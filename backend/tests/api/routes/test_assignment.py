"""Tests for the assignment routes."""

from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.models.assignment import Assignment
from app.models.booking import Booking
from app.models.package import Package
from app.models.status import BookingStatus, ItineraryStatus, ReviewStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate
from app.schemas.package import PackageCreate
from app.schemas.user import AdminCreate, GuideCreate
from app.services import authorization as authorization_service
from app.services import booking as booking_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import user as user_service


@pytest.fixture
def create_itinerary(create_itinerary):
    """Return a function that stores an approved itinerary, the only kind that can be assigned."""

    def create(status=ItineraryStatus.APPROVED) -> int:
        return create_itinerary(status=status)

    return create


@pytest.fixture
def approve_package(db_session, itinerary_owners):
    """Approve the package the itineraries belong to; only those can be assigned."""
    db_session.get(Package, itinerary_owners["package_id"]).status = ReviewStatus.APPROVED
    db_session.commit()


def _create_user(client, role, email, **fields) -> int:
    return client.post(
        "/api/users",
        json={"name": "Ada", "role": role, "email": email, "password": "x", **fields},
    ).json()["id"]


def _create_tourist(client, email="ada@example.com") -> int:
    return _create_user(client, "tourist", email, age=30)


def _create_admin(client, email="ana@example.com") -> int:
    return _create_user(client, "admin", email)


def _approve_package(db_session, package_id: int) -> None:
    """Approve a package in place, so it accepts bookings (RN-09)."""
    row = db_session.get(Package, package_id)
    row.status = ReviewStatus.APPROVED
    db_session.commit()


def _itinerary_of_another_package(db_session) -> int:
    """Store an itinerary of a second package, so a tourist may hold two (RN-04)."""
    admin = user_service.create_user(
        db_session,
        AdminCreate(
            name="Owner", role="admin", email=f"{uuid4().hex}@example.com", password="x"
        ),
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil",
            role="guide",
            email=f"{uuid4().hex}@example.com",
            password="x",
            specialty="History",
        ),
    )
    package = package_service.create_package(
        db_session, PackageCreate(name="Segundo paquete", destination="Cusco", admin_id=admin.id)
    )
    authorization_service.create_authorization(
        db_session, package.id, guide.id, AuthorizationUpsert(can_generate=True)
    )
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=2,
            package_id=package.id,
            guide_id=guide.id,
        ),
    )
    itinerary.status = ItineraryStatus.APPROVED
    db_session.commit()
    return itinerary.id
def _item_url(itinerary_id, tourist_id, assignment_date=None):
    """URL of one assignment; it is identified by its date, which defaults to today."""
    day = (assignment_date or date.today()).isoformat()
    return f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}/{day}"


def _book(db_session, itinerary_owners, tourist_id, status=BookingStatus.PENDING):
    """Enroll the tourist in the package of the itineraries."""
    db_session.add(
        Booking(tourist_id=tourist_id, package_id=itinerary_owners["package_id"], status=status)
    )
    db_session.commit()


def _create_group(client, itinerary_owners, tourist_ids) -> int:
    """Create a travel group with the given tourists and return its id."""
    group_id = client.post(
        "/api/travel-groups", json={"name": "Group", "guide_id": itinerary_owners["guide_id"]}
    ).json()["id"]
    for tourist_id in tourist_ids:
        client.post(f"/api/travel-groups/{group_id}/tourists/{tourist_id}")
    return group_id


def _bulk(client, as_user, itinerary_id, admin_id, **body):
    """Assign in bulk acting as the stored admin, who ends up recorded in the assignments."""
    with as_user(admin_id):
        return client.post(f"/api/itineraries/{itinerary_id}/assignments", json=body)


def test_create_assignment_returns_201(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}", json={"admin_id": admin_id}
    )

    assert response.status_code == 201
    assert response.json() == {
        "itinerary_id": itinerary_id,
        "tourist_id": tourist_id,
        "assignment_date": date.today().isoformat(),
        "status": "assigned",
        "admin_id": admin_id,
    }


def test_create_assignment_keeps_the_given_date(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}",
        json={"admin_id": admin_id, "assignment_date": "2026-05-01"},
    )

    assert response.status_code == 201
    assert response.json()["assignment_date"] == "2026-05-01"


def test_create_assignment_twice_returns_409(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    url = f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}"
    client.post(url, json={"admin_id": admin_id})

    response = client.post(url, json={"admin_id": admin_id})

    assert response.status_code == 409


def test_the_same_itinerary_can_be_assigned_on_two_dates(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    url = f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}"

    first = client.post(url, json={"admin_id": admin_id, "assignment_date": "2026-05-01"})
    second = client.post(url, json={"admin_id": admin_id, "assignment_date": "2026-06-01"})
    again = client.post(url, json={"admin_id": admin_id, "assignment_date": "2026-06-01"})

    assert first.status_code == 201
    assert second.status_code == 201
    assert again.status_code == 409
    assert len(client.get(f"/api/itineraries/{itinerary_id}/assignments").json()) == 2


@pytest.mark.parametrize(
    "status",
    [ItineraryStatus.PENDING, ItineraryStatus.VALIDATED, ItineraryStatus.REJECTED],
)
def test_create_assignment_returns_409_when_itinerary_not_approved(
    client, create_itinerary, status
):
    itinerary_id = create_itinerary(status)
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}", json={"admin_id": admin_id}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Only approved itineraries can be assigned"


def test_create_assignment_with_invalid_date_returns_422(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}",
        json={"admin_id": admin_id, "assignment_date": "not-a-date"},
    )

    assert response.status_code == 422


def test_create_assignment_returns_404_when_itinerary_missing(client):
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/999999/assignments/{tourist_id}", json={"admin_id": admin_id}
    )

    assert response.status_code == 404


def test_create_assignment_returns_404_when_user_is_not_a_tourist(client, create_itinerary):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{admin_id}", json={"admin_id": admin_id}
    )

    assert response.status_code == 404


def test_create_assignment_returns_404_when_user_is_not_an_admin(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}", json={"admin_id": tourist_id}
    )

    assert response.status_code == 404


def test_create_assignment_without_admin_returns_422(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)

    response = client.post(f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}", json={})

    assert response.status_code == 422


def test_update_assignment_changes_the_status(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    url = f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}"
    client.post(url, json={"admin_id": admin_id})

    response = client.patch(_item_url(itinerary_id, tourist_id), json={"status": "in_progress"})

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"


def test_update_assignment_with_unknown_status_returns_422(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    url = f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}"
    client.post(url, json={"admin_id": admin_id})

    response = client.patch(_item_url(itinerary_id, tourist_id), json={"status": "lost"})

    assert response.status_code == 422


def test_update_assignment_returns_404_when_missing(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)

    response = client.patch(_item_url(itinerary_id, tourist_id), json={"status": "finished"})

    assert response.status_code == 404


def test_update_assignment_returns_404_for_another_date(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}", json={"admin_id": admin_id}
    )

    response = client.patch(
        _item_url(itinerary_id, tourist_id, date(2026, 1, 1)), json={"status": "in_progress"}
    )

    assert response.status_code == 404


def test_list_assignments_returns_the_itinerary_tourists(client, create_itinerary):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    bob = _create_tourist(client, "bob@example.com")
    admin_id = _create_admin(client)
    client.post(f"/api/itineraries/{itinerary_id}/assignments/{ada}", json={"admin_id": admin_id})
    client.post(f"/api/itineraries/{itinerary_id}/assignments/{bob}", json={"admin_id": admin_id})

    response = client.get(f"/api/itineraries/{itinerary_id}/assignments")

    assert response.status_code == 200
    assert {a["tourist_id"] for a in response.json()} == {ada, bob}


def test_list_assignments_returns_404_when_itinerary_missing(client):
    response = client.get("/api/itineraries/999999/assignments")

    assert response.status_code == 404


def test_list_tourist_assignments_returns_its_itineraries(
    client, db_session, itinerary_owners, create_itinerary
):
    """A tourist holds one itinerary per package (RN-04), so two packages are used."""
    first = create_itinerary()
    second = _itinerary_of_another_package(db_session)
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    client.post(f"/api/itineraries/{first}/assignments/{tourist_id}", json={"admin_id": admin_id})
    client.post(f"/api/itineraries/{second}/assignments/{tourist_id}", json={"admin_id": admin_id})

    response = client.get(f"/api/users/{tourist_id}/assignments")

    assert response.status_code == 200
    assert {a["itinerary_id"] for a in response.json()} == {first, second}


def test_list_tourist_assignments_returns_404_when_not_a_tourist(client):
    admin_id = _create_admin(client)

    response = client.get(f"/api/users/{admin_id}/assignments")

    assert response.status_code == 404


def test_delete_assignment_returns_204(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    url = f"/api/itineraries/{itinerary_id}/assignments/{tourist_id}"
    client.post(url, json={"admin_id": admin_id})

    response = client.delete(_item_url(itinerary_id, tourist_id))

    assert response.status_code == 204
    assert client.get(f"/api/itineraries/{itinerary_id}/assignments").json() == []


def test_delete_assignment_returns_404_when_missing(client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)

    response = client.delete(_item_url(itinerary_id, tourist_id))

    assert response.status_code == 404


def test_assign_itinerary_moves_every_booking_to_assigned(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """The bulk endpoint described by the contract assigns several tourists at once."""
    itinerary_id = create_itinerary()
    package_id = itinerary_owners["package_id"]
    _approve_package(db_session, package_id)
    first = _create_tourist(client, "first@example.com")
    second = _create_tourist(client, "second@example.com")
    client.post(f"/api/packages/{package_id}/bookings", json={"tourist_id": first})
    client.post(f"/api/packages/{package_id}/bookings", json={"tourist_id": second})
    admin_id = _create_admin(client)

    with as_user(admin_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [first, second]}
        )

    assert response.status_code == 201
    assert response.json() == {"itinerary_id": itinerary_id, "user_ids": [first, second]}
    for tourist_id in (first, second):
        booking = booking_service.get_booking(db_session, tourist_id, package_id)
        assert booking.status is BookingStatus.ASSIGNED
        assert booking.itinerary_id == itinerary_id


def test_assign_itinerary_enrols_a_tourist_without_booking(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """A tourist the admin assigns straight from the queue gets a booking on the spot."""
    itinerary_id = create_itinerary()
    package_id = itinerary_owners["package_id"]
    _approve_package(db_session, package_id)
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    with as_user(admin_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
        )

    assert response.status_code == 201
    booking = booking_service.get_booking(db_session, tourist_id, package_id)
    assert booking is not None
    assert booking.status is BookingStatus.ASSIGNED
    assert booking.itinerary_id == itinerary_id


def test_assign_itinerary_starts_on_the_chosen_date(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """The trip starts on the date the admin picks, not on the day they assign it."""
    itinerary_id = create_itinerary()
    _approve_package(db_session, itinerary_owners["package_id"])
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    start = date.today() + timedelta(days=7)

    with as_user(admin_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments",
            json={"user_ids": [tourist_id], "start_date": start.isoformat()},
        )

    assert response.status_code == 201
    assert db_session.get(Assignment, (itinerary_id, tourist_id, start)) is not None
    assert db_session.get(Assignment, (itinerary_id, tourist_id, date.today())) is None


def test_assign_itinerary_without_start_date_starts_today(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """Without a start date the trip starts on the day of the assignment."""
    itinerary_id = create_itinerary()
    _approve_package(db_session, itinerary_owners["package_id"])
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    with as_user(admin_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
        )

    assert response.status_code == 201
    assert db_session.get(Assignment, (itinerary_id, tourist_id, date.today())) is not None


def test_assign_second_itinerary_of_the_same_package_returns_409(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """RN-04: nobody gets two itineraries of the same package."""
    first = create_itinerary()
    second = create_itinerary()
    _approve_package(db_session, itinerary_owners["package_id"])
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    with as_user(admin_id):
        client.post(f"/api/itineraries/{first}/assignments", json={"user_ids": [tourist_id]})

        response = client.post(
            f"/api/itineraries/{second}/assignments", json={"user_ids": [tourist_id]}
        )

    assert response.status_code == 409


def test_assign_itinerary_requires_an_approved_itinerary(
    client, db_session, itinerary_owners, create_itinerary
):
    itinerary_id = create_itinerary(status=ItineraryStatus.PENDING)
    tourist_id = _create_tourist(client)

    response = client.post(
        f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Only approved itineraries can be assigned"


def test_assign_itinerary_returns_409_when_the_package_is_not_approved(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """RN-09: a package that was not validated admits no assignments."""
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)

    with as_user(admin_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
        )

    assert response.status_code == 409
    assert response.json()["detail"] == "Only itineraries of approved packages can be assigned"


def test_assign_itinerary_without_tourists_returns_422(client, create_itinerary):
    itinerary_id = create_itinerary()

    response = client.post(f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": []})

    assert response.status_code == 422


def test_assign_itinerary_without_token_returns_401(anonymous_client, create_itinerary):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(anonymous_client)

    response = anonymous_client.post(
        f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
    )

    assert response.status_code == 401


def test_assign_itinerary_as_tourist_returns_403(
    client, db_session, create_itinerary, as_user
):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)

    with as_user(tourist_id):
        response = client.post(
            f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]}
        )

    assert response.status_code == 403


def test_assigned_booking_leaves_the_pending_queue(
    client, db_session, itinerary_owners, create_itinerary, as_user
):
    """Once assigned, the booking is not pending any more and the tourist cannot cancel it."""
    itinerary_id = create_itinerary()
    package_id = itinerary_owners["package_id"]
    _approve_package(db_session, package_id)
    tourist_id = _create_tourist(client)
    admin_id = _create_admin(client)
    client.post(f"/api/packages/{package_id}/bookings", json={"tourist_id": tourist_id})
    with as_user(admin_id):
        client.post(f"/api/itineraries/{itinerary_id}/assignments", json={"user_ids": [tourist_id]})

    pending = client.get("/api/bookings?status=pending")

    assert pending.status_code == 200
    assert not any(
        b["tourist_id"] == tourist_id and b["package_id"] == package_id for b in pending.json()
    )
    with as_user(tourist_id):
        response = client.patch(
            f"/api/packages/{package_id}/bookings/{tourist_id}", json={"status": "cancelled"}
        )

    assert response.status_code == 409


# authorization


def test_list_assignments_without_token_returns_401(anonymous_client, create_itinerary):
    itinerary_id = create_itinerary()
    assert anonymous_client.get(
        f"/api/itineraries/{itinerary_id}/assignments"
    ).status_code == 401


def test_list_assignments_as_another_tourist_returns_403(
    client, as_user, create_itinerary
):
    itinerary_id = create_itinerary()
    tourist_id = _create_tourist(client)
    with as_user(tourist_id):
        assert client.get(
            f"/api/itineraries/{itinerary_id}/assignments"
        ).status_code == 403


def test_list_tourist_assignments_without_token_returns_401(anonymous_client):
    assert anonymous_client.get("/api/users/1/assignments").status_code == 401


def test_list_tourist_assignments_as_another_tourist_returns_403(
    client, as_user, create_itinerary
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    bob = _create_tourist(client, "bob@example.com")
    admin_id = _create_admin(client)
    client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{ada}",
        json={"admin_id": admin_id},
    )
    with as_user(bob):
        assert client.get(f"/api/users/{ada}/assignments").status_code == 403


def test_list_tourist_assignments_as_owner_returns_200(
    client, as_user, create_itinerary
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    admin_id = _create_admin(client)
    client.post(
        f"/api/itineraries/{itinerary_id}/assignments/{ada}",
        json={"admin_id": admin_id},
    )
    with as_user(ada):
        response = client.get(f"/api/users/{ada}/assignments")

    assert response.status_code == 200
    assert {a["itinerary_id"] for a in response.json()} == {itinerary_id}
