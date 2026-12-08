"""Tests for the attraction routes."""

from datetime import date, time
from math import degrees

import pytest

from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.schemas.user import AdminCreate
from app.services import user as user_service
from app.services.attraction_network.tariff import EARTH_RADIUS_M

PAYLOAD = {"name": "Malecón", "address": "Av. del Puerto", "latitude": 23.14, "longitude": -82.36}


@pytest.fixture
def guide_id(client):
    """Id of a guide, a role that can read attractions but not change them."""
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


def test_create_attraction_returns_201(client):
    response = client.post("/api/attractions", json=PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] is not None
    assert {k: body[k] for k in PAYLOAD} == PAYLOAD
    assert body["activity_count"] == 0


def test_create_attraction_returns_422_for_invalid_coordinates(client):
    response = client.post("/api/attractions", json={**PAYLOAD, "latitude": 91})

    assert response.status_code == 422


def test_create_attraction_is_allowed_for_a_guide(client, as_user, guide_id):
    with as_user(guide_id):
        response = client.post("/api/attractions", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["activity_count"] == 0


def test_create_attraction_returns_403_for_a_tourist(client, as_user):
    tourist_id = client.post(
        "/api/users",
        json={
            "name": "Ada",
            "role": "tourist",
            "email": "ada@example.com",
            "password": "x",
            "age": 30,
        },
    ).json()["id"]

    with as_user(tourist_id):
        response = client.post("/api/attractions", json=PAYLOAD)

    assert response.status_code == 403


def test_create_attraction_returns_401_without_credentials(anonymous_client):
    response = anonymous_client.post("/api/attractions", json=PAYLOAD)

    assert response.status_code == 401


def test_list_attractions_includes_created_attraction(client):
    client.post("/api/attractions", json=PAYLOAD)

    response = client.get("/api/attractions")

    assert response.status_code == 200
    assert any(a["name"] == "Malecón" for a in response.json())


def test_list_attractions_is_allowed_for_non_admin(client, as_user, guide_id):
    with as_user(guide_id):
        response = client.get("/api/attractions")

    assert response.status_code == 200


def test_get_attraction_returns_it(client):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    response = client.get(f"/api/attractions/{created['id']}")

    assert response.status_code == 200
    assert response.json() == {
        **created,
        "activity_count": 0,
        "activities": [],
        "connections": [],
    }


def test_list_attractions_counts_their_activities(client, insert_activity):
    activity = insert_activity()
    insert_activity("Climbing")
    client.post("/api/attractions", json=PAYLOAD)

    counts = {a["id"]: a["activity_count"] for a in client.get("/api/attractions").json()}

    assert counts[activity.attraction_id] == 2
    assert 0 in counts.values()


def test_get_attraction_includes_its_activities(client, insert_activity):
    activity = insert_activity()

    body = client.get(f"/api/attractions/{activity.attraction_id}").json()

    assert body["activity_count"] == 1
    assert [a["id"] for a in body["activities"]] == [activity.id]
    assert body["activities"][0]["name"] == "Hiking"


def test_get_attraction_hides_the_activities_the_user_cannot_see(
    client, as_user, guide_id, insert_activity
):
    activity = insert_activity()  # pending, and written by another guide

    with as_user(guide_id):
        body = client.get(f"/api/attractions/{activity.attraction_id}").json()

    assert body["activity_count"] == 0
    assert body["activities"] == []


def test_get_attraction_includes_its_connections_quickest_first(client):
    plaza = client.post("/api/attractions", json={**PAYLOAD, "latitude": 23.1400}).json()
    near = client.post("/api/attractions", json={**PAYLOAD, "latitude": 23.1445}).json()  # 500 m
    far = client.post("/api/attractions", json={**PAYLOAD, "latitude": 23.1760}).json()  # 4 km

    response = client.get(f"/api/attractions/{plaza['id']}")

    walk, taxi = response.json()["connections"]
    assert walk == {
        "attraction_id": near["id"],
        "name": "Malecón",
        "meters": 500,
        "minutes": 8,
        "cost": 0,
        "mode": "walk",
    }
    assert taxi["attraction_id"] == far["id"]
    assert taxi["mode"] == "taxi"
    assert taxi["minutes"] == 18  # 6 min waiting + 4 km at 20 km/h
    assert taxi["cost"] == round(taxi["cost"], 2)


def test_get_attraction_returns_404_when_missing(client):
    response = client.get("/api/attractions/999")

    assert response.status_code == 404


def test_update_attraction_changes_only_sent_fields(client):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    response = client.patch(f"/api/attractions/{created['id']}", json={"name": "New"})

    assert response.status_code == 200
    assert response.json() == {**created, "name": "New"}


def test_update_attraction_returns_its_activity_count(client, insert_activity):
    activity = insert_activity()

    response = client.patch(f"/api/attractions/{activity.attraction_id}", json={"name": "New"})

    assert response.json()["activity_count"] == 1


def test_update_attraction_returns_422_for_null_field(client):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    response = client.patch(f"/api/attractions/{created['id']}", json={"name": None})

    assert response.status_code == 422


def test_update_attraction_returns_404_when_missing(client):
    response = client.patch("/api/attractions/999", json={"name": "New"})

    assert response.status_code == 404


def test_update_attraction_returns_403_for_non_admin(client, as_user, guide_id):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    with as_user(guide_id):
        response = client.patch(f"/api/attractions/{created['id']}", json={"name": "New"})

    assert response.status_code == 403


def test_delete_attraction_removes_it(client):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    response = client.delete(f"/api/attractions/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/attractions/{created['id']}").status_code == 404


def test_delete_attraction_returns_403_for_non_admin(client, as_user, guide_id):
    created = client.post("/api/attractions", json=PAYLOAD).json()

    with as_user(guide_id):
        response = client.delete(f"/api/attractions/{created['id']}")

    assert response.status_code == 403


@pytest.fixture
def activity_refs(client, guide_id):
    """Category, activity type and guide that every activity needs."""
    category = client.post("/api/categories/create", json={"name": "Adventure"}).json()
    client.post("/api/activity-types", json={"code": "HIKE", "name": "Hiking"})
    return {"category_id": category["id"], "activity_type_code": "HIKE", "guide_id": guide_id}


def _create_attraction(client, name):
    created = client.post("/api/attractions", json={**PAYLOAD, "name": name}).json()
    created.pop("activity_count")
    return created


def _add_activity(client, as_user, activity_refs, attraction, name):
    payload = {
        "name": name,
        "effort_level": 3,
        "duration": 90,
        "attraction_id": attraction["id"],
        **activity_refs,
    }
    with as_user(activity_refs["guide_id"]):
        return client.post("/api/activities", json=payload)


def test_activities_by_attraction_returns_only_its_activities_ordered_by_name(
    client, as_user, activity_refs
):
    malecon = _create_attraction(client, "Malecón")
    capitolio = _create_attraction(client, "Capitolio")
    _add_activity(client, as_user, activity_refs, malecon, "Beta")
    _add_activity(client, as_user, activity_refs, malecon, "Alpha")
    _add_activity(client, as_user, activity_refs, capitolio, "Visita")

    response = client.get(f"/api/attractions/activities_by_attraction/{malecon['id']}")

    assert response.status_code == 200
    assert [a["name"] for a in response.json()] == ["Alpha", "Beta"]


def test_activities_by_attraction_returns_empty_list_when_it_has_none(client):
    attraction = _create_attraction(client, "Vacía")

    response = client.get(f"/api/attractions/activities_by_attraction/{attraction['id']}")

    assert response.status_code == 200
    assert response.json() == []


def test_activities_by_attraction_returns_404_when_attraction_is_missing(client):
    response = client.get("/api/attractions/activities_by_attraction/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Attraction not found"


def test_activities_count_includes_attractions_without_activities(client, as_user, activity_refs):
    malecon = _create_attraction(client, "Malecón")
    capitolio = _create_attraction(client, "Capitolio")
    _add_activity(client, as_user, activity_refs, malecon, "Alpha")
    _add_activity(client, as_user, activity_refs, malecon, "Beta")

    response = client.get("/api/attractions/count_activities_by_attraction")

    assert response.status_code == 200
    assert response.json() == [[malecon, 2], [capitolio, 0]]


def test_activities_count_is_empty_without_attractions(client):
    response = client.get("/api/attractions/count_activities_by_attraction")

    assert response.status_code == 200
    assert response.json() == []


def test_delete_attraction_with_activities_returns_409(client, as_user, activity_refs):
    attraction = _create_attraction(client, "Malecón")
    _add_activity(client, as_user, activity_refs, attraction, "Alpha")

    response = client.delete(f"/api/attractions/{attraction['id']}")

    assert response.status_code == 409
    assert client.get(f"/api/attractions/{attraction['id']}").status_code == 200


@pytest.fixture
def hand_example(client, as_user, activity_refs, approve_activity):
    """The example worked by hand: B is 1300 m north of A and C 1100 m north of A.

    From A, B takes 10 min by taxi ($3.95) or 22 min walking through C ($0). The group is
    at A, where "Museum A" can't take place, and "Gallery B" (90 min) can replace it.
    """
    places = {
        name: client.post(
            "/api/attractions",
            json={**PAYLOAD, "name": name, "latitude": 23.14 + degrees(meters / EARTH_RADIUS_M)},
        ).json()
        for name, meters in [("A", 0), ("B", 1300), ("C", 1100)]
    }
    museum = _add_activity(client, as_user, activity_refs, places["A"], "Museum A").json()
    gallery = _add_activity(client, as_user, activity_refs, places["B"], "Gallery B").json()
    approve_activity(gallery["id"])
    return {"places": places, "museum": museum, "gallery": gallery}


def _alternatives(client, attraction_id, activity_id, minutes=None, **params):
    if minutes is not None:
        params["minutes"] = minutes
    return client.get(
        f"/api/attractions/{attraction_id}/alternatives",
        params={"activity_id": activity_id, **params},
    )


def test_alternatives_leave_out_what_the_itinerary_already_has(client, db_session, hand_example):
    a = hand_example["places"]["A"]["id"]
    admin = user_service.create_user(
        db_session, AdminCreate(name="Owen", role="admin", email="owen@example.com", password="x")
    )
    package = Package(name="Havana", destination="Cuba", admin_id=admin.id)
    db_session.add(package)
    db_session.flush()
    itinerary = Itinerary(
        creation_date=date(2026, 1, 1),
        activity_count=1,
        package_id=package.id,
        guide_id=hand_example["museum"]["guide_id"],
    )
    db_session.add(itinerary)
    db_session.flush()
    db_session.add(
        ItineraryComposition(
            itinerary_id=itinerary.id,
            activity_id=hand_example["gallery"]["id"],
            day=1,
            order=1,
            start_time=time(11),
        )
    )
    db_session.commit()

    response = _alternatives(
        client, a, hand_example["museum"]["id"], minutes=120, itinerary_id=itinerary.id
    )

    assert response.status_code == 200
    assert response.json() == []  # the gallery fits, but the group already goes there


def test_alternatives_have_the_quickest_and_the_cheapest_route(client, hand_example):
    a, b, c = (hand_example["places"][name]["id"] for name in "ABC")

    response = _alternatives(client, a, hand_example["museum"]["id"], minutes=120)

    assert response.status_code == 200
    [alternative] = response.json()
    assert alternative["activity"]["id"] == hand_example["gallery"]["id"]
    assert alternative["quickest"] == {
        "minutes": 10,
        "cost": 3.95,
        "meters": 1300,
        "legs": [
            {
                "attraction_id": b,
                "name": "B",
                "meters": 1300,
                "minutes": 10,
                "cost": 3.95,
                "mode": "taxi",
            }
        ],
    }
    cheapest = alternative["cheapest"]
    assert (cheapest["minutes"], cheapest["cost"]) == (22, 0)
    assert sum(leg["minutes"] for leg in cheapest["legs"]) == 22  # 18.3 + 3.3, no gap
    assert [(leg["attraction_id"], leg["mode"]) for leg in cheapest["legs"]] == [
        (c, "walk"),
        (b, "walk"),
    ]


def test_alternatives_leave_out_the_cheapest_route_when_it_arrives_too_late(client, hand_example):
    a = hand_example["places"]["A"]["id"]

    response = _alternatives(client, a, hand_example["museum"]["id"], minutes=105)

    [alternative] = response.json()
    assert alternative["quickest"]["minutes"] == 10  # 10 + 90 <= 105
    assert alternative["cheapest"] is None  # 22 + 90 > 105


def test_alternatives_are_an_empty_list_when_none_arrives_in_time(client, hand_example):
    a = hand_example["places"]["A"]["id"]

    response = _alternatives(client, a, hand_example["museum"]["id"], minutes=90)

    assert response.status_code == 200
    assert response.json() == []


def test_alternatives_return_404_when_the_attraction_is_missing(client, hand_example):
    response = _alternatives(client, 999, hand_example["museum"]["id"], minutes=120)

    assert response.status_code == 404
    assert response.json()["detail"] == "Attraction not found"


def test_alternatives_return_404_when_the_activity_is_missing(client, hand_example):
    response = _alternatives(client, hand_example["places"]["A"]["id"], 999, minutes=120)

    assert response.status_code == 404
    assert response.json()["detail"] == "Activity not found"


def test_alternatives_return_404_for_an_activity_the_user_cannot_see(
    client, as_user, guide_id, insert_activity
):
    activity = insert_activity()  # pending, and written by another guide

    with as_user(guide_id):
        response = _alternatives(client, activity.attraction_id, activity.id, minutes=120)

    assert response.status_code == 404


def test_alternatives_without_minutes_propose_the_quickest_even_if_it_does_not_fit(
    client, hand_example
):
    a = hand_example["places"]["A"]["id"]

    response = _alternatives(client, a, hand_example["museum"]["id"])

    # The same gallery that 90 minutes leave out (10 + 90 > 90), with both routes
    [alternative] = response.json()
    assert alternative["activity"]["id"] == hand_example["gallery"]["id"]
    assert alternative["quickest"]["minutes"] == 10
    assert alternative["cheapest"]["minutes"] == 22


@pytest.mark.parametrize("minutes", [0, -5])
def test_alternatives_return_422_for_minutes_that_are_not_positive(client, hand_example, minutes):
    response = _alternatives(
        client, hand_example["places"]["A"]["id"], hand_example["museum"]["id"], minutes=minutes
    )

    assert response.status_code == 422
