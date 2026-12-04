"""Service for the ratings consulted by guides and tourists (RF-27/RF-28)."""

from datetime import date, timedelta

from sqlalchemy import func, select, union
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.authorization import Authorization
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.status import AssignmentStatus, VisitStatus
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.rating import ActivityRating, MyActivityRating, TripRatings


def _rated_visits():
    """Select the visits the tourist finished and rated."""
    return select(Visit).where(Visit.status == VisitStatus.DONE, Visit.rating.is_not(None))


def _guide_packages(guide_id: int):
    """Select the packages a guide is authorized on or guides an itinerary of (RNF-10)."""
    return union(
        select(Authorization.package_id).where(Authorization.guide_id == guide_id),
        select(Itinerary.package_id).where(Itinerary.guide_id == guide_id),
    )


def list_guide_ratings(db: Session, guide_id: int) -> list[ActivityRating]:
    """Return the ratings of the activities in the guide's packages, newest first."""
    rows = db.execute(
        _rated_visits()
        .add_columns(Activity, Itinerary, Package, User.name, ItineraryComposition.day)
        .join(Itinerary, Itinerary.id == Visit.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(Activity, Activity.id == Visit.activity_id)
        .join(
            ItineraryComposition,
            (ItineraryComposition.itinerary_id == Visit.itinerary_id)
            & (ItineraryComposition.activity_id == Visit.activity_id),
        )
        .join(User, User.id == Visit.tourist_id)
        .where(Itinerary.package_id.in_(_guide_packages(guide_id)))
    ).all()

    ratings = [
        ActivityRating(
            id=(
                f"{visit.itinerary_id}-{visit.tourist_id}-"
                f"{visit.assignment_date.isoformat()}-{visit.activity_id}"
            ),
            visit_date=visit.assignment_date + timedelta(days=day - 1),
            tourist_name=tourist_name,
            package_id=package.id,
            package_name=package.name,
            itinerary_id=itinerary.id,
            activity_id=activity.id,
            activity_name=activity.name,
            effort_level=activity.effort_level,
            rating=visit.rating,
            comment=visit.comment,
            is_mine=activity.guide_id == guide_id,
        )
        for visit, activity, itinerary, package, tourist_name, day in rows
    ]
    return sorted(ratings, key=lambda rating: (rating.visit_date, rating.id), reverse=True)


def _trip_status(start: date, end: date, today: date) -> AssignmentStatus:
    """Derive the progress of a trip from its dates."""
    if today < start:
        return AssignmentStatus.ASSIGNED
    if today > end:
        return AssignmentStatus.FINISHED
    return AssignmentStatus.IN_PROGRESS


def list_tourist_ratings(
    db: Session, tourist_id: int, today: date | None = None
) -> list[TripRatings]:
    """Return the tourist's ratings grouped by each trip already started, newest first."""
    current_date = today or date.today()
    trips = db.execute(
        select(Assignment, Package.name)
        .join(Itinerary, Itinerary.id == Assignment.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .where(Assignment.tourist_id == tourist_id, Assignment.assignment_date <= current_date)
        .order_by(Assignment.assignment_date.desc(), Assignment.itinerary_id.desc())
    ).all()
    if not trips:
        return []

    itinerary_ids = {assignment.itinerary_id for assignment, _ in trips}
    durations = dict(
        db.execute(
            select(ItineraryComposition.itinerary_id, func.max(ItineraryComposition.day))
            .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
            .group_by(ItineraryComposition.itinerary_id)
        ).all()
    )

    visits = db.execute(
        _rated_visits()
        .add_columns(Activity)
        .join(Activity, Activity.id == Visit.activity_id)
        .where(Visit.tourist_id == tourist_id, Visit.itinerary_id.in_(itinerary_ids))
        .order_by(Activity.name, Activity.id)
    ).all()
    by_trip: dict[tuple[int, date], list[MyActivityRating]] = {}
    for visit, activity in visits:
        by_trip.setdefault((visit.itinerary_id, visit.assignment_date), []).append(
            MyActivityRating(
                activity_id=activity.id,
                activity_name=activity.name,
                effort_level=activity.effort_level,
                rating=visit.rating,
                comment=visit.comment,
            )
        )

    result = []
    for assignment, package_name in trips:
        start = assignment.assignment_date
        end = start + timedelta(days=max(durations.get(assignment.itinerary_id, 1), 1) - 1)
        status = _trip_status(start, end, current_date)
        activities = by_trip.get((assignment.itinerary_id, start), [])
        overall = (
            sum(item.rating for item in activities) / len(activities)
            if status == AssignmentStatus.FINISHED and activities
            else None
        )
        result.append(
            TripRatings(
                itinerary_id=assignment.itinerary_id,
                package_name=package_name,
                status=status,
                start_date=start,
                end_date=end,
                overall=overall,
                activities=activities,
            )
        )
    return result
