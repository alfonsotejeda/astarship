"""Tests for what the itinerary screens show: the list rows and the detail (#337)."""

from datetime import UTC, date, datetime, time
from itertools import count
from types import SimpleNamespace

import pytest
from sqlalchemy import event, select

from app.models.activity_type import ActivityType
from app.models.assignment import Assignment
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.proportion_category import ProportionCategory
from app.models.proportion_type import ProportionType
from app.models.status import ApprovalResult, AssignmentStatus, ItineraryStatus
from app.models.user.user import User, UserRole
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.package import PackageCreate
from app.schemas.user import AdminCreate, GuideCreate, OperationsManagerCreate, TouristCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import itinerary_read
from app.services import package as package_service
from app.services import user as user_service

PENDING, VALIDATED = ItineraryStatus.PENDING, ItineraryStatus.VALIDATED


@pytest.fixture
def world(db_session, itinerary_owners, insert_activity):
    """The owners' package (Andes, by Gil) and someone of every role around it.

    The package covers Museums and Beaches. Ana is a guide who can validate its itineraries.
    """
    insert_activity("Seed")  # stores the `hike` type and what every activity needs
    db_session.add(ActivityType(code="visit", name="Visit"))
    for name in ("Museums", "Beaches", "Nightlife"):
        db_session.add(Category(name=name))
    db_session.flush()
    categories = {category.name: category.id for category in db_session.scalars(select(Category))}
    for name in ("Museums", "Beaches"):
        db_session.add(
            Coverage(package_id=itinerary_owners["package_id"], category_id=categories[name])
        )

    def user(schema, name, role, **extra):
        data = schema(
            name=name, role=role, email=f"{name.lower()}@example.com", password="x", **extra
        )
        return user_service.create_user(db_session, data).id

    reviewer_id = user(GuideCreate, "Ana", "guide", specialty="Nature")
    authorization_service.create_authorization(
        db_session,
        itinerary_owners["package_id"],
        reviewer_id,
        AuthorizationUpsert(can_validate=True),
    )
    world = SimpleNamespace(
        **itinerary_owners,
        reviewer_id=reviewer_id,
        manager_id=user(OperationsManagerCreate, "Mia", "operations_manager"),
        admin_id=user(AdminCreate, "Ada", "admin"),
        tourist_id=user(TouristCreate, "Tom", "tourist", age=30),
        categories=categories,
    )
    db_session.commit()
    return world


@pytest.fixture
def make(db_session, world, insert_activity):
    """Return a function that stores an itinerary of the package and returns its id.

    Each stop is (day, effort level, activity type, category); each gets its own activity.
    """
    names = count(1)

    def make_itinerary(
        stops=(),
        types=(),
        categories=(),
        activity_count=None,
        status=PENDING,
        submitted=None,
        assigned=False,
        creation_date=date(2026, 1, 1),
        guide_id=None,
        package_id=None,
    ):
        itinerary = Itinerary(
            creation_date=creation_date,
            submitted_date=submitted,
            status=status,
            activity_count=len(stops) if activity_count is None else activity_count,
            package_id=package_id or world.package_id,
            guide_id=guide_id or world.guide_id,
        )
        db_session.add(itinerary)
        db_session.flush()
        for code, value in types:
            db_session.add(
                ProportionType(itinerary_id=itinerary.id, activity_type_code=code, value=value)
            )
        for name, value in categories:
            db_session.add(
                ProportionCategory(
                    itinerary_id=itinerary.id, category_id=world.categories[name], value=value
                )
            )
        for order, (day, effort, code, category) in enumerate(stops, start=1):
            activity = insert_activity(f"Stop {next(names)}")
            activity.effort_level = effort
            activity.activity_type_code = code
            activity.category_id = world.categories[category]
            db_session.add(
                ItineraryComposition(
                    itinerary_id=itinerary.id,
                    activity_id=activity.id,
                    day=day,
                    order=order,
                    start_time=time(8 + order),
                )
            )
        if assigned:
            db_session.add(
                Assignment(
                    itinerary_id=itinerary.id,
                    tourist_id=world.tourist_id,
                    admin_id=world.admin_id,
                    status=AssignmentStatus.ASSIGNED,
                )
            )
        db_session.commit()
        return itinerary.id

    return make_itinerary


def _viewer(db_session, user_id) -> User:
    """Load the user who asks, with their role, as get_current_user does before the route."""
    user = db_session.get(User, user_id)
    assert user.role is not None
    return user


def _rows(db_session, viewer_id) -> dict[int, object]:
    """Read the list as the route does, by itinerary id."""
    itineraries = itinerary_service.list_itineraries(db_session)
    rows = itinerary_read.read_itineraries(db_session, itineraries, _viewer(db_session, viewer_id))
    return {row.id: row for row in rows}


def _detail(db_session, itinerary_id, viewer_id):
    itinerary = itinerary_service.get_itinerary(db_session, itinerary_id)
    return itinerary_read.get_detail(db_session, itinerary, _viewer(db_session, viewer_id))


STOP = (1, 1, "hike", "Museums")


# The list rows


def test_a_row_has_the_names_and_whether_it_is_assigned(db_session, world, make):
    assigned_id = make(assigned=True)
    free_id = make()

    rows = _rows(db_session, world.admin_id)

    assert (rows[free_id].package_name, rows[free_id].guide_name) == ("Andes", "Gil")
    assert (rows[assigned_id].assigned, rows[free_id].assigned) == (True, False)


def test_a_row_is_mine_only_for_the_guide_who_generated_it(db_session, world, make):
    itinerary_id = make()

    assert _rows(db_session, world.guide_id)[itinerary_id].is_mine is True
    assert _rows(db_session, world.reviewer_id)[itinerary_id].is_mine is False


def test_a_row_counts_the_effort_and_the_days_of_its_stops(db_session, world, make):
    itinerary_id = make(
        stops=[
            (1, 1, "hike", "Museums"),
            (1, 2, "hike", "Museums"),
            (2, 3, "hike", "Museums"),
            (3, 5, "visit", "Beaches"),
        ]
    )
    empty_id = make()

    rows = _rows(db_session, world.admin_id)

    assert rows[itinerary_id].effort.model_dump() == {"low": 1, "medium": 1, "high": 2}
    assert rows[itinerary_id].days == 3
    assert rows[empty_id].effort.model_dump() == {"low": 0, "medium": 0, "high": 0}
    assert rows[empty_id].days == 0


def test_a_row_has_its_proportion_types_sorted_by_type(db_session, world, make):
    make(types=[("hike", 100)])  # another itinerary's, which must not leak in
    itinerary_id = make(types=[("visit", 60), ("hike", 40)])

    row = _rows(db_session, world.admin_id)[itinerary_id]

    assert [(p.activity_type_code, p.value) for p in row.proportion_types] == [
        ("hike", 40),
        ("visit", 60),
    ]


def test_the_criteria_compare_the_stops_with_what_the_guide_asked(db_session, world, make):
    # 4 activities, half hikes and half visits, and at least half of them in Museums
    itinerary_id = make(
        stops=[
            (1, 1, "hike", "Museums"),
            (1, 1, "hike", "Museums"),
            (2, 1, "hike", "Beaches"),
            (2, 1, "visit", "Beaches"),
        ],
        types=[("hike", 50), ("visit", 50)],
        categories=[("Museums", 50)],
    )

    row = _rows(db_session, world.admin_id)[itinerary_id]
    detail = _detail(db_session, itinerary_id, world.admin_id)

    assert [(c.key, c.subject, c.target, c.actual, c.met) for c in detail.criteria] == [
        ("activity_count", None, 4, 4, True),
        ("type_proportion", "hike", 2, 3, False),
        ("type_proportion", "visit", 2, 1, False),
        ("category_coverage", "Museums", 2, 2, True),
    ]
    assert (row.criteria_met, row.criteria_total) == (2, 4)


def test_without_proportions_only_the_activity_count_is_checked(db_session, world, make):
    itinerary_id = make(stops=[STOP], activity_count=2)

    row = _rows(db_session, world.admin_id)[itinerary_id]

    assert (row.criteria_met, row.criteria_total) == (0, 1)


# What the viewer may do


def _itinerary(status=PENDING, submitted=date(2026, 1, 2), guide_id=1, package_id=10):
    return SimpleNamespace(
        status=status, submitted_date=submitted, guide_id=guide_id, package_id=package_id
    )


@pytest.mark.parametrize(
    ("itinerary", "role", "validatable", "expected"),
    [
        (_itinerary(), UserRole.GUIDE, {10}, "validate"),
        (_itinerary(guide_id=2), UserRole.GUIDE, {10}, None),  # they generated it
        (_itinerary(submitted=None), UserRole.GUIDE, {10}, None),  # still a draft
        (_itinerary(), UserRole.GUIDE, {11}, None),  # no CanValidate in its package
        (_itinerary(status=VALIDATED), UserRole.GUIDE, {10}, None),
        (_itinerary(status=VALIDATED), UserRole.OPERATIONS_MANAGER, set(), "approve"),
        (_itinerary(), UserRole.OPERATIONS_MANAGER, set(), None),
        (_itinerary(status=ItineraryStatus.APPROVED), UserRole.OPERATIONS_MANAGER, set(), None),
        (_itinerary(status=VALIDATED), UserRole.ADMIN, set(), None),
        (_itinerary(status=VALIDATED), UserRole.TOURIST, set(), None),
    ],
)
def test_review_action(itinerary, role, validatable, expected):
    assert itinerary_read.review_action(itinerary, 2, role, validatable) == expected


def test_the_list_offers_to_review_what_the_review_queue_holds(db_session, world, make):
    submitted = date(2026, 1, 2)
    make(status=PENDING, submitted=submitted)
    make(status=PENDING)  # a draft
    make(status=PENDING, submitted=submitted, guide_id=world.reviewer_id)  # the reviewer's own
    make(status=VALIDATED, submitted=submitted)
    make(status=ItineraryStatus.APPROVED, submitted=submitted)

    for viewer_id, action, queue in (
        (
            world.reviewer_id,
            "validate",
            itinerary_service.list_pending_for_guide(db_session, world.reviewer_id),
        ),
        (world.manager_id, "approve", itinerary_service.list_validated(db_session)),
    ):
        offered = {row.id for row in _rows(db_session, viewer_id).values() if row.review == action}
        assert offered == {itinerary.id for itinerary in queue}
        assert offered  # each role has something to review in this world
        assert all(row.review in (None, action) for row in _rows(db_session, viewer_id).values())


# The detail


def test_the_detail_has_the_names_and_parameters_of_the_itinerary(db_session, world, make):
    make(types=[("hike", 100)], assigned=True)  # another itinerary, which must not leak in
    itinerary_id = make(stops=[STOP, STOP], types=[("visit", 60), ("hike", 40)])

    detail = _detail(db_session, itinerary_id, world.guide_id)

    assert (detail.package_id, detail.guide_id) == (world.package_id, world.guide_id)
    assert (detail.package_name, detail.guide_name) == ("Andes", "Gil")
    assert detail.package_categories == ["Beaches", "Museums"]
    assert [(p.activity_type_code, p.value) for p in detail.proportion_types] == [
        ("hike", 40),
        ("visit", 60),
    ]
    assert (detail.is_mine, detail.assigned) == (True, False)
    assert [len(day.stops) for day in detail.days] == [2]


def test_the_detail_says_what_the_viewer_may_do(db_session, world, make):
    itinerary_id = make(status=PENDING, submitted=date(2026, 1, 2))

    assert _detail(db_session, itinerary_id, world.reviewer_id).review == "validate"
    assert _detail(db_session, itinerary_id, world.guide_id).review is None


@pytest.mark.parametrize("status", list(AssignmentStatus))
def test_the_detail_is_assigned_whatever_the_tourist_progress(db_session, world, make, status):
    itinerary_id = make(assigned=True)
    for assignment in db_session.scalars(select(Assignment)):
        assignment.status = status
    db_session.commit()

    assert _detail(db_session, itinerary_id, world.guide_id).assigned is True


def _review(db_session, world, itinerary_id, when, observations, by_manager=False):
    if by_manager:
        db_session.add(
            ItineraryApproval(
                itinerary_id=itinerary_id,
                manager_id=world.manager_id,
                approval_date=when,
                result=ApprovalResult.APPROVED,
                observations=observations,
            )
        )
    else:
        db_session.add(
            ItineraryValidation(
                itinerary_id=itinerary_id,
                guide_id=world.reviewer_id,
                validation_date=when,
                result=True,
                observations=observations,
            )
        )
    db_session.commit()


def test_the_history_shows_the_newest_other_itineraries_of_the_package(db_session, world, make):
    oldest = make(creation_date=date(2026, 1, 1))
    approved_last = make(creation_date=date(2026, 2, 1), assigned=True)
    validated_last = make(creation_date=date(2026, 2, 15))
    unreviewed = make(creation_date=date(2026, 2, 20))
    other_package = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=world.admin_id)
    )
    make(creation_date=date(2026, 3, 1), package_id=other_package.id)
    itinerary_id = make(creation_date=date(2026, 3, 1))
    _review(db_session, world, approved_last, datetime(2026, 2, 2, tzinfo=UTC), "Validated")
    _review(db_session, world, approved_last, datetime(2026, 2, 3, tzinfo=UTC), "Approved", True)
    _review(db_session, world, validated_last, datetime(2026, 2, 16, tzinfo=UTC), "Old", True)
    _review(db_session, world, validated_last, datetime(2026, 2, 17, tzinfo=UTC), "Redone")

    history = _detail(db_session, itinerary_id, world.guide_id).history

    assert [(item.itinerary_id, item.date, item.observations) for item in history] == [
        (unreviewed, date(2026, 2, 20), None),
        (validated_last, date(2026, 2, 15), "Redone"),
        (approved_last, date(2026, 2, 1), "Approved"),
    ]
    assert [item.assigned for item in history] == [False, False, True]
    assert oldest not in [item.itinerary_id for item in history]


# Queries


def _queries(db_session, call) -> int:
    """Run the call and return how many SQL statements it sent."""
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        call()
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(queries)


def _full(make, world):
    """Store an itinerary with stops, proportions of both kinds and an assignment."""
    return make(
        stops=[(1, 1, "hike", "Museums"), (2, 3, "visit", "Beaches")],
        types=[("hike", 50), ("visit", 50)],
        categories=[("Museums", 50), ("Beaches", 50)],
        assigned=True,
        submitted=date(2026, 1, 2),
    )


@pytest.mark.parametrize("who", ["reviewer_id", "manager_id", "admin_id"])
def test_the_list_takes_the_same_queries_however_many_itineraries(db_session, world, make, who):
    def queries_for_list():
        viewer = _viewer(db_session, getattr(world, who))
        itineraries = itinerary_service.list_itineraries(db_session)
        return _queries(
            db_session, lambda: itinerary_read.read_itineraries(db_session, itineraries, viewer)
        )

    _full(make, world)
    one = queries_for_list()
    for _ in range(4):
        _full(make, world)

    assert queries_for_list() == one
    assert one <= 5


def test_the_detail_takes_the_same_queries_however_big_the_itinerary(db_session, world, make):
    def queries_for(itinerary_id):
        db_session.expire_all()  # forget what is loaded, as a new request would
        viewer = _viewer(db_session, world.guide_id)
        itinerary = itinerary_service.get_itinerary(db_session, itinerary_id)
        return _queries(
            db_session, lambda: itinerary_read.get_detail(db_session, itinerary, viewer)
        )

    for _ in range(3):  # a history to show, with reviews
        _review(db_session, world, _full(make, world), datetime(2026, 2, 2, tzinfo=UTC), "Ok")

    assert queries_for(_full(make, world)) == queries_for(make())
