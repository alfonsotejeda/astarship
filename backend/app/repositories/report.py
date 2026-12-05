"""Report repository: SQLAlchemy data access for RC-1 to RC-6."""

from datetime import date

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
from app.models.status import ItineraryStatus
from app.models.travel_group import TravelGroup
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.report import Rc1SortColumn, Rc2SortColumn, Rc4SortColumn, SortOrder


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


class ReportRepository:
    """Data access for the RC-1 to RC-6 analytical reports."""

    def __init__(self, db: Session) -> None:
        """Store the session used for report queries."""
        self.db = db

    def list_itineraries(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
        sort: Rc1SortColumn,
        order: SortOrder,
    ) -> list[tuple]:
        """Return RC-1 itinerary rows with package name and creator name."""
        column = _rc1_sort_column(sort)
        statement = _rc1_filter(
            select(Itinerary, Package.name, User.name)
            .join(Package, Package.id == Itinerary.package_id)
            .join(User, User.id == Itinerary.guide_id),
            package_id,
            date_from,
            date_to,
        ).order_by(column.asc() if order is SortOrder.ASC else column.desc(), Itinerary.id)
        return list(self.db.execute(statement).all())

    def list_rc1_type_params(self, itinerary_ids: list[int]) -> list[tuple]:
        """Return RC-1 type proportion rows for the given itineraries."""
        if not itinerary_ids:
            return []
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
        return list(self.db.execute(statement).all())

    def list_rc1_category_params(self, itinerary_ids: list[int]) -> list[tuple]:
        """Return RC-1 category proportion rows for the given itineraries."""
        if not itinerary_ids:
            return []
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
        return list(self.db.execute(statement).all())

    def list_rc1_chart(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-1 chart rows grouped by creator and status."""
        statement = _rc1_filter(
            select(Itinerary.guide_id, User.name, Itinerary.status, func.count(Itinerary.id))
            .join(User, User.id == Itinerary.guide_id)
            .group_by(Itinerary.guide_id, User.name, Itinerary.status)
            .order_by(User.name, Itinerary.guide_id, Itinerary.status),
            package_id,
            date_from,
            date_to,
        )
        return list(self.db.execute(statement).all())

    def list_activity_uses(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
        sort: Rc2SortColumn,
        order: SortOrder,
    ) -> list[tuple]:
        """Return RC-2 aggregated activity usage rows."""
        column = _rc2_sort_column(sort)
        statement = _rc2_filter(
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
        return list(self.db.execute(statement).all())

    def count_final_itineraries(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> int:
        """Return the number of final itineraries matching RC-2 filters."""
        statement = _rc2_filter(select(func.count(Itinerary.id)), package_id, date_from, date_to)
        return self.db.scalar(statement) or 0

    def list_validation_rows(
        self,
        reviewer_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-3 guide validation rows matching the filters."""
        creator = aliased(User)
        reviewer = aliased(User)
        statement = (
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
            statement = statement.where(ItineraryValidation.guide_id == reviewer_id)
        if date_from is not None:
            statement = statement.where(
                func.date(ItineraryValidation.validation_date) >= date_from
            )
        if date_to is not None:
            statement = statement.where(func.date(ItineraryValidation.validation_date) <= date_to)
        return list(self.db.execute(statement).all())

    def list_approval_rows(
        self,
        reviewer_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-3 manager approval rows matching the filters."""
        creator = aliased(User)
        reviewer = aliased(User)
        statement = (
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
            statement = statement.where(ItineraryApproval.manager_id == reviewer_id)
        if date_from is not None:
            statement = statement.where(func.date(ItineraryApproval.approval_date) >= date_from)
        if date_to is not None:
            statement = statement.where(func.date(ItineraryApproval.approval_date) <= date_to)
        return list(self.db.execute(statement).all())

    def list_reviewer_options(self) -> list[tuple]:
        """Return guides and managers that have made at least one review."""
        reviewer_ids = set(self.db.scalars(select(ItineraryValidation.guide_id).distinct()))
        reviewer_ids.update(self.db.scalars(select(ItineraryApproval.manager_id).distinct()))
        if not reviewer_ids:
            return []
        statement = (
            select(User.id, User.name)
            .where(User.id.in_(reviewer_ids))
            .order_by(func.lower(User.name), User.id)
        )
        return list(self.db.execute(statement).all())

    @staticmethod
    def rc4_group_options_statement() -> Select:
        """Build the RC-4 group options query.

        The query uses GROUP BY so PostgreSQL accepts the case-insensitive ORDER BY.
        """
        return (
            select(TravelGroup.id, TravelGroup.name)
            .join(Membership, Membership.travel_group_id == TravelGroup.id)
            .join(Visit, Visit.tourist_id == Membership.tourist_id)
            .group_by(TravelGroup.id, TravelGroup.name)
            .order_by(func.lower(TravelGroup.name), TravelGroup.id)
        )

    def list_rc4_activity_rows(
        self,
        itinerary_id: int | None,
        group_id: int | None,
        sort: Rc4SortColumn,
        order: SortOrder,
    ) -> list[tuple]:
        """Return RC-4 aggregated activity rows for the selected filters."""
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

        statement = _rc4_filter(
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
        return list(self.db.execute(statement).all())

    def count_rc4_tourists(self, itinerary_id: int | None, group_id: int | None) -> int:
        """Return the number of distinct tourists in the RC-4 selection."""
        statement = _rc4_filter(
            select(func.count(distinct(Visit.tourist_id))), itinerary_id, group_id
        )
        return self.db.scalar(statement) or 0

    def list_rc4_itinerary_options(self) -> list[tuple]:
        """Return itineraries that have at least one visit."""
        statement = (
            select(Itinerary.id, Package.name)
            .join(Package, Package.id == Itinerary.package_id)
            .join(Visit, Visit.itinerary_id == Itinerary.id)
            .distinct()
            .order_by(Itinerary.id.desc())
        )
        return list(self.db.execute(statement).all())

    def list_rc4_group_options(self) -> list[tuple]:
        """Return travel groups that have at least one visit."""
        return list(self.db.execute(self.rc4_group_options_statement()).all())

    def list_rc5_itineraries(
        self,
        itinerary_set: str,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-5 itinerary rows with package names for the selected set."""
        statement = select(Itinerary, Package.name).join(
            Package, Package.id == Itinerary.package_id
        )
        if itinerary_set == "assigned":
            statement = statement.join(
                Assignment, Assignment.itinerary_id == Itinerary.id
            ).distinct()
        elif itinerary_set:
            statement = statement.where(Itinerary.status == ItineraryStatus(itinerary_set))
        if date_from is not None:
            statement = statement.where(Itinerary.creation_date >= date_from)
        if date_to is not None:
            statement = statement.where(Itinerary.creation_date <= date_to)
        return list(self.db.execute(statement.order_by(Package.name, Itinerary.id)).all())

    def list_rc5_stops(self, itinerary_ids: list[int]) -> list[tuple]:
        """Return RC-5 activity stop rows for the given itineraries."""
        if not itinerary_ids:
            return []
        statement = (
            select(
                ItineraryComposition.itinerary_id,
                Activity.activity_type_code,
                Activity.category_id,
                Activity.effort_level,
                ItineraryComposition.start_time,
            )
            .join(Activity, Activity.id == ItineraryComposition.activity_id)
            .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
        )
        return list(self.db.execute(statement).all())

    def list_rc5_assigned_itinerary_ids(self, itinerary_ids: list[int]) -> set[int]:
        """Return itinerary ids that have at least one assignment."""
        if not itinerary_ids:
            return set()
        rows = self.db.execute(
            select(Assignment.itinerary_id)
            .where(Assignment.itinerary_id.in_(itinerary_ids))
            .distinct()
        )
        return {itinerary_id for (itinerary_id,) in rows}

    def list_rc5_type_params(self, itinerary_ids: list[int]) -> list[tuple]:
        """Return RC-5 type proportion rows for the given itineraries."""
        if not itinerary_ids:
            return []
        statement = select(
            ProportionType.itinerary_id,
            ProportionType.activity_type_code,
            ProportionType.value,
        ).where(ProportionType.itinerary_id.in_(itinerary_ids))
        return list(self.db.execute(statement).all())

    def list_rc5_category_params(self, itinerary_ids: list[int]) -> list[tuple]:
        """Return RC-5 category proportion rows for the given itineraries."""
        if not itinerary_ids:
            return []
        statement = select(
            ProportionCategory.itinerary_id,
            ProportionCategory.category_id,
            ProportionCategory.value,
        ).where(ProportionCategory.itinerary_id.in_(itinerary_ids))
        return list(self.db.execute(statement).all())

    def list_rc5_coverage(self, package_ids: set[int]) -> list[tuple]:
        """Return package-category coverage rows for the given packages."""
        if not package_ids:
            return []
        statement = select(Coverage.package_id, Coverage.category_id).where(
            Coverage.package_id.in_(package_ids)
        )
        return list(self.db.execute(statement).all())

    def list_rc5_activity_types(self) -> list[tuple]:
        """Return all activity type code/name pairs."""
        return list(self.db.execute(select(ActivityType.code, ActivityType.name)).all())

    def list_rc6_visit_rows(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-6 visit rows with package, activity and creator details."""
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
        statement = statement.order_by(
            Package.name, Activity.name, Activity.id, Visit.tourist_id
        )
        return list(self.db.execute(statement).all())

    def list_rc6_request_rows(
        self,
        package_id: int | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[tuple]:
        """Return RC-6 modification request rows with tourist and package names."""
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
        statement = statement.order_by(
            User.name, ModificationRequest.tourist_id, Itinerary.package_id
        )
        return list(self.db.execute(statement).all())

    def list_memberships(self) -> list[tuple]:
        """Return travel group membership pairs."""
        statement = select(Membership.travel_group_id, Membership.tourist_id)
        return list(self.db.execute(statement).all())

    def list_group_names(self) -> list[tuple]:
        """Return travel group id/name pairs."""
        return list(self.db.execute(select(TravelGroup.id, TravelGroup.name)).all())
