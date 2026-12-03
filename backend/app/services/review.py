"""Review history service."""

from datetime import UTC, datetime, timedelta
from typing import TypeAlias

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_validation import ItineraryValidation
from app.models.package import Package
from app.models.status import ApprovalResult, ItineraryStatus
from app.models.user.user import User
from app.schemas.review import ItineraryReview

_ReviewRow: TypeAlias = tuple[int, str, str, datetime, ItineraryStatus, str | None]

_VALIDATION_RESULTS = {
    True: ItineraryStatus.VALIDATED,
    False: ItineraryStatus.REJECTED,
}
_APPROVAL_RESULTS = {
    ApprovalResult.APPROVED: ItineraryStatus.APPROVED,
    ApprovalResult.REJECTED: ItineraryStatus.REJECTED,
}


def list_reviews_by_reviewer(db: Session, reviewer_id: int, days: int) -> list[ItineraryReview]:
    """Return the reviewer's validations and approvals within the last `days` days.

    This is the history consumed by `GET /reviews`; pending work is exposed separately by
    `GET /itineraries/review-queue` (#51).
    """
    since = datetime.now(UTC) - timedelta(days=days)
    rows = _validation_rows(db, reviewer_id) + _approval_rows(db, reviewer_id)
    reviews = [
        _to_review(*row)
        for row in rows
        if _as_utc(row[3]) >= since
    ]
    return sorted(
        reviews, key=lambda review: (review.review_date, review.itinerary_id), reverse=True
    )


def _validation_rows(db: Session, reviewer_id: int) -> list[_ReviewRow]:
    """Return the guide's validations as API rows."""
    statement = (
        select(
            Itinerary.id,
            Package.name,
            User.name,
            ItineraryValidation.validation_date,
            ItineraryValidation.result,
            ItineraryValidation.observations,
        )
        .join(Itinerary, Itinerary.id == ItineraryValidation.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(User, User.id == Itinerary.guide_id)
        .where(ItineraryValidation.guide_id == reviewer_id)
    )
    return [
        (
            itinerary_id,
            package_name,
            guide_name,
            reviewed_at,
            _VALIDATION_RESULTS[result],
            observations,
        )
        for itinerary_id, package_name, guide_name, reviewed_at, result, observations in db.execute(
            statement
        )
    ]


def _approval_rows(db: Session, reviewer_id: int) -> list[_ReviewRow]:
    """Return the manager's approvals as API rows."""
    statement = (
        select(
            Itinerary.id,
            Package.name,
            User.name,
            ItineraryApproval.approval_date,
            ItineraryApproval.result,
            ItineraryApproval.observations,
        )
        .join(Itinerary, Itinerary.id == ItineraryApproval.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(User, User.id == Itinerary.guide_id)
        .where(ItineraryApproval.manager_id == reviewer_id)
    )
    return [
        (
            itinerary_id,
            package_name,
            guide_name,
            reviewed_at,
            _APPROVAL_RESULTS[result],
            observations,
        )
        for itinerary_id, package_name, guide_name, reviewed_at, result, observations in db.execute(
            statement
        )
    ]


def _to_review(
    itinerary_id: int,
    package_name: str,
    guide_name: str,
    reviewed_at: datetime,
    result: ItineraryStatus,
    observations: str | None,
) -> ItineraryReview:
    """Build the API row of one decision."""
    return ItineraryReview(
        itinerary_id=itinerary_id,
        package_name=package_name,
        guide_name=guide_name,
        review_date=_as_utc(reviewed_at).date(),
        result=result,
        observations=observations,
    )


def _as_utc(value: datetime) -> datetime:
    """Treat naive datetimes stored by SQLite as UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
