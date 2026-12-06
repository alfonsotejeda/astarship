"""Itinerary service."""

from datetime import date
from itertools import groupby

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.authorization import Authorization
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.proportion_type import ProportionType
from app.models.status import ItineraryStatus
from app.models.user.user import User
from app.schemas.itinerary import (
    ItineraryCreate,
    ItineraryDay,
    ItineraryDetail,
    ItineraryRead,
    ItineraryStop,
    ItineraryUpdate,
)
from app.schemas.proportion_type import ProportionTypeParam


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


def get_detail(db: Session, itinerary: Itinerary, user_id: int) -> ItineraryDetail:
    """Return what the itinerary's detail screen shows, as seen by the given user.

    It takes four queries however many stops, categories or proportions there are.
    """
    package_name, guide_name, assigned = _header(db, itinerary.id)
    return ItineraryDetail(
        # The itinerary's own fields (id, status, dates...), copied as ItineraryRead returns them
        **ItineraryRead.model_validate(itinerary).model_dump(),
        package_name=package_name,
        package_categories=_package_categories(db, itinerary.package_id),
        guide_name=guide_name,
        is_mine=itinerary.guide_id == user_id,
        assigned=assigned,
        proportion_types=_proportion_types(db, itinerary.id),
        days=list_days(db, itinerary.id),
    )


def _header(db: Session, itinerary_id: int) -> tuple[str, str, bool]:
    """Return the package's name, the guide's name and whether the itinerary is assigned.

    Both joins are many-to-one, and the assignments only go into an EXISTS, so it is one row.
    """
    has_assignment = select(Assignment).where(Assignment.itinerary_id == Itinerary.id).exists()
    statement = (
        select(Package.name, User.name, has_assignment)
        .select_from(Itinerary)
        .join(Package, Package.id == Itinerary.package_id)
        # A guide is a user with the same id, and the name lives in users
        .join(User, User.id == Itinerary.guide_id)
        .where(Itinerary.id == itinerary_id)
    )
    return db.execute(statement).tuples().one()


def _package_categories(db: Session, package_id: int) -> list[str]:
    """Return the names of the categories the package covers, alphabetically."""
    statement = (
        select(Category.name)
        .join(Coverage, Coverage.category_id == Category.id)
        .where(Coverage.package_id == package_id)
        .order_by(Category.name)
    )
    return list(db.scalars(statement))


def _proportion_types(db: Session, itinerary_id: int) -> list[ProportionTypeParam]:
    """Return the activity type proportions the itinerary was generated with.

    Sorted by type, so the frontend always shows them in the same order.
    """
    statement = (
        select(ProportionType.activity_type_code, ProportionType.value)
        .where(ProportionType.itinerary_id == itinerary_id)
        .order_by(ProportionType.activity_type_code)
    )
    return [
        ProportionTypeParam(activity_type_code=code, value=value)
        for code, value in db.execute(statement)
    ]


def list_days(db: Session, itinerary_id: int) -> list[ItineraryDay]:
    """Return the stops of an itinerary grouped by day, each day in the order it is visited.

    One query joins each stop to its activity and the activity to its attraction. Both joins
    are many-to-one, so they add columns without repeating rows, and nothing is left to load
    stop by stop afterwards (N+1).
    """
    statement = (
        select(ItineraryComposition, Activity, Attraction.name)
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .join(Attraction, Attraction.id == Activity.attraction_id)
        .where(ItineraryComposition.itinerary_id == itinerary_id)
        .order_by(ItineraryComposition.day, ItineraryComposition.order)
    )
    rows = db.execute(statement).all()
    # The rows come sorted by day, so each day is one run of consecutive rows
    return [
        ItineraryDay(day=day, stops=[_stop(*row) for row in group])
        for day, group in groupby(rows, key=lambda row: row[0].day)
    ]


def _stop(
    composition: ItineraryComposition, activity: Activity, attraction_name: str
) -> ItineraryStop:
    """Build a stop from one row of the join."""
    return ItineraryStop(
        activity_id=activity.id,
        order=composition.order,
        start_time=composition.start_time,
        activity_name=activity.name,
        attraction_id=activity.attraction_id,
        attraction_name=attraction_name,
        activity_type_code=activity.activity_type_code,
        effort_level=activity.effort_level,
        duration_minutes=activity.duration,
    )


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
