"""ModificationRequest service."""

from datetime import date, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.authorization import Authorization
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.status import ItineraryStatus, ModificationRequestStatus
from app.models.travel_group import TravelGroup
from app.models.user.guide import Guide
from app.models.user.user import User, UserRole
from app.schemas.modification_request import (
    ModificationRequestAsk,
    ModificationRequestCreate,
    ModificationRequestDetail,
    ModificationRequestUpdate,
    SupportGuideRead,
)

CLOSED_STATUSES = {
    ModificationRequestStatus.RESOLVED,
    ModificationRequestStatus.DENIED,
}


class ModificationRequestConflict(Exception):
    """The request cannot change because it is already closed."""


def list_modification_requests(
    db: Session, itinerary_id: int, tourist_id: int, assignment_date: date
) -> list[ModificationRequest]:
    """Return the modification requests of an assignment."""
    statement = (
        select(ModificationRequest)
        .where(
            ModificationRequest.itinerary_id == itinerary_id,
            ModificationRequest.tourist_id == tourist_id,
            ModificationRequest.assignment_date == assignment_date,
        )
        .order_by(ModificationRequest.request_date)
    )
    return list(db.scalars(statement))


def list_guide_modification_requests(db: Session, guide_id: int) -> list[ModificationRequest]:
    """Return the modification requests handled by a guide."""
    statement = select(ModificationRequest).where(ModificationRequest.guide_id == guide_id)
    return list(db.scalars(statement))


def get_modification_request(
    db: Session,
    itinerary_id: int,
    tourist_id: int,
    assignment_date: date,
    guide_id: int,
    request_date: datetime,
) -> ModificationRequest | None:
    """Return a modification request by its natural key, or None if it doesn't exist."""
    statement = select(ModificationRequest).where(
        ModificationRequest.itinerary_id == itinerary_id,
        ModificationRequest.tourist_id == tourist_id,
        ModificationRequest.assignment_date == assignment_date,
        ModificationRequest.guide_id == guide_id,
        ModificationRequest.request_date == request_date,
    )
    return db.scalar(statement)


def get_modification_request_by_id(
    db: Session, modification_request_id: int
) -> ModificationRequest | None:
    """Return a modification request by its surrogate id, or None if it doesn't exist."""
    return db.get(ModificationRequest, modification_request_id)


def default_guide_id(db: Session, tourist_id: int) -> int | None:
    """Return the guide attending the tourist's travel groups, or None if not exactly one."""
    statement = (
        select(TravelGroup.guide_id)
        .join(Membership, Membership.travel_group_id == TravelGroup.id)
        .where(Membership.tourist_id == tourist_id)
        .distinct()
    )
    guide_ids = list(db.scalars(statement))
    return guide_ids[0] if len(guide_ids) == 1 else None


def create_modification_request(
    db: Session,
    itinerary_id: int,
    tourist_id: int,
    guide_id: int,
    data: ModificationRequestCreate,
) -> ModificationRequest:
    """Record a modification request of an assignment, handled by the given guide."""
    modification_request = ModificationRequest(
        itinerary_id=itinerary_id,
        tourist_id=tourist_id,
        guide_id=guide_id,
        **data.model_dump(exclude={"guide_id"}, exclude_none=True),
    )
    db.add(modification_request)
    db.commit()
    db.refresh(modification_request)
    return modification_request


def update_modification_request(
    db: Session, modification_request: ModificationRequest, data: ModificationRequestUpdate
) -> ModificationRequest:
    """Apply partial updates to an existing modification request."""
    for field, value in data.model_dump(exclude_unset=True, exclude={"notify_tourist"}).items():
        setattr(modification_request, field, value)
    db.commit()
    db.refresh(modification_request)
    return modification_request


def delete_modification_request(db: Session, modification_request: ModificationRequest) -> None:
    """Delete a modification request."""
    db.delete(modification_request)
    db.commit()


def list_requests_for_user(db: Session, user: User) -> list[ModificationRequest]:
    """Return the requests the user may see, scoped by role (RNF-10)."""
    if user.role is UserRole.TOURIST:
        statement = (
            select(ModificationRequest)
            .where(ModificationRequest.tourist_id == user.id)
            .order_by(
                ModificationRequest.request_date.desc(),
                ModificationRequest.id.desc(),
            )
        )
        return list(db.scalars(statement))

    if user.role is UserRole.GUIDE:
        statement = (
            select(ModificationRequest)
            .join(Itinerary, Itinerary.id == ModificationRequest.itinerary_id)
            .where(
                or_(
                    ModificationRequest.guide_id == user.id,
                    ModificationRequest.support_guide_id == user.id,
                    Itinerary.guide_id == user.id,
                )
            )
            .order_by(
                ModificationRequest.request_date.desc(),
                ModificationRequest.id.desc(),
            )
        )
        return list(db.scalars(statement))

    raise PermissionError("Only guides and tourists have modification requests")


def _latest_assignment(
    db: Session, tourist_id: int, itinerary_id: int
) -> Assignment | None:
    """Return the most recent assignment of an itinerary to a tourist."""
    statement = (
        select(Assignment)
        .where(
            Assignment.tourist_id == tourist_id,
            Assignment.itinerary_id == itinerary_id,
        )
        .order_by(Assignment.assignment_date.desc())
    )
    return db.scalar(statement)


def _requested_activities(
    db: Session, itinerary_id: int, activity_ids: list[int]
) -> list[Activity]:
    """Return the activities, rejecting those that are not part of the itinerary."""
    activities: list[Activity] = []
    for activity_id in dict.fromkeys(activity_ids):
        activity = db.get(Activity, activity_id)
        if activity is None:
            raise LookupError("Activity not found")
        if db.get(ItineraryComposition, (itinerary_id, activity_id)) is None:
            raise ValueError("Activity does not belong to the itinerary")
        activities.append(activity)
    return activities


def create_for_tourist(
    db: Session, tourist_id: int, data: ModificationRequestAsk
) -> ModificationRequest:
    """Create the request sent from the tourist screen and return it."""
    itinerary = db.get(Itinerary, data.itinerary_id)
    if itinerary is None:
        raise LookupError("Itinerary not found")

    assignment = _latest_assignment(db, tourist_id, itinerary.id)
    if assignment is None:
        raise LookupError("Assignment not found")

    if data.support_guide_id is not None:
        if db.get(Guide, data.support_guide_id) is None:
            raise LookupError("Support guide not found")
        if data.support_guide_id == itinerary.guide_id:
            raise ValueError("The support guide must be different from the assigned guide")

    guide_id = data.support_guide_id or itinerary.guide_id
    modification_request = ModificationRequest(
        itinerary_id=itinerary.id,
        tourist_id=tourist_id,
        assignment_date=assignment.assignment_date,
        guide_id=guide_id,
        request_date=datetime.now(),
        description=data.description,
        support_guide_id=data.support_guide_id,
        activities=_requested_activities(db, itinerary.id, data.activity_ids),
    )
    db.add(modification_request)
    db.commit()
    db.refresh(modification_request)
    return modification_request


def handles_request(db: Session, modification_request: ModificationRequest, guide_id: int) -> bool:
    """Return whether the guide is the assigned one or was asked as support (RN-08)."""
    itinerary = db.get(Itinerary, modification_request.itinerary_id)
    return (
        modification_request.guide_id == guide_id
        or modification_request.support_guide_id == guide_id
        or (itinerary is not None and itinerary.guide_id == guide_id)
    )


def _check_replacement(
    db: Session, modification_request: ModificationRequest, new_itinerary_id: int
) -> None:
    """Ensure the replacing itinerary is approved and belongs to the same package (RF-31)."""
    replacement = db.get(Itinerary, new_itinerary_id)
    if replacement is None:
        raise LookupError("Itinerary not found")
    current = db.get(Itinerary, modification_request.itinerary_id)
    if (
        current is not None
        and (
            replacement.id == current.id
            or replacement.package_id != current.package_id
            or replacement.status is not ItineraryStatus.APPROVED
        )
    ):
        raise ValueError(
            "The replacing itinerary must be approved and belong to the same package"
        )


def update_for_guide(
    db: Session,
    modification_request: ModificationRequest,
    guide_id: int,
    data: ModificationRequestUpdate,
) -> ModificationRequest:
    """Update a request the guide handles, recording its result and replacement."""
    if not handles_request(db, modification_request, guide_id):
        raise PermissionError("This modification request is not yours to handle")
    if modification_request.status in CLOSED_STATUSES:
        raise ModificationRequestConflict("The modification request is already closed")

    closing = data.status in CLOSED_STATUSES
    if closing and not (data.result or modification_request.result):
        raise ValueError("Record the result before closing the request")
    if data.new_itinerary_id is not None:
        _check_replacement(db, modification_request, data.new_itinerary_id)

    return update_modification_request(db, modification_request, data)


def _group_name(db: Session, tourist_id: int) -> str | None:
    """Return the tourist's travel group name, if it belongs to one."""
    statement = (
        select(TravelGroup.name)
        .join(Membership, Membership.travel_group_id == TravelGroup.id)
        .where(Membership.tourist_id == tourist_id)
        .order_by(TravelGroup.id)
        .limit(1)
    )
    return db.scalar(statement)


def to_detail(
    db: Session, modification_request: ModificationRequest, viewer_id: int
) -> ModificationRequestDetail:
    """Build the shape the Requests screen consumes, with the names it shows."""
    itinerary = db.get(Itinerary, modification_request.itinerary_id)
    package = db.get(Package, itinerary.package_id) if itinerary is not None else None
    tourist = db.get(User, modification_request.tourist_id)
    guide = db.get(User, itinerary.guide_id) if itinerary is not None else None
    support_guide = (
        db.get(User, modification_request.support_guide_id)
        if modification_request.support_guide_id is not None
        else None
    )
    is_support = (
        modification_request.support_guide_id == viewer_id
        and itinerary is not None
        and itinerary.guide_id != viewer_id
    )
    return ModificationRequestDetail(
        id=modification_request.id,
        itinerary_id=modification_request.itinerary_id,
        package_id=package.id if package is not None else 0,
        package_name=package.name if package is not None else "",
        tourist_id=modification_request.tourist_id,
        tourist_name=tourist.name if tourist is not None else "",
        group_name=_group_name(db, modification_request.tourist_id),
        guide_name=guide.name if guide is not None else "",
        support_guide_name=support_guide.name if support_guide is not None else None,
        is_support=is_support,
        request_date=modification_request.request_date,
        description=modification_request.description,
        activity_names=[activity.name for activity in modification_request.activities],
        status=modification_request.status,
        result=modification_request.result,
        new_itinerary_id=modification_request.new_itinerary_id,
    )


def list_support_guides(
    db: Session, tourist_id: int, itinerary_id: int
) -> list[SupportGuideRead]:
    """Return the other guides authorized on the package of the tourist's trip (RF-30)."""
    if _latest_assignment(db, tourist_id, itinerary_id) is None:
        raise LookupError("Assignment not found")
    itinerary = db.get(Itinerary, itinerary_id)
    if itinerary is None:
        raise LookupError("Itinerary not found")

    rows = db.execute(
        select(User.id, User.name, Guide.specialty)
        .join(Guide, Guide.id == User.id)
        .join(Authorization, Authorization.guide_id == Guide.id)
        .where(
            Authorization.package_id == itinerary.package_id,
            Guide.id != itinerary.guide_id,
        )
        .order_by(User.name, User.id)
    ).all()
    return [
        SupportGuideRead(id=guide_id, name=name, specialty=specialty)
        for guide_id, name, specialty in rows
    ]
