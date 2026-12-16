"""Tests for the activity routes."""

from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import func, select

from app.models.activity import Activity
from app.models.activity_duplicate_dismissal import ActivityDuplicateDismissal
from app.models.activity_validation import ActivityValidation
from app.models.itinerary_composition import ItineraryComposition
from app.models.status import ReviewStatus, ValidationResult
from app.schemas.user import AdminCreate
from app.services import activity as activity_service
from app.services import user as user_service


@pytest.fixture
def guide_id(client):
    """Id of a guide that describes the activities of a test."""
    return client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    ).json()["id"]


@pytest.fixture
def refs(client, guide_id):
    """Category, activity type, guide and attraction every activity needs."""
    category = client.post("/api/categories/create", json={"name": "Adventure"}).json()
    client.post("/api/activity-types", json={"code": "HIKE", "name": "Hiking"})
    attraction = client.post(
        "/api/attractions",
        json={
            "name": "Malecón",
            "address": "Av. del Puerto",
            "latitude": 23.14,
            "longitude": -82.36,
        },
    ).json()
    return {
        "category_id": category["id"],
        "activity_type_code": "HIKE",
        "guide_id": guide_id,
        "attraction_id": attraction["id"],
    }


@pytest.fixture
def as_guide(as_user, guide_id):
    """Context manager that makes the client call as the test guide."""
    return lambda: as_user(guide_id)


def _create(client, as_guide, refs, name="Hiking", effort_level=3, duration=90, **overrides):
    # The body the frontend sends: the author comes from the token, not from here
    payload = {
        "name": name,
        "effort_level": effort_level,
        "duration": duration,
        **{field: value for field, value in refs.items() if field != "guide_id"},
        **overrides,
    }
    with as_guide():
        return client.post("/api/activities", json=payload)


def test_create_activity_returns_201(client, as_guide, refs):
    response = _create(client, as_guide, refs)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Hiking"
    assert body["duration"] == 90
    assert body["category_id"] == refs["category_id"]
    assert body["activity_type_code"] == "HIKE"
    assert body["guide_id"] == refs["guide_id"]
    assert body["attraction_id"] == refs["attraction_id"]
    assert body["status"] == "pending"
    assert body["creation_date"] == date.today().isoformat()
    assert body["attraction_name"] == "Malecón"
    assert body["author_name"] == "Gil"
    assert body["uses"] == 0
    assert body["last_validation"] is None


def test_create_activity_returns_422_without_duration(client, as_guide, refs):
    with as_guide():
        response = client.post(
            "/api/activities", json={"name": "Hiking", "effort_level": 3, **refs}
        )

    assert response.status_code == 422


def test_create_activity_returns_422_for_non_positive_duration(client, as_guide, refs):
    response = _create(client, as_guide, refs, duration=0)

    assert response.status_code == 422


@pytest.mark.parametrize("missing", ["activity_type_code", "category_id", "attraction_id"])
def test_create_activity_without_a_foreign_key_returns_422(client, as_guide, refs, missing):
    payload = {"name": "Hiking", "effort_level": 3, "duration": 90}
    payload.update({k: v for k, v in refs.items() if k != missing})

    with as_guide():
        response = client.post("/api/activities", json=payload)

    assert response.status_code == 422


def test_create_activity_returns_403_for_non_guide(client, refs):
    response = client.post(
        "/api/activities", json={"name": "Hiking", "effort_level": 3, "duration": 90, **refs}
    )

    assert response.status_code == 403


def test_create_activity_author_is_the_logged_in_guide(client, as_guide, refs, other_guide_id):
    # Gil tries to describe it in Olga's name: the guide in the body is ignored
    response = _create(client, as_guide, refs, guide_id=other_guide_id)

    assert response.status_code == 201
    assert response.json()["guide_id"] == refs["guide_id"]
    assert response.json()["author_name"] == "Gil"


@pytest.mark.parametrize(
    "field, value, text",
    [
        ("category_id", 999999, "Category"),
        ("activity_type_code", "MISSING", "Activity Type"),
        ("attraction_id", 999999, "Attraction"),
    ],
)
def test_create_activity_with_unknown_reference_returns_404(
    client, as_guide, refs, field, value, text
):
    response = _create(client, as_guide, refs, **{field: value})

    assert response.status_code == 404
    assert text in response.json()["detail"]


def test_create_activity_with_repeated_name_in_attraction_returns_409(client, as_guide, refs):
    _create(client, as_guide, refs, name="Tour")

    response = _create(client, as_guide, refs, name="Tour")

    assert response.status_code == 409


def test_list_activities_includes_created_activity(client, as_guide, refs):
    _create(client, as_guide, refs)

    response = client.get("/api/activities")

    assert response.status_code == 200
    assert any(a["name"] == "Hiking" for a in response.json())


def test_get_activity_returns_404_when_missing(client):
    response = client.get("/api/activities/999999")

    assert response.status_code == 404


@pytest.fixture
def other_guide_id(client):
    """Id of a guide who didn't describe the activities of a test."""
    return client.post(
        "/api/users",
        json={
            "name": "Olga",
            "role": "guide",
            "email": "olga@example.com",
            "password": "x",
            "specialty": "Art",
        },
    ).json()["id"]


def test_get_activity_shows_a_pending_activity_to_its_author(client, as_guide, refs):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.get(f"/api/activities/{created['id']}")

    assert response.status_code == 200


def test_get_activity_hides_a_pending_activity_from_other_guides(
    client, as_guide, as_user, refs, other_guide_id
):
    created = _create(client, as_guide, refs).json()

    with as_user(other_guide_id):
        detail = client.get(f"/api/activities/{created['id']}")
        listed = client.get("/api/activities").json()

    assert detail.status_code == 404
    assert listed == []


def test_update_activity_changes_name(client, as_guide, refs):
    created = _create(client, as_guide, refs, name="Old", effort_level=1).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={"name": "New"})

    assert response.status_code == 200
    assert response.json()["name"] == "New"


def test_update_activity_changes_duration(client, as_guide, refs):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={"duration": 45})

    assert response.status_code == 200
    assert response.json()["duration"] == 45


def test_update_activity_with_only_effort_level_keeps_the_rest(client, as_guide, refs):
    created = _create(client, as_guide, refs, name="Temp", effort_level=1).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={"effort_level": 5})

    assert response.status_code == 200
    body = response.json()
    assert body["effort_level"] == 5
    assert body["category_id"] == refs["category_id"]
    assert body["guide_id"] == refs["guide_id"]
    assert body["attraction_id"] == refs["attraction_id"]


def test_update_activity_ignores_status(client, as_guide, refs):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={"status": "approved"})

    assert response.status_code == 200
    assert response.json()["status"] == "pending"


@pytest.mark.parametrize(
    "field, text", [("category_id", "Category"), ("attraction_id", "Attraction")]
)
def test_update_activity_with_unknown_reference_returns_404(client, as_guide, refs, field, text):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={field: 999999})

    assert response.status_code == 404
    assert text in response.json()["detail"]


@pytest.mark.parametrize("field", ["category_id", "attraction_id"])
def test_update_activity_with_null_foreign_key_returns_422(client, as_guide, refs, field):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.patch(f"/api/activities/{created['id']}", json={field: None})

    assert response.status_code == 422


def test_update_activity_to_a_taken_name_returns_409(client, as_guide, refs):
    _create(client, as_guide, refs, name="Taken")
    other = _create(client, as_guide, refs, name="Free").json()

    with as_guide():
        response = client.patch(f"/api/activities/{other['id']}", json={"name": "Taken"})

    assert response.status_code == 409


def test_update_activity_returns_403_for_a_guide_who_did_not_describe_it(
    client, as_guide, as_user, refs, other_guide_id, approve_activity
):
    created = _create(client, as_guide, refs).json()
    approve_activity(created["id"])  # Olga can see it now, but it is still Gil's

    with as_user(other_guide_id):
        response = client.patch(f"/api/activities/{created['id']}", json={"name": "Mine"})

    assert response.status_code == 403


def test_update_activity_hides_a_pending_activity_of_another_guide(
    client, as_guide, as_user, refs, other_guide_id
):
    created = _create(client, as_guide, refs).json()

    with as_user(other_guide_id):
        response = client.patch(f"/api/activities/{created['id']}", json={"name": "Mine"})

    assert response.status_code == 404


def test_update_activity_returns_403_for_admin(client, as_guide, refs):
    created = _create(client, as_guide, refs).json()

    response = client.patch(f"/api/activities/{created['id']}", json={"name": "New"})

    assert response.status_code == 403


def test_update_activity_cannot_hand_it_to_another_guide(client, as_guide, refs, other_guide_id):
    created = _create(client, as_guide, refs).json()

    with as_guide():
        response = client.patch(
            f"/api/activities/{created['id']}", json={"guide_id": other_guide_id}
        )

    assert response.status_code == 200
    assert response.json()["guide_id"] == refs["guide_id"]


def test_delete_activity_removes_it(client, as_guide, refs):
    created = _create(client, as_guide, refs, name="Temp", effort_level=1).json()

    response = client.delete(f"/api/activities/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/activities/{created['id']}").status_code == 404


def test_delete_activity_returns_403_for_guide(client, as_guide, refs):
    created = _create(client, as_guide, refs, name="Temp", effort_level=1).json()

    with as_guide():
        response = client.delete(f"/api/activities/{created['id']}")

    assert response.status_code == 403


def test_list_activities_filters_by_status(client, as_guide, refs, approve_activity):
    approved = _create(client, as_guide, refs, name="A", effort_level=1).json()
    _create(client, as_guide, refs, name="B", effort_level=1)
    approve_activity(approved["id"])

    response = client.get("/api/activities", params={"status": "approved"})

    assert response.status_code == 200
    assert [a["id"] for a in response.json()] == [approved["id"]]


def test_activities_by_type_returns_only_that_type_ordered_by_name(client, as_guide, refs):
    client.post("/api/activity-types", json={"code": "MUSEUM", "name": "Museum"})
    _create(client, as_guide, refs, name="Beta")
    _create(client, as_guide, refs, name="Alpha")
    _create(client, as_guide, refs, name="Louvre", activity_type_code="MUSEUM")

    response = client.get("/api/activities/by_type/HIKE")

    assert response.status_code == 200
    assert [a["name"] for a in response.json()] == ["Alpha", "Beta"]


def test_activities_by_type_returns_404_when_type_is_missing(client):
    response = client.get("/api/activities/by_type/MISSING")

    assert response.status_code == 404


@pytest.fixture
def review(db_session):
    """Return a function that stores an administrator's review of an activity on a given day.

    It writes straight to the database instead of using the validation route, so these
    tests don't depend on how that route identifies the administrator (#267).
    """

    def store(activity, reviewer, day, result, observations=None):
        admin = user_service.create_user(
            db_session,
            AdminCreate(
                name=reviewer, role="admin", email=f"{reviewer.lower()}@example.com", password="x"
            ),
        )
        db_session.add(
            ActivityValidation(
                activity_id=activity.id,
                admin_id=admin.id,
                validation_date=datetime(2026, 11, day, tzinfo=UTC),
                result=result,
                observations=observations,
            )
        )
        db_session.commit()

    return store


def test_get_activity_returns_its_latest_validation(client, insert_activity, review):
    activity = insert_activity()
    # The newest is stored in the middle: neither the first nor the last added is the answer
    review(activity, "Ana", 1, ValidationResult.REJECTED, "Duplicate of the castle tour")
    review(activity, "Bea", 3, ValidationResult.APPROVED)
    review(activity, "Carla", 2, ValidationResult.REJECTED, "Missing the meeting point")

    last = client.get(f"/api/activities/{activity.id}").json()["last_validation"]

    assert last["reviewer_name"] == "Bea"
    assert last["result"] == "approved"
    assert last["observations"] is None
    assert last["validation_date"].startswith("2026-11-03")


def test_rejected_activity_shows_why_it_was_rejected(client, insert_activity, review):
    activity = insert_activity()
    review(activity, "Ana", 1, ValidationResult.REJECTED, "Duplicate of the castle tour")

    last = client.get(f"/api/activities/{activity.id}").json()["last_validation"]

    assert last["reviewer_name"] == "Ana"
    assert last["result"] == "rejected"
    assert last["observations"] == "Duplicate of the castle tour"


# --- duplicated activities (RF-06, RN-03) --------------------------------------------------


def _other_attraction(client):
    """Id of a second attraction."""
    return client.post(
        "/api/attractions",
        json={"name": "Catedral", "address": "Av. 2", "latitude": 23.13, "longitude": -82.36},
    ).json()["id"]


def _place(db_session, itinerary_id, activity_id, order=1):
    db_session.add(
        ItineraryComposition(
            itinerary_id=itinerary_id,
            activity_id=activity_id,
            order=order,
            day=1,
            start_time=time(9, 0),
        )
    )
    db_session.commit()


def _dismissals(db_session):
    return db_session.scalar(select(func.count()).select_from(ActivityDuplicateDismissal))


def test_create_activity_warns_about_a_similar_one_in_the_same_attraction(
    client, as_guide, refs, approve_activity
):
    existing = _create(client, as_guide, refs, name="Visita al museo").json()
    approve_activity(existing["id"])

    response = _create(client, as_guide, refs, name="Visita al museo.")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["possible_duplicates"] == [
        {"id": existing["id"], "name": "Visita al museo", "status": "approved"}
    ]


def test_create_activity_warns_about_a_pending_one_of_the_same_guide(client, as_guide, refs):
    first = _create(client, as_guide, refs, name="Visita al museo").json()

    response = _create(client, as_guide, refs, name="Visita al museo.")

    assert response.json()["possible_duplicates"] == [
        {"id": first["id"], "name": "Visita al museo", "status": "pending"}
    ]


def test_create_activity_without_similar_ones_has_no_warning(client, as_guide, refs):
    _create(client, as_guide, refs, name="Visita al museo")

    response = _create(client, as_guide, refs, name="Paseo en bote")

    assert response.status_code == 201
    assert response.json()["possible_duplicates"] == []


def test_create_activity_ignores_similar_ones_of_another_attraction(client, as_guide, refs):
    other = _other_attraction(client)
    _create(client, as_guide, refs, name="Visita al museo", attraction_id=other)

    response = _create(client, as_guide, refs, name="Visita al museo.")

    assert response.json()["possible_duplicates"] == []


def test_create_activity_does_not_reveal_pending_ones_of_other_guides(
    client, as_guide, as_user, refs, other_guide_id
):
    _create(client, as_guide, refs, name="Visita al museo")
    payload = {
        "name": "Visita al museo.",
        "effort_level": 3,
        "duration": 90,
        **{k: v for k, v in refs.items() if k != "guide_id"},
    }

    with as_user(other_guide_id):
        response = client.post("/api/activities", json=payload)

    assert response.status_code == 201
    assert response.json()["possible_duplicates"] == []


def test_list_duplicates_returns_the_suspicious_pairs(client, as_guide, refs):
    first = _create(client, as_guide, refs, name="Visita al museo").json()
    second = _create(client, as_guide, refs, name="Visita al museo.").json()
    _create(client, as_guide, refs, name="Paseo en bote")

    response = client.get("/api/activities/duplicates")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["pair"] == f"{first['id']}-{second['id']}"
    assert body[0]["similarity"] >= activity_service.SIMILARITY_THRESHOLD
    assert body[0]["first"]["id"] == first["id"]
    assert body[0]["second"]["id"] == second["id"]
    assert body[0]["first"]["attraction_name"] == "Malecón"


def test_list_duplicates_does_not_pair_activities_of_different_attractions(
    client, as_guide, refs
):
    other = _other_attraction(client)
    _create(client, as_guide, refs, name="Visita al museo")
    _create(client, as_guide, refs, name="Visita al museo.", attraction_id=other)

    assert client.get("/api/activities/duplicates").json() == []


def test_list_duplicates_leaves_out_rejected_activities(client, as_guide, refs, db_session):
    _create(client, as_guide, refs, name="Visita al museo")
    rejected = _create(client, as_guide, refs, name="Visita al museo.").json()
    db_session.get(Activity, rejected["id"]).status = ReviewStatus.REJECTED
    db_session.commit()

    assert client.get("/api/activities/duplicates").json() == []


def test_list_duplicates_returns_403_for_a_guide(client, as_guide):
    with as_guide():
        response = client.get("/api/activities/duplicates")

    assert response.status_code == 403


def test_dismiss_removes_the_pair_from_the_list(client, as_guide, refs):
    first = _create(client, as_guide, refs, name="Visita al museo").json()
    second = _create(client, as_guide, refs, name="Visita al museo.").json()
    url = f"/api/activities/duplicates/{first['id']}-{second['id']}/dismiss"

    response = client.post(url)

    assert response.status_code == 204
    assert client.get("/api/activities/duplicates").json() == []


def test_dismiss_accepts_the_ids_in_any_order_and_twice(client, as_guide, refs, db_session):
    first = _create(client, as_guide, refs, name="Visita al museo").json()
    second = _create(client, as_guide, refs, name="Visita al museo.").json()

    one = client.post(f"/api/activities/duplicates/{second['id']}-{first['id']}/dismiss")
    two = client.post(f"/api/activities/duplicates/{first['id']}-{second['id']}/dismiss")

    assert one.status_code == 204
    assert two.status_code == 204
    assert _dismissals(db_session) == 1


def test_dismiss_returns_422_for_a_malformed_pair(client):
    assert client.post("/api/activities/duplicates/abc/dismiss").status_code == 422
    assert client.post("/api/activities/duplicates/1-2-3/dismiss").status_code == 422


def test_dismiss_returns_409_for_the_same_activity_twice(client, as_guide, refs):
    activity = _create(client, as_guide, refs, name="Visita al museo").json()
    pair = f"{activity['id']}-{activity['id']}"

    response = client.post(f"/api/activities/duplicates/{pair}/dismiss")

    assert response.status_code == 409


def test_dismiss_returns_404_for_a_missing_activity(client):
    assert client.post("/api/activities/duplicates/998-999/dismiss").status_code == 404


def test_dismiss_returns_403_for_a_guide(client, as_guide, refs):
    first = _create(client, as_guide, refs, name="Visita al museo").json()
    second = _create(client, as_guide, refs, name="Visita al museo.").json()
    pair = f"{first['id']}-{second['id']}"

    with as_guide():
        response = client.post(f"/api/activities/duplicates/{pair}/dismiss")

    assert response.status_code == 403


def test_merge_moves_the_uses_and_deletes_the_other_activity(
    client, as_guide, refs, approve_activity, db_session, itinerary_of
):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.").json()
    approve_activity(keep["id"])
    itinerary_id = itinerary_of(refs["guide_id"])
    _place(db_session, itinerary_id, drop["id"])

    response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 200
    assert response.json()["id"] == keep["id"]
    assert client.get(f"/api/activities/{drop['id']}").status_code == 404
    assert db_session.get(ItineraryComposition, (itinerary_id, keep["id"])) is not None
    assert db_session.get(ItineraryComposition, (itinerary_id, drop["id"])) is None


def test_merge_removes_the_dismissed_pairs_of_the_deleted_activity(
    client, as_guide, refs, approve_activity, db_session
):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.").json()
    approve_activity(keep["id"])
    client.post(f"/api/activities/duplicates/{keep['id']}-{drop['id']}/dismiss")

    response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 200
    assert _dismissals(db_session) == 0


def test_merge_returns_409_when_both_are_in_the_same_itinerary(
    client, as_guide, refs, approve_activity, db_session, itinerary_of
):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.").json()
    approve_activity(keep["id"])
    itinerary_id = itinerary_of(refs["guide_id"])
    _place(db_session, itinerary_id, keep["id"], order=1)
    _place(db_session, itinerary_id, drop["id"], order=2)

    response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 409
    assert str(itinerary_id) in response.json()["detail"]
    assert client.get(f"/api/activities/{drop['id']}").status_code == 200


def test_merge_returns_409_into_an_activity_that_is_not_approved(client, as_guide, refs):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.").json()

    response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 409


def test_merge_returns_409_into_itself(client, as_guide, refs, approve_activity):
    activity = _create(client, as_guide, refs, name="Visita al museo").json()
    approve_activity(activity["id"])

    response = client.post(
        f"/api/activities/{activity['id']}/merge", json={"into": activity["id"]}
    )

    assert response.status_code == 409


def test_merge_returns_409_for_activities_of_different_attractions(
    client, as_guide, refs, approve_activity
):
    other = _other_attraction(client)
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.", attraction_id=other).json()
    approve_activity(keep["id"])

    response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 409


def test_merge_returns_404_for_a_missing_activity(client, as_guide, refs, approve_activity):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    approve_activity(keep["id"])

    missing_source = client.post("/api/activities/999999/merge", json={"into": keep["id"]})
    missing_target = client.post(f"/api/activities/{keep['id']}/merge", json={"into": 999999})

    assert missing_source.status_code == 404
    assert missing_target.status_code == 404


def test_merge_returns_422_without_the_activity_to_keep(client, as_guide, refs):
    activity = _create(client, as_guide, refs, name="Visita al museo").json()

    response = client.post(f"/api/activities/{activity['id']}/merge", json={})

    assert response.status_code == 422


def test_merge_returns_403_for_a_guide(client, as_guide, refs, approve_activity):
    keep = _create(client, as_guide, refs, name="Visita al museo").json()
    drop = _create(client, as_guide, refs, name="Visita al museo.").json()
    approve_activity(keep["id"])

    with as_guide():
        response = client.post(f"/api/activities/{drop['id']}/merge", json={"into": keep["id"]})

    assert response.status_code == 403
