"""Assignment service."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assignment import Assignment
from app.models.booking import Booking
from app.models.itinerary import Itinerary
from app.models.package import Package
from app.models.status import BookingStatus, ItineraryStatus, ReviewStatus
from app.schemas.assignment import AssignmentCreate, AssignmentRejection, AssignmentUpdate
from app.services import user as user_service

_INACTIVE_BOOKINGS = (BookingStatus.REJECTED, BookingStatus.CANCELLED)


def list_assignments(db: Session, itinerary_id: int) -> list[Assignment]:
    """Return the assignments of an itinerary."""
    statement = select(Assignment).where(Assignment.itinerary_id == itinerary_id)
    return list(db.scalars(statement))


def list_tourist_assignments(db: Session, tourist_id: int) -> list[Assignment]:
    """Return the assignments of a tourist."""
    statement = select(Assignment).where(Assignment.tourist_id == tourist_id)
    return list(db.scalars(statement))


def get_assignment( db: Session, itinerary_id: int,
                    tourist_id: int, assignment_date: date) -> Assignment | None:
    """Return the assignment of an itinerary to a tourist, or None if it doesn't exist."""
    return db.get(Assignment, (itinerary_id, tourist_id, assignment_date))


def create_assignment(
    db: Session, itinerary_id: int, tourist_id: int, data: AssignmentCreate
) -> Assignment:
    """Assign an itinerary to a tourist."""
    assignment = Assignment(
        itinerary_id=itinerary_id,
        tourist_id=tourist_id,
        **data.model_dump(exclude_none=True),
    )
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


def check_itinerary_assignable(db: Session, itinerary: Itinerary) -> None:
    """Raise a ValueError unless the itinerary and its package are both approved (RN-09)."""
    if itinerary.status is not ItineraryStatus.APPROVED:
        raise ValueError("Only approved itineraries can be assigned")
    package = db.get(Package, itinerary.package_id)
    if package is None or package.status is not ReviewStatus.APPROVED:
        raise ValueError("Only itineraries of approved packages can be assigned")


def has_assignment_in_package_on_date(
        db: Session, 
        tourist_id: int,
        package_id: int,
        assignment_date: date
                ) -> bool:
    """Return True if the tourist already has an itinerary of the package on that date (RN-04)."""
    stmt = (
        select(Assignment.itinerary_id)
        .join(Itinerary, Itinerary.id == Assignment.itinerary_id)
        .where(
            Assignment.tourist_id == tourist_id,
            Assignment.assignment_date == assignment_date,
            Itinerary.package_id == package_id,
        ).limit(1)
    )
    return db.scalars(stmt).first() is not None


def is_booked_in_package(db: Session, tourist_id: int, package_id: int) -> bool:
    """Return True if the tourist has an active booking in the package."""
    stmt = (
        select(Booking)
        .where(
            Booking.tourist_id == tourist_id,
            Booking.package_id == package_id,
            Booking.status.not_in(_INACTIVE_BOOKINGS)
            ).limit(1)
    )
    return db.scalars(stmt).first() is not None


def rejection_reason(
        db: Session,
        itinerary: Itinerary,
        tourist_id: int,
        assignment_date: date
) -> str | None:
    """Return why the tourist can't be assigned the itinerary, or None if they can."""
    if has_assignment_in_package_on_date(db, tourist_id, itinerary.package_id, assignment_date):
        return "already_assigned_in_package"
    if not is_booked_in_package(db, tourist_id, itinerary.package_id):
        return "not_booked_in_package"
    return None


def create_assignments(
    db: Session,
    itinerary: Itinerary,
    tourist_ids: list[int],
    admin_id: int,
    assignment_date: date
) -> tuple[list[Assignment], list[AssignmentRejection]]:
    """Assign the itinerary to every tourist that meets the rules and report the others.

    Raises:
        LookupError: If any tourist doesn't exist; in that case nobody is assigned.
    """
    unique_ids = list(dict.fromkeys(tourist_ids))
    for tourist_id in unique_ids:
        if user_service.get_tourist(db, tourist_id) is None:
            raise LookupError(f"Tourist {tourist_id} not found")
    assignments: list[Assignment] = []
    rejections: list[AssignmentRejection] = []
    for tourist_id in unique_ids:
        reason = rejection_reason(db, itinerary, tourist_id, assignment_date)
        if reason is not None:
            rejections.append(AssignmentRejection(tourist_id=tourist_id, reason=reason))
            continue
        assignments.append(
            Assignment(
                itinerary_id=itinerary.id,
                tourist_id=tourist_id,
                assignment_date=assignment_date,
                admin_id=admin_id,
                        )
                    )
    if assignments:
        db.add_all(assignments)
        db.commit()
        for assignment in assignments:
            db.refresh(assignment)
    return assignments, rejections
