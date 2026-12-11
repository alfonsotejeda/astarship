"""Tests for the auth routes."""

import pytest
from pydantic import TypeAdapter

from app.core.security import create_access_token
from app.schemas.user import UserCreate
from app.services import user as user_service


@pytest.fixture
def client(anonymous_client):
    """These tests exercise the real token check, so no user is faked."""
    return anonymous_client


def _create_user(db_session, **overrides):
    """Store a user directly: signing up through the API only creates tourists."""
    payload = {"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "s3cret"}
    payload.update(overrides)
    user = user_service.create_user(db_session, TypeAdapter(UserCreate).validate_python(payload))
    return {"id": user.id}


def _login(client, email="ada@example.com", password="s3cret"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def _auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_bearer_token(client, db_session):
    _create_user(db_session)

    response = _login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_with_wrong_password_returns_401(client, db_session):
    _create_user(db_session)

    response = _login(client, password="wrong")

    assert response.status_code == 401


def test_login_with_unknown_email_returns_401(client):
    response = _login(client, email="nobody@example.com")

    assert response.status_code == 401


def test_me_without_token_returns_401(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_me_with_invalid_token_returns_401(client):
    response = client.get("/api/auth/me", headers=_auth_header("not-a-token"))

    assert response.status_code == 401


def test_me_with_token_of_deleted_user_returns_401(client, db_session):
    created = _create_user(db_session)
    token = create_access_token(created["id"])
    client.delete(f"/api/users/{created['id']}", headers=_auth_header(token))

    response = client.get("/api/auth/me", headers=_auth_header(token))

    assert response.status_code == 401


def test_me_returns_current_user_and_role(client, db_session):
    created = _create_user(db_session)
    token = _login(client).json()["access_token"]

    response = client.get("/api/auth/me", headers=_auth_header(token))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["role"] == "admin"
    assert body["guide"] is None
    assert "password_hash" not in body


def test_me_returns_guide_authorizations(client, db_session):
    guide = _create_user(db_session, role="guide", specialty="History")
    admin = _create_user(db_session, name="Grace", email="grace@example.com")
    admin_headers = _auth_header(create_access_token(admin["id"]))
    package = client.post(
        "/api/packages",
        json={"name": "Rutas del Sur", "destination": "Sevilla", "admin_id": admin["id"]},
        headers=admin_headers,
    ).json()
    client.put(
        f"/api/authorizations/packages/{package['id']}/guides/{guide['id']}",
        json={"can_generate": True},
        headers=admin_headers,
    )
    token = _login(client).json()["access_token"]

    response = client.get("/api/auth/me", headers=_auth_header(token))

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "guide"
    assert body["guide"]["specialty"] == "History"
    assert body["guide"]["authorizations"] == [
        {
            "guide_id": guide["id"],
            "package_id": package["id"],
            "can_generate": True,
            "can_validate": False,
        }
    ]
