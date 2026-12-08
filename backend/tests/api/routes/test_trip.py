"""Tests for the trip routes consumed by the tourist screens."""

from datetime import date

from app.models.assignment import Assignment
from app.models.visit import Visit
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.user import GuideCreate
from app.services import authorization as authorization_service
from app.services import user as user_service


def _assign(db_session, scenario, tourist_id, assignment_date):
    """Assign the scenario itinerary to a tourist on a date."""
    assignment = Assignment(
        itinerary_id=scenario["itinerary_id"],
        tourist_id=tourist_id,
        assignment_date=assignment_date,
        admin_id=scenario["admin_id"],
    )
    db_session.add(assignment)
    db_session.commit()
    return assignment


def _visit_url(scenario, activity=0, tourist="tourist_id"):
    """URL of the trip visit endpoint used by the frontend."""
    return (
        f"/api/assignments/{scenario['itinerary_id']}/{scenario[tourist]}"
        f"/visits/{scenario['activity_ids'][activity]}"
    )


def _rating_url(scenario, tourist="tourist_id"):
    """URL of the trip rating endpoint used by the frontend."""
    return f"/api/assignments/{scenario['itinerary_id']}/{scenario[tourist]}"


def _create_visit(db_session, scenario, activity=0, **overrides):
    """Store a visit of the scenario assignment."""
    visit = Visit(
        itinerary_id=scenario["itinerary_id"],
        tourist_id=scenario["tourist_id"],
        assignment_date=scenario["assignment_date"],
        activity_id=scenario["activity_ids"][activity],
        status=overrides.pop("status", "done"),
        rating=overrides.pop("rating", 4),
        **overrides,
    )
    db_session.add(visit)
    db_session.commit()
    return visit


# list


def test_my_assignments_returns_the_tourist_trips(client, as_user, db_session, visit_scenario):
    today = date.today()
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], today)

    with as_user(visit_scenario["tourist_id"]):
        response = client.get("/api/me/assignments")

    assert response.status_code == 200
    trips = response.json()
    current = next(item for item in trips if item["start_date"] == today.isoformat())
    assert current == {
        "itinerary_id": visit_scenario["itinerary_id"],
        "package_name": "Andes",
        "guide_name": "Gil",
        "status": "in_progress",
        "start_date": today.isoformat(),
        "end_date": today.isoformat(),
        "days": 1,
        "activity_count": 2,
        "effort": {"low": 0, "medium": 0, "high": 2},
        "rating": None,
    }


def test_my_assignments_are_scoped_to_the_authenticated_tourist(
    client, as_user, visit_scenario
):
    with as_user(visit_scenario["stranger_id"]):
        response = client.get("/api/me/assignments")

    assert response.status_code == 200
    assert response.json() == []


def test_my_assignments_reject_non_tourists(client):
    assert client.get("/api/me/assignments").status_code == 403


# detail


def test_my_assignment_returns_the_trip_days(client, as_user, db_session, visit_scenario):
    _create_visit(db_session, visit_scenario, rating=5)

    with as_user(visit_scenario["tourist_id"]):
        response = client.get(f"/api/me/assignments/{visit_scenario['itinerary_id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "finished"
    assert body["comment"] is None
    assert body["trip_days"][0]["date"] == visit_scenario["assignment_date"].isoformat()
    assert body["trip_days"][0]["stops"][0]["visit_status"] == "done"
    assert body["trip_days"][0]["stops"][0]["rating"] == 5


def test_my_assignment_hides_another_tourists_trip(client, as_user, visit_scenario):
    with as_user(visit_scenario["stranger_id"]):
        response = client.get(f"/api/me/assignments/{visit_scenario['itinerary_id']}")

    assert response.status_code == 404


def test_my_assignment_returns_404_when_missing(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        response = client.get("/api/me/assignments/999")

    assert response.status_code == 404


def test_my_assignment_rejects_non_tourists(client, visit_scenario):
    response = client.get(f"/api/me/assignments/{visit_scenario['itinerary_id']}")

    assert response.status_code == 403


# visits


def test_record_visit_persists_a_done_activity_without_rating(
    client, as_user, db_session, visit_scenario
):
    with as_user(visit_scenario["tourist_id"]):
        response = client.put(_visit_url(visit_scenario), json={"status": "done", "rating": None})

    assert response.status_code == 200
    assert response.json()["visit_status"] == "done"
    assert response.json()["rating"] is None
    assert (
        db_session.get(
            Visit,
            (
                visit_scenario["itinerary_id"],
                visit_scenario["tourist_id"],
                visit_scenario["assignment_date"],
                visit_scenario["activity_ids"][0],
            ),
        )
        is not None
    )


def test_record_visit_updates_the_rating(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        client.put(_visit_url(visit_scenario), json={"status": "done", "rating": None})
        response = client.put(_visit_url(visit_scenario), json={"status": "done", "rating": 5})

    assert response.status_code == 200
    assert response.json()["rating"] == 5


def test_record_visit_with_null_status_leaves_it_pending(
    client, as_user, db_session, visit_scenario
):
    _create_visit(db_session, visit_scenario)

    with as_user(visit_scenario["tourist_id"]):
        response = client.put(_visit_url(visit_scenario), json={"status": None, "rating": None})

    assert response.status_code == 200
    assert response.json()["visit_status"] is None
    assert response.json()["rating"] is None


def test_record_visit_rejects_acting_for_another_tourist(
    client, as_user, visit_scenario
):
    with as_user(visit_scenario["tourist_id"]):
        response = client.put(
            _visit_url(visit_scenario, tourist="other_tourist_id"),
            json={"status": "done", "rating": None},
        )

    assert response.status_code == 403


def test_record_visit_returns_404_for_an_activity_outside_the_itinerary(
    client, as_user, visit_scenario
):
    url = (
        f"/api/assignments/{visit_scenario['itinerary_id']}/{visit_scenario['tourist_id']}"
        f"/visits/{visit_scenario['outside_activity_id']}"
    )
    with as_user(visit_scenario["tourist_id"]):
        response = client.put(url, json={"status": "done", "rating": None})

    assert response.status_code == 404


def test_record_visit_returns_404_without_assignment(client, as_user, visit_scenario):
    with as_user(visit_scenario["stranger_id"]):
        response = client.put(
            _visit_url(visit_scenario, tourist="stranger_id"),
            json={"status": "done", "rating": None},
        )

    assert response.status_code == 404


def test_record_visit_rejects_an_unknown_status(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        response = client.put(
            _visit_url(visit_scenario), json={"status": "pending", "rating": None}
        )

    assert response.status_code == 422


def test_record_visit_rejects_non_tourists(client, visit_scenario):
    response = client.put(_visit_url(visit_scenario), json={"status": "done", "rating": None})

    assert response.status_code == 403


# trip rating


def test_rate_trip_persists_the_rating_and_comment(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        response = client.patch(
            _rating_url(visit_scenario), json={"rating": 5, "comment": "Great trip"}
        )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "finished"
    assert body["rating"] == 5
    assert body["comment"] == "Great trip"


def test_rate_trip_can_be_read_back(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        client.patch(_rating_url(visit_scenario), json={"rating": 4, "comment": "Nice"})
        response = client.get(f"/api/me/assignments/{visit_scenario['itinerary_id']}")

    assert response.json()["rating"] == 4
    assert response.json()["comment"] == "Nice"


def test_rate_trip_returns_409_when_the_trip_is_not_finished(
    client, as_user, db_session, visit_scenario
):
    _assign(db_session, visit_scenario, visit_scenario["tourist_id"], date.today())

    with as_user(visit_scenario["tourist_id"]):
        response = client.patch(_rating_url(visit_scenario), json={"rating": 5, "comment": ""})

    assert response.status_code == 409


def test_rate_trip_rejects_an_invalid_rating(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        response = client.patch(_rating_url(visit_scenario), json={"rating": 6, "comment": ""})

    assert response.status_code == 422


def test_rate_trip_rejects_acting_for_another_tourist(client, as_user, visit_scenario):
    with as_user(visit_scenario["tourist_id"]):
        response = client.patch(
            _rating_url(visit_scenario, tourist="other_tourist_id"),
            json={"rating": 5, "comment": ""},
        )

    assert response.status_code == 403


def test_rate_trip_returns_404_without_assignment(client, as_user, visit_scenario):
    with as_user(visit_scenario["stranger_id"]):
        response = client.patch(
            _rating_url(visit_scenario, tourist="stranger_id"),
            json={"rating": 5, "comment": ""},
        )

    assert response.status_code == 404


def test_rate_trip_rejects_non_tourists(client, visit_scenario):
    response = client.patch(_rating_url(visit_scenario), json={"rating": 5, "comment": ""})

    assert response.status_code == 403


# support guides


def test_support_guides_lists_the_other_authorized_guides(
    client, as_user, db_session, visit_scenario, itinerary_owners
):
    support = user_service.create_user(
        db_session,
        GuideCreate(
            name="Bea",
            role="guide",
            email="bea@example.com",
            password="x",
            specialty="Nature",
        ),
    )
    user_service.create_user(
        db_session,
        GuideCreate(
            name="Cleo",
            role="guide",
            email="cleo@example.com",
            password="x",
            specialty="Art",
        ),
    )
    authorization_service.create_authorization(
        db_session,
        itinerary_owners["package_id"],
        support.id,
        AuthorizationUpsert(can_generate=True),
    )

    with as_user(visit_scenario["tourist_id"]):
        response = client.get(
            f"/api/me/assignments/{visit_scenario['itinerary_id']}/support-guides"
        )

    assert response.status_code == 200
    assert response.json() == [{"id": support.id, "name": "Bea", "specialty": "Nature"}]


def test_support_guides_hide_another_tourists_trip(client, as_user, visit_scenario):
    with as_user(visit_scenario["stranger_id"]):
        response = client.get(
            f"/api/me/assignments/{visit_scenario['itinerary_id']}/support-guides"
        )

    assert response.status_code == 404


def test_support_guides_reject_non_tourists(client, visit_scenario):
    response = client.get(
        f"/api/me/assignments/{visit_scenario['itinerary_id']}/support-guides"
    )

    assert response.status_code == 403
