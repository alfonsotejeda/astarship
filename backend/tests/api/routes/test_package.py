"""Tests for the package routes."""

from datetime import date

import pytest

from app.models.booking import Booking
from app.models.status import BookingStatus, ItineraryStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate
from app.schemas.package import PackageCreate
from app.schemas.user import GuideCreate, OperationsManagerCreate, TouristCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import user as user_service


@pytest.fixture
def admin_id(client):
    """Id of an admin that generates the packages of a test."""
    return client.post(
        "/api/users",
        json={"name": "Ada", "role": "admin", "email": "ada@example.com", "password": "x"},
    ).json()["id"]


def _create_package(client, admin_id, name="Europa Capitales", destination="París"):
    """Create a helper package through the API."""
    return client.post(
        "/api/packages", json={"name": name, "destination": destination, "admin_id": admin_id}
    ).json()


def test_create_package_returns_201(client, admin_id):
    response = client.post(
        "/api/packages",
        json={"name": "Rutas del Sur", "destination": "Sevilla", "admin_id": admin_id},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Rutas del Sur"
    assert body["destination"] == "Sevilla"
    assert body["status"] == "pending"
    assert body["creation_date"] == date.today().isoformat()
    assert body["admin_id"] == admin_id
    assert body["id"] > 0


def test_create_package_requires_name_and_destination(client, admin_id):
    assert (
        client.post(
            "/api/packages", json={"name": "Solo nombre", "admin_id": admin_id}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/packages", json={"destination": "Solo destino", "admin_id": admin_id}
        ).status_code
        == 422
    )


def test_create_package_requires_admin_id(client, admin_id):
    response = client.post("/api/packages", json={"name": "X", "destination": "Y"})

    assert response.status_code == 422


def test_create_package_returns_404_when_admin_missing(client, admin_id):
    response = client.post(
        "/api/packages", json={"name": "X", "destination": "Y", "admin_id": 999999}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Admin not found"


def test_create_package_rejects_non_admin_user(client, admin_id):
    guide_id = client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    ).json()["id"]

    response = client.post(
        "/api/packages", json={"name": "X", "destination": "Y", "admin_id": guide_id}
    )

    assert response.status_code == 404


def test_update_package_ignores_admin_id(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.patch(f"/api/packages/{created['id']}", json={"admin_id": 999999})

    assert response.status_code == 200
    assert response.json()["admin_id"] == admin_id


def test_create_package_ignores_status_in_payload(client, admin_id):
    response = client.post(
        "/api/packages",
        json={"name": "X", "destination": "Y", "status": "approved", "admin_id": admin_id},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "pending"


def test_create_package_returns_409_on_duplicate(client, admin_id):
    _create_package(client, admin_id)

    response = client.post(
        "/api/packages",
        json={"name": "Europa Capitales", "destination": "París", "admin_id": admin_id},
    )

    assert response.status_code == 409


def test_list_packages_includes_created_package(client, admin_id):
    _create_package(client, admin_id)

    response = client.get("/api/packages")

    assert response.status_code == 200
    assert any(p["name"] == "Europa Capitales" for p in response.json())


def test_get_package_returns_404_when_missing(client, admin_id):
    response = client.get("/api/packages/999999")

    assert response.status_code == 404


def test_get_package_returns_created_package(client, admin_id):
    created = _create_package(client, admin_id, name="Costa Azul", destination="Niza")

    response = client.get(f"/api/packages/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_update_package_treats_null_fields_as_not_sent(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.patch(f"/api/packages/{created['id']}", json={"name": None, "status": None})

    assert response.status_code == 200
    assert response.json() == created


def test_update_package_changes_name(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.patch(f"/api/packages/{created['id']}", json={"name": "Nuevo nombre"})

    assert response.status_code == 200
    assert response.json()["name"] == "Nuevo nombre"


def test_update_package_changes_status(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.patch(f"/api/packages/{created['id']}", json={"status": "approved"})

    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_update_package_rejects_unknown_status(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.patch(f"/api/packages/{created['id']}", json={"status": "validated"})

    assert response.status_code == 422


def test_list_packages_filters_by_status(client, admin_id):
    approved = _create_package(client, admin_id, name="A", destination="Roma")
    _create_package(client, admin_id, name="B", destination="Roma")
    client.patch(f"/api/packages/{approved['id']}", json={"status": "approved"})

    response = client.get("/api/packages", params={"status": "approved"})

    assert response.status_code == 200
    assert [p["id"] for p in response.json()] == [approved["id"]]


def test_list_packages_rejects_unknown_status(client, admin_id):
    assert client.get("/api/packages", params={"status": "foo"}).status_code == 422


def test_update_package_returns_409_on_duplicate(client, admin_id):
    _create_package(client, admin_id, name="A", destination="Roma")
    second = _create_package(client, admin_id, name="B", destination="Roma")

    response = client.patch(f"/api/packages/{second['id']}", json={"name": "A"})

    assert response.status_code == 409


def test_delete_package_removes_it(client, admin_id):
    created = _create_package(client, admin_id)

    response = client.delete(f"/api/packages/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/packages/{created['id']}").status_code == 404


def _create_tourist(client, email="ada@example.com", age=30):
    return client.post(
        "/api/users",
        json={"name": "Ada", "role": "tourist", "email": email, "password": "s3cret", "age": age},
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


def test_get_package_tourists_returns_booked_tourists(client, db_session, admin_id):
    tourist = _create_tourist(client, email="pkgtourist@example.com", age=30)
    package = _create_package(client, admin_id)
    _create_booking(client, db_session, tourist["id"], package["id"])

    response = client.get(f"/api/packages/{package['id']}/tourists")

    assert response.status_code == 200
    assert any(t["age"] == 30 for t in response.json())


def test_get_package_tourists_returns_404_when_package_missing(client):
    response = client.get("/api/packages/999999/tourists")

    assert response.status_code == 404


def test_get_package_tourists_anonymous_returns_401(anonymous_client):
    response = anonymous_client.get("/api/packages/1/tourists")

    assert response.status_code == 401


def test_get_package_tourists_empty_when_no_bookings(client, admin_id):
    package = _create_package(client, admin_id)

    response = client.get(f"/api/packages/{package['id']}/tourists")

    assert response.status_code == 200
    assert response.json() == []


def test_get_package_tourists_tourist_returns_403(client, db_session, as_user, admin_id):
    tourist = _create_tourist(client, email="tourist-tourists@example.com", age=30)
    package = _create_package(client, admin_id)
    _create_booking(client, db_session, tourist["id"], package["id"])

    with as_user(tourist["id"]):
        response = client.get(f"/api/packages/{package['id']}/tourists")

    assert response.status_code == 403


def test_get_package_tourists_admin_returns_200(client, db_session, admin_id):
    tourist = _create_tourist(client, email="admin-tourists@example.com", age=30)
    package = _create_package(client, admin_id)
    _create_booking(client, db_session, tourist["id"], package["id"])

    response = client.get(f"/api/packages/{package['id']}/tourists")

    assert response.status_code == 200


def test_create_package_conflict_leaves_session_usable(client, db_session, monkeypatch, admin_id):
    """A 409 from a real IntegrityError must not poison the shared session."""
    from app.models.package import Package
    from app.services import package as package_service

    # Simulate the race window: the pre-check sees no duplicate...
    monkeypatch.setattr(package_service, "find_package_by_name_destination", lambda *a, **k: None)
    # ...but another request already committed the pair.
    db_session.add(Package(name="Roma", destination="Coliseo", admin_id=admin_id))
    db_session.commit()

    response = client.post(
        "/api/packages", json={"name": "Roma", "destination": "Coliseo", "admin_id": admin_id}
    )

    assert response.status_code == 409
    # The session must still be usable: no PendingRollbackError.
    assert client.get("/api/packages").status_code == 200
    # And a subsequent create on the same session works.
    assert (
        client.post(
            "/api/packages", json={"name": "Otro", "destination": "Lugar", "admin_id": admin_id}
        ).status_code
        == 201
    )


@pytest.fixture
def categories(client):
    """Two stored categories as returned by the API."""
    return [
        client.post("/api/categories/create", json={"name": n}).json()
        for n in ("Cultura", "Aventura")
    ]


def _put_categories(client, package_id, category_ids):
    return client.put(f"/api/packages/{package_id}/categories", json={"category_ids": category_ids})


def test_package_responses_include_categories(client, admin_id):
    created = _create_package(client, admin_id)

    assert created["categories"] == []
    assert client.get(f"/api/packages/{created['id']}").json()["categories"] == []
    assert client.get("/api/packages").json()[0]["categories"] == []


def test_put_package_categories_returns_the_package_with_them(client, admin_id, categories):
    created = _create_package(client, admin_id)

    response = _put_categories(client, created["id"], [c["id"] for c in categories])

    assert response.status_code == 200
    assert sorted(response.json()["categories"], key=lambda c: c["id"]) == categories
    stored = client.get(f"/api/packages/{created['id']}").json()["categories"]
    assert sorted(stored, key=lambda c: c["id"]) == categories


def test_put_package_categories_sends_approved_package_back_to_pending(
    client, admin_id, categories
):
    created = _create_package(client, admin_id)
    _put_categories(client, created["id"], [categories[0]["id"]])
    client.patch(f"/api/packages/{created['id']}", json={"status": "approved"})

    response = _put_categories(client, created["id"], [c["id"] for c in categories])

    assert response.json()["status"] == "pending"


def test_put_package_categories_with_same_set_keeps_approval(client, admin_id, categories):
    created = _create_package(client, admin_id)
    ids = [c["id"] for c in categories]
    _put_categories(client, created["id"], ids)
    client.patch(f"/api/packages/{created['id']}", json={"status": "approved"})

    response = _put_categories(client, created["id"], list(reversed(ids)))

    assert response.json()["status"] == "approved"


def test_put_package_categories_returns_404_when_package_missing(client):
    response = _put_categories(client, 999999, [])

    assert response.status_code == 404
    assert response.json()["detail"] == "Package not found"


def test_put_package_categories_returns_404_when_category_missing(client, admin_id, categories):
    created = _create_package(client, admin_id)

    response = _put_categories(client, created["id"], [categories[0]["id"], 999999])

    assert response.status_code == 404
    assert response.json()["detail"] == "Categories not found: [999999]"
    assert client.get(f"/api/packages/{created['id']}").json()["categories"] == []


def test_put_package_categories_rejects_malformed_body(client, admin_id):
    created = _create_package(client, admin_id)

    assert _put_categories(client, created["id"], "hola").status_code == 422
    assert client.put(f"/api/packages/{created['id']}/categories", json={}).status_code == 422


def test_put_package_categories_requires_admin(client, as_user, admin_id, categories):
    created = _create_package(client, admin_id)
    guide_id = client.post(
        "/api/users",
        json={
            "name": "Gil",
            "role": "guide",
            "email": "gil@example.com",
            "password": "x",
            "specialty": "History",
        },
    ).json()["id"]

    with as_user(guide_id):
        response = _put_categories(client, created["id"], [categories[0]["id"]])

    assert response.status_code == 403
    assert client.get(f"/api/packages/{created['id']}").json()["categories"] == []


def test_list_packages_returns_itinerary_and_enrollment_counts(client, db_session, admin_id):
    package = package_service.create_package(
        db_session, PackageCreate(name="Andes", destination="Peru", admin_id=admin_id)
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil",
            role="guide",
            email="gil@example.com",
            password="x",
            specialty="History",
        ),
    )
    authorization_service.create_authorization(
        db_session, package.id, guide.id, AuthorizationUpsert(can_generate=True)
    )
    ada = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ada",
            role="tourist",
            email="ada-route@example.com",
            password="x",
            age=30,
        ),
    )
    ben = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ben",
            role="tourist",
            email="ben-route@example.com",
            password="x",
            age=31,
        ),
    )

    approved = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=2,
            package_id=package.id,
            guide_id=guide.id,
        ),
    )
    approved.status = ItineraryStatus.APPROVED
    pending = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 2),
            activity_count=2,
            package_id=package.id,
            guide_id=guide.id,
        ),
    )
    pending.status = ItineraryStatus.PENDING
    rejected = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 3),
            activity_count=2,
            package_id=package.id,
            guide_id=guide.id,
        ),
    )
    rejected.status = ItineraryStatus.REJECTED
    db_session.commit()

    cleo = user_service.create_user(
        db_session,
        TouristCreate(
            name="Cleo",
            role="tourist",
            email="cleo-route@example.com",
            password="x",
            age=32,
        ),
    )
    db_session.add_all(
        [
            Booking(tourist_id=ada.id, package_id=package.id, status=BookingStatus.PENDING),
            Booking(tourist_id=ben.id, package_id=package.id, status=BookingStatus.ASSIGNED),
            Booking(
                tourist_id=cleo.id,
                package_id=package.id,
                status=BookingStatus.REJECTED,
                rejection_reason="Sin plazas",
            ),
        ]
    )
    db_session.commit()

    response = client.get("/api/packages")

    assert response.status_code == 200
    body = {p["id"]: p for p in response.json()}
    assert body[package.id]["total_itineraries"] == 3
    assert body[package.id]["approved_itineraries"] == 1
    assert body[package.id]["enrolled"] == 2


# --- What each role gets (RNF-10) and the validation response (#342) -------------------


@pytest.fixture
def roles(client, db_session, admin_id):
    """Two packages, Rome approved and Paris pending; Gil may generate only in Rome."""
    rome = _create_package(client, admin_id, name="Roma clásica", destination="Roma")
    paris = _create_package(client, admin_id, name="París", destination="París")
    client.patch(f"/api/packages/{rome['id']}", json={"status": "approved"})
    gil = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil-roles@example.com", password="x", specialty="Arte"
        ),
    )
    authorization_service.create_authorization(
        db_session, rome["id"], gil.id, AuthorizationUpsert(can_generate=True)
    )
    manager = user_service.create_user(
        db_session,
        OperationsManagerCreate(
            name="Mia", role="operations_manager", email="mia-roles@example.com", password="x"
        ),
    )
    teo = user_service.create_user(
        db_session,
        TouristCreate(
            name="Teo", role="tourist", email="teo-roles@example.com", password="x", age=30
        ),
    )
    return {"rome": rome, "paris": paris, "gil": gil.id, "manager": manager.id, "teo": teo.id}


def test_a_guide_lists_only_the_packages_where_it_holds_a_permission(client, as_user, roles):
    with as_user(roles["gil"]):
        response = client.get("/api/packages")

    assert response.status_code == 200
    [rome] = response.json()
    assert rome["id"] == roles["rome"]["id"]
    assert rome["my_permissions"] == ["generate_itinerary"]
    assert rome["can_edit"] is False


def test_a_package_the_guide_cant_see_is_a_404(client, as_user, roles):
    with as_user(roles["gil"]):
        assert client.get(f"/api/packages/{roles['paris']['id']}").status_code == 404
        assert client.get(f"/api/packages/{roles['rome']['id']}").status_code == 200


def test_a_tourist_lists_no_packages(client, as_user, roles):
    with as_user(roles["teo"]):
        response = client.get("/api/packages")

    assert response.status_code == 200
    assert response.json() == []


def test_the_generator_gets_the_approved_packages_the_guide_can_generate(client, as_user, roles):
    with as_user(roles["gil"]):
        response = client.get("/api/packages", params={"permission": "generate_itinerary"})

    assert [p["id"] for p in response.json()] == [roles["rome"]["id"]]


def test_an_unknown_permission_is_rejected(client):
    assert client.get("/api/packages", params={"permission": "fly"}).status_code == 422


def test_the_admin_gets_names_people_and_actions(client, roles):
    rome = client.get(f"/api/packages/{roles['rome']['id']}").json()

    assert rome["admin_name"] == "Ada"
    assert [(p["name"], p["permissions"]) for p in rome["people"]] == [
        ("Gil", ["generate_itinerary"]),
        ("Mia", ["validate_itinerary", "validate_package"]),
    ]
    assert rome["my_permissions"] == []
    assert rome["can_edit"] is True
    assert rome["last_validation"] is None


def test_validating_returns_the_package_as_the_screen_shows_it(client, as_user, roles):
    paris = roles["paris"]["id"]
    with as_user(roles["manager"]):
        before = client.get(f"/api/packages/{paris}").json()
        response = client.post(
            f"/api/packages/{paris}/validations",
            json={"result": "rejected", "observations": "Faltan categorías."},
        )

    assert before["can_validate"] is True
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "rejected"
    assert body["can_validate"] is False
    assert body["last_validation"]["result"] == "rejected"
    assert body["last_validation"]["reviewer_name"] == "Mia"
    assert body["last_validation"]["observations"] == "Faltan categorías."

