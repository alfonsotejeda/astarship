"""What the itinerary screens show: each row of the list and the detail (#337).

Both are built for the user who asks, in a fixed number of queries however many itineraries,
stops or proportions there are. The detail is the list row of its itinerary plus what only
the detail shows, so the two never disagree on `review` or on the criteria.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.authorization import Authorization
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.package import Package
from app.models.proportion_category import ProportionCategory
from app.models.proportion_type import ProportionType
from app.models.status import ItineraryStatus
from app.models.user.user import User, UserRole
from app.schemas.itinerary import (
    BalanceCriterion,
    EffortCounts,
    ItineraryDetail,
    ItineraryRead,
    ItinerarySummary,
    PackageHistoryItem,
    ReviewAction,
)
from app.schemas.proportion_type import ProportionTypeParam
from app.services.itinerary import list_days
from app.services.itinerary_generator import category_quotas, evaluate_criteria, type_quotas
from app.services.review import _as_utc

# How many other itineraries of the package the detail's history shows, newest first
HISTORY_SIZE = 3


@dataclass
class _Header:
    package_name: str
    guide_name: str
    assigned: bool


@dataclass
class _Stop:
    day: int
    activity: Activity


@dataclass
class _Read:
    """A list row together with the criteria it counts, which only the detail lists."""

    summary: ItinerarySummary
    criteria: list[BalanceCriterion]


def read_itineraries(
    db: Session, itineraries: list[Itinerary], viewer: User
) -> list[ItinerarySummary]:
    """Return the list row of each itinerary as the viewer sees it, in the same order."""
    return [read.summary for read in _read(db, itineraries, viewer)]


def get_detail(db: Session, itinerary: Itinerary, viewer: User) -> ItineraryDetail:
    """Return what the itinerary's detail screen shows, as seen by the viewer."""
    read = _read(db, [itinerary], viewer)[0]
    row = read.summary.model_dump(exclude={"days", "effort", "criteria_met", "criteria_total"})
    return ItineraryDetail(
        **row,
        package_categories=_package_categories(db, itinerary.package_id),
        days=list_days(db, itinerary.id),
        criteria=read.criteria,
        history=_history(db, itinerary),
    )


def review_action(
    itinerary: Itinerary, viewer_id: int, role: UserRole | None, validatable: set[int]
) -> ReviewAction | None:
    """Return what the viewer may do with the itinerary, the same rule as the review queue.

    A guide validates a submitted pending itinerary they did not generate, in a package where
    they hold CanValidate (RN-07). The operations manager approves a validated one.
    """
    if role is UserRole.OPERATIONS_MANAGER:
        return "approve" if itinerary.status is ItineraryStatus.VALIDATED else None
    if (
        role is UserRole.GUIDE
        and itinerary.package_id in validatable
        and itinerary.guide_id != viewer_id
        and itinerary.status is ItineraryStatus.PENDING
        and itinerary.submitted_date is not None
    ):
        return "validate"
    return None


def effort_counts(activities: list[Activity]) -> EffortCounts:
    """Count the activities by effort, on the scale of the reports: 1 low, 2 medium, 3 high."""
    counts = EffortCounts()
    for activity in activities:
        if activity.effort_level <= 1:
            counts.low += 1
        elif activity.effort_level == 2:
            counts.medium += 1
        else:
            counts.high += 1
    return counts


def _read(db: Session, itineraries: list[Itinerary], viewer: User) -> list[_Read]:
    """Build the list row and the criteria of each itinerary in five queries at most."""
    if not itineraries:
        return []
    ids = [itinerary.id for itinerary in itineraries]
    headers = _headers(db, ids)
    stops = _stops(db, ids)
    types = _proportion_types(db, ids)
    categories, category_names = _proportion_categories(db, ids)
    role = viewer.role
    validatable = _validatable_packages(db, viewer.id) if role is UserRole.GUIDE else set()

    reads = []
    for itinerary in itineraries:
        header = headers[itinerary.id]
        activities = [stop.activity for stop in stops[itinerary.id]]
        criteria = _criteria(
            itinerary, activities, types[itinerary.id], categories[itinerary.id], category_names
        )
        summary = ItinerarySummary(
            # The itinerary's own fields (id, status, dates...), as ItineraryRead returns them
            **ItineraryRead.model_validate(itinerary).model_dump(),
            package_name=header.package_name,
            guide_name=header.guide_name,
            assigned=header.assigned,
            is_mine=itinerary.guide_id == viewer.id,
            review=review_action(itinerary, viewer.id, role, validatable),
            days=max((stop.day for stop in stops[itinerary.id]), default=0),
            effort=effort_counts(activities),
            proportion_types=types[itinerary.id],
            criteria_met=sum(criterion.met for criterion in criteria),
            criteria_total=len(criteria),
        )
        reads.append(_Read(summary=summary, criteria=criteria))
    return reads


def _criteria(
    itinerary: Itinerary,
    activities: list[Activity],
    types: list[ProportionTypeParam],
    categories: list[ProportionCategory],
    category_names: dict[int, str],
) -> list[BalanceCriterion]:
    """Check the itinerary's activities against what its guide asked for when generating it.

    The same check as the generator's, with the proportions stored with the itinerary. A
    category is named instead of numbered, because the screen shows it.
    """
    criteria = evaluate_criteria(
        activities,
        itinerary.activity_count,
        type_quotas(types, itinerary.activity_count),
        category_quotas(categories, itinerary.activity_count),
    )
    return [
        criterion.model_copy(update={"subject": category_names[int(criterion.subject)]})
        if criterion.key == "category_coverage" and criterion.subject is not None
        else criterion
        for criterion in criteria
    ]


def _headers(db: Session, ids: list[int]) -> dict[int, _Header]:
    """Return the package's name, the guide's name and whether it is assigned, by itinerary.

    Both joins are many-to-one, and the assignments only go into an EXISTS, so it is one row
    per itinerary.
    """
    has_assignment = select(Assignment).where(Assignment.itinerary_id == Itinerary.id).exists()
    statement = (
        select(Itinerary.id, Package.name, User.name, has_assignment)
        .join(Package, Package.id == Itinerary.package_id)
        # A guide is a user with the same id, and the name lives in users
        .join(User, User.id == Itinerary.guide_id)
        .where(Itinerary.id.in_(ids))
    )
    return {
        itinerary_id: _Header(package_name, guide_name, assigned)
        for itinerary_id, package_name, guide_name, assigned in db.execute(statement)
    }


def _stops(db: Session, ids: list[int]) -> dict[int, list[_Stop]]:
    """Return the day and the activity of every stop, by itinerary, in one query."""
    statement = (
        select(ItineraryComposition.itinerary_id, ItineraryComposition.day, Activity)
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .where(ItineraryComposition.itinerary_id.in_(ids))
    )
    stops: dict[int, list[_Stop]] = defaultdict(list)
    for itinerary_id, day, activity in db.execute(statement):
        stops[itinerary_id].append(_Stop(day, activity))
    return stops


def _proportion_types(db: Session, ids: list[int]) -> dict[int, list[ProportionTypeParam]]:
    """Return the activity type proportions each itinerary was generated with.

    Sorted by type, so the frontend always shows them in the same order.
    """
    statement = (
        select(ProportionType.itinerary_id, ProportionType.activity_type_code, ProportionType.value)
        .where(ProportionType.itinerary_id.in_(ids))
        .order_by(ProportionType.itinerary_id, ProportionType.activity_type_code)
    )
    types: dict[int, list[ProportionTypeParam]] = defaultdict(list)
    for itinerary_id, code, value in db.execute(statement):
        types[itinerary_id].append(ProportionTypeParam(activity_type_code=code, value=value))
    return types


def _proportion_categories(
    db: Session, ids: list[int]
) -> tuple[dict[int, list[ProportionCategory]], dict[int, str]]:
    """Return the category proportions of each itinerary and the names of those categories."""
    statement = (
        select(ProportionCategory, Category.name)
        .join(Category, Category.id == ProportionCategory.category_id)
        .where(ProportionCategory.itinerary_id.in_(ids))
    )
    categories: dict[int, list[ProportionCategory]] = defaultdict(list)
    names = {}
    for proportion, name in db.execute(statement):
        categories[proportion.itinerary_id].append(proportion)
        names[proportion.category_id] = name
    return categories, names


def _validatable_packages(db: Session, guide_id: int) -> set[int]:
    """Return the packages where the guide holds CanValidate."""
    statement = select(Authorization.package_id).where(
        Authorization.guide_id == guide_id, Authorization.can_validate.is_(True)
    )
    return set(db.scalars(statement))


def _package_categories(db: Session, package_id: int) -> list[str]:
    """Return the names of the categories the package covers, alphabetically."""
    statement = (
        select(Category.name)
        .join(Coverage, Coverage.category_id == Category.id)
        .where(Coverage.package_id == package_id)
        .order_by(Category.name)
    )
    return list(db.scalars(statement))


def _history(db: Session, itinerary: Itinerary) -> list[PackageHistoryItem]:
    """Return the newest other itineraries of the package, with their last observations.

    The last review is the newest validation or approval; three queries in all.
    """
    has_assignment = select(Assignment).where(Assignment.itinerary_id == Itinerary.id).exists()
    statement = (
        select(Itinerary.id, Itinerary.creation_date, Itinerary.status, has_assignment)
        .where(Itinerary.package_id == itinerary.package_id, Itinerary.id != itinerary.id)
        .order_by(Itinerary.creation_date.desc(), Itinerary.id.desc())
        .limit(HISTORY_SIZE)
    )
    others = db.execute(statement).all()
    observations = _last_observations(db, [row[0] for row in others])
    return [
        PackageHistoryItem(
            itinerary_id=other_id,
            date=creation_date,
            status=status,
            assigned=assigned,
            observations=observations.get(other_id),
        )
        for other_id, creation_date, status, assigned in others
    ]


def _last_observations(db: Session, ids: list[int]) -> dict[int, str | None]:
    """Return the observations of the newest review of each itinerary that has one."""
    if not ids:
        return {}
    validations = select(
        ItineraryValidation.itinerary_id,
        ItineraryValidation.validation_date,
        ItineraryValidation.observations,
    ).where(ItineraryValidation.itinerary_id.in_(ids))
    approvals = select(
        ItineraryApproval.itinerary_id,
        ItineraryApproval.approval_date,
        ItineraryApproval.observations,
    ).where(ItineraryApproval.itinerary_id.in_(ids))
    newest: dict[int, tuple[datetime, str | None]] = {}
    for statement in (validations, approvals):
        for itinerary_id, review_date, observations in db.execute(statement):
            # SQLite gives naive datetimes back: compare them all as UTC
            review_date = _as_utc(review_date)
            if itinerary_id not in newest or review_date > newest[itinerary_id][0]:
                newest[itinerary_id] = (review_date, observations)
    return {itinerary_id: observations for itinerary_id, (_, observations) in newest.items()}
