"""Tests for the itinerary service."""

from datetime import date, time

import pytest
from sqlalchemy import event, select

from app.models.activity_type import ActivityType
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary_composition import ItineraryComposition
from app.models.proportion_type import ProportionType
from app.models.status import AssignmentStatus, ItineraryStatus
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate, ItineraryUpdate
from app.schemas.user import AdminCreate, GuideCreate, TouristCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import package as package_service
from app.services import user as user_service


@pytest.fixture
def owners(itinerary_owners):
    return itinerary_owners


def test_create_itinerary_persists_it(db_session, owners):
    data = ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=2, **owners)

    itinerary = itinerary_service.create_itinerary(db_session, data)

    assert itinerary.id is not None
    assert itinerary.creation_date == date(2026, 1, 1)
    assert itinerary.activity_count == 2
    assert itinerary.status is ItineraryStatus.PENDING
    assert itinerary.package_id == owners["package_id"]
    assert itinerary.guide_id == owners["guide_id"]


def test_get_itinerary_returns_none_when_missing(db_session):
    assert itinerary_service.get_itinerary(db_session, 999) is None


def test_update_itinerary_applies_partial_changes(db_session, owners):
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=2, **owners),
    )

    updated = itinerary_service.update_itinerary(
        db_session, itinerary, ItineraryUpdate(activity_count=3)
    )

    assert updated.activity_count == 3
    assert updated.creation_date == date(2026, 1, 1)
    assert updated.status is ItineraryStatus.PENDING


def test_delete_itinerary_removes_it(db_session, owners):
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=1, **owners),
    )

    itinerary_service.delete_itinerary(db_session, itinerary)

    assert itinerary_service.get_itinerary(db_session, itinerary.id) is None


def test_deleting_package_removes_its_itineraries(db_session, owners):
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=1, **owners),
    )
    package = package_service.get_package(db_session, owners["package_id"])

    package_service.delete_package(db_session, package)

    assert itinerary_service.get_itinerary(db_session, itinerary.id) is None


@pytest.fixture
def reviewer_id(db_session, owners):
    """Id of a guide that can validate the itineraries of the owners' package."""
    reviewer = user_service.create_user(
        db_session,
        GuideCreate(
            name="Ana", role="guide", email="ana@example.com", password="x", specialty="Nature"
        ),
    )
    authorization_service.create_authorization(
        db_session, owners["package_id"], reviewer.id, AuthorizationUpsert(can_validate=True)
    )
    return reviewer.id


def _create_with_status(db_session, owners, status, creation_date=date(2026, 1, 1)) -> int:
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=creation_date, activity_count=2, **owners),
    )
    itinerary.status = status
    if status is ItineraryStatus.PENDING:
        itinerary.submitted_date = creation_date
    db_session.commit()
    return itinerary.id


def test_list_pending_for_guide_returns_the_pending_ones_oldest_first(
    db_session, owners, reviewer_id
):
    newer = _create_with_status(db_session, owners, ItineraryStatus.PENDING, date(2026, 2, 1))
    older = _create_with_status(db_session, owners, ItineraryStatus.PENDING, date(2026, 1, 1))
    _create_with_status(db_session, owners, ItineraryStatus.VALIDATED)

    queue = itinerary_service.list_pending_for_guide(db_session, reviewer_id)

    assert [itinerary.id for itinerary in queue] == [older, newer]


def test_list_pending_for_guide_skips_their_own_itineraries(db_session, owners):
    authorization = authorization_service.get_authorization(
        db_session, owners["package_id"], owners["guide_id"]
    )
    authorization.can_validate = True
    db_session.commit()
    _create_with_status(db_session, owners, ItineraryStatus.PENDING)

    assert itinerary_service.list_pending_for_guide(db_session, owners["guide_id"]) == []


def test_list_pending_for_guide_needs_can_validate(db_session, owners, reviewer_id):
    authorization = authorization_service.get_authorization(
        db_session, owners["package_id"], reviewer_id
    )
    authorization.can_validate = False
    db_session.commit()
    _create_with_status(db_session, owners, ItineraryStatus.PENDING)

    assert itinerary_service.list_pending_for_guide(db_session, reviewer_id) == []


def test_list_validated_returns_the_validated_ones(db_session, owners):
    validated = _create_with_status(db_session, owners, ItineraryStatus.VALIDATED)
    for status in (ItineraryStatus.PENDING, ItineraryStatus.APPROVED, ItineraryStatus.REJECTED):
        _create_with_status(db_session, owners, status)

    queue = itinerary_service.list_validated(db_session)

    assert [itinerary.id for itinerary in queue] == [validated]


def _add_stop(db_session, itinerary_id, activity, day, order, start_time):
    db_session.add(
        ItineraryComposition(
            itinerary_id=itinerary_id,
            activity_id=activity.id,
            day=day,
            order=order,
            start_time=start_time,
        )
    )
    db_session.commit()


def test_list_days_groups_the_stops_by_day_in_visiting_order(
    db_session, create_itinerary, insert_activity
):
    itinerary_id = create_itinerary(activity_count=3)
    other_id = create_itinerary(activity_count=1)
    hike, museum, concert = (insert_activity(name) for name in ("Hike", "Museum", "Concert"))
    gallery = Attraction(name="Gallery", address="Street 2", latitude=20.01, longitude=-76.0)
    db_session.add(gallery)
    db_session.flush()
    concert.attraction_id = gallery.id
    # Stored out of order on purpose: the order has to come from the query
    _add_stop(db_session, itinerary_id, concert, day=2, order=3, start_time=time(9))
    _add_stop(db_session, itinerary_id, museum, day=1, order=2, start_time=time(11, 30))
    _add_stop(db_session, itinerary_id, hike, day=1, order=1, start_time=time(9))
    _add_stop(db_session, other_id, hike, day=1, order=1, start_time=time(8))

    days = itinerary_service.list_days(db_session, itinerary_id)

    assert [(day.day, [stop.activity_name for stop in day.stops]) for day in days] == [
        (1, ["Hike", "Museum"]),
        (2, ["Concert"]),
    ]
    stop = days[1].stops[0]
    assert (stop.activity_id, stop.order, stop.start_time) == (concert.id, 3, time(9))
    assert (stop.attraction_id, stop.attraction_name) == (gallery.id, "Gallery")
    assert (stop.activity_type_code, stop.effort_level, stop.duration_minutes) == ("hike", 3, 60)


def test_list_days_is_empty_for_an_itinerary_without_stops(db_session, create_itinerary):
    assert itinerary_service.list_days(db_session, create_itinerary()) == []


def test_list_days_takes_one_query_however_many_stops(
    db_session, create_itinerary, insert_activity
):
    itinerary_id = create_itinerary(activity_count=4)
    for order in range(1, 5):
        activity = insert_activity(f"Stop {order}")
        day = 1 if order <= 2 else 2
        _add_stop(db_session, itinerary_id, activity, day, order, time(8 + order))
    db_session.expire_all()  # forget what is loaded, as a new request would

    days, queries = _counting_queries(
        db_session, lambda: itinerary_service.list_days(db_session, itinerary_id)
    )

    assert sum(len(day.stops) for day in days) == 4
    assert queries == 1


def _counting_queries(db_session, call):
    """Run the call and return its result with how many SQL statements it sent."""
    engine = db_session.get_bind()
    queries = []

    def record(*args):
        queries.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        result = call()
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return result, len(queries)


@pytest.fixture
def make_itinerary(db_session, owners, create_itinerary, insert_activity):
    """Return a function that stores an itinerary of the owners and returns it freshly loaded.

    The owners' package covers Museums and Beaches but not Nightlife. Each itinerary gets the
    proportions and stops it is given, and an assignment if `assigned_status` is set.
    """
    insert_activity("Hike")  # also stores the `hike` activity type
    db_session.add(ActivityType(code="visit", name="Visit"))
    for name in ("Museums", "Beaches", "Nightlife"):
        db_session.add(Category(name=name))
    db_session.flush()
    for name in ("Museums", "Beaches"):
        category_id = db_session.scalar(select(Category.id).where(Category.name == name))
        db_session.add(Coverage(package_id=owners["package_id"], category_id=category_id))
    admin = user_service.create_user(
        db_session, AdminCreate(name="Ada", role="admin", email="ada@example.com", password="x")
    )
    tourist = user_service.create_user(
        db_session,
        TouristCreate(name="Tom", role="tourist", email="tom@example.com", password="x", age=30),
    )

    def make(proportions=(), stops=0, assigned_status=None):
        itinerary_id = create_itinerary(activity_count=stops)
        for code, value in proportions:
            db_session.add(
                ProportionType(itinerary_id=itinerary_id, activity_type_code=code, value=value)
            )
        for order in range(1, stops + 1):
            # An activity appears once per itinerary, so each stop gets its own
            activity = insert_activity(f"Stop {itinerary_id}.{order}")
            _add_stop(db_session, itinerary_id, activity, 1, order, time(8 + order))
        if assigned_status is not None:
            db_session.add(
                Assignment(
                    itinerary_id=itinerary_id,
                    tourist_id=tourist.id,
                    admin_id=admin.id,
                    status=assigned_status,
                )
            )
        db_session.commit()
        db_session.expire_all()  # forget what is loaded, as a new request would
        return itinerary_service.get_itinerary(db_session, itinerary_id)

    return make


def test_get_detail_returns_the_names_and_parameters_of_the_itinerary(
    db_session, owners, make_itinerary
):
    # Another itinerary with its own proportions and assignment, which must not leak in
    make_itinerary(proportions=[("hike", 100)], assigned_status=AssignmentStatus.ASSIGNED)
    itinerary = make_itinerary(proportions=[("visit", 60), ("hike", 40)], stops=2)

    detail = itinerary_service.get_detail(db_session, itinerary, owners["guide_id"])

    assert (detail.package_id, detail.guide_id) == (owners["package_id"], owners["guide_id"])
    assert (detail.package_name, detail.guide_name) == ("Andes", "Gil")
    assert detail.package_categories == ["Beaches", "Museums"]
    assert [(p.activity_type_code, p.value) for p in detail.proportion_types] == [
        ("hike", 40),
        ("visit", 60),
    ]
    assert detail.assigned is False
    assert [len(day.stops) for day in detail.days] == [2]


def test_get_detail_is_mine_only_for_the_guide_who_generated_it(
    db_session, owners, reviewer_id, make_itinerary
):
    itinerary = make_itinerary()

    as_its_guide = itinerary_service.get_detail(db_session, itinerary, owners["guide_id"])
    as_another_guide = itinerary_service.get_detail(db_session, itinerary, reviewer_id)

    assert as_its_guide.is_mine is True
    assert as_another_guide.is_mine is False


@pytest.mark.parametrize("status", list(AssignmentStatus))
def test_get_detail_is_assigned_whatever_the_tourist_progress(
    db_session, owners, make_itinerary, status
):
    itinerary = make_itinerary(assigned_status=status)

    detail = itinerary_service.get_detail(db_session, itinerary, owners["guide_id"])

    assert detail.assigned is True


def test_get_detail_takes_four_queries_however_big_the_itinerary(
    db_session, owners, make_itinerary
):
    def queries_for(**contents):
        # Made right before counting: making another one expires it, and reloading it
        # would add a query of its own
        itinerary = make_itinerary(**contents)
        _, count = _counting_queries(
            db_session,
            lambda: itinerary_service.get_detail(db_session, itinerary, owners["guide_id"]),
        )
        return count

    assert queries_for() == 4
    assert (
        queries_for(
            proportions=[("hike", 50), ("visit", 50)],
            stops=5,
            assigned_status=AssignmentStatus.ASSIGNED,
        )
        == 4
    )
