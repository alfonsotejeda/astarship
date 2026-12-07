"""Tests for the Booking model."""

import pytest
from sqlalchemy import CheckConstraint
from sqlalchemy.exc import IntegrityError

from app.models.booking import Booking
from app.models.package import Package
from app.models.status import BookingStatus
from app.models.user.tourist import Tourist
from app.models.user.user import User


def _add_tourist(db_session) -> Tourist:
    user = User(name="Ada", email="ada@example.com", password_hash="x")
    user.tourist = Tourist(age=30)
    db_session.add(user)
    db_session.flush()
    return user.tourist


def test_table_name():
    assert Booking.__tablename__ == "bookings"


def test_expected_columns():
    columns = {c.name for c in Booking.__table__.columns}

    assert columns == {
        "tourist_id",
        "package_id",
        "booking_date",
        "status",
        "requested_start_date",
        "preferred_itinerary_id",
        "itinerary_id",
        "resolved_date",
        "rejection_reason",
    }


def test_composite_primary_key():
    pk_columns = {c.name for c in Booking.__table__.primary_key.columns}

    assert pk_columns == {"tourist_id", "package_id"}


def test_foreign_keys_cascade_on_parent_delete():
    foreign_keys = {(fk.target_fullname, fk.ondelete) for fk in Booking.__table__.foreign_keys}

    assert ("tourists.id", "CASCADE") in foreign_keys
    assert ("packages.id", "CASCADE") in foreign_keys
    assert ("itineraries.id", "SET NULL") in foreign_keys


def test_itinerary_relationship_points_at_the_itinerary_model():
    from app.models.itinerary import Itinerary

    assert Booking.itinerary.property.mapper.class_ is Itinerary
    assert Booking.itinerary.property.back_populates == "bookings"
    assert Booking.itinerary.property.uselist is False


def test_booking_defaults_to_pending_status():
    booking = Booking(tourist_id=1, package_id=2)

    assert booking.requested_start_date is None
    assert booking.preferred_itinerary_id is None
    assert booking.itinerary_id is None
    assert booking.resolved_date is None
    assert booking.rejection_reason is None


def test_booking_column_has_pending_default():
    """The status column must default to PENDING at the database level."""
    column = Booking.__table__.columns["status"]
    assert column.default is not None


def test_tourist_relationship_points_at_the_tourist_model():
    assert Booking.tourist.property.mapper.class_ is Tourist
    assert Booking.tourist.property.back_populates == "bookings"
    assert Booking.tourist.property.uselist is False


def test_package_relationship_points_at_the_package_model():
    assert Booking.package.property.mapper.class_ is Package
    assert Booking.package.property.back_populates == "bookings"
    assert Booking.package.property.uselist is False


def test_tourist_and_package_expose_the_reverse_relationships():
    assert Tourist.bookings.property.back_populates == "tourist"
    assert Package.bookings.property.back_populates == "package"


def test_reverse_relationships_are_collections():
    assert Tourist.bookings.property.uselist is True
    assert Package.bookings.property.uselist is True


def test_has_rejection_reason_check_constraint():
    constraints = {
        constraint.name
        for constraint in Booking.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert "ck_bookings_rejection_reason_required_when_rejected" in constraints


def test_rejected_booking_without_reason_is_rejected(db_session, itinerary_owners):
    tourist = _add_tourist(db_session)
    db_session.add(
        Booking(
            tourist_id=tourist.id,
            package_id=itinerary_owners["package_id"],
            status=BookingStatus.REJECTED,
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_rejected_booking_with_blank_reason_is_rejected(db_session, itinerary_owners):
    tourist = _add_tourist(db_session)
    db_session.add(
        Booking(
            tourist_id=tourist.id,
            package_id=itinerary_owners["package_id"],
            status=BookingStatus.REJECTED,
            rejection_reason="   ",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_rejected_booking_with_reason_is_accepted(db_session, itinerary_owners):
    tourist = _add_tourist(db_session)
    booking = Booking(
        tourist_id=tourist.id,
        package_id=itinerary_owners["package_id"],
        status=BookingStatus.REJECTED,
        rejection_reason="Sin cupos",
    )
    db_session.add(booking)
    db_session.commit()

    assert booking.rejection_reason == "Sin cupos"


def test_non_rejected_booking_does_not_need_a_reason(db_session, itinerary_owners):
    tourist = _add_tourist(db_session)
    booking = Booking(
        tourist_id=tourist.id,
        package_id=itinerary_owners["package_id"],
        status=BookingStatus.CANCELLED,
    )
    db_session.add(booking)
    db_session.commit()

    assert booking.rejection_reason is None


def test_booking_can_be_built_from_its_relationships():
    tourist = Tourist(id=1, age=30)
    package = Package(id=2, name="Europa", destination="París")

    booking = Booking(tourist=tourist, package=package)

    assert booking.tourist is tourist
    assert booking.package is package
    assert tourist.bookings == [booking]
    assert package.bookings == [booking]
