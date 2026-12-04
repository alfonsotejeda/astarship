"""Itinerary service."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.authorization import Authorization
from app.models.itinerary import Itinerary
from app.models.status import ItineraryStatus
from app.schemas.itinerary import ItineraryCreate, ItineraryUpdate


def list_itineraries(db: Session, status: ItineraryStatus | None = None) -> list[Itinerary]:
    """Return all itineraries, optionally only those with the given status."""
    statement = select(Itinerary)
    if status is not None:
        statement = statement.where(Itinerary.status == status)
    return list(db.scalars(statement))


def list_pending_for_guide(db: Session, guide_id: int) -> list[Itinerary]:
    """Return the submitted pending itineraries a guide can validate, oldest first.

    A draft that has not been sent to review (`submitted_date` is null) is not offered yet.
    """
    statement = (
        select(Itinerary)
        .join(Authorization, Authorization.package_id == Itinerary.package_id)
        .where(
            Authorization.guide_id == guide_id,
            Authorization.can_validate.is_(True),
            Itinerary.guide_id != guide_id,
            Itinerary.status == ItineraryStatus.PENDING,
            Itinerary.submitted_date.is_not(None),
        )
        .order_by(Itinerary.creation_date, Itinerary.id)
    )
    return list(db.scalars(statement))


def list_validated(db: Session) -> list[Itinerary]:
    """Return the validated itineraries waiting for a manager's decision, oldest first."""
    statement = (
        select(Itinerary)
        .where(Itinerary.status == ItineraryStatus.VALIDATED)
        .order_by(Itinerary.creation_date, Itinerary.id)
    )
    return list(db.scalars(statement))


def get_itinerary(db: Session, itinerary_id: int) -> Itinerary | None:
    """Return an itinerary by id, or None if it doesn't exist."""
    return db.get(Itinerary, itinerary_id)


def create_itinerary(db: Session, data: ItineraryCreate) -> Itinerary:
    """Create and persist a new itinerary."""
    itinerary = Itinerary(**data.model_dump())
    db.add(itinerary)
    db.commit()
    db.refresh(itinerary)
    return itinerary


def update_itinerary(db: Session, itinerary: Itinerary, data: ItineraryUpdate) -> Itinerary:
    """Apply partial updates to an existing itinerary."""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(itinerary, field, value)
    db.commit()
    db.refresh(itinerary)
    return itinerary


def submit_itinerary(db: Session, itinerary: Itinerary) -> Itinerary:
    """Mark a pending itinerary as sent for review (RF-19).

    The itinerary keeps its `pending` status until a guide with CanValidate validates it
    (#51, RF-21): `submitted_date` is the marker that distinguishes a submitted itinerary
    from a still private draft.
    """
    if itinerary.status is not ItineraryStatus.PENDING:
        raise ValueError("Only pending itineraries can be submitted")
    if itinerary.submitted_date is not None:
        raise ValueError("Itinerary already submitted")
    itinerary.submitted_date = date.today()
    db.commit()
    db.refresh(itinerary)
    return itinerary


def delete_itinerary(db: Session, itinerary: Itinerary) -> None:
    """Delete an itinerary."""
    db.delete(itinerary)
    db.commit()
