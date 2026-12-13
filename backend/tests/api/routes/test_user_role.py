"""Tests for changing a user's role (PUT /api/users/{id}/role)."""

import pytest
from sqlalchemy import select

import app.main  # noqa: F401  (loads every model, as the running API does)
from app.core.security import verify_password
from app.db.base import Base
from app.models.membership import Membership
from app.models.package import Package
from app.models.travel_group import TravelGroup
from app.models.user.guide import Guide
from app.models.user.tourist import Tourist
from app.models.user.user import User


def _create(client, role: str, email: str, **fields) -> int:
    payload = {"name": email.split("@")[0], "role": role, "email": email, "password": "s3cret"}
    payload.update(fields)
    response = client.post("/api/users", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _tourist(client, email: str = "lia@example.com") -> int:
    return _create(client, "tourist", email, age=25)


def _guide(client, email: str = "gil@example.com") -> int:
    return _create(client, "guide", email, specialty="Historia")


def test_admin_makes_a_tourist_a_guide(client, db_session):
    user_id = _tourist(client)

    response = client.put(
        f"/api/users/{user_id}/role", json={"role": "guide", "specialty": "Historia"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user_id
    assert body["role"] == "guide"
    assert body["guide"] == {"specialty": "Historia"}
    assert body["tourist"] is None
    db_session.expire_all()
    assert db_session.get(Tourist, user_id) is None
    assert db_session.get(Guide, user_id) is not None


def test_the_user_keeps_email_and_password(client, db_session):
    user_id = _tourist(client)

    client.put(f"/api/users/{user_id}/role", json={"role": "operations_manager"})

    user = db_session.get(User, user_id)
    assert user.email == "lia@example.com"
    assert verify_password("s3cret", user.password_hash)


def test_a_guide_without_rows_can_become_a_tourist(client):
    user_id = _guide(client)

    response = client.put(f"/api/users/{user_id}/role", json={"role": "tourist", "age": 30})

    assert response.status_code == 200
    assert response.json()["tourist"]["age"] == 30


@pytest.mark.parametrize(
    "payload",
    [
        {"role": "guide"},
        {"role": "guide", "specialty": ""},
        {"role": "tourist"},
        {"role": "admin", "specialty": "Historia"},
        {"role": "pirate"},
    ],
    ids=[
        "guide-no-specialty",
        "guide-empty-specialty",
        "tourist-no-age",
        "extra-field",
        "bad-role",
    ],
)
def test_the_new_role_needs_its_own_fields(client, payload):
    user_id = _tourist(client)

    response = client.put(f"/api/users/{user_id}/role", json=payload)

    assert response.status_code == 422


def test_only_an_admin_changes_roles(client, as_user):
    user_id = _tourist(client)
    guide_id = _guide(client)

    with as_user(guide_id):
        response = client.put(f"/api/users/{user_id}/role", json={"role": "admin"})

    assert response.status_code == 403


def test_without_login_it_is_401(anonymous_client):
    response = anonymous_client.put("/api/users/1/role", json={"role": "admin"})

    assert response.status_code == 401


def test_unknown_user_is_404(client):
    response = client.put("/api/users/999/role", json={"role": "admin"})

    assert response.status_code == 404


def test_an_admin_cannot_change_their_own_role(client):
    # `client` calls as the stored admin with id 0
    response = client.put("/api/users/0/role", json={"role": "tourist", "age": 40})

    assert response.status_code == 409
    assert "own role" in response.json()["detail"]


def test_the_same_role_is_refused(client):
    user_id = _tourist(client)

    response = client.put(f"/api/users/{user_id}/role", json={"role": "tourist", "age": 30})

    assert response.status_code == 409


def test_a_tourist_in_a_group_keeps_its_role_and_its_membership(client, db_session):
    guide_id = _guide(client)
    tourist_id = _tourist(client)
    group = TravelGroup(name="Grupo 1", guide_id=guide_id)
    db_session.add(group)
    db_session.flush()
    db_session.add(Membership(tourist_id=tourist_id, travel_group_id=group.id))
    db_session.commit()

    response = client.put(
        f"/api/users/{tourist_id}/role", json={"role": "guide", "specialty": "Historia"}
    )

    assert response.status_code == 409
    assert "memberships" in response.json()["detail"]
    db_session.expire_all()
    assert db_session.get(Tourist, tourist_id) is not None
    assert db_session.scalar(select(Membership).where(Membership.tourist_id == tourist_id))


def test_a_guide_with_activities_keeps_its_role(client, db_session, insert_activity):
    activity = insert_activity()

    response = client.put(
        f"/api/users/{activity.guide_id}/role", json={"role": "tourist", "age": 30}
    )

    assert response.status_code == 409
    assert "activities" in response.json()["detail"]
    db_session.expire_all()
    assert db_session.get(Guide, activity.guide_id) is not None


def test_an_admin_with_packages_keeps_its_role(client, db_session):
    admin_id = _create(client, "admin", "ada@example.com")
    db_session.add(Package(name="Habana", destination="La Habana", admin_id=admin_id))
    db_session.commit()

    response = client.put(f"/api/users/{admin_id}/role", json={"role": "tourist", "age": 30})

    assert response.status_code == 409
    assert "packages" in response.json()["detail"]


def test_every_table_that_points_to_a_role_is_checked():
    """A new table pointing to a role row must not let a role change delete its rows."""
    roles = {"admins", "guides", "operations_managers", "tourists"}
    pointing = {
        table.name
        for table in Base.metadata.sorted_tables
        for foreign_key in table.foreign_keys
        if foreign_key.column.table.name in roles
    }

    # The scan in role_dependencies reads these same foreign keys; listing them here makes a
    # new table show up in review, to decide whether its rows should block a role change
    assert pointing == {
        "activities",
        "activity_validations",
        "assignments",
        "authorizations",
        "bookings",
        "itineraries",
        "itinerary_approvals",
        "itinerary_validations",
        "memberships",
        "modification_requests",
        "package_validations",
        "packages",
        "travel_groups",
    }
