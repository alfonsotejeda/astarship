"""Tests for the user routes."""

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.user.admin import Admin
from app.models.user.user import User


def test_create_user_returns_201(client):
    response = client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "s3cret"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert body["role"] == "admin"
    assert "password" not in body
    assert "password_hash" not in body


def test_create_user_with_existing_email_returns_409(client):
    payload = {"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "s3cret"}
    client.post("/api/users", json=payload)

    response = client.post("/api/users", json=payload)

    assert response.status_code == 409


def test_create_tourist_returns_its_subtype_fields(client):
    response = client.post(
        "/api/users",
        json={
            "name": "Ada",
            "role": "tourist",
            "email": "ada@example.com",
            "password": "x",
            "age": 30,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "tourist"
    assert body["tourist"] == {"age": 30, "travel_groups": []}
    assert body["guide"] is None


def test_create_guide_without_specialty_returns_422(client):
    response = client.post(
        "/api/users",
        json={"name": "Gil", "role": "guide", "email": "gil@example.com", "password": "x"},
    )

    assert response.status_code == 422


def test_list_users_includes_created_user(client):
    client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
    )

    response = client.get("/api/users")

    assert response.status_code == 200
    assert any(u["email"] == "ada@example.com" for u in response.json())


def test_list_users_includes_guide_specialty(client):
    created = client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    ).json()

    response = client.get("/api/users")

    assert response.status_code == 200
    guide = next(u for u in response.json() if u["id"] == created["id"])
    assert guide["role"] == "guide"
    assert guide["guide"] == {"specialty": "History"}


def test_get_user_returns_404_when_missing(client):
    response = client.get("/api/users/999999")

    assert response.status_code == 404


def test_update_user_changes_name(client):
    created = client.post(
        "/api/users",
        json={"name": "Old", "role": "admin", "email": "old@example.com", "password": "x"},
    ).json()

    response = client.patch(f"/api/users/{created['id']}", json={"name": "New"})

    assert response.status_code == 200
    assert response.json()["name"] == "New"


def test_update_user_rejects_fields_of_other_roles(client):
    created = client.post(
        "/api/users",
        json={"name": "Old", "role": "admin", "email": "old@example.com", "password": "x"},
    ).json()

    response = client.patch(f"/api/users/{created['id']}", json={"guide": {"specialty": "History"}})

    assert response.status_code == 422


def test_delete_user_removes_it(client):
    created = client.post(
        "/api/users",
        json={"name": "Temp", "role": "admin", "email": "temp@example.com", "password": "x"},
    ).json()

    response = client.delete(f"/api/users/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/users/{created['id']}").status_code == 404


def test_delete_admin_with_packages_returns_409(client, as_user):
    admin = client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
    ).json()
    with as_user(admin["id"]):
        client.post("/api/packages", json={"name": "Andes", "destination": "Peru"})

    response = client.delete(f"/api/users/{admin['id']}")

    assert response.status_code == 409
    assert client.get(f"/api/users/{admin['id']}").status_code == 200


def test_delete_admin_with_validations_returns_409(client, as_user, insert_activity):
    admin = client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
    ).json()
    activity_id = insert_activity().id
    with as_user(admin["id"]):
        client.post(f"/api/activities/{activity_id}/validations", json={"result": "approved"})

    response = client.delete(f"/api/users/{admin['id']}")

    assert response.status_code == 409
    assert client.get(f"/api/users/{admin['id']}").status_code == 200


def _create_guide(client):
    return client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    ).json()


def test_create_guide_returns_its_subtype_fields(client):
    response = client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "guide"
    assert body["guide"] == {"specialty": "History"}
    assert body["tourist"] is None


def test_delete_guide_without_activities_returns_204(client):
    guide = _create_guide(client)

    response = client.delete(f"/api/users/{guide['id']}")

    assert response.status_code == 204


def test_delete_guide_with_activities_returns_409(client, as_user):
    guide = _create_guide(client)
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
    with as_user(guide["id"]):
        client.post(
            "/api/activities",
            json={
                "name": "Hiking",
                "effort_level": 3,
                "duration": 90,
                "activity_type_code": "HIKE",
                "category_id": category["id"],
                "guide_id": guide["id"],
                "attraction_id": attraction["id"],
            },
        )

    response = client.delete(f"/api/users/{guide['id']}")

    assert response.status_code == 409
    assert client.get(f"/api/users/{guide['id']}").status_code == 200


# Sign-up: anyone can create a tourist, only an admin the other roles


def _tourist(email: str = "lia@example.com") -> dict:
    return {"name": "Lía", "role": "tourist", "email": email, "password": "x", "age": 25}


def _guide(email: str = "gil@example.com") -> dict:
    return {
        "name": "Gil",
        "role": "guide",
        "email": email,
        "password": "x",
        "specialty": "Historia",
    }


def test_anyone_can_sign_up_as_a_tourist(anonymous_client):
    response = anonymous_client.post("/api/users", json=_tourist())

    assert response.status_code == 201
    assert response.json()["role"] == "tourist"


def test_an_expired_token_does_not_stop_a_tourist_sign_up(anonymous_client):
    response = anonymous_client.post(
        "/api/users", json=_tourist(), headers={"Authorization": "Bearer not-a-valid-token"}
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    "payload",
    [
        _guide(),
        {"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
        {"name": "Ana", "role": "operations_manager", "email": "ana@example.com", "password": "x"},
    ],
    ids=["guide", "admin", "operations_manager"],
)
def test_signing_up_with_another_role_needs_a_login(anonymous_client, db_session, payload):
    response = anonymous_client.post("/api/users", json=payload)

    assert response.status_code == 401
    assert db_session.scalar(select(User).where(User.email == payload["email"])) is None


def test_only_an_admin_creates_users_of_another_role(client, as_user):
    tourist_id = client.post("/api/users", json=_tourist()).json()["id"]

    with as_user(tourist_id):
        response = client.post(
            "/api/users",
            json={"name": "Eve", "role": "admin", "email": "eve@example.com", "password": "x"},
        )

    assert response.status_code == 403


def test_an_admin_token_creates_a_guide(anonymous_client, db_session):
    admin = User(name="Ada", email="ada@example.com", password_hash="", admin=Admin())
    db_session.add(admin)
    db_session.commit()

    response = anonymous_client.post(
        "/api/users",
        json=_guide(),
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "guide"


@pytest.mark.parametrize(
    "extra",
    [
        {"role": "guide", "specialty": "History"},
        {"role": "operations_manager"},
        {"role": "tourist", "age": 30},
    ],
)
def test_list_users_is_only_for_admins(client, as_user, extra):
    caller = client.post(
        "/api/users",
        json={"name": "Not admin", "email": "caller@example.com", "password": "x", **extra},
    ).json()

    with as_user(caller["id"]):
        response = client.get("/api/users")

    assert response.status_code == 403


def test_get_user_lets_a_user_read_only_themselves(client, as_user):
    guide = _create_guide(client)
    other = client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
    ).json()

    with as_user(guide["id"]):
        own = client.get(f"/api/users/{guide['id']}")
        foreign = client.get(f"/api/users/{other['id']}")

    assert own.status_code == 200
    assert own.json()["email"] == "gil@example.com"
    assert foreign.status_code == 403


def test_admin_reads_any_user(client):
    guide = _create_guide(client)

    response = client.get(f"/api/users/{guide['id']}")

    assert response.status_code == 200
    assert response.json()["guide"] == {"specialty": "History"}
