"""Tests for the membership routes."""


def _create_tourist(client, email="ada@example.com") -> int:
    return client.post(
        "/api/users",
        json={"name": "Ada", "role": "tourist", "email": email, "password": "x", "age": 30},
    ).json()["id"]


def _create_guide(client, email="gil@example.com") -> int:
    return client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": email,
            "password": "x",
            "specialty": "History",
        },
    ).json()["id"]


def _create_travel_group(client, name="Backpackers") -> int:
    guide_id = _create_guide(client, f"{name.lower()}@example.com")
    return client.post(
        "/api/travel-groups", json={"name": name, "guide_id": guide_id}
    ).json()["id"]


def test_add_tourist_returns_201(client):
    tourist_id = _create_tourist(client)
    travel_group_id = _create_travel_group(client)

    response = client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    assert response.status_code == 201
    assert response.json() == {"tourist_id": tourist_id, "travel_group_id": travel_group_id}


def test_tourist_lists_all_its_groups(client):
    tourist_id = _create_tourist(client)
    first = _create_travel_group(client, "First")
    second = _create_travel_group(client, "Second")
    client.post(f"/api/travel-groups/{first}/tourists/{tourist_id}")
    client.post(f"/api/travel-groups/{second}/tourists/{tourist_id}")

    response = client.get(f"/api/users/{tourist_id}")

    groups = response.json()["tourist"]["travel_groups"]
    assert {g["id"] for g in groups} == {first, second}


def test_add_tourist_twice_returns_409(client):
    tourist_id = _create_tourist(client)
    travel_group_id = _create_travel_group(client)
    client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    response = client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    assert response.status_code == 409


def test_add_tourist_returns_404_when_travel_group_missing(client):
    tourist_id = _create_tourist(client)

    response = client.post(f"/api/travel-groups/999999/tourists/{tourist_id}")

    assert response.status_code == 404


def test_add_tourist_returns_404_when_user_is_not_a_tourist(client):
    admin_id = client.post(
        "/api/users",
        json={"name": "Ana", "role": "admin", "email": "ana@example.com", "password": "x"},
    ).json()["id"]
    travel_group_id = _create_travel_group(client)

    response = client.post(f"/api/travel-groups/{travel_group_id}/tourists/{admin_id}")

    assert response.status_code == 404


def test_remove_tourist_returns_204(client):
    tourist_id = _create_tourist(client)
    travel_group_id = _create_travel_group(client)
    client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    response = client.delete(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    assert response.status_code == 204
    assert client.get(f"/api/users/{tourist_id}").json()["tourist"]["travel_groups"] == []


def test_remove_tourist_returns_404_when_not_a_member(client):
    tourist_id = _create_tourist(client)
    travel_group_id = _create_travel_group(client)

    response = client.delete(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    assert response.status_code == 404


def test_list_group_tourists_returns_members(client):
    tourist_id = _create_tourist(client)
    travel_group_id = _create_travel_group(client)
    client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    response = client.get(f"/api/travel-groups/{travel_group_id}/tourists")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == tourist_id
    assert body[0]["packages"] == []
    assert body[0]["itinerary_id"] is None


def test_list_group_tourists_returns_404_when_group_missing(client):
    response = client.get("/api/travel-groups/999999/tourists")

    assert response.status_code == 404


def test_list_group_tourists_excludes_non_members(client):
    tourist_id = _create_tourist(client)
    other_id = _create_tourist(client, email="ben@example.com")
    travel_group_id = _create_travel_group(client)
    client.post(f"/api/travel-groups/{travel_group_id}/tourists/{tourist_id}")

    response = client.get(f"/api/travel-groups/{travel_group_id}/tourists")

    assert response.status_code == 200
    ids = {t["id"] for t in response.json()}
    assert ids == {tourist_id}
    assert other_id not in ids


def test_list_group_tourists_includes_packages_and_itinerary(
    client, db_session, as_user
):
    from datetime import date

    from app.models.assignment import Assignment
    from app.models.booking import Booking
    from app.models.membership import Membership
    from app.models.travel_group import TravelGroup
    from app.schemas.itinerary import ItineraryCreate
    from app.schemas.package import PackageCreate
    from app.schemas.user import AdminCreate, GuideCreate, TouristCreate
    from app.services import itinerary as itinerary_service
    from app.services import package as package_service
    from app.services import user as user_service

    admin = user_service.create_user(
        db_session, AdminCreate(name="Ana", role="admin", email="ana@example.com", password="x")
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )
    package = package_service.create_package(
        db_session, PackageCreate(name="Andes", destination="Peru", admin_id=admin.id)
    )
    ada = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ada", role="tourist", email="ada@example.com", password="x", age=30
        ),
    )
    ben = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ben", role="tourist", email="ben@example.com", password="x", age=31
        ),
    )
    group = TravelGroup(name="Alpine", guide_id=guide.id)
    db_session.add(group)
    db_session.flush()
    db_session.add_all(
        [
            Membership(tourist_id=ada.id, travel_group_id=group.id),
            Membership(tourist_id=ben.id, travel_group_id=group.id),
        ]
    )
    db_session.add(Booking(tourist_id=ada.id, package_id=package.id))
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=0,
            package_id=package.id,
            guide_id=guide.id,
        ),
    )
    db_session.add(
        Assignment(
            itinerary_id=itinerary.id,
            tourist_id=ada.id,
            assignment_date=date(2026, 2, 1),
            admin_id=admin.id,
        )
    )
    db_session.commit()

    response = client.get(f"/api/travel-groups/{group.id}/tourists")

    assert response.status_code == 200
    body = {t["id"]: t for t in response.json()}
    assert set(body) == {ada.id, ben.id}
    assert body[ada.id]["packages"] == [{"id": package.id, "name": "Andes"}]
    assert body[ada.id]["itinerary_id"] == itinerary.id
    assert body[ben.id]["packages"] == []
    assert body[ben.id]["itinerary_id"] is None
