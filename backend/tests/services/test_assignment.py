"""Tests for the assignment service."""

from datetime import date

import pytest

from app.models.booking import Booking
from app.models.package import Package
from app.models.status import AssignmentStatus, BookingStatus, ItineraryStatus, ReviewStatus
from app.schemas.assignment import AssignmentCreate, AssignmentUpdate
from app.schemas.itinerary import ItineraryCreate
from app.schemas.user import AdminCreate, TouristCreate
from app.services import assignment as assignment_service
from app.services import itinerary as itinerary_service
from app.services import user as user_service


def _create_itinerary(db_session, owners):
    return itinerary_service.create_itinerary(
        db_session, ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=2, **owners)
    )


def _create_tourist(db_session, email="ada@example.com"):
    return user_service.create_user(
        db_session,
        TouristCreate(name="Ada", role="tourist", email=email, password="x", age=30),
    )


def _create_admin(db_session, email="ana@example.com"):
    return user_service.create_user(
        db_session, AdminCreate(name="Ana", role="admin", email=email, password="x")
    )


def _assign(db_session, itinerary, tourist, admin, assignment_date=None):
    return assignment_service.create_assignment(
        db_session,
        itinerary.id,
        tourist.id,
        AssignmentCreate(admin_id=admin.id, assignment_date=assignment_date or date.today()),
    )


def _approve(db_session, itinerary):
    """Approve the itinerary and its package, the only kind that can be assigned."""
    itinerary.status = ItineraryStatus.APPROVED
    db_session.get(Package, itinerary.package_id).status = ReviewStatus.APPROVED
    db_session.commit()


def _book(db_session, tourist, itinerary, status=BookingStatus.PENDING):
    """Enroll the tourist in the package of the itinerary."""
    reason = "No disponible" if status is BookingStatus.REJECTED else None
    db_session.add(
        Booking(
            tourist_id=tourist.id,
            package_id=itinerary.package_id,
            status=status,
            rejection_reason=reason,
        )
    )
    db_session.commit()


def _bulk(db_session, itinerary, tourists, admin, assignment_date=None):
    return assignment_service.create_assignments(
        db_session,
        itinerary,
        [t.id for t in tourists],
        admin.id,
        assignment_date or date.today(),
    )


def test_create_assignment_is_born_assigned_today(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)

    assignment = _assign(db_session, itinerary, tourist, admin)

    assert assignment.itinerary_id == itinerary.id
    assert assignment.tourist_id == tourist.id
    assert assignment.admin_id == admin.id
    assert assignment.status is AssignmentStatus.ASSIGNED
    assert assignment.assignment_date == date.today()


def test_create_assignment_keeps_the_given_date(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)

    assignment = _assign(db_session, itinerary, tourist, admin, assignment_date=date(2026, 5, 1))

    assert assignment.assignment_date == date(2026, 5, 1)


def test_list_assignments_only_returns_the_itinerary_ones(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    other = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session, "ada@example.com")
    bob = _create_tourist(db_session, "bob@example.com")
    admin = _create_admin(db_session)
    _assign(db_session, itinerary, ada, admin)
    _assign(db_session, itinerary, bob, admin)
    _assign(db_session, other, ada, admin)

    assignments = assignment_service.list_assignments(db_session, itinerary.id)

    assert {a.tourist_id for a in assignments} == {ada.id, bob.id}


def test_list_tourist_assignments_only_returns_the_tourist_ones(db_session, itinerary_owners):
    first = _create_itinerary(db_session, itinerary_owners)
    second = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session, "ada@example.com")
    bob = _create_tourist(db_session, "bob@example.com")
    admin = _create_admin(db_session)
    _assign(db_session, first, ada, admin)
    _assign(db_session, second, ada, admin)
    _assign(db_session, first, bob, admin)

    assignments = assignment_service.list_tourist_assignments(db_session, ada.id)

    assert {a.itinerary_id for a in assignments} == {first.id, second.id}


def test_update_assignment_advances_the_status(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)
    assignment = _assign(db_session, itinerary, tourist, admin)

    assignment_service.update_assignment(
        db_session, assignment, AssignmentUpdate(status=AssignmentStatus.IN_PROGRESS)
    )

    assignment = assignment_service.get_assignment(
        db_session, itinerary.id, tourist.id, date.today()
    )
    assert assignment.status is AssignmentStatus.IN_PROGRESS
    assert assignment.assignment_date == date.today()


def test_get_assignment_returns_none_when_missing(db_session):
    assert assignment_service.get_assignment(db_session, 999, 999, date.today()) is None


def test_delete_assignment_removes_it(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)
    assignment = _assign(db_session, itinerary, tourist, admin)

    assignment_service.delete_assignment(db_session, assignment)

    assert (
        assignment_service.get_assignment(db_session, itinerary.id, tourist.id, date.today())
        is None
    )


def test_deleting_the_itinerary_removes_its_assignments(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _assign(db_session, itinerary, tourist, admin)

    itinerary_service.delete_itinerary(db_session, itinerary)

    assert assignment_service.list_tourist_assignments(db_session, tourist.id) == []


def test_deleting_the_tourist_removes_its_assignments(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _assign(db_session, itinerary, tourist, admin)

    user_service.delete_user(db_session, tourist)

    assert assignment_service.list_assignments(db_session, itinerary.id) == []


def test_the_same_itinerary_can_be_assigned_to_a_tourist_on_two_dates(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    tourist = _create_tourist(db_session)
    admin = _create_admin(db_session)

    _assign(db_session, itinerary, tourist, admin, assignment_date=date(2026, 5, 1))
    _assign(db_session, itinerary, tourist, admin, assignment_date=date(2026, 6, 1))

    assignments = assignment_service.list_assignments(db_session, itinerary.id)
    assert {a.assignment_date for a in assignments} == {date(2026, 5, 1), date(2026, 6, 1)}
    assert (
        assignment_service.get_assignment(db_session, itinerary.id, tourist.id, date(2026, 6, 1))
        is not None
    )


def test_check_assignable_requires_an_approved_itinerary(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    db_session.get(Package, itinerary.package_id).status = ReviewStatus.APPROVED

    with pytest.raises(ValueError, match="approved itineraries"):
        assignment_service.check_itinerary_assignable(db_session, itinerary)


def test_check_assignable_requires_an_approved_package(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    itinerary.status = ItineraryStatus.APPROVED

    with pytest.raises(ValueError, match="approved packages"):
        assignment_service.check_itinerary_assignable(db_session, itinerary)


def test_check_assignable_accepts_an_approved_itinerary_of_an_approved_package(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    _approve(db_session, itinerary)

    assignment_service.check_itinerary_assignable(db_session, itinerary)


def test_create_assignments_assigns_the_booked_tourists_and_records_the_admin(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session, "ada@example.com")
    bob = _create_tourist(db_session, "bob@example.com")
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)
    _book(db_session, bob, itinerary, BookingStatus.ASSIGNED)

    assigned, rejected = _bulk(db_session, itinerary, [ada, bob], admin)

    assert {a.tourist_id for a in assigned} == {ada.id, bob.id}
    assert {a.admin_id for a in assigned} == {admin.id}
    assert rejected == []


def test_create_assignments_rejects_a_tourist_without_booking(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)

    assigned, rejected = _bulk(db_session, itinerary, [ada], admin)

    assert assigned == []
    assert [(r.tourist_id, r.reason) for r in rejected] == [(ada.id, "not_booked_in_package")]


@pytest.mark.parametrize("status", [BookingStatus.REJECTED, BookingStatus.CANCELLED])
def test_create_assignments_does_not_count_a_dead_booking(db_session, itinerary_owners, status):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary, status)

    assigned, rejected = _bulk(db_session, itinerary, [ada], admin)

    assert assigned == []
    assert rejected[0].reason == "not_booked_in_package"


def test_create_assignments_rejects_another_itinerary_of_the_package_on_the_same_date(
    db_session, itinerary_owners
):
    first = _create_itinerary(db_session, itinerary_owners)
    second = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, first)
    _bulk(db_session, first, [ada], admin, date(2026, 5, 1))

    assigned, rejected = _bulk(db_session, second, [ada], admin, date(2026, 5, 1))

    assert assigned == []
    assert rejected[0].reason == "already_assigned_in_package"


def test_create_assignments_allows_another_itinerary_of_the_package_on_another_date(
    db_session, itinerary_owners
):
    first = _create_itinerary(db_session, itinerary_owners)
    second = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, first)
    _bulk(db_session, first, [ada], admin, date(2026, 5, 1))

    assigned, rejected = _bulk(db_session, second, [ada], admin, date(2026, 9, 1))

    assert len(assigned) == 1
    assert rejected == []


def test_create_assignments_allows_the_same_itinerary_on_another_date(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)
    _bulk(db_session, itinerary, [ada], admin, date(2026, 5, 1))

    assigned, rejected = _bulk(db_session, itinerary, [ada], admin, date(2026, 6, 1))

    assert len(assigned) == 1
    assert rejected == []


def test_create_assignments_rejects_the_same_itinerary_on_the_same_date(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)
    _bulk(db_session, itinerary, [ada], admin, date(2026, 5, 1))

    assigned, rejected = _bulk(db_session, itinerary, [ada], admin, date(2026, 5, 1))

    assert assigned == []
    assert rejected[0].reason == "already_assigned_in_package"


def test_create_assignments_assigns_the_valid_ones_and_reports_the_rest(
    db_session, itinerary_owners
):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session, "ada@example.com")
    bob = _create_tourist(db_session, "bob@example.com")
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)

    assigned, rejected = _bulk(db_session, itinerary, [ada, bob], admin)

    assert [a.tourist_id for a in assigned] == [ada.id]
    assert [r.tourist_id for r in rejected] == [bob.id]


def test_create_assignments_ignores_repeated_tourists(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)

    assigned, rejected = _bulk(db_session, itinerary, [ada, ada], admin)

    assert len(assigned) == 1
    assert rejected == []


def test_create_assignments_raises_when_a_tourist_does_not_exist(db_session, itinerary_owners):
    itinerary = _create_itinerary(db_session, itinerary_owners)
    ada = _create_tourist(db_session)
    admin = _create_admin(db_session)
    _book(db_session, ada, itinerary)

    with pytest.raises(LookupError):
        assignment_service.create_assignments(
            db_session, itinerary, [ada.id, 999999], admin.id, date.today()
        )

    assert assignment_service.list_assignments(db_session, itinerary.id) == []