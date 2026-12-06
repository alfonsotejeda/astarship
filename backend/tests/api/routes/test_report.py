"""Tests for the report routes."""

from datetime import date, datetime

import pytest

from app.models.assignment import Assignment
from app.models.itinerary_composition import ItineraryComposition
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.travel_group import TravelGroup
from app.models.visit import Visit
from app.schemas.itinerary import ItineraryCreate
from app.schemas.user import AdminCreate, TouristCreate
from app.services import itinerary as itinerary_service
from app.services import user as user_service


def test_rc1_returns_rows_and_chart(client, create_itinerary, itinerary_owners):
    itinerary_id = create_itinerary(activity_count=3)

    response = client.get("/api/reports/rc1")

    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == [
        {
            "id": itinerary_id,
            "package_id": itinerary_owners["package_id"],
            "package_name": "Andes",
            "guide_id": itinerary_owners["guide_id"],
            "creator": "Gil",
            "creation_date": "2026-01-01",
            "status": "pending",
            "activity_count": 3,
            "proportion_types": [],
            "proportion_categories": [],
        }
    ]
    assert body["chart"] == [
        {
            "guide_id": itinerary_owners["guide_id"],
            "creator": "Gil",
            "status": "pending",
            "count": 1,
        }
    ]


def test_rc1_applies_package_and_date_filters(client, create_itinerary, itinerary_owners):
    create_itinerary()

    other_package = client.get(
        "/api/reports/rc1", params={"package_id": itinerary_owners["package_id"] + 1}
    )
    out_of_range = client.get("/api/reports/rc1", params={"date_from": "2026-02-01"})
    in_range = client.get(
        "/api/reports/rc1",
        params={
            "package_id": itinerary_owners["package_id"],
            "date_from": "2026-01-01",
            "date_to": "2026-01-31",
        },
    )

    assert other_package.json() == {"rows": [], "chart": []}
    assert out_of_range.json() == {"rows": [], "chart": []}
    assert len(in_range.json()["rows"]) == 1


def test_rc1_accepts_sort_column_and_order(client, create_itinerary):
    first = create_itinerary(activity_count=2)
    second = create_itinerary(activity_count=5)

    response = client.get("/api/reports/rc1", params={"sort": "activity_count", "order": "desc"})

    assert [row["id"] for row in response.json()["rows"]] == [second, first]


def test_rc1_rejects_unknown_sort_column(client):
    response = client.get("/api/reports/rc1", params={"sort": "password"})

    assert response.status_code == 422


def test_rc1_rejects_inverted_date_range(client):
    response = client.get(
        "/api/reports/rc1", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}
    )

    assert response.status_code == 422


def _create_user(client, role, email, **fields) -> int:
    return client.post(
        "/api/users",
        json={"name": "Una", "role": role, "email": email, "password": "x", **fields},
    ).json()["id"]


def _create_package(client, name) -> int:
    admin_id = _create_user(client, "admin", f"{name}@example.com")
    return client.post(
        "/api/packages", json={"name": name, "destination": "Peru", "admin_id": admin_id}
    ).json()["id"]


def test_rc1_is_available_to_the_operations_manager(client, as_user, create_itinerary):
    create_itinerary()
    manager_id = _create_user(client, "operations_manager", "una@example.com")

    with as_user(manager_id):
        response = client.get("/api/reports/rc1")

    assert response.status_code == 200
    assert len(response.json()["rows"]) == 1


def test_rc1_is_forbidden_to_tourists(client, as_user, create_itinerary):
    create_itinerary()
    tourist_id = _create_user(client, "tourist", "ada@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc1")

    assert response.status_code == 403


def test_rc1_shows_a_guide_every_package_regardless_of_authorization(
    client, as_user, db_session, create_itinerary, itinerary_owners
):
    create_itinerary()
    other_package_id = _create_package(client, "Alps")
    other_guide_id = _create_user(client, "guide", "ana@example.com", specialty="Nature")
    itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=2,
            package_id=other_package_id,
            guide_id=other_guide_id,
        ),
    )

    with as_user(itinerary_owners["guide_id"]):
        response = client.get("/api/reports/rc1")

    assert response.status_code == 200
    assert {row["package_name"] for row in response.json()["rows"]} == {"Andes", "Alps"}


def test_rc1_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc1")

    assert response.status_code == 401


def test_rc2_returns_rows_chart_and_summary(client, rc2_data):
    response = client.get("/api/reports/rc2")

    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == [
        {
            "activity_id": rc2_data["peak_id"],
            "activity_name": "Peak",
            "category_id": rc2_data["hiking_category_id"],
            "category_name": "Hiking routes",
            "activity_type_code": "hike",
            "activity_type_name": "Hike",
            "effort": "high",
            "uses": 3,
            "percentage": pytest.approx(3 / 7 * 100),
        },
        {
            "activity_id": rc2_data["forest_id"],
            "activity_name": "Forest",
            "category_id": rc2_data["hiking_category_id"],
            "category_name": "Hiking routes",
            "activity_type_code": "hike",
            "activity_type_name": "Hike",
            "effort": "medium",
            "uses": 2,
            "percentage": pytest.approx(2 / 7 * 100),
        },
        {
            "activity_id": rc2_data["river_id"],
            "activity_name": "River",
            "category_id": rc2_data["water_category_id"],
            "category_name": "Water",
            "activity_type_code": "boat",
            "activity_type_name": "Boat",
            "effort": "low",
            "uses": 2,
            "percentage": pytest.approx(2 / 7 * 100),
        },
    ]
    assert body["chart"] == [
        {
            "category_id": rc2_data["hiking_category_id"],
            "category": "Hiking routes",
            "low": 0,
            "medium": 2,
            "high": 3,
        },
        {
            "category_id": rc2_data["water_category_id"],
            "category": "Water",
            "low": 2,
            "medium": 0,
            "high": 0,
        },
    ]
    assert body["summary"] == {
        "final_itineraries": 4,
        "distinct_activities": 3,
        "total_uses": 7,
        "high_effort_uses": 3,
    }


def test_rc2_applies_package_and_date_filters(client, rc2_data):
    other_package = client.get("/api/reports/rc2", params={"package_id": rc2_data["alps_id"]})
    out_of_range = client.get("/api/reports/rc2", params={"date_from": "2026-04-01"})
    in_range = client.get(
        "/api/reports/rc2",
        params={
            "package_id": rc2_data["andes_id"],
            "date_from": "2026-02-01",
            "date_to": "2026-02-28",
        },
    )

    assert [row["activity_name"] for row in other_package.json()["rows"]] == ["River"]
    assert other_package.json()["summary"]["final_itineraries"] == 1
    assert out_of_range.json() == {
        "rows": [],
        "chart": [],
        "summary": {
            "final_itineraries": 0,
            "distinct_activities": 0,
            "total_uses": 0,
            "high_effort_uses": 0,
        },
    }
    assert [row["activity_name"] for row in in_range.json()["rows"]] == ["Peak", "River"]
    assert in_range.json()["summary"]["final_itineraries"] == 1


def test_rc2_accepts_sort_column_and_order(client, rc2_data):
    response = client.get("/api/reports/rc2", params={"sort": "effort", "order": "asc"})

    assert [row["activity_name"] for row in response.json()["rows"]] == [
        "River",
        "Forest",
        "Peak",
    ]


def test_rc2_rejects_unknown_sort_column(client):
    response = client.get("/api/reports/rc2", params={"sort": "password"})

    assert response.status_code == 422


def test_rc2_rejects_inverted_date_range(client):
    response = client.get(
        "/api/reports/rc2", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}
    )

    assert response.status_code == 422


def test_rc2_is_available_to_the_operations_manager(client, as_user, rc2_data):
    manager_id = _create_user(client, "operations_manager", "rc2-manager@example.com")

    with as_user(manager_id):
        response = client.get("/api/reports/rc2")

    assert response.status_code == 200
    assert len(response.json()["rows"]) == 3


def test_rc2_is_forbidden_to_tourists(client, as_user, rc2_data):
    tourist_id = _create_user(client, "tourist", "rc2-tourist@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc2")

    assert response.status_code == 403


def test_rc2_shows_a_guide_every_package(client, as_user, itinerary_owners, rc2_data):
    with as_user(itinerary_owners["guide_id"]):
        response = client.get("/api/reports/rc2")

    assert response.status_code == 200
    # The guide is only authorized for Andes, but the report counts the Alps itinerary too.
    assert response.json()["summary"]["final_itineraries"] == 4


def test_rc2_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc2")

    assert response.status_code == 401


def test_rc4_returns_rows_chart_summary_and_filter_options(client, rc4_data):
    response = client.get("/api/reports/rc4")

    assert response.status_code == 200
    body = response.json()
    assert [(row["id"], row["effort"], row["visits"]) for row in body["rows"]] == [
        (rc4_data["activities"]["Canyon"], "low", 3),
        (rc4_data["activities"]["Museum"], "medium", 3),
        (rc4_data["activities"]["Peak"], "high", 2),
    ]
    assert [(point["effort"], point["label"]) for point in body["chart"]] == [
        ("low", "Bajo"),
        ("medium", "Medio"),
        ("high", "Alto"),
    ]
    assert body["summary"] == {
        "visits": 8,
        "completed": 5,
        "skipped": 3,
        "rated": 5,
        "tourists": 3,
        "rating": 19 / 5,
        "satisfaction": 3 / 8 * 100,
        "abandonment": 3 / 8 * 100,
    }
    assert [item["id"] for item in body["itineraries"]] == rc4_data["itineraries"][::-1]
    assert [item["name"] for item in body["groups"]] == ["Alpha", "Beta"]


def test_rc4_applies_itinerary_and_group_filters(client, rc4_data):
    first = client.get(
        "/api/reports/rc4", params={"itinerary_id": rc4_data["itineraries"][0]}
    ).json()
    beta = client.get("/api/reports/rc4", params={"group_id": rc4_data["groups"]["beta"]}).json()
    both = client.get(
        "/api/reports/rc4",
        params={
            "itinerary_id": rc4_data["itineraries"][0],
            "group_id": rc4_data["groups"]["beta"],
        },
    ).json()

    assert [row["visits"] for row in first["rows"]] == [2, 2, 2]
    assert [row["visits"] for row in beta["rows"]] == [1, 1]
    assert both["rows"] == []


def test_rc4_accepts_sort_column_and_order(client, rc4_data):
    response = client.get("/api/reports/rc4", params={"sort": "abandonment", "order": "desc"})

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["rows"]] == [
        rc4_data["activities"]["Museum"],
        rc4_data["activities"]["Peak"],
        rc4_data["activities"]["Canyon"],
    ]


def test_rc4_rejects_unknown_sort_column(client):
    response = client.get("/api/reports/rc4", params={"sort": "password"})

    assert response.status_code == 422


def test_rc4_is_available_to_the_operations_manager(client, as_user, rc4_data):
    manager_id = _create_user(client, "operations_manager", "ops@example.com")

    with as_user(manager_id):
        response = client.get("/api/reports/rc4")

    assert response.status_code == 200
    assert len(response.json()["rows"]) == 3


def test_rc4_is_forbidden_to_tourists(client, as_user, rc4_data):
    tourist_id = _create_user(client, "tourist", "tourist@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc4")

    assert response.status_code == 403


def test_rc4_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc4")

    assert response.status_code == 401


def test_rc5_returns_rows_charts_and_summary(client, rc5_data):
    response = client.get("/api/reports/rc5")

    assert response.status_code == 200
    body = response.json()
    assert [row["id"] for row in body["rows"]] == [
        rc5_data["itineraries"]["second"],
        rc5_data["itineraries"]["first"],
        rc5_data["itineraries"]["third"],
    ]
    assert body["rows"][1]["proportion"] == [33, 33, 34]
    assert body["rows"][1]["balanced"] is True
    assert body["effort_chart"] == [
        {
            "package_id": rc5_data["packages"]["alps"],
            "package_name": "Alps",
            "low": 1,
            "medium": 0,
            "high": 1,
        },
        {
            "package_id": rc5_data["packages"]["andes"],
            "package_name": "Andes",
            "low": 2,
            "medium": 1,
            "high": 1,
        },
    ]
    assert body["summary"] == {
        "itineraries": 3,
        "packages": 2,
        "activities": 6,
        "balanced": 1,
        "unbalanced": 2,
        "high_effort": 2,
    }


def test_rc5_applies_set_and_date_filters(client, rc5_data):
    assigned = client.get("/api/reports/rc5", params={"set": "assigned"}).json()
    status = client.get("/api/reports/rc5", params={"set": "approved"}).json()
    dates = client.get(
        "/api/reports/rc5", params={"date_from": "2026-02-01", "date_to": "2026-02-28"}
    ).json()

    assert [row["id"] for row in assigned["rows"]] == [rc5_data["itineraries"]["third"]]
    assert [row["id"] for row in status["rows"]] == [rc5_data["itineraries"]["first"]]
    assert [row["id"] for row in dates["rows"]] == [rc5_data["itineraries"]["second"]]


def test_rc5_accepts_sort_column_and_order(client, rc5_data):
    response = client.get("/api/reports/rc5", params={"sort": "criteria_met", "order": "desc"})

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["rows"]] == [
        rc5_data["itineraries"]["first"],
        rc5_data["itineraries"]["third"],
        rc5_data["itineraries"]["second"],
    ]


def test_rc5_rejects_unknown_set_and_sort_column(client):
    assert client.get("/api/reports/rc5", params={"set": "everything"}).status_code == 422
    assert client.get("/api/reports/rc5", params={"sort": "password"}).status_code == 422


def test_rc5_rejects_inverted_date_range(client):
    response = client.get(
        "/api/reports/rc5", params={"date_from": "2026-03-01", "date_to": "2026-02-01"}
    )

    assert response.status_code == 422


def test_rc5_is_available_to_the_operations_manager(client, as_user, rc5_data):
    manager_id = _create_user(client, "operations_manager", "ops@example.com")

    with as_user(manager_id):
        response = client.get("/api/reports/rc5")

    assert response.status_code == 200
    assert len(response.json()["rows"]) == 3


def test_rc5_is_forbidden_to_tourists(client, as_user, rc5_data):
    tourist_id = _create_user(client, "tourist", "tourist@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc5")

    assert response.status_code == 403


def test_rc5_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc5")

    assert response.status_code == 401


@pytest.fixture
def rc6_api_data(db_session, itinerary_owners, insert_activity):
    """One itinerary with three tourists, one visit each and one modification request."""
    package_id, guide_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = user_service.create_user(
        db_session,
        AdminCreate(name="Chief", role="admin", email="chief@example.com", password="x"),
    ).id
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=1,
            package_id=package_id,
            guide_id=guide_id,
        ),
    )
    activity = insert_activity("Museum")
    db_session.add(
        ItineraryComposition(
            itinerary_id=itinerary.id,
            activity_id=activity.id,
            order=1,
            day=1,
            start_time=datetime(2026, 1, 1, 9).time(),
        )
    )
    tourists = [
        user_service.create_user(
            db_session,
            TouristCreate(
                name=name,
                role="tourist",
                email=f"api-{name.lower()}@example.com",
                password="x",
                age=30,
            ),
        )
        for name in ("Ada", "Bob", "Eve")
    ]
    assignment_date = date(2026, 3, 1)
    for tourist in tourists:
        db_session.add(
            Assignment(
                itinerary_id=itinerary.id,
                tourist_id=tourist.id,
                assignment_date=assignment_date,
                admin_id=admin_id,
            )
        )
        db_session.add(
            Visit(
                itinerary_id=itinerary.id,
                tourist_id=tourist.id,
                assignment_date=assignment_date,
                activity_id=activity.id,
                status="skipped" if tourist == tourists[2] else "done",
                rating=None if tourist == tourists[2] else 4 if tourist == tourists[0] else 2,
            )
        )
    group = TravelGroup(name="API Group", guide_id=guide_id)
    db_session.add(group)
    db_session.flush()
    for tourist in tourists:
        db_session.add(Membership(tourist_id=tourist.id, travel_group_id=group.id))
    db_session.add(
        ModificationRequest(
            itinerary_id=itinerary.id,
            tourist_id=tourists[0].id,
            assignment_date=assignment_date,
            guide_id=guide_id,
            request_date=datetime(2026, 3, 2, 10),
            description="Another route",
        )
    )
    db_session.commit()
    return {
        "package_id": package_id,
        "itinerary_id": itinerary.id,
        "tourist_id": tourists[0].id,
        "activity_id": activity.id,
        "group_id": group.id,
        "assignment_date": assignment_date,
    }


def test_rc6_returns_charts_tables_and_trend(client, rc6_api_data):
    response = client.get("/api/reports/rc6")

    assert response.status_code == 200
    body = response.json()
    assert len(body["scatter"]) == 1
    assert body["scatter"][0]["effort"] == "high"
    assert body["scatter"][0]["rating"] == 3.0
    assert body["package_chart"] == [
        {
            "package_id": rc6_api_data["package_id"],
            "package_name": "Andes",
            "low": None,
            "medium": None,
            "high": 3.0,
        }
    ]
    assert body["effort_summary"][2]["visits"] == 3
    assert body["abandonment"] == [
        {
            "id": f"{rc6_api_data['activity_id']}-{rc6_api_data['package_id']}",
            "activity_id": rc6_api_data["activity_id"],
            "activity_name": "Museum",
            "effort": "high",
            "package_id": rc6_api_data["package_id"],
            "package_name": "Andes",
            "guide_id": body["abandonment"][0]["guide_id"],
            "guide_name": "Hugo",
            "visits": 3,
            "completed": 2,
            "skipped": 1,
            "abandonment": pytest.approx(100 / 3),
            "rating": 3.0,
        }
    ]
    assert body["requesters"] == [
        {
            "id": (
                f"{rc6_api_data['tourist_id']}-{rc6_api_data['group_id']}-"
                f"{rc6_api_data['package_id']}"
            ),
            "tourist_id": rc6_api_data["tourist_id"],
            "tourist_name": "Ada",
            "group_id": rc6_api_data["group_id"],
            "group_name": "API Group",
            "package_id": rc6_api_data["package_id"],
            "package_name": "Andes",
            "requests": 1,
            "visits": 1,
            "rated": 1,
            "rating": 4.0,
            "group_rating": 2.0,
            "difference": 2.0,
        }
    ]
    assert body["trend"] is None
    assert body["summary"]["visits"] == 3
    assert body["summary"]["requests"] == 1


def test_rc6_trend_uses_the_chart_aliases(client, db_session, rc6_api_data, insert_activity):
    activity = insert_activity("Walk")
    activity.effort_level = 1
    db_session.add(
        ItineraryComposition(
            itinerary_id=rc6_api_data["itinerary_id"],
            activity_id=activity.id,
            order=2,
            day=2,
            start_time=datetime(2026, 1, 1, 10).time(),
        )
    )
    db_session.add(
        Visit(
            itinerary_id=rc6_api_data["itinerary_id"],
            tourist_id=rc6_api_data["tourist_id"],
            assignment_date=rc6_api_data["assignment_date"],
            activity_id=activity.id,
            status="done",
            rating=5,
        )
    )
    db_session.commit()

    trend = client.get("/api/reports/rc6").json()["trend"]

    assert set(trend) == {"slope", "intercept", "correlation", "from", "to"}
    assert trend["from"][0] == 1 and trend["to"][0] == 3


def test_rc6_applies_package_and_date_filters(client, rc6_api_data):
    other = client.get("/api/reports/rc6", params={"package_id": rc6_api_data["package_id"] + 100})
    out_of_range = client.get("/api/reports/rc6", params={"date_to": "2026-03-01"})
    in_range = client.get(
        "/api/reports/rc6", params={"date_from": "2026-03-01", "date_to": "2026-03-02"}
    )

    assert other.json()["summary"]["visits"] == 0
    assert other.json()["requesters"] == []
    assert out_of_range.json()["summary"]["requests"] == 0
    assert in_range.json()["summary"]["visits"] == 3
    assert in_range.json()["summary"]["requests"] == 1


def test_rc6_accepts_sort_columns_and_rejects_unknown(client, rc6_api_data):
    sorted_abandonment = client.get(
        "/api/reports/rc6",
        params={"abandonment_sort": "activity_name", "abandonment_order": "asc"},
    )
    sorted_requesters = client.get(
        "/api/reports/rc6",
        params={"requesters_sort": "difference", "requesters_order": "desc"},
    )

    assert sorted_abandonment.status_code == 200
    assert sorted_requesters.status_code == 200
    assert sorted_abandonment.json()["abandonment"][0]["activity_name"] == "Museum"
    assert sorted_requesters.json()["requesters"][0]["tourist_name"] == "Ada"
    assert client.get("/api/reports/rc6", params={"abandonment_sort": "nope"}).status_code == 422
    assert client.get("/api/reports/rc6", params={"requesters_sort": "nope"}).status_code == 422


def test_rc6_rejects_inverted_date_range(client):
    response = client.get(
        "/api/reports/rc6", params={"date_from": "2026-03-02", "date_to": "2026-03-01"}
    )

    assert response.status_code == 422


def test_rc6_is_available_to_the_operations_manager(client, as_user, rc6_api_data):
    manager_id = _create_user(client, "operations_manager", "rc6-manager@example.com")

    with as_user(manager_id):
        response = client.get("/api/reports/rc6")

    assert response.status_code == 200
    assert response.json()["summary"]["visits"] == 3


def test_rc6_is_forbidden_to_tourists(client, as_user, rc6_api_data):
    tourist_id = _create_user(client, "tourist", "rc6-tourist@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc6")

    assert response.status_code == 403


def test_rc6_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc6")

    assert response.status_code == 401
# Front-back contract of issue #306: the four reports answer with exactly these keys,
# and effort bands are always the English low/medium/high.
EFFORT_BANDS = {"low", "medium", "high"}


def _assert_exact_keys(obj, expected: set[str]) -> None:
    """Assert a JSON object carries exactly the expected keys, no more, no less."""
    assert set(obj) == expected


def test_rc1_response_contract_has_exact_keys(client, rc5_data):
    response = client.get("/api/reports/rc1")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "chart"})
    for row in body["rows"]:
        _assert_exact_keys(
            row,
            {
                "id",
                "package_id",
                "package_name",
                "guide_id",
                "creator",
                "creation_date",
                "status",
                "activity_count",
                "proportion_types",
                "proportion_categories",
            },
        )
        for param in row["proportion_types"]:
            _assert_exact_keys(param, {"activity_type_code", "activity_type_name", "value"})
        for param in row["proportion_categories"]:
            _assert_exact_keys(param, {"category_id", "category_name", "value"})
    for point in body["chart"]:
        _assert_exact_keys(point, {"guide_id", "creator", "status", "count"})


def test_rc2_response_contract_has_exact_keys(client, rc2_data):
    response = client.get("/api/reports/rc2")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "chart", "summary"})
    for row in body["rows"]:
        _assert_exact_keys(
            row,
            {
                "activity_id",
                "activity_name",
                "category_id",
                "category_name",
                "activity_type_code",
                "activity_type_name",
                "effort",
                "uses",
                "percentage",
            },
        )
        assert row["effort"] in EFFORT_BANDS
    for point in body["chart"]:
        _assert_exact_keys(point, {"category_id", "category", "low", "medium", "high"})
    _assert_exact_keys(
        body["summary"],
        {"final_itineraries", "distinct_activities", "total_uses", "high_effort_uses"},
    )


def test_rc4_response_contract_has_exact_keys(client, rc4_data):
    response = client.get("/api/reports/rc4")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "chart", "summary", "itineraries", "groups"})
    for row in body["rows"]:
        _assert_exact_keys(
            row,
            {
                "id",
                "activity_name",
                "effort",
                "visits",
                "completed",
                "rating",
                "satisfaction",
                "abandonment",
            },
        )
        assert row["effort"] in EFFORT_BANDS
    for point in body["chart"]:
        _assert_exact_keys(point, {"effort", "label", "satisfaction", "abandonment"})
        assert point["effort"] in EFFORT_BANDS
    _assert_exact_keys(
        body["summary"],
        {
            "visits",
            "completed",
            "skipped",
            "rated",
            "tourists",
            "rating",
            "satisfaction",
            "abandonment",
        },
    )
    for item in body["itineraries"]:
        _assert_exact_keys(item, {"id", "package_name"})
    for group in body["groups"]:
        _assert_exact_keys(group, {"id", "name"})


def test_rc5_response_contract_has_exact_keys(client, rc5_data):
    response = client.get("/api/reports/rc5")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "type_chart", "effort_chart", "summary"})
    for row in body["rows"]:
        _assert_exact_keys(
            row,
            {
                "id",
                "package_id",
                "package_name",
                "creation_date",
                "status",
                "assigned",
                "activity_count",
                "activity_types",
                "proportion",
                "covered_categories",
                "package_categories",
                "high_effort",
                "criteria_met",
                "criteria_total",
                "balanced",
            },
        )
        for value in row["activity_types"]:
            _assert_exact_keys(value, {"activity_type_code", "activity_type_name", "count"})
    for point in body["type_chart"]:
        _assert_exact_keys(point, {"package_id", "package_name", "visita", "excursion", "taller"})
    for point in body["effort_chart"]:
        _assert_exact_keys(point, {"package_id", "package_name", "low", "medium", "high"})
    _assert_exact_keys(
        body["summary"],
        {"itineraries", "packages", "activities", "balanced", "unbalanced", "high_effort"},
    )


def test_rc5_empty_response_keeps_the_contract_keys(client, rc5_data):
    response = client.get("/api/reports/rc5", params={"set": "rejected"})

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "type_chart", "effort_chart", "summary"})
    assert body["rows"] == []
    assert body["type_chart"] == []
    assert body["effort_chart"] == []
    _assert_exact_keys(
        body["summary"],
        {"itineraries", "packages", "activities", "balanced", "unbalanced", "high_effort"},
    )


def test_rc3_returns_rows_chart_summary_and_reviewers(client, rc3_data):
    response = client.get("/api/reports/rc3")

    assert response.status_code == 200
    body = response.json()
    assert [row["reviewer_name"] for row in body["rows"]] == ["Marta", "Marta", "Rosa", "Rosa"]
    assert body["rows"][0] == {
        "key": f"{rc3_data['itineraries'][2]}-{rc3_data['manager_id']}-2026-03-05-rejected",
        "itinerary_id": rc3_data["itineraries"][2],
        "package_name": "Alps",
        "guide_name": "Gil",
        "reviewer_id": rc3_data["manager_id"],
        "reviewer_name": "Marta",
        "review_date": "2026-03-05",
        "result": "rejected",
        "observations": "Too long",
    }
    assert body["chart"] == [
        {"month": "2026-01", "label": "ene 2026", "approved": 0, "returned": 0, "validated": 1},
        {"month": "2026-02", "label": "feb 2026", "approved": 1, "returned": 1, "validated": 0},
        {"month": "2026-03", "label": "mar 2026", "approved": 0, "returned": 1, "validated": 0},
    ]
    assert body["summary"] == {
        "validations": 4,
        "approved": 1,
        "returned": 2,
        "itineraries": 3,
    }
    assert body["reviewers"] == [
        {"id": rc3_data["manager_id"], "name": "Marta"},
        {"id": rc3_data["reviewer_id"], "name": "Rosa"},
    ]


def test_rc3_applies_reviewer_and_date_filters(client, rc3_data):
    by_reviewer = client.get(
        "/api/reports/rc3", params={"reviewer_id": rc3_data["reviewer_id"]}
    )
    in_range = client.get(
        "/api/reports/rc3",
        params={"date_from": "2026-02-01", "date_to": "2026-02-28"},
    )
    out_of_range = client.get("/api/reports/rc3", params={"date_to": "2025-12-31"})

    assert len(by_reviewer.json()["rows"]) == 2
    assert by_reviewer.json()["summary"]["itineraries"] == 2
    assert [(row["reviewer_name"], row["review_date"]) for row in in_range.json()["rows"]] == [
        ("Marta", "2026-02-20"),
        ("Rosa", "2026-02-10"),
    ]
    assert out_of_range.json()["rows"] == []
    assert out_of_range.json()["chart"] == []
    assert out_of_range.json()["reviewers"] == [
        {"id": rc3_data["manager_id"], "name": "Marta"},
        {"id": rc3_data["reviewer_id"], "name": "Rosa"},
    ]


def test_rc3_accepts_sort_column_and_order(client, rc3_data):
    by_package = client.get(
        "/api/reports/rc3", params={"sort": "package_name", "order": "asc"}
    )
    by_result = client.get("/api/reports/rc3", params={"sort": "result", "order": "asc"})

    assert [row["package_name"] for row in by_package.json()["rows"]] == [
        "Alps",
        "Andes",
        "Andes",
        "Andes",
    ]
    assert [row["result"] for row in by_result.json()["rows"]] == [
        "approved",
        "rejected",
        "rejected",
        "validated",
    ]


def test_rc3_rejects_unknown_sort_column(client):
    response = client.get("/api/reports/rc3", params={"sort": "password"})

    assert response.status_code == 422


def test_rc3_rejects_inverted_date_range(client):
    response = client.get(
        "/api/reports/rc3", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}
    )

    assert response.status_code == 422


def test_rc3_is_available_to_the_operations_manager(client, as_user, rc3_data):
    with as_user(rc3_data["manager_id"]):
        response = client.get("/api/reports/rc3")

    assert response.status_code == 200
    assert len(response.json()["rows"]) == 4


def test_rc3_is_forbidden_to_tourists(client, as_user, rc3_data):
    tourist_id = _create_user(client, "tourist", "ada@example.com", age=30)

    with as_user(tourist_id):
        response = client.get("/api/reports/rc3")

    assert response.status_code == 403


def test_rc3_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/reports/rc3")

    assert response.status_code == 401


def test_rc3_empty_response_keeps_the_contract_keys(client):
    response = client.get("/api/reports/rc3")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "chart", "summary", "reviewers"})
    assert body["rows"] == []
    assert body["chart"] == []
    assert body["reviewers"] == []
    _assert_exact_keys(body["summary"], {"validations", "approved", "returned", "itineraries"})


def test_rc3_response_contract_has_exact_keys(client, rc3_data):
    response = client.get("/api/reports/rc3")

    assert response.status_code == 200
    body = response.json()
    _assert_exact_keys(body, {"rows", "chart", "summary", "reviewers"})
    for row in body["rows"]:
        _assert_exact_keys(
            row,
            {
                "key",
                "itinerary_id",
                "package_name",
                "guide_name",
                "reviewer_id",
                "reviewer_name",
                "review_date",
                "result",
                "observations",
            },
        )
    for point in body["chart"]:
        _assert_exact_keys(
            point, {"month", "label", "approved", "returned", "validated"}
        )
    _assert_exact_keys(body["summary"], {"validations", "approved", "returned", "itineraries"})
    for reviewer in body["reviewers"]:
        _assert_exact_keys(reviewer, {"id", "name"})
