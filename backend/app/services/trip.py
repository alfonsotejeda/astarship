"""Service for the trips assigned to a tourist (RF-24/RF-25/RF-26)."""

from datetime import date, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.authorization import Authorization
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.status import AssignmentStatus
from app.models.user.guide import Guide
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.trip import TripRatingUpdate, TripVisitUpdate


def _trip_metrics(db: Session, itinerary_ids: list[int]) -> dict[int, dict[str, int]]:
    """Return the number of days and activities, plus the effort counts, of each itinerary."""
    metrics = {
        itinerary_id: {"days": 0, "activity_count": 0, "low": 0, "medium": 0, "high": 0}
        for itinerary_id in itinerary_ids
    }
    if not itinerary_ids:
        return metrics

    duration_rows = db.execute(
        select(
            ItineraryComposition.itinerary_id,
            func.max(ItineraryComposition.day),
            func.count(),
        )
        .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
        .group_by(ItineraryComposition.itinerary_id)
    ).all()
    for itinerary_id, days, activity_count in duration_rows:
        metrics[itinerary_id]["days"] = days or 0
        metrics[itinerary_id]["activity_count"] = activity_count

    effort_rows = db.execute(
        select(
            ItineraryComposition.itinerary_id,
            Activity.effort_level,
            func.count(),
        )
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
        .group_by(ItineraryComposition.itinerary_id, Activity.effort_level)
    ).all()
    for itinerary_id, effort_level, total in effort_rows:
        band = "low" if effort_level <= 1 else "medium" if effort_level == 2 else "high"
        metrics[itinerary_id][band] += total
    return metrics


def _end_date(start_date: date, total_days: int) -> date:
    """Return the last day of a trip, counting the start date as its first day."""
    return start_date + timedelta(days=max(total_days - 1, 0))


def _status(assignment: Assignment, total_days: int, current_date: date) -> AssignmentStatus:
    """Derive the trip state from the assignment date and the itinerary duration."""
    end_date = _end_date(assignment.assignment_date, total_days)
    if current_date < assignment.assignment_date:
        return AssignmentStatus.ASSIGNED
    if current_date > end_date:
        return AssignmentStatus.FINISHED
    return AssignmentStatus.IN_PROGRESS


def _pick_assignment(
    assignments: list[Assignment],
    metrics: dict[str, int],
    current_date: date,
) -> Assignment:
    """Choose the relevant assignment when the same itinerary has several dates."""
    active = [
        assignment
        for assignment in assignments
        if assignment.assignment_date
        <= current_date
        <= _end_date(assignment.assignment_date, metrics["days"])
    ]
    if active:
        return max(active, key=lambda assignment: assignment.assignment_date)

    upcoming = [
        assignment for assignment in assignments if assignment.assignment_date > current_date
    ]
    if upcoming:
        return min(upcoming, key=lambda assignment: assignment.assignment_date)

    return max(assignments, key=lambda assignment: assignment.assignment_date)


def _assignments_for(
    db: Session, tourist_id: int, itinerary_id: int | None = None
) -> list[Assignment]:
    """Return a tourist's assignments, optionally of one itinerary."""
    statement = select(Assignment).where(Assignment.tourist_id == tourist_id)
    if itinerary_id is not None:
        statement = statement.where(Assignment.itinerary_id == itinerary_id)
    statement = statement.order_by(Assignment.assignment_date, Assignment.itinerary_id)
    return list(db.scalars(statement))


def _summary(
    assignment: Assignment,
    itinerary: Itinerary,
    package: Package | None,
    guide_user: User | None,
    metrics: dict[str, int],
    current_date: date,
) -> dict:
    """Build the summary shape consumed by the trips list and detail screens."""
    return {
        "itinerary_id": itinerary.id,
        "package_name": package.name if package else "",
        "guide_name": guide_user.name if guide_user else "",
        "status": _status(assignment, metrics["days"], current_date),
        "start_date": assignment.assignment_date,
        "end_date": _end_date(assignment.assignment_date, metrics["days"]),
        "days": metrics["days"],
        "activity_count": metrics["activity_count"],
        "effort": {
            "low": metrics["low"],
            "medium": metrics["medium"],
            "high": metrics["high"],
        },
        "rating": assignment.rating,
    }


def _stop(
    composition: ItineraryComposition,
    activity: Activity,
    attraction: Attraction | None,
    visit: Visit | None,
) -> dict:
    """Build one trip stop with its visit state."""
    return {
        "activity_id": activity.id,
        "order": composition.order,
        "start_time": composition.start_time,
        "activity_name": activity.name,
        "attraction_id": attraction.id if attraction else None,
        "attraction_name": attraction.name if attraction else None,
        "activity_type_code": activity.activity_type_code,
        "effort_level": activity.effort_level,
        "duration_minutes": activity.duration,
        "visit_status": visit.status if visit else None,
        "rating": visit.rating if visit else None,
        "travel": None,
    }


def _trip_days(db: Session, assignment: Assignment, total_days: int) -> list[dict]:
    """Return every day of the trip with its stops and the tourist's visit state."""
    rows = db.execute(
        select(ItineraryComposition, Activity, Attraction, Visit)
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .outerjoin(Attraction, Attraction.id == Activity.attraction_id)
        .outerjoin(
            Visit,
            and_(
                Visit.itinerary_id == ItineraryComposition.itinerary_id,
                Visit.activity_id == ItineraryComposition.activity_id,
                Visit.tourist_id == assignment.tourist_id,
                Visit.assignment_date == assignment.assignment_date,
            ),
        )
        .where(ItineraryComposition.itinerary_id == assignment.itinerary_id)
        .order_by(ItineraryComposition.day, ItineraryComposition.order)
    ).all()

    days = [
        {
            "day": day_number,
            "date": assignment.assignment_date + timedelta(days=day_number - 1),
            "stops": [],
        }
        for day_number in range(1, total_days + 1)
    ]
    for composition, activity, attraction, visit in rows:
        days[composition.day - 1]["stops"].append(
            _stop(composition, activity, attraction, visit)
        )
    return days


def _detail(
    db: Session,
    assignment: Assignment,
    itinerary: Itinerary,
    package: Package | None,
    guide_user: User | None,
    metrics: dict[str, int],
    current_date: date,
) -> dict:
    """Build the detail shape with the trip days."""
    detail = _summary(assignment, itinerary, package, guide_user, metrics, current_date)
    detail.update(
        {
            "comment": assignment.comment,
            "trip_days": _trip_days(db, assignment, metrics["days"]),
        }
    )
    return detail


def _find_assignment(
    db: Session, tourist_id: int, itinerary_id: int, current_date: date | None = None
) -> tuple[Assignment, Itinerary, Package | None, User | None, dict[str, int]]:
    """Return the relevant assignment and its itinerary data, or raise a LookupError."""
    assignments = _assignments_for(db, tourist_id, itinerary_id)
    if not assignments:
        raise LookupError("Assignment not found")

    metrics = _trip_metrics(db, [itinerary_id])[itinerary_id]
    assignment = _pick_assignment(assignments, metrics, current_date or date.today())
    itinerary = db.get(Itinerary, itinerary_id)
    if itinerary is None:
        raise LookupError("Itinerary not found")
    package = db.get(Package, itinerary.package_id)
    guide = db.get(Guide, itinerary.guide_id)
    guide_user = db.get(User, guide.id) if guide else None
    return assignment, itinerary, package, guide_user, metrics


def list_my_assignments(
    db: Session, tourist_id: int, current_date: date | None = None
) -> list[dict]:
    """Return every trip assigned to the tourist (RF-24)."""
    assignments = _assignments_for(db, tourist_id)
    metrics = _trip_metrics(db, sorted({item.itinerary_id for item in assignments}))
    today = current_date or date.today()

    result = []
    for assignment in assignments:
        itinerary = db.get(Itinerary, assignment.itinerary_id)
        if itinerary is None:
            continue
        package = db.get(Package, itinerary.package_id)
        guide = db.get(Guide, itinerary.guide_id)
        guide_user = db.get(User, guide.id) if guide else None
        result.append(
            _summary(
                assignment,
                itinerary,
                package,
                guide_user,
                metrics[assignment.itinerary_id],
                today,
            )
        )
    return result


def get_my_assignment(
    db: Session, tourist_id: int, itinerary_id: int, current_date: date | None = None
) -> dict:
    """Return the detail of one of the tourist's trips (RF-24)."""
    assignment, itinerary, package, guide_user, metrics = _find_assignment(
        db, tourist_id, itinerary_id, current_date
    )
    return _detail(
        db,
        assignment,
        itinerary,
        package,
        guide_user,
        metrics,
        current_date or date.today(),
    )


def record_visit(
    db: Session,
    tourist_id: int,
    itinerary_id: int,
    activity_id: int,
    data: TripVisitUpdate,
    current_date: date | None = None,
) -> dict:
    """Create, update or remove a visit and return the resulting stop (RF-25)."""
    assignment, _, _, _, _ = _find_assignment(db, tourist_id, itinerary_id, current_date)
    composition = db.get(ItineraryComposition, (itinerary_id, activity_id))
    if composition is None:
        raise LookupError("Itinerary Composition not found")

    visit = db.get(
        Visit,
        (
            itinerary_id,
            tourist_id,
            assignment.assignment_date,
            activity_id,
        ),
    )
    if data.status is None:
        if visit is not None:
            db.delete(visit)
            db.commit()
        visit = None
    else:
        rating = data.rating if data.status == "done" else None
        if visit is None:
            visit = Visit(
                itinerary_id=itinerary_id,
                tourist_id=tourist_id,
                assignment_date=assignment.assignment_date,
                activity_id=activity_id,
                status=data.status,
                rating=rating,
            )
            db.add(visit)
        else:
            visit.status = data.status
            visit.rating = rating
        db.commit()
        db.refresh(visit)

    activity = db.get(Activity, activity_id)
    attraction = db.get(Attraction, activity.attraction_id) if activity.attraction_id else None
    return _stop(composition, activity, attraction, visit)


def rate_trip(
    db: Session,
    tourist_id: int,
    itinerary_id: int,
    data: TripRatingUpdate,
    current_date: date | None = None,
) -> dict:
    """Store the tourist's rating of a finished trip (RF-26)."""
    today = current_date or date.today()
    assignment, itinerary, package, guide_user, metrics = _find_assignment(
        db, tourist_id, itinerary_id, today
    )
    if _status(assignment, metrics["days"], today) is not AssignmentStatus.FINISHED:
        raise ValueError("The trip can only be rated once it has finished")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(assignment, field, value)
    db.commit()
    db.refresh(assignment)

    return _detail(db, assignment, itinerary, package, guide_user, metrics, today)


def list_support_guides(db: Session, tourist_id: int, itinerary_id: int) -> list[dict]:
    """Return the other guides of the package that can support the tourist (RF-30)."""
    _, itinerary, _, _, _ = _find_assignment(db, tourist_id, itinerary_id)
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
        {"id": guide_id, "name": name, "specialty": specialty}
        for guide_id, name, specialty in rows
    ]
