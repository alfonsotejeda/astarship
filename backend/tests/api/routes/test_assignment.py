"""Tests for the assignment routes."""

from datetime import date

import pytest

from app.models.booking import Booking
from app.models.package import Package
from app.models.status import BookingStatus, ItineraryStatus, ReviewStatus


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


def test_list_tourist_assignments_returns_its_itineraries(client, create_itinerary):
    first = create_itinerary()
    second = create_itinerary()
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


def test_bulk_assign_a_list_of_tourists_returns_201(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    bob = _create_tourist(client, "bob@example.com")
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)
    _book(db_session, itinerary_owners, bob)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[ada, bob])

    assert response.status_code == 201
    body = response.json()
    assert {a["tourist_id"] for a in body["assigned"]} == {ada, bob}
    assert {a["admin_id"] for a in body["assigned"]} == {admin_id}
    assert body["rejected"] == []


def test_bulk_assign_a_whole_travel_group(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    bob = _create_tourist(client, "bob@example.com")
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)
    _book(db_session, itinerary_owners, bob)
    group_id = _create_group(client, itinerary_owners, [ada, bob])

    response = _bulk(client, as_user, itinerary_id, admin_id, travel_group_id=group_id)

    assert response.status_code == 201
    assert {a["tourist_id"] for a in response.json()["assigned"]} == {ada, bob}


def test_bulk_assign_uses_the_given_date(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client)
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)

    response = _bulk(
        client, as_user, itinerary_id, admin_id, tourist_ids=[ada], assignment_date="2026-05-01"
    )

    assert response.json()["assigned"][0]["assignment_date"] == "2026-05-01"


def test_bulk_assign_reports_the_rejected_tourists_and_assigns_the_rest(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client, "ada@example.com")
    bob = _create_tourist(client, "bob@example.com")
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[ada, bob])

    assert response.status_code == 201
    body = response.json()
    assert [a["tourist_id"] for a in body["assigned"]] == [ada]
    assert body["rejected"] == [{"tourist_id": bob, "reason": "not_booked_in_package"}]


def test_bulk_assign_returns_409_when_nobody_can_be_assigned(
    client, as_user, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client)
    admin_id = _create_admin(client)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[ada])

    assert response.status_code == 409
    assert response.json()["assigned"] == []
    assert response.json()["rejected"][0]["reason"] == "not_booked_in_package"


def test_bulk_assign_rejects_a_second_itinerary_of_the_package_on_the_same_date(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    first = create_itinerary()
    second = create_itinerary()
    ada = _create_tourist(client)
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)
    _bulk(client, as_user, first, admin_id, tourist_ids=[ada], assignment_date="2026-05-01")

    response = _bulk(
        client, as_user, second, admin_id, tourist_ids=[ada], assignment_date="2026-05-01"
    )

    assert response.status_code == 409
    assert response.json()["rejected"] == [
        {"tourist_id": ada, "reason": "already_assigned_in_package"}
    ]


def test_bulk_assign_allows_a_second_itinerary_of_the_package_on_another_date(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package
):
    first = create_itinerary()
    second = create_itinerary()
    ada = _create_tourist(client)
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)
    _bulk(client, as_user, first, admin_id, tourist_ids=[ada], assignment_date="2026-05-01")

    response = _bulk(
        client, as_user, second, admin_id, tourist_ids=[ada], assignment_date="2026-09-01"
    )

    assert response.status_code == 201
    assert response.json()["rejected"] == []


def test_bulk_assign_returns_409_when_the_package_is_not_approved(
    client, as_user, db_session, itinerary_owners, create_itinerary
):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client)
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[ada])

    assert response.status_code == 409
    assert response.json()["detail"] == "Only itineraries of approved packages can be assigned"


@pytest.mark.parametrize(
    "status",
    [ItineraryStatus.PENDING, ItineraryStatus.VALIDATED, ItineraryStatus.REJECTED],
)
def test_bulk_assign_returns_409_when_the_itinerary_is_not_approved(
    client, as_user, db_session, itinerary_owners, create_itinerary, approve_package, status
):
    itinerary_id = create_itinerary(status)
    ada = _create_tourist(client)
    admin_id = _create_admin(client)
    _book(db_session, itinerary_owners, ada)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[ada])

    assert response.status_code == 409
    assert response.json()["detail"] == "Only approved itineraries can be assigned"


def test_bulk_assign_returns_404_when_the_itinerary_is_missing(client, as_user):
    ada = _create_tourist(client)
    admin_id = _create_admin(client)

    response = _bulk(client, as_user, 999999, admin_id, tourist_ids=[ada])

    assert response.status_code == 404


def test_bulk_assign_returns_404_when_a_tourist_does_not_exist(
    client, as_user, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[999999])

    assert response.status_code == 404


def test_bulk_assign_returns_404_when_the_travel_group_does_not_exist(
    client, as_user, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)

    response = _bulk(client, as_user, itinerary_id, admin_id, travel_group_id=999999)

    assert response.status_code == 404


def test_bulk_assign_a_travel_group_without_tourists_returns_409(
    client, as_user, itinerary_owners, create_itinerary, approve_package
):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)
    group_id = _create_group(client, itinerary_owners, [])

    response = _bulk(client, as_user, itinerary_id, admin_id, travel_group_id=group_id)

    assert response.status_code == 409
    assert response.json() == {"assigned": [], "rejected": []}


def test_bulk_assign_needs_tourists_or_a_group(client, as_user, create_itinerary):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)

    assert _bulk(client, as_user, itinerary_id, admin_id).status_code == 422
    assert _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[]).status_code == 422


def test_bulk_assign_rejects_tourists_and_group_together(client, as_user, create_itinerary):
    itinerary_id = create_itinerary()
    admin_id = _create_admin(client)

    response = _bulk(client, as_user, itinerary_id, admin_id, tourist_ids=[1], travel_group_id=1)

    assert response.status_code == 422


def test_bulk_assign_is_forbidden_for_a_tourist(client, as_user, create_itinerary):
    itinerary_id = create_itinerary()
    ada = _create_tourist(client)

    response = _bulk(client, as_user, itinerary_id, ada, tourist_ids=[ada])

    assert response.status_code == 403