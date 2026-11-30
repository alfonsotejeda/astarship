"""Assignment service."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assignment import Assignment
from app.models.booking import Booking
from app.models.itinerary import Itinerary
from app.models.status import BookingStatus
from app.schemas.assignment import AssignmentCreate, AssignmentUpdate


def list_assignments(db: Session, itinerary_id: int) -> list[Assignment]:
    """Return the assignments of an itinerary."""
    statement = select(Assignment).where(Assignment.itinerary_id == itinerary_id)
    return list(db.scalars(statement))


def list_tourist_assignments(db: Session, tourist_id: int) -> list[Assignment]:
    """Return the assignments of a tourist."""
    statement = select(Assignment).where(Assignment.tourist_id == tourist_id)
    return list(db.scalars(statement))


def get_assignment(db: Session, itinerary_id: int, tourist_id: int) -> Assignment | None:
    """Return the assignment of an itinerary to a tourist, or None if it doesn't exist."""
    return db.get(Assignment, (itinerary_id, tourist_id))


def _new_assignment(itinerary_id: int, tourist_id: int, data: AssignmentCreate) -> Assignment:
    """Build an assignment row, leaving out the fields the caller did not send."""
    return Assignment(
        itinerary_id=itinerary_id,
        tourist_id=tourist_id,
        **data.model_dump(exclude_none=True),
    )


def create_assignment(
    db: Session, itinerary_id: int, tourist_id: int, data: AssignmentCreate
) -> Assignment:
    """Assign an itinerary to a tourist."""
    assignment = _new_assignment(itinerary_id, tourist_id, data)
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


def assign_itinerary(
    db: Session, itinerary: Itinerary, tourist_id: int, admin_id: int
) -> Assignment:
    """Assign an itinerary to a tourist and resolve their booking of the package.

    The booking is what the frontend lists, so assigning an itinerary must leave
    it in ``assigned`` with the itinerary stamped and resolved today. A tourist
    without a booking is enrolled on the spot, since the admin may assign
    straight from the pending queue.

    Raises:
        ValueError: if the tourist already has an itinerary of the same package (RN-04).
    """
    booking = (
        db.execute(
            select(Booking).where(
                Booking.tourist_id == tourist_id,
                Booking.package_id == itinerary.package_id,
            )
        )
        .scalars()
        .first()
    )
    if booking is not None and booking.status is BookingStatus.ASSIGNED:
        raise ValueError("El turista ya tiene un itinerario de este paquete.")

    assignment = _new_assignment(itinerary.id, tourist_id, AssignmentCreate(admin_id=admin_id))
    if booking is None:
        db.add(
            Booking(
                tourist_id=tourist_id,
                package_id=itinerary.package_id,
                booking_date=date.today(),
                itinerary_id=itinerary.id,
                status=BookingStatus.ASSIGNED,
                resolved_date=date.today(),
            )
        )
    else:
        booking.itinerary_id = itinerary.id
        booking.status = BookingStatus.ASSIGNED
        booking.resolved_date = date.today()
        db.add(booking)
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


def update_assignment(db: Session, assignment: Assignment, data: AssignmentUpdate) -> Assignment:
    """Apply partial updates to an existing assignment."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(assignment, field, value)
    db.commit()
    db.refresh(assignment)
    return assignment


def delete_assignment(db: Session, assignment: Assignment) -> None:
    """Remove an itinerary from a tourist."""
    db.delete(assignment)
    db.commit()
