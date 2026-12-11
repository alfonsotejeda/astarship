"""Tests for cities and how attractions, packages and activities link to them."""

import pytest
from sqlalchemy import func, select

from app.models.city import City
from app.schemas.activity import ActivityRead

ATTRACTION = {
    "name": "Plaza Mayor",
    "address": "Centro, Trinidad",
    "latitude": 21.8,
    "longitude": -79.98,
}


@pytest.fixture
def city_ids(db_session) -> dict[str, int]:
    """The cities the migration creates; the tests build the schema without migrations."""
    cities = [City(name=name) for name in ("La Habana", "Trinidad", "Viñales")]
    db_session.add_all(cities)
    db_session.commit()
    return {city.name: city.id for city in cities}


@pytest.fixture
def guide_id(client) -> int:
    """Id of a guide, who sees the cities but cannot add them."""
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


def _city_count(db_session) -> int:
    return db_session.scalar(select(func.count()).select_from(City))


def test_list_cities_by_name(client, city_ids):
    response = client.get("/api/cities")

    assert response.status_code == 200
    assert [city["name"] for city in response.json()] == ["La Habana", "Trinidad", "Viñales"]


def test_admin_adds_a_city(client, city_ids):
    response = client.post("/api/cities", json={"name": "  Cienfuegos "})

    assert response.status_code == 201
    assert response.json()["name"] == "Cienfuegos"


def test_a_city_with_the_same_name_in_other_case_is_a_conflict(client, db_session, city_ids):
    response = client.post("/api/cities", json={"name": "viñales"})

    assert response.status_code == 409
    assert _city_count(db_session) == 3


def test_a_city_needs_a_name(client):
    assert client.post("/api/cities", json={"name": "   "}).status_code == 422


def test_only_the_admin_adds_cities(client, as_user, guide_id):
    with as_user(guide_id):
        assert client.post("/api/cities", json={"name": "Baracoa"}).status_code == 403


def test_a_package_with_a_city_takes_its_name_as_destination(client, city_ids):
    response = client.post(
        "/api/packages",
        json={"name": "Valle", "destination": "escrito a mano", "city_id": city_ids["Viñales"]},
    )

    assert response.status_code == 201
    assert response.json()["destination"] == "Viñales"
    assert response.json()["city_id"] == city_ids["Viñales"]


def test_a_destination_spelled_like_a_city_links_to_it(client, city_ids):
    response = client.post("/api/packages", json={"name": "Colonial", "destination": "Trinidad"})

    assert response.json()["city_id"] == city_ids["Trinidad"]


def test_a_misspelled_destination_links_to_no_city_and_creates_none(client, db_session, city_ids):
    response = client.post("/api/packages", json={"name": "Valle", "destination": "Vinales"})

    assert response.status_code == 201
    assert response.json()["city_id"] is None
    assert _city_count(db_session) == 3


def test_a_package_with_a_missing_city_is_rejected(client):
    response = client.post(
        "/api/packages", json={"name": "Valle", "destination": "Viñales", "city_id": 999}
    )

    assert response.status_code == 422


def test_changing_the_destination_updates_the_city(client, city_ids):
    package_id = client.post(
        "/api/packages", json={"name": "Ruta", "destination": "Trinidad"}
    ).json()["id"]

    picked = client.patch(f"/api/packages/{package_id}", json={"city_id": city_ids["La Habana"]})
    typed = client.patch(f"/api/packages/{package_id}", json={"destination": "Cuba entera"})

    assert (picked.json()["destination"], picked.json()["city_id"]) == (
        "La Habana",
        city_ids["La Habana"],
    )
    assert (typed.json()["destination"], typed.json()["city_id"]) == ("Cuba entera", None)


def test_renaming_a_package_keeps_its_city(client, city_ids):
    package_id = client.post(
        "/api/packages", json={"name": "Ruta", "destination": "Trinidad"}
    ).json()["id"]

    response = client.patch(f"/api/packages/{package_id}", json={"name": "Ruta nueva"})

    assert response.json()["city_id"] == city_ids["Trinidad"]


def test_an_attraction_keeps_the_city_picked(client, city_ids):
    created = client.post("/api/attractions", json={**ATTRACTION, "city_id": city_ids["Trinidad"]})
    moved = client.patch(
        f"/api/attractions/{created.json()['id']}", json={"city_id": city_ids["Viñales"]}
    )

    assert created.status_code == 201
    assert created.json()["city_id"] == city_ids["Trinidad"]
    assert moved.json()["city_id"] == city_ids["Viñales"]


def test_an_attraction_without_a_city_is_still_allowed(client):
    response = client.post("/api/attractions", json=ATTRACTION)

    assert response.status_code == 201
    assert response.json()["city_id"] is None


def test_an_attraction_with_a_missing_city_is_rejected(client):
    response = client.post("/api/attractions", json={**ATTRACTION, "city_id": 999})

    assert response.status_code == 422


def test_an_activity_reads_the_city_of_its_attraction(db_session, city_ids, insert_activity):
    activity = insert_activity()
    activity.attraction.city_id = city_ids["Trinidad"]
    db_session.commit()

    assert ActivityRead.model_validate(activity).city_id == city_ids["Trinidad"]
