"""Report service: the RC queries behind the reports screens."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, time
from math import sqrt

from sqlalchemy import Select, and_, case, distinct, func, select
from sqlalchemy.orm import Session, aliased

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.assignment import Assignment
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.proportion_category import ProportionCategory
from app.models.proportion_type import ProportionType
from app.models.status import ApprovalResult, ItineraryStatus
from app.models.travel_group import TravelGroup
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.report import (
    EffortLevel,
    Rc1CategoryParam,
    Rc1ChartPoint,
    Rc1Report,
    Rc1Row,
    Rc1SortColumn,
    Rc1TypeParam,
    Rc2ChartPoint,
    Rc2Report,
    Rc2Row,
    Rc2SortColumn,
    Rc2Summary,
    Rc3ChartPoint,
    Rc3Report,
    Rc3Reviewer,
    Rc3Row,
    Rc3SortColumn,
    Rc3Summary,
    Rc4ChartPoint,
    Rc4Group,
    Rc4Itinerary,
    Rc4Report,
    Rc4Row,
    Rc4SortColumn,
    Rc4Summary,
    Rc5EffortChartPoint,
    Rc5Report,
    Rc5Row,
    Rc5Set,
    Rc5SortColumn,
    Rc5Summary,
    Rc5TypeChartPoint,
    Rc5TypeValue,
    Rc6AbandonmentRow,
    Rc6AbandonmentSortColumn,
    Rc6EffortSummary,
    Rc6PackagePoint,
    Rc6Report,
    Rc6RequesterRow,
    Rc6RequesterSortColumn,
    Rc6ScatterPoint,
    Rc6Summary,
    Rc6Trend,
    SortOrder,
)


def _rc1_sort_column(sort: Rc1SortColumn):
    """Return the column the RC-1 rows are sorted by."""
    columns = {
        Rc1SortColumn.ID: Itinerary.id,
        Rc1SortColumn.PACKAGE: Package.name,
        Rc1SortColumn.CREATOR: User.name,
        Rc1SortColumn.CREATION_DATE: Itinerary.creation_date,
        Rc1SortColumn.STATUS: Itinerary.status,
        Rc1SortColumn.ACTIVITY_COUNT: Itinerary.activity_count,
    }
    return columns[sort]


def _rc1_filter(
    statement: Select,
    package_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> Select:
    """Restrict an RC-1 query to a package and a creation date range."""
    if package_id is not None:
        statement = statement.where(Itinerary.package_id == package_id)
    if date_from is not None:
        statement = statement.where(Itinerary.creation_date >= date_from)
    if date_to is not None:
        statement = statement.where(Itinerary.creation_date <= date_to)
    return statement


def _rc1_type_params(db: Session, itinerary_ids: list[int]) -> dict[int, list[Rc1TypeParam]]:
    """Return the activity type proportions of each itinerary, by itinerary id."""
    statement = (
        select(
            ProportionType.itinerary_id,
            ProportionType.activity_type_code,
            ActivityType.name,
            ProportionType.value,
        )
        .join(ActivityType, ActivityType.code == ProportionType.activity_type_code)
        .where(ProportionType.itinerary_id.in_(itinerary_ids))
        .order_by(ProportionType.activity_type_code)
    )
    params = defaultdict(list)
    for itinerary_id, code, name, value in db.execute(statement):
        params[itinerary_id].append(
            Rc1TypeParam(activity_type_code=code, activity_type_name=name, value=value)
        )
    return params


def _rc1_category_params(
    db: Session, itinerary_ids: list[int]
) -> dict[int, list[Rc1CategoryParam]]:
    """Return the category proportions of each itinerary, by itinerary id."""
    statement = (
        select(
            ProportionCategory.itinerary_id,
            ProportionCategory.category_id,
            Category.name,
            ProportionCategory.value,
        )
        .join(Category, Category.id == ProportionCategory.category_id)
        .where(ProportionCategory.itinerary_id.in_(itinerary_ids))
        .order_by(Category.name)
    )
    params = defaultdict(list)
    for itinerary_id, category_id, name, value in db.execute(statement):
        params[itinerary_id].append(
            Rc1CategoryParam(category_id=category_id, category_name=name, value=value)
        )
    return params


def rc1_generated_itineraries(
    db: Session,
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc1SortColumn = Rc1SortColumn.CREATION_DATE,
    order: SortOrder = SortOrder.DESC,
) -> Rc1Report:
    """RC-1: generated itineraries with creator, date and parameters, plus the chart data."""
    column = _rc1_sort_column(sort)
    rows_statement = _rc1_filter(
        select(Itinerary, Package.name, User.name)
        .join(Package, Package.id == Itinerary.package_id)
        .join(User, User.id == Itinerary.guide_id),
        package_id,
        date_from,
        date_to,
    ).order_by(column.asc() if order is SortOrder.ASC else column.desc(), Itinerary.id)
    results = db.execute(rows_statement).all()

    itinerary_ids = [itinerary.id for itinerary, _, _ in results]
    type_params = _rc1_type_params(db, itinerary_ids)
    category_params = _rc1_category_params(db, itinerary_ids)
    rows = [
        Rc1Row(
            id=itinerary.id,
            package_id=itinerary.package_id,
            package_name=package_name,
            guide_id=itinerary.guide_id,
            creator=creator,
            creation_date=itinerary.creation_date,
            status=itinerary.status,
            activity_count=itinerary.activity_count,
            proportion_types=type_params[itinerary.id],
            proportion_categories=category_params[itinerary.id],
        )
        for itinerary, package_name, creator in results
    ]

    chart_statement = _rc1_filter(
        select(Itinerary.guide_id, User.name, Itinerary.status, func.count(Itinerary.id))
        .join(User, User.id == Itinerary.guide_id)
        .group_by(Itinerary.guide_id, User.name, Itinerary.status)
        .order_by(User.name, Itinerary.guide_id, Itinerary.status),
        package_id,
        date_from,
        date_to,
    )
    chart = [
        Rc1ChartPoint(guide_id=guide_id, creator=creator, status=status, count=count)
        for guide_id, creator, status, count in db.execute(chart_statement)
    ]
    return Rc1Report(rows=rows, chart=chart)


def _effort_level(level: int) -> EffortLevel:
    """Map an activity's numeric effort level to the band shown in the report."""
    if level <= 1:
        return EffortLevel.LOW
    if level == 2:
        return EffortLevel.MEDIUM
    return EffortLevel.HIGH


def _rc2_sort_column(sort: Rc2SortColumn):
    """Return the expression the RC-2 rows are sorted by."""
    uses = func.count(ItineraryComposition.itinerary_id)
    effort_band = case(
        (Activity.effort_level <= 1, 1),
        (Activity.effort_level == 2, 2),
        else_=3,
    )
    columns = {
        Rc2SortColumn.ACTIVITY_ID: Activity.id,
        Rc2SortColumn.ACTIVITY_NAME: Activity.name,
        Rc2SortColumn.CATEGORY_ID: Category.id,
        Rc2SortColumn.CATEGORY: Category.name,
        Rc2SortColumn.ACTIVITY_TYPE_CODE: ActivityType.code,
        Rc2SortColumn.ACTIVITY_TYPE: ActivityType.name,
        Rc2SortColumn.EFFORT: effort_band,
        Rc2SortColumn.USES: uses,
        # Both are the same order: every row divides its uses by the same total.
        Rc2SortColumn.PERCENTAGE: uses,
    }
    return columns[sort]


def _rc2_filter(
    statement: Select,
    package_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> Select:
    """Restrict an RC-2 query to final itineraries of a package and a creation date range."""
    statement = statement.where(Itinerary.status == ItineraryStatus.APPROVED)
    if package_id is not None:
        statement = statement.where(Itinerary.package_id == package_id)
    if date_from is not None:
        statement = statement.where(Itinerary.creation_date >= date_from)
    if date_to is not None:
        statement = statement.where(Itinerary.creation_date <= date_to)
    return statement


def rc2_most_used_activities(
    db: Session,
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc2SortColumn = Rc2SortColumn.USES,
    order: SortOrder = SortOrder.DESC,
) -> Rc2Report:
    """RC-2: activities used in final itineraries, grouped by effort and category."""
    column = _rc2_sort_column(sort)
    uses_statement = _rc2_filter(
        select(
            Activity.id,
            Activity.name,
            Category.id,
            Category.name,
            ActivityType.code,
            ActivityType.name,
            Activity.effort_level,
            func.count(ItineraryComposition.itinerary_id).label("uses"),
        )
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .join(Category, Category.id == Activity.category_id)
        .join(ActivityType, ActivityType.code == Activity.activity_type_code)
        .join(Itinerary, Itinerary.id == ItineraryComposition.itinerary_id)
        .group_by(
            Activity.id,
            Activity.name,
            Category.id,
            Category.name,
            ActivityType.code,
            ActivityType.name,
            Activity.effort_level,
        ),
        package_id,
        date_from,
        date_to,
    ).order_by(
        column.asc() if order is SortOrder.ASC else column.desc(),
        Activity.id,
    )
    results = db.execute(uses_statement).all()

    total_uses = sum(uses for *_, uses in results)
    rows = [
        Rc2Row(
            activity_id=activity_id,
            activity_name=activity_name,
            category_id=category_id,
            category_name=category_name,
            activity_type_code=type_code,
            activity_type_name=type_name,
            effort=_effort_level(effort_level),
            uses=uses,
            percentage=(uses / total_uses * 100) if total_uses else 0.0,
        )
        for (
            activity_id,
            activity_name,
            category_id,
            category_name,
            type_code,
            type_name,
            effort_level,
            uses,
        ) in results
    ]

    chart_by_category: dict[int, Rc2ChartPoint] = {}
    for row in rows:
        point = chart_by_category.get(row.category_id)
        if point is None:
            point = Rc2ChartPoint(
                category_id=row.category_id,
                category=row.category_name,
                low=0,
                medium=0,
                high=0,
            )
            chart_by_category[row.category_id] = point
        setattr(point, row.effort.value, getattr(point, row.effort.value) + row.uses)
    chart = sorted(
        chart_by_category.values(),
        key=lambda point: (-(point.low + point.medium + point.high), point.category),
    )

    finals_statement = _rc2_filter(select(func.count(Itinerary.id)), package_id, date_from, date_to)
    summary = Rc2Summary(
        final_itineraries=db.scalar(finals_statement) or 0,
        distinct_activities=len(rows),
        total_uses=total_uses,
        high_effort_uses=sum(row.uses for row in rows if row.effort is EffortLevel.HIGH),
    )
    return Rc2Report(rows=rows, chart=chart, summary=summary)


_RC3_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _rc3_month_label(month: str) -> str:
    """Turn a YYYY-MM month into the label shown under each chart bar."""
    year, number = month.split("-")
    return f"{_RC3_MONTHS[int(number) - 1]} {year}"


def _rc3_sort_key(sort: Rc3SortColumn, row: Rc3Row):
    """Return the comparable value of a row for the requested sort column."""
    if sort is Rc3SortColumn.PACKAGE:
        return row.package_name.casefold()
    if sort is Rc3SortColumn.GUIDE:
        return row.guide_name.casefold()
    if sort is Rc3SortColumn.REVIEWER:
        return row.reviewer_name.casefold()
    if sort is Rc3SortColumn.RESULT:
        return row.result.value
    if sort is Rc3SortColumn.OBSERVATIONS:
        return (row.observations or "").casefold()
    return getattr(row, sort.value)


def _rc3_review_rows(
    db: Session,
    reviewer_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> list[Rc3Row]:
    """Read the guide validations and manager approvals that match the filters."""
    creator = aliased(User)
    reviewer = aliased(User)
    rows: list[Rc3Row] = []

    validations = (
        select(
            ItineraryValidation.itinerary_id,
            ItineraryValidation.validation_date,
            ItineraryValidation.observations,
            ItineraryValidation.guide_id,
            Package.name,
            creator.name,
            reviewer.name,
            ItineraryValidation.result,
        )
        .join(Itinerary, Itinerary.id == ItineraryValidation.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(creator, creator.id == Itinerary.guide_id)
        .join(reviewer, reviewer.id == ItineraryValidation.guide_id)
    )
    if reviewer_id is not None:
        validations = validations.where(ItineraryValidation.guide_id == reviewer_id)
    if date_from is not None:
        validations = validations.where(func.date(ItineraryValidation.validation_date) >= date_from)
    if date_to is not None:
        validations = validations.where(func.date(ItineraryValidation.validation_date) <= date_to)
    for (
        itinerary_id,
        review_date,
        observations,
        reviewer_id_value,
        package_name,
        guide_name,
        reviewer_name,
        result,
    ) in db.execute(validations):
        status = ItineraryStatus.VALIDATED if result else ItineraryStatus.REJECTED
        day = review_date.date()
        rows.append(
            Rc3Row(
                key=f"{itinerary_id}-{reviewer_id_value}-{day.isoformat()}-{status.value}",
                itinerary_id=itinerary_id,
                package_name=package_name,
                guide_name=guide_name,
                reviewer_id=reviewer_id_value,
                reviewer_name=reviewer_name,
                review_date=day,
                result=status,
                observations=observations,
            )
        )

    approvals = (
        select(
            ItineraryApproval.itinerary_id,
            ItineraryApproval.approval_date,
            ItineraryApproval.observations,
            ItineraryApproval.manager_id,
            Package.name,
            creator.name,
            reviewer.name,
            ItineraryApproval.result,
        )
        .join(Itinerary, Itinerary.id == ItineraryApproval.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(creator, creator.id == Itinerary.guide_id)
        .join(reviewer, reviewer.id == ItineraryApproval.manager_id)
    )
    if reviewer_id is not None:
        approvals = approvals.where(ItineraryApproval.manager_id == reviewer_id)
    if date_from is not None:
        approvals = approvals.where(func.date(ItineraryApproval.approval_date) >= date_from)
    if date_to is not None:
        approvals = approvals.where(func.date(ItineraryApproval.approval_date) <= date_to)
    for (
        itinerary_id,
        review_date,
        observations,
        reviewer_id_value,
        package_name,
        guide_name,
        reviewer_name,
        result,
    ) in db.execute(approvals):
        status = (
            ItineraryStatus.APPROVED
            if result is ApprovalResult.APPROVED
            else ItineraryStatus.REJECTED
        )
        day = review_date.date()
        rows.append(
            Rc3Row(
                key=f"{itinerary_id}-{reviewer_id_value}-{day.isoformat()}-{status.value}",
                itinerary_id=itinerary_id,
                package_name=package_name,
                guide_name=guide_name,
                reviewer_id=reviewer_id_value,
                reviewer_name=reviewer_name,
                review_date=day,
                result=status,
                observations=observations,
            )
        )

    return rows


def _rc3_reviewer_options(db: Session) -> list[Rc3Reviewer]:
    """Return every guide and manager that has made a review, sorted by name."""
    reviewer_ids = set(db.scalars(select(ItineraryValidation.guide_id).distinct()))
    reviewer_ids.update(db.scalars(select(ItineraryApproval.manager_id).distinct()))
    if not reviewer_ids:
        return []
    statement = (
        select(User.id, User.name)
        .where(User.id.in_(reviewer_ids))
        .order_by(func.lower(User.name), User.id)
    )
    return [Rc3Reviewer(id=user_id, name=name) for user_id, name in db.execute(statement)]


def rc3_reviewed_itineraries(
    db: Session,
    reviewer_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc3SortColumn = Rc3SortColumn.REVIEW_DATE,
    order: SortOrder = SortOrder.DESC,
) -> Rc3Report:
    """RC-3: itineraries reviewed by a guide or manager, with date, result and observations."""
    rows = _rc3_review_rows(db, reviewer_id, date_from, date_to)
    # Itinerary and reviewer stay ascending tiebreakers whatever direction was requested.
    rows.sort(key=lambda row: (row.itinerary_id, row.reviewer_id, row.key))
    rows.sort(key=lambda row: _rc3_sort_key(sort, row), reverse=order is SortOrder.DESC)

    by_month: dict[str, Rc3ChartPoint] = {}
    for row in rows:
        month = row.review_date.strftime("%Y-%m")
        point = by_month.get(month)
        if point is None:
            point = Rc3ChartPoint(
                month=month,
                label=_rc3_month_label(month),
                approved=0,
                returned=0,
                validated=0,
            )
            by_month[month] = point
        if row.result is ItineraryStatus.APPROVED:
            point.approved += 1
        elif row.result is ItineraryStatus.REJECTED:
            point.returned += 1
        else:
            point.validated += 1
    chart = sorted(by_month.values(), key=lambda point: point.month)

    summary = Rc3Summary(
        validations=len(rows),
        approved=sum(row.result is ItineraryStatus.APPROVED for row in rows),
        returned=sum(row.result is ItineraryStatus.REJECTED for row in rows),
        itineraries=len({row.itinerary_id for row in rows}),
    )
    return Rc3Report(
        rows=rows,
        chart=chart,
        summary=summary,
        reviewers=_rc3_reviewer_options(db),
    )


_EFFORT_LABELS = {
    EffortLevel.LOW: "Bajo",
    EffortLevel.MEDIUM: "Medio",
    EffortLevel.HIGH: "Alto",
}


def _effort_band():
    """Return the sortable numeric band of an activity's effort level."""
    return case(
        (Activity.effort_level <= 1, 1),
        (Activity.effort_level == 2, 2),
        else_=3,
    )


def _rc4_filter(
    statement: Select,
    itinerary_id: int | None,
    group_id: int | None,
) -> Select:
    """Restrict an RC-4 query to an itinerary and to visitors of a travel group."""
    statement = statement.join(
        Assignment,
        and_(
            Assignment.itinerary_id == Visit.itinerary_id,
            Assignment.tourist_id == Visit.tourist_id,
            Assignment.assignment_date == Visit.assignment_date,
        ),
    )
    if itinerary_id is not None:
        statement = statement.where(Visit.itinerary_id == itinerary_id)
    if group_id is not None:
        statement = statement.join(Membership, Membership.tourist_id == Visit.tourist_id).where(
            Membership.travel_group_id == group_id
        )
    return statement


def _rc4_group_options_statement() -> Select:
    """Build the group options with GROUP BY so PostgreSQL accepts the case-insensitive ORDER BY."""
    return (
        select(TravelGroup.id, TravelGroup.name)
        .join(Membership, Membership.travel_group_id == TravelGroup.id)
        .join(Visit, Visit.tourist_id == Membership.tourist_id)
        .group_by(TravelGroup.id, TravelGroup.name)
        .order_by(func.lower(TravelGroup.name), TravelGroup.id)
    )


def rc4_tourist_experience(
    db: Session,
    itinerary_id: int | None = None,
    group_id: int | None = None,
    sort: Rc4SortColumn = Rc4SortColumn.EFFORT,
    order: SortOrder = SortOrder.ASC,
) -> Rc4Report:
    """RC-4: tourist experience of an itinerary's activities, by effort level."""
    done = Visit.status == "done"
    visits = func.count(Visit.activity_id)
    completed = func.count(case((done, 1), else_=None))
    skipped = func.count(case((Visit.status == "skipped", 1), else_=None))
    rated = func.count(case((done, Visit.rating), else_=None))
    rating_sum = func.coalesce(func.sum(case((done, Visit.rating), else_=0)), 0)
    satisfied = func.count(case((and_(done, Visit.rating >= 4), 1), else_=None))
    effort_band = _effort_band()

    rating_expr = case((rated > 0, rating_sum * 1.0 / rated), else_=None)
    satisfaction_expr = case((visits > 0, satisfied * 100.0 / visits), else_=0.0)
    abandonment_expr = case((visits > 0, skipped * 100.0 / visits), else_=0.0)
    sort_columns = {
        Rc4SortColumn.ACTIVITY_ID: Activity.id,
        Rc4SortColumn.ACTIVITY_NAME: func.lower(Activity.name),
        Rc4SortColumn.EFFORT: effort_band,
        Rc4SortColumn.VISITS: visits,
        Rc4SortColumn.COMPLETED: completed,
        Rc4SortColumn.RATING: rating_expr,
        Rc4SortColumn.SATISFACTION: satisfaction_expr,
        Rc4SortColumn.ABANDONMENT: abandonment_expr,
    }
    column = sort_columns[sort]
    primary = column.asc() if order is SortOrder.ASC else column.desc()

    rows_statement = _rc4_filter(
        select(
            Activity.id,
            Activity.name,
            Activity.effort_level,
            visits,
            completed,
            skipped,
            rated,
            rating_sum,
            satisfied,
        )
        .join(Activity, Activity.id == Visit.activity_id)
        .group_by(Activity.id, Activity.name, Activity.effort_level),
        itinerary_id,
        group_id,
    ).order_by(
        primary.nullslast(),
        visits.desc(),
        effort_band.asc(),
        func.lower(Activity.name).asc(),
        Activity.id.asc(),
    )
    entries = []
    for (
        activity_id,
        activity_name,
        effort_level,
        visit_count,
        completed_count,
        skipped_count,
        rated_count,
        rating_total,
        satisfied_count,
    ) in db.execute(rows_statement):
        entries.append(
            {
                "row": Rc4Row(
                    id=activity_id,
                    activity_name=activity_name,
                    effort=_effort_level(effort_level),
                    visits=visit_count,
                    completed=completed_count,
                    rating=(rating_total / rated_count) if rated_count else None,
                    satisfaction=(satisfied_count / visit_count * 100) if visit_count else 0.0,
                    abandonment=(skipped_count / visit_count * 100) if visit_count else 0.0,
                ),
                "effort": _effort_level(effort_level),
                "visits": visit_count,
                "skipped": skipped_count,
                "satisfied": satisfied_count,
                "rated": rated_count,
                "rating_sum": rating_total,
            }
        )
    rows = [entry["row"] for entry in entries]

    chart = []
    for effort in (EffortLevel.LOW, EffortLevel.MEDIUM, EffortLevel.HIGH):
        band = [entry for entry in entries if entry["effort"] is effort]
        band_visits = sum(entry["visits"] for entry in band)
        chart.append(
            Rc4ChartPoint(
                effort=effort,
                label=_EFFORT_LABELS[effort],
                satisfaction=(
                    sum(entry["satisfied"] for entry in band) / band_visits * 100
                    if band_visits
                    else 0.0
                ),
                abandonment=(
                    sum(entry["skipped"] for entry in band) / band_visits * 100
                    if band_visits
                    else 0.0
                ),
            )
        )

    tourists_statement = _rc4_filter(
        select(func.count(distinct(Visit.tourist_id))), itinerary_id, group_id
    )
    total_visits = sum(entry["visits"] for entry in entries)
    total_rated = sum(entry["rated"] for entry in entries)
    summary = Rc4Summary(
        visits=total_visits,
        completed=sum(row.completed for row in rows),
        skipped=sum(entry["skipped"] for entry in entries),
        rated=total_rated,
        tourists=db.scalar(tourists_statement) or 0,
        rating=(
            sum(entry["rating_sum"] for entry in entries) / total_rated if total_rated else None
        ),
        satisfaction=(
            sum(entry["satisfied"] for entry in entries) / total_visits * 100
            if total_visits
            else 0.0
        ),
        abandonment=(
            sum(entry["skipped"] for entry in entries) / total_visits * 100 if total_visits else 0.0
        ),
    )

    itineraries_statement = (
        select(Itinerary.id, Package.name)
        .join(Package, Package.id == Itinerary.package_id)
        .join(Visit, Visit.itinerary_id == Itinerary.id)
        .distinct()
        .order_by(Itinerary.id.desc())
    )
    itineraries = [
        Rc4Itinerary(id=itinerary_id, package_name=package_name)
        for itinerary_id, package_name in db.execute(itineraries_statement)
    ]
    groups_statement = _rc4_group_options_statement()
    groups = [Rc4Group(id=group_id, name=name) for group_id, name in db.execute(groups_statement)]
    return Rc4Report(
        rows=rows,
        chart=chart,
        summary=summary,
        itineraries=itineraries,
        groups=groups,
    )


_RC5_TYPE_CODES = ("visita", "excursion", "taller")
_RC5_TYPE_ORDER = {code: index for index, code in enumerate(_RC5_TYPE_CODES)}
_RC5_BANDS = tuple(level.value for level in EffortLevel)
_RC5_CRITERIA = 4
_RC5_LATE_HOUR = 17



def _rc5_quota(value: int, activity_count: int) -> int:
    """Return the activities a requested share stands for, as the generator does."""
    return (value * activity_count + 50) // 100


def _rc5_percentages(counts: Counter[str]) -> list[int]:
    """Return the three type shares adding up to 100."""
    total = sum(counts[code] for code in _RC5_TYPE_CODES)
    if total == 0:
        return [0, 0, 0]
    visita = int(counts["visita"] * 100 / total + 0.5)
    excursion = int(counts["excursion"] * 100 / total + 0.5)
    taller = 100 - visita - excursion
    if taller < 0:
        excursion += taller
        taller = 0
    return [visita, excursion, taller]


def _rc5_sort_key(sort: Rc5SortColumn, row: Rc5Row):
    """Return the comparable value of a row for the requested sort column."""
    if sort is Rc5SortColumn.PACKAGE:
        return row.package_name.casefold()
    if sort is Rc5SortColumn.STATUS:
        return row.status.value
    if sort is Rc5SortColumn.PROPORTION:
        return tuple(row.proportion)
    if sort is Rc5SortColumn.COVERAGE:
        return row.covered_categories / row.package_categories if row.package_categories else 0
    if sort is Rc5SortColumn.ASSIGNED:
        return int(row.assigned)
    if sort is Rc5SortColumn.BALANCED:
        return int(row.balanced)
    return getattr(row, sort.value)


def rc5_compare_packages(
    db: Session,
    itinerary_set: Rc5Set = Rc5Set.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Rc5SortColumn = Rc5SortColumn.PACKAGE,
    order: SortOrder = SortOrder.ASC,
) -> Rc5Report:
    """RC-5: compare itineraries of different packages against their parametrization."""
    statement = select(Itinerary, Package.name).join(Package, Package.id == Itinerary.package_id)
    if itinerary_set is Rc5Set.ASSIGNED:
        statement = statement.join(Assignment, Assignment.itinerary_id == Itinerary.id).distinct()
    elif itinerary_set is not Rc5Set.ALL:
        statement = statement.where(Itinerary.status == ItineraryStatus(itinerary_set.value))
    if date_from is not None:
        statement = statement.where(Itinerary.creation_date >= date_from)
    if date_to is not None:
        statement = statement.where(Itinerary.creation_date <= date_to)
    selected = list(db.execute(statement.order_by(Package.name, Itinerary.id)))

    empty = Rc5Report(
        rows=[],
        type_chart=[],
        effort_chart=[],
        summary=Rc5Summary(
            itineraries=0, packages=0, activities=0, balanced=0, unbalanced=0, high_effort=0
        ),
    )
    if not selected:
        return empty

    itinerary_ids = [itinerary.id for itinerary, _ in selected]
    package_ids = {itinerary.package_id for itinerary, _ in selected}
    package_names = {itinerary.package_id: name for itinerary, name in selected}

    stops = defaultdict(list)
    for itinerary_id, code, category_id, effort, start in db.execute(
        select(
            ItineraryComposition.itinerary_id,
            Activity.activity_type_code,
            Activity.category_id,
            Activity.effort_level,
            ItineraryComposition.start_time,
        )
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
    ):
        stops[itinerary_id].append((code, category_id, effort, start))

    assigned = {
        itinerary_id
        for (itinerary_id,) in db.execute(
            select(Assignment.itinerary_id)
            .where(Assignment.itinerary_id.in_(itinerary_ids))
            .distinct()
        )
    }
    type_params = defaultdict(dict)
    for itinerary_id, code, value in db.execute(
        select(
            ProportionType.itinerary_id,
            ProportionType.activity_type_code,
            ProportionType.value,
        ).where(ProportionType.itinerary_id.in_(itinerary_ids))
    ):
        type_params[itinerary_id][code] = value
    category_params = defaultdict(dict)
    for itinerary_id, category_id, value in db.execute(
        select(
            ProportionCategory.itinerary_id,
            ProportionCategory.category_id,
            ProportionCategory.value,
        ).where(ProportionCategory.itinerary_id.in_(itinerary_ids))
    ):
        category_params[itinerary_id][category_id] = value

    coverage = defaultdict(set)
    for package_id, category_id in db.execute(
        select(Coverage.package_id, Coverage.category_id).where(
            Coverage.package_id.in_(package_ids)
        )
    ):
        coverage[package_id].add(category_id)

    activity_types = sorted(
        db.execute(select(ActivityType.code, ActivityType.name)),
        key=lambda item: (_RC5_TYPE_ORDER.get(item[0], len(_RC5_TYPE_ORDER)), item[0]),
    )

    rows = []
    effort_bands = {}
    for itinerary, package_name in selected:
        activities = stops[itinerary.id]
        type_counts = Counter(code for code, *_ in activities)
        category_counts = Counter(category_id for _, category_id, _, _ in activities)
        bands = Counter(_effort_level(effort).value for _, _, effort, _ in activities)
        effort_bands[itinerary.id] = bands
        package_categories = coverage[itinerary.package_id]
        requested = itinerary.activity_count
        count_ok = len(activities) == requested
        type_ok = all(
            type_counts[code] == _rc5_quota(value, requested)
            for code, value in type_params[itinerary.id].items()
        )
        category_ok = all(
            category_counts[category_id] >= max(_rc5_quota(value, requested), 1 if value else 0)
            for category_id, value in category_params[itinerary.id].items()
        )
        late_ok = not any(
            effort >= 3 and start >= time(_RC5_LATE_HOUR, 0) for _, _, effort, start in activities
        )
        criteria_met = sum((count_ok, type_ok, category_ok, late_ok))
        rows.append(
            Rc5Row(
                id=itinerary.id,
                package_id=itinerary.package_id,
                package_name=package_name,
                creation_date=itinerary.creation_date,
                status=itinerary.status,
                assigned=itinerary.id in assigned,
                activity_count=len(activities),
                activity_types=[
                    Rc5TypeValue(
                        activity_type_code=code,
                        activity_type_name=name,
                        count=type_counts[code],
                    )
                    for code, name in activity_types
                ],
                proportion=_rc5_percentages(type_counts),
                covered_categories=len(package_categories.intersection(category_counts)),
                package_categories=len(package_categories),
                high_effort=bands[EffortLevel.HIGH.value],
                criteria_met=criteria_met,
                criteria_total=_RC5_CRITERIA,
                balanced=criteria_met == _RC5_CRITERIA,
            )
        )

    # Package and id stay ascending tiebreakers whatever direction was requested.
    rows.sort(key=lambda row: (row.package_name.casefold(), row.id))
    rows.sort(key=lambda row: _rc5_sort_key(sort, row), reverse=order is SortOrder.DESC)

    type_totals = defaultdict(lambda: {code: 0 for code in _RC5_TYPE_CODES})
    effort_totals = defaultdict(lambda: {band: 0 for band in _RC5_BANDS})
    for row in rows:
        counts = {value.activity_type_code: value.count for value in row.activity_types}
        for code in _RC5_TYPE_CODES:
            type_totals[row.package_id][code] += counts.get(code, 0)
        for band in _RC5_BANDS:
            effort_totals[row.package_id][band] += effort_bands[row.id][band]

    def by_package_name(package_id: int):
        return (package_names[package_id].casefold(), package_id)

    type_chart = sorted(
        (
            Rc5TypeChartPoint(
                package_id=package_id, package_name=package_names[package_id], **counts
            )
            for package_id, counts in type_totals.items()
        ),
        key=lambda point: by_package_name(point.package_id),
    )
    effort_chart = sorted(
        (
            Rc5EffortChartPoint(
                package_id=package_id, package_name=package_names[package_id], **counts
            )
            for package_id, counts in effort_totals.items()
        ),
        key=lambda point: by_package_name(point.package_id),
    )
    summary = Rc5Summary(
        itineraries=len(rows),
        packages=len(package_names),
        activities=sum(row.activity_count for row in rows),
        balanced=sum(row.balanced for row in rows),
        unbalanced=sum(not row.balanced for row in rows),
        high_effort=sum(row.high_effort for row in rows),
    )
    return Rc5Report(rows=rows, type_chart=type_chart, effort_chart=effort_chart, summary=summary)


_RC6_BANDS = (EffortLevel.LOW, EffortLevel.MEDIUM, EffortLevel.HIGH)
_RC6_VALUES = {EffortLevel.LOW: 1, EffortLevel.MEDIUM: 2, EffortLevel.HIGH: 3}
_RC6_LABELS = {
    EffortLevel.LOW: "Bajo",
    EffortLevel.MEDIUM: "Medio",
    EffortLevel.HIGH: "Alto",
}
_RC6_DONE = "done"
_RC6_TOP_ABANDONMENT = 10


def _rc6_band(level: int) -> EffortLevel:
    """Turn the activity's numeric effort level into a report band."""
    if level <= 1:
        return EffortLevel.LOW
    if level == 2:
        return EffortLevel.MEDIUM
    return EffortLevel.HIGH


@dataclass
class _Rc6Totals:
    """Counts behind a mean rating and an abandonment rate."""

    visits: int = 0
    completed: int = 0
    skipped: int = 0
    rated: int = 0
    rating_sum: int = 0

    def add(self, status: str, rating: int | None) -> None:
        """Account for one visit, counting only completed rated visits in the mean."""
        self.visits += 1
        if status == _RC6_DONE:
            self.completed += 1
            if rating is not None:
                self.rated += 1
                self.rating_sum += rating
        else:
            self.skipped += 1

    def absorb(self, other: "_Rc6Totals") -> None:
        """Add up another set of counts."""
        self.visits += other.visits
        self.completed += other.completed
        self.skipped += other.skipped
        self.rated += other.rated
        self.rating_sum += other.rating_sum

    @property
    def rating(self) -> float | None:
        """Mean rating of the completed visits, or None when none was rated."""
        return self.rating_sum / self.rated if self.rated else None

    @property
    def abandonment(self) -> float:
        """Percentage of visits the tourists skipped."""
        return self.skipped * 100 / self.visits if self.visits else 0.0


@dataclass(frozen=True)
class _Rc6Visit:
    """A visit reduced to the fields the report aggregates by."""

    tourist_id: int
    activity_id: int
    package_id: int
    effort: EffortLevel
    status: str
    rating: int | None


@dataclass(frozen=True)
class _Rc6Activity:
    """Identity of an activity in the report, including the guide who created it."""

    name: str
    package_id: int
    package_name: str
    effort: EffortLevel
    guide_id: int
    guide_name: str


def _rc6_visit_rows(
    db: Session,
    package_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[_Rc6Visit], dict[tuple[int, int], _Rc6Activity]]:
    """Read the visits in the period with their package, activity and creator details."""
    statement = (
        select(
            Visit.tourist_id,
            Visit.activity_id,
            Visit.status,
            Visit.rating,
            Itinerary.package_id,
            Package.name,
            Activity.name,
            Activity.effort_level,
            Activity.guide_id,
            User.name,
        )
        .join(Itinerary, Itinerary.id == Visit.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(Activity, Activity.id == Visit.activity_id)
        .join(User, User.id == Activity.guide_id)
    )
    if package_id is not None:
        statement = statement.where(Itinerary.package_id == package_id)
    if date_from is not None:
        statement = statement.where(Visit.assignment_date >= date_from)
    if date_to is not None:
        statement = statement.where(Visit.assignment_date <= date_to)
    statement = statement.order_by(Package.name, Activity.name, Activity.id, Visit.tourist_id)

    visits: list[_Rc6Visit] = []
    activities: dict[tuple[int, int], _Rc6Activity] = {}
    for (
        tourist_id,
        activity_id,
        status,
        rating,
        visit_package_id,
        package_name,
        activity_name,
        effort_level,
        guide_id,
        guide_name,
    ) in db.execute(statement):
        visits.append(
            _Rc6Visit(
                tourist_id=tourist_id,
                activity_id=activity_id,
                package_id=visit_package_id,
                effort=_rc6_band(effort_level),
                status=status,
                rating=rating,
            )
        )
        activities[(activity_id, visit_package_id)] = _Rc6Activity(
            name=activity_name,
            package_id=visit_package_id,
            package_name=package_name,
            effort=_rc6_band(effort_level),
            guide_id=guide_id,
            guide_name=guide_name,
        )
    return visits, activities


def _rc6_request_rows(
    db: Session,
    package_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> list[tuple[int, int, str, str]]:
    """Read modification requests with the tourist, package and their names."""
    statement = (
        select(ModificationRequest.tourist_id, Itinerary.package_id, Package.name, User.name)
        .join(Itinerary, Itinerary.id == ModificationRequest.itinerary_id)
        .join(Package, Package.id == Itinerary.package_id)
        .join(User, User.id == ModificationRequest.tourist_id)
    )
    if package_id is not None:
        statement = statement.where(Itinerary.package_id == package_id)
    if date_from is not None:
        statement = statement.where(func.date(ModificationRequest.request_date) >= date_from)
    if date_to is not None:
        statement = statement.where(func.date(ModificationRequest.request_date) <= date_to)
    statement = statement.order_by(User.name, ModificationRequest.tourist_id, Itinerary.package_id)
    return [
        (tourist_id, pkg_id, package_name, tourist_name)
        for tourist_id, pkg_id, package_name, tourist_name in db.execute(statement)
    ]


def _rc6_trend(points: list[Rc6ScatterPoint]) -> Rc6Trend | None:
    """Fit a line to the dispersion points and compute their Pearson coefficient."""
    count = len(points)
    if count < 2:
        return None
    mean_x = sum(point.effort_value for point in points) / count
    mean_y = sum(point.rating for point in points) / count
    variance_x = sum((point.effort_value - mean_x) ** 2 for point in points)
    if variance_x == 0:
        return None
    covariance = sum((point.effort_value - mean_x) * (point.rating - mean_y) for point in points)
    slope = covariance / variance_x
    intercept = mean_y - slope * mean_x
    variance_y = sum((point.rating - mean_y) ** 2 for point in points)
    correlation = covariance / sqrt(variance_x * variance_y) if variance_y else None
    return Rc6Trend(
        slope=slope,
        intercept=intercept,
        correlation=correlation,
        from_=(1, intercept + slope),
        to=(3, intercept + slope * 3),
    )


def _rc6_abandonment_sort_key(sort: Rc6AbandonmentSortColumn, row: Rc6AbandonmentRow):
    """Return the comparable value of an abandonment row for the requested sort."""
    if sort is Rc6AbandonmentSortColumn.ACTIVITY_NAME:
        return (row.activity_name.casefold(), row.activity_id, row.package_id)
    if sort is Rc6AbandonmentSortColumn.GUIDE:
        return (
            row.guide_name.casefold(),
            row.guide_id,
            row.activity_name.casefold(),
            row.activity_id,
            row.package_id,
        )
    if sort is Rc6AbandonmentSortColumn.PACKAGE:
        return (
            row.package_name.casefold(),
            row.package_id,
            row.activity_name.casefold(),
            row.activity_id,
        )
    if sort is Rc6AbandonmentSortColumn.EFFORT:
        return (_RC6_VALUES[row.effort], row.activity_name.casefold(), row.activity_id)
    if sort is Rc6AbandonmentSortColumn.VISITS:
        return (row.visits, row.activity_name.casefold(), row.activity_id, row.package_id)
    if sort is Rc6AbandonmentSortColumn.SKIPPED:
        return (row.skipped, row.activity_name.casefold(), row.activity_id, row.package_id)
    return (row.abandonment, row.activity_name.casefold(), row.activity_id, row.package_id)


def _rc6_requester_sort_key(sort: Rc6RequesterSortColumn, row: Rc6RequesterRow):
    """Return the comparable value of a requester row for the requested sort."""
    if sort is Rc6RequesterSortColumn.TOURIST:
        return (
            row.tourist_name.casefold(),
            row.tourist_id,
            row.group_name.casefold(),
            row.group_id,
            row.package_name.casefold(),
            row.package_id,
        )
    if sort is Rc6RequesterSortColumn.GROUP:
        return (
            row.group_name.casefold(),
            row.group_id,
            row.tourist_name.casefold(),
            row.tourist_id,
            row.package_name.casefold(),
            row.package_id,
        )
    if sort is Rc6RequesterSortColumn.PACKAGE:
        return (
            row.package_name.casefold(),
            row.package_id,
            row.tourist_name.casefold(),
            row.tourist_id,
            row.group_name.casefold(),
            row.group_id,
        )
    if sort is Rc6RequesterSortColumn.REQUESTS:
        return (row.requests, row.tourist_name.casefold(), row.tourist_id, row.group_id)
    if sort is Rc6RequesterSortColumn.RATING:
        return (
            row.rating if row.rating is not None else -1,
            row.tourist_name.casefold(),
            row.tourist_id,
            row.group_id,
        )
    if sort is Rc6RequesterSortColumn.GROUP_RATING:
        return (
            row.group_rating if row.group_rating is not None else -1,
            row.tourist_name.casefold(),
            row.tourist_id,
            row.group_id,
        )
    return (
        row.difference if row.difference is not None else -99,
        row.tourist_name.casefold(),
        row.tourist_id,
        row.group_id,
    )


def rc6_effort_and_rating(
    db: Session,
    package_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    abandonment_sort: Rc6AbandonmentSortColumn = Rc6AbandonmentSortColumn.ABANDONMENT,
    abandonment_order: SortOrder = SortOrder.DESC,
    requesters_sort: Rc6RequesterSortColumn = Rc6RequesterSortColumn.TOURIST,
    requesters_order: SortOrder = SortOrder.ASC,
) -> Rc6Report:
    """RC-6: correlate effort with ratings, rank abandonment and compare requesters."""
    visits, activities = _rc6_visit_rows(db, package_id, date_from, date_to)

    totals = _Rc6Totals()
    by_package_effort: dict[tuple[int, EffortLevel], _Rc6Totals] = defaultdict(_Rc6Totals)
    by_activity: dict[tuple[int, int], _Rc6Totals] = defaultdict(_Rc6Totals)
    by_effort: dict[EffortLevel, _Rc6Totals] = defaultdict(_Rc6Totals)
    by_tourist_package: dict[tuple[int, int], _Rc6Totals] = defaultdict(_Rc6Totals)
    for visit in visits:
        for accumulator in (
            totals,
            by_package_effort[(visit.package_id, visit.effort)],
            by_activity[(visit.activity_id, visit.package_id)],
            by_effort[visit.effort],
            by_tourist_package[(visit.tourist_id, visit.package_id)],
        ):
            accumulator.add(visit.status, visit.rating)

    package_names = {activity.package_id: activity.package_name for activity in activities.values()}

    # Dispersion: one point per package and effort band, only where there is a rating
    scatter = [
        Rc6ScatterPoint(
            package_id=package_id,
            package_name=package_names[package_id],
            effort=effort,
            effort_value=_RC6_VALUES[effort],
            visits=counts.visits,
            rated=counts.rated,
            rating=counts.rating,
        )
        for (package_id, effort), counts in by_package_effort.items()
        if counts.rated
    ]
    scatter.sort(
        key=lambda point: (point.package_name.casefold(), point.package_id, point.effort_value)
    )
    trend = _rc6_trend(scatter)

    # Grouped bars: one row per package with a rating, leaving unrated bands empty
    rated_packages = {
        package_id for (package_id, _), counts in by_package_effort.items() if counts.rated
    }
    package_chart = [
        Rc6PackagePoint(
            package_id=package_id,
            package_name=package_names[package_id],
            **{
                band.value: by_package_effort[(package_id, band)].rating
                if (package_id, band) in by_package_effort
                else None
                for band in _RC6_BANDS
            },
        )
        for package_id in rated_packages
    ]
    package_chart.sort(key=lambda point: (point.package_name.casefold(), point.package_id))

    effort_summary = [
        Rc6EffortSummary(
            effort=band,
            label=_RC6_LABELS[band],
            visits=by_effort[band].visits,
            rated=by_effort[band].rated,
            rating=by_effort[band].rating,
            abandonment=by_effort[band].abandonment,
        )
        for band in _RC6_BANDS
    ]

    # Top abandoned activities: an activity shared by two packages gets one row per package
    abandonment = [
        Rc6AbandonmentRow(
            id=f"{activity_id}-{package_id}",
            activity_id=activity_id,
            activity_name=activities[(activity_id, package_id)].name,
            effort=activities[(activity_id, package_id)].effort,
            package_id=package_id,
            package_name=package_names[package_id],
            guide_id=activities[(activity_id, package_id)].guide_id,
            guide_name=activities[(activity_id, package_id)].guide_name,
            visits=counts.visits,
            completed=counts.completed,
            skipped=counts.skipped,
            abandonment=counts.abandonment,
            rating=counts.rating,
        )
        for (activity_id, package_id), counts in by_activity.items()
    ]
    # The top ten is always the ten highest abandonment rates; the requested sort only
    # changes the display order of those ten rows.
    abandonment.sort(
        key=lambda row: (
            -row.abandonment,
            -row.visits,
            row.activity_name.casefold(),
            row.activity_id,
            row.package_id,
        )
    )
    abandonment = abandonment[:_RC6_TOP_ABANDONMENT]
    abandonment.sort(
        key=lambda row: _rc6_abandonment_sort_key(abandonment_sort, row),
        reverse=abandonment_order is SortOrder.DESC,
    )

    # A requester is compared with each of their groups, in the package of the request.
    # Travel groups are N:M with tourists and have no package of their own: the package
    # is fixed by the request and by the visits of the members' assignments.
    requests = _rc6_request_rows(db, package_id, date_from, date_to)
    request_counts: dict[tuple[int, int], int] = defaultdict(int)
    request_names: dict[tuple[int, int], tuple[str, str]] = {}
    for tourist_id, request_package_id, package_name, tourist_name in requests:
        key = (tourist_id, request_package_id)
        request_counts[key] += 1
        if key not in request_names:
            package_names[request_package_id] = package_name
            request_names[key] = (tourist_name, package_name)

    groups_by_tourist: dict[int, list[int]] = defaultdict(list)
    members_by_group: dict[int, set[int]] = defaultdict(set)
    group_names: dict[int, str] = {}
    if request_counts:
        for group_id, tourist_id in db.execute(
            select(Membership.travel_group_id, Membership.tourist_id)
        ):
            groups_by_tourist[tourist_id].append(group_id)
            members_by_group[group_id].add(tourist_id)
        group_names = {
            group_id: name
            for group_id, name in db.execute(select(TravelGroup.id, TravelGroup.name))
        }

    requesters = []
    for (tourist_id, request_package_id), count in request_counts.items():
        tourist_name, package_name = request_names[(tourist_id, request_package_id)]
        own = by_tourist_package.get((tourist_id, request_package_id), _Rc6Totals())
        # A requester without a travel group has no comparison row, but still counts in
        # the summary; the table only shows requesters that can be compared with a group.
        for group_id in sorted(groups_by_tourist.get(tourist_id, [])):
            group = _Rc6Totals()
            for member_id in members_by_group[group_id]:
                if member_id == tourist_id:
                    continue
                member = by_tourist_package.get((member_id, request_package_id))
                if member is not None:
                    group.absorb(member)
            requesters.append(
                Rc6RequesterRow(
                    id=f"{tourist_id}-{group_id}-{request_package_id}",
                    tourist_id=tourist_id,
                    tourist_name=tourist_name,
                    group_id=group_id,
                    group_name=group_names[group_id],
                    package_id=request_package_id,
                    package_name=package_name,
                    requests=count,
                    visits=own.visits,
                    rated=own.rated,
                    rating=own.rating,
                    group_rating=group.rating,
                    difference=(
                        own.rating - group.rating
                        if own.rating is not None and group.rating is not None
                        else None
                    ),
                )
            )
    requesters.sort(
        key=lambda row: _rc6_requester_sort_key(requesters_sort, row),
        reverse=requesters_order is SortOrder.DESC,
    )

    summary = Rc6Summary(
        packages=len(
            {visit.package_id for visit in visits}
            | {request_package_id for _, request_package_id, _, _ in requests}
        ),
        activities=len({visit.activity_id for visit in visits}),
        visits=totals.visits,
        completed=totals.completed,
        skipped=totals.skipped,
        rated=totals.rated,
        rating=totals.rating,
        abandonment=totals.abandonment,
        requesters=len({tourist_id for tourist_id, _ in request_counts}),
        requests=len(requests),
    )
    return Rc6Report(
        scatter=scatter,
        package_chart=package_chart,
        effort_summary=effort_summary,
        abandonment=abandonment,
        requesters=requesters,
        trend=trend,
        summary=summary,
    )
