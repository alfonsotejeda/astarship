"""Tests for the category routes."""

import pytest


def _create_category(client, name="Adventure"):
    return client.post("/api/categories/create", json={"name": name}).json()


def _create_tourist(client, email="tourist@example.com"):
    return client.post(
        "/api/users",
        json={
            "name": "Tourist User",
            "role": "tourist",
            "email": email,
            "password": "x",
            "age": 30,
        },
    ).json()


def test_list_categories_returns_empty_list(client):
    response = client.get("/api/categories")

    assert response.status_code == 200
    assert response.json() == []


def test_list_categories_returns_created_categories_ordered(client):
    _create_category(client, "Zebra")
    _create_category(client, "Alpha")
    _create_category(client, "Mango")

    response = client.get("/api/categories")

    assert response.status_code == 200
    names = [c["name"] for c in response.json()]
    assert set(names) == {"Zebra", "Alpha", "Mango"}
    assert len(names) == 3


def test_get_category_by_id_returns_category(client):
    created = _create_category(client, "Hiking")

    response = client.get(f"/api/categories/{created['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["name"] == "Hiking"


def test_get_category_by_id_returns_404_when_missing(client):
    response = client.get("/api/categories/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Category not found"


def test_get_category_by_name_returns_category(client):
    _create_category(client, "Culture")

    response = client.get("/api/categories/name/Culture")

    assert response.status_code == 200
    assert response.json()["name"] == "Culture"


def test_get_category_by_name_returns_404_when_missing(client):
    response = client.get("/api/categories/name/DoesNotExist")

    assert response.status_code == 404
    assert response.json()["detail"] == "Category not found"


def test_create_category_returns_201_for_admin(client):
    response = client.post("/api/categories/create", json={"name": "New Category"})

    assert response.status_code == 201
    assert response.json()["name"] == "New Category"
    assert response.json()["id"] > 0


def test_create_category_requires_authentication(anonymous_client):
    response = anonymous_client.post("/api/categories/create", json={"name": "No Auth"})

    assert response.status_code == 401


def test_create_category_returns_403_for_non_admin(client, as_user):
    tourist = _create_tourist(client)
    with as_user(tourist["id"]):
        response = client.post("/api/categories/create", json={"name": "Tourist Category"})

    assert response.status_code == 403


def test_create_category_returns_409_on_duplicate(client):
    _create_category(client, "Dup")

    response = client.post("/api/categories/create", json={"name": "Dup"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Category with that name already exists"


def test_create_category_returns_422_on_invalid_payload(client):
    response = client.post("/api/categories/create", json={})

    assert response.status_code == 422


def test_update_category_changes_name_for_admin(client):
    created = _create_category(client, "Old Name")

    response = client.put(f"/api/categories/{created['id']}", json={"name": "New Name"})

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


def test_update_category_returns_404_when_missing(client):
    response = client.put("/api/categories/999999", json={"name": "Whatever"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Category not found"


def test_update_category_returns_409_on_duplicate_name(client):
    _create_category(client, "Keep")
    second = _create_category(client, "Change")

    response = client.put(f"/api/categories/{second['id']}", json={"name": "Keep"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Category with that name already exists"


def test_update_category_returns_403_for_non_admin(client, as_user):
    created = _create_category(client, "Tourist Target")
    tourist = _create_tourist(client, email="tourist2@example.com")
    with as_user(tourist["id"]):
        response = client.put(f"/api/categories/{created['id']}", json={"name": "Hacked"})

    assert response.status_code == 403


def test_delete_category_returns_204_for_admin(client):
    created = _create_category(client, "To Delete")

    response = client.delete(f"/api/categories/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/categories/{created['id']}").status_code == 404


def test_delete_category_returns_404_when_missing(client):
    response = client.delete("/api/categories/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Category not found"


def test_delete_category_returns_403_for_non_admin(client, as_user):
    created = _create_category(client, "Tourist Delete")
    tourist = _create_tourist(client, email="tourist3@example.com")
    with as_user(tourist["id"]):
        response = client.delete(f"/api/categories/{created['id']}")

    assert response.status_code == 403


def test_delete_category_returns_409_when_a_package_covers_it(client, db_session):
    from app.models.coverage import Coverage
    from app.models.package import Package

    created = _create_category(client, "Covered")
    package = Package(name="Ruta", destination="La Habana", admin_id=0)
    db_session.add(package)
    db_session.flush()
    db_session.add(Coverage(category_id=created["id"], package_id=package.id))
    db_session.commit()

    response = client.delete(f"/api/categories/{created['id']}")

    assert response.status_code == 409
    assert response.json()["detail"] == "Category is still used by packages"
    assert client.get(f"/api/categories/{created['id']}").status_code == 200
    assert db_session.get(Coverage, (created["id"], package.id)) is not None


def test_delete_category_returns_409_when_an_itinerary_keeps_its_proportion(
    client, create_itinerary
):
    created = _create_category(client, "Proportioned")
    itinerary_id = create_itinerary(activity_count=4)
    client.post(
        f"/api/itineraries/{itinerary_id}/proportion-categories/{created['id']}",
        json={"value": 40},
    )

    response = client.delete(f"/api/categories/{created['id']}")

    assert response.status_code == 409
    assert response.json()["detail"] == "Category is still used by itineraries"
    assert client.get(f"/api/categories/{created['id']}").status_code == 200


@pytest.mark.parametrize("name", ["", "   "])
def test_create_category_returns_422_on_blank_name(client, name):
    response = client.post("/api/categories/create", json={"name": name})

    assert response.status_code == 422


def test_create_category_trims_the_name(client):
    response = client.post("/api/categories/create", json={"name": "  Playa  "})

    assert response.status_code == 201
    assert response.json()["name"] == "Playa"


def test_update_category_returns_422_on_blank_name(client):
    created = _create_category(client, "Keep")

    response = client.put(f"/api/categories/{created['id']}", json={"name": "  "})

    assert response.status_code == 422
