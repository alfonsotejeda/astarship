"""Tests for the package validation routes."""

from datetime import UTC, datetime


def _create_user(client, role, email, **fields) -> int:
    return client.post(
        "/api/users",
        json={"name": "Una", "role": role, "email": email, "password": "x", **fields},
    ).json()["id"]


def _create_package(client, admin_id, name="Andes", destination="Peru") -> int:
    """Create a package through the API and return its id."""
    return client.post(
        "/api/packages", json={"name": name, "destination": destination, "admin_id": admin_id}
    ).json()["id"]


def _create_manager(client, email="olga@example.com") -> int:
    return _create_user(client, "operations_manager", email, name="Olga")


def _validate(client, package_id, result, observations=None):
    payload = {"result": result}
    if observations is not None:
        payload["observations"] = observations
    return client.post(f"/api/packages/{package_id}/validations", json=payload)


# --- GET /packages/{package_id}/validations ---


def test_list_validations_returns_empty_list_for_package_without_validations(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = client.get(f"/api/packages/{package_id}/validations")

    assert response.status_code == 200
    assert response.json() == []


def test_list_validations_returns_the_most_recent_first(client, as_user, monkeypatch):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    fixed = [
        datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 12, 0, 1, tzinfo=UTC),
    ]

    with as_user(manager_id):
        monkeypatch.setattr("app.models.package_validation._utcnow", lambda: fixed[0])
        first = _validate(client, package_id, "rejected", observations="Needs work")
        assert first.status_code == 201

    # Reabrir el paquete como admin (el PATCH a packages requiere admin)
    assert (
        client.patch(f"/api/packages/{package_id}", json={"status": "pending"}).status_code == 200
    )

    with as_user(manager_id):
        monkeypatch.setattr("app.models.package_validation._utcnow", lambda: fixed[1])
        second = _validate(client, package_id, "approved")
        assert second.status_code == 201

    # El GET requiere operations_manager
    with as_user(manager_id):
        response = client.get(f"/api/packages/{package_id}/validations")

    assert response.status_code == 200
    body = response.json()
    assert [v["result"] for v in body] == ["approved", "rejected"]
    assert datetime.fromisoformat(body[0]["validation_date"]) == fixed[1].replace(tzinfo=None)
    assert datetime.fromisoformat(body[1]["validation_date"]) == fixed[0].replace(tzinfo=None)
    assert body[0]["observations"] is None
    assert body[1]["observations"] == "Needs work"
    assert body[0]["reviewer_id"] == manager_id
    assert body[0]["reviewer_name"] == "Olga"
    assert body[1]["reviewer_id"] == manager_id
    assert body[1]["reviewer_name"] == "Olga"


def test_list_validations_returns_404_when_package_missing(client, as_user):
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = client.get("/api/packages/999999/validations")

    assert response.status_code == 404


def test_list_validations_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/packages/1/validations")

    assert response.status_code == 401


def test_list_validations_forbidden_to_non_operations_manager(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    tourist_id = _create_user(client, "tourist", "tim@example.com", age=30)
    guide_id = _create_user(client, "guide", "lea@example.com", specialty="Nature")
    admin_tourist_id = _create_user(client, "admin", "admin2@example.com")

    for user_id in (admin_tourist_id, tourist_id, guide_id):
        with as_user(user_id):
            response = client.get(f"/api/packages/{package_id}/validations")
            assert response.status_code == 403


# --- POST /packages/{package_id}/validations ---


def test_create_validation_approved_returns_201_and_approves_package(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = _validate(client, package_id, "approved")

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == package_id
    assert body["status"] == "approved"
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "approved"


def test_create_validation_rejected_with_observations_returns_201_and_rejects_package(
    client, as_user
):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = _validate(client, package_id, "rejected", observations="Needs work")

    assert response.status_code == 201
    assert response.json()["status"] == "rejected"
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "rejected"


def test_create_validation_rejected_without_observations_returns_422(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = _validate(client, package_id, "rejected")

    assert response.status_code == 422
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "pending"


def test_create_validation_rejected_with_blank_observations_returns_422(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = _validate(client, package_id, "rejected", observations="   ")

    assert response.status_code == 422
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "pending"


def test_create_validation_returns_404_when_package_missing(client, as_user):
    manager_id = _create_manager(client)

    with as_user(manager_id):
        response = _validate(client, 999999, "approved")

    assert response.status_code == 404


def test_create_validation_forbidden_to_non_operations_manager(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    tourist_id = _create_user(client, "tourist", "tim@example.com", age=30)
    guide_id = _create_user(client, "guide", "lea@example.com", specialty="Nature")
    admin2_id = _create_user(client, "admin", "admin2@example.com")

    for user_id in (admin2_id, tourist_id, guide_id):
        with as_user(user_id):
            response = _validate(client, package_id, "approved")
            assert response.status_code == 403


def test_create_validation_requires_authentication(anonymous_client):
    response = anonymous_client.post("/api/packages/1/validations", json={"result": "approved"})

    assert response.status_code == 401


def test_create_validation_returns_409_when_package_already_validated(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        first = _validate(client, package_id, "approved")
        assert first.status_code == 201
        # Pydantic requires observations when rejected; without them it
        # returns 422 before the service.
        second = _validate(client, package_id, "rejected", observations="Ya está validado")

    assert second.status_code == 409
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "approved"


def test_create_validation_returns_409_when_package_rejected(client, as_user):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    with as_user(manager_id):
        first = _validate(client, package_id, "rejected", observations="Needs work")
        assert first.status_code == 201
        second = _validate(client, package_id, "approved")

    assert second.status_code == 409
    assert client.get(f"/api/packages/{package_id}").json()["status"] == "rejected"


def test_create_validation_integrity_error_returns_409_and_session_stays_healthy(
    client, as_user, monkeypatch
):
    admin_id = _create_user(client, "admin", "ana@example.com")
    package_id = _create_package(client, admin_id)
    manager_id = _create_manager(client)

    fixed = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)

    with as_user(manager_id):
        monkeypatch.setattr("app.models.package_validation._utcnow", lambda: fixed)
        first = _validate(client, package_id, "approved")
        assert first.status_code == 201

    # Reabrir el paquete como admin (client por defecto es admin) para superar la
    # guarda ReviewStatus.PENDING y llegar realmente a db.commit().
    assert (
        client.patch(f"/api/packages/{package_id}", json={"status": "pending"}).status_code == 200
    )

    with as_user(manager_id):
        # Mismo timestamp: colisión real de PK (package_id, manager_id,
        # validation_date) que dispara IntegrityError en db.commit().
        monkeypatch.setattr("app.models.package_validation._utcnow", lambda: fixed)
        response = _validate(client, package_id, "approved")

    assert response.status_code == 409
    assert response.json()["detail"] == "Validation conflicts with an existing record or constraint"

    # La sesión sigue sana: reabrir el paquete como admin y validar con fecha distinta.
    assert (
        client.patch(f"/api/packages/{package_id}", json={"status": "pending"}).status_code == 200
    )
    later = fixed.replace(microsecond=1)
    with as_user(manager_id):
        monkeypatch.setattr("app.models.package_validation._utcnow", lambda: later)
        again = _validate(client, package_id, "rejected", observations="Retry")
    assert again.status_code == 201
