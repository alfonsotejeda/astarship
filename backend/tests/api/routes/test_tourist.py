"""Tests for the tourist routes."""

from uuid import uuid4


def _create_tourist(client, email="ada@example.com"):
    return client.post(
        "/api/users",
        json={
            "name": "Ada",
            "role": "tourist",
            "email": email,
            "password": "s3cret",
            "age": 30,
        },
    ).json()


def _create_package(client, name="Europa Capitales", destination="París"):
    admin = client.post(
        "/api/users",
        json={
            "name": "Owner",
            "role": "admin",
            "email": f"{uuid4().hex}@example.com",
            "password": "s3cret",
        },
    ).json()
    return client.post(
        "/api/packages",
        json={"name": name, "destination": destination, "admin_id": admin["id"]},
    ).json()


def _create_booking(client, db_session, tourist_id, package_id, booking_date="2026-10-01"):
    from app.models.package import Package
    from app.models.status import ReviewStatus

    pkg = db_session.get(Package, package_id)
    pkg.status = ReviewStatus.APPROVED
    db_session.commit()
    return client.post(
        f"/api/packages/{package_id}/bookings",
        json={"tourist_id": tourist_id},
    )


def test_get_tourist_packages_returns_booked_packages(client, db_session):
    tourist = _create_tourist(client, email="viajera@example.com")
    package = _create_package(client)
    _create_booking(client, db_session, tourist["id"], package["id"])

    response = client.get(f"/api/tourists/{tourist['id']}/packages")

    assert response.status_code == 200
    assert [p["id"] for p in response.json()] == [package["id"]]


def test_get_tourist_packages_owner_returns_200(client, db_session, as_user):
    tourist = _create_tourist(client, email="owner-packages@example.com")
    package = _create_package(client)
    _create_booking(client, db_session, tourist["id"], package["id"])

    with as_user(tourist["id"]):
        response = client.get(f"/api/tourists/{tourist['id']}/packages")

    assert response.status_code == 200
    assert [p["id"] for p in response.json()] == [package["id"]]


def test_get_tourist_packages_other_tourist_returns_403(client, db_session, as_user):
    owner = _create_tourist(client, email="owner-other-packages@example.com")
    other = _create_tourist(client, email="other-packages@example.com")
    package = _create_package(client)
    _create_booking(client, db_session, owner["id"], package["id"])

    with as_user(other["id"]):
        response = client.get(f"/api/tourists/{owner['id']}/packages")

    assert response.status_code == 403


def test_get_tourist_packages_returns_404_when_tourist_missing(client):
    response = client.get("/api/tourists/999999/packages")

    assert response.status_code == 404


def test_get_tourist_packages_anonymous_returns_401(anonymous_client):
    response = anonymous_client.get("/api/tourists/1/packages")

    assert response.status_code == 401


def test_get_tourist_packages_empty_when_no_bookings(client):
    tourist = _create_tourist(client, email="sola@example.com")

    response = client.get(f"/api/tourists/{tourist['id']}/packages")

    assert response.status_code == 200
    assert response.json() == []


def test_get_tourist_packages_other_tourist_missing_id_returns_403(client, as_user):
    other = _create_tourist(client, email="other-missing@example.com")

    with as_user(other["id"]):
        response = client.get("/api/tourists/999999/packages")

    assert response.status_code == 403
