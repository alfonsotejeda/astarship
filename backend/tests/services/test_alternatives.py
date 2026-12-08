"""Tests for the alternatives to an activity that can't take place (RF-33)."""

from datetime import date, time
from math import degrees

import pytest

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.status import ReviewStatus
from app.schemas.user import AdminCreate, GuideCreate
from app.services import user as user_service
from app.services.alternatives import AlternativesService
from app.services.attraction_network.tariff import EARTH_RADIUS_M


@pytest.fixture
def world(db_session):
    """The example worked by hand, stored: B is 1300 m north of A, C is 1100 m north of A.

    From A, B takes 594 s by taxi ($3.95) or 1300 s walking through C ($0).
    """
    attractions = {
        name: Attraction(
            name=name,
            address="Street 1",
            latitude=23.0 + degrees(meters_north / EARTH_RADIUS_M),
            longitude=-82.0,
        )
        for name, meters_north in [("A", 0), ("B", 1300), ("C", 1100), ("FAR", 60_000)]
    }
    museums = Category(name="Museums")
    other_category = Category(name="Beaches")
    visit = ActivityType(code="visit", name="Visit")
    other_type = ActivityType(code="hike", name="Hike")
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )
    db_session.add_all([*attractions.values(), museums, other_category, visit, other_type])
    db_session.flush()

    def add(name, at, *, duration=60, status=ReviewStatus.APPROVED, category=museums, type_=visit):
        activity = Activity(
            name=name,
            effort_level=2,
            duration=duration,
            status=status,
            activity_type_code=type_.code,
            category_id=category.id,
            guide_id=guide.id,
            attraction_id=attractions[at].id,
        )
        db_session.add(activity)
        db_session.commit()
        return activity

    return {
        "attractions": attractions,
        "add": add,
        "other_category": other_category,
        "other_type": other_type,
        "guide": guide,
    }


def _find(db_session, world, activity, minutes=None, origin="A", itinerary_id=None):
    origin_id = world["attractions"][origin].id
    return AlternativesService().find(db_session, origin_id, activity, minutes, itinerary_id)


def _itinerary(db_session, world, activities):
    """Store an itinerary of the world's guide with those activities, one after another."""
    admin = user_service.create_user(
        db_session, AdminCreate(name="Owen", role="admin", email="owen@example.com", password="x")
    )
    package = Package(name="Havana", destination="Cuba", admin_id=admin.id)
    db_session.add(package)
    db_session.flush()
    itinerary = Itinerary(
        creation_date=date(2026, 1, 1),
        activity_count=len(activities),
        package_id=package.id,
        guide_id=world["guide"].id,
    )
    db_session.add(itinerary)
    db_session.flush()
    for order, activity in enumerate(activities, start=1):
        db_session.add(
            ItineraryComposition(
                itinerary_id=itinerary.id,
                activity_id=activity.id,
                day=1,
                order=order,
                start_time=time(8 + order),
            )
        )
    db_session.commit()
    return itinerary.id


def test_proposes_both_routes_when_both_arrive_in_time(db_session, world):
    original = world["add"]("Museum A", "A")
    gallery = world["add"]("Gallery B", "B")

    [alternative] = _find(db_session, world, original, minutes=90)

    assert alternative.activity.id == gallery.id
    assert alternative.quickest.seconds == pytest.approx(594)  # by taxi: 10 + 60 <= 90
    assert alternative.cheapest.cost == 0  # walking through C: 22 + 60 <= 90
    assert alternative.cheapest.seconds == pytest.approx(1300)


def test_the_cheapest_route_is_left_out_when_it_arrives_too_late(db_session, world):
    original = world["add"]("Museum A", "A")
    world["add"]("Gallery B", "B")

    [alternative] = _find(db_session, world, original, minutes=75)

    assert alternative.quickest.seconds == pytest.approx(594)  # 10 + 60 <= 75
    assert alternative.cheapest is None  # 22 + 60 > 75


def test_an_activity_not_even_the_quickest_route_reaches_in_time_is_not_proposed(db_session, world):
    original = world["add"]("Museum A", "A")
    world["add"]("Gallery B", "B")

    assert _find(db_session, world, original, minutes=65) == []  # 10 + 60 > 65


def test_only_approved_activities_of_the_same_category_and_type_are_candidates(db_session, world):
    original = world["add"]("Museum A", "A")
    candidate = world["add"]("Gallery B", "B")
    world["add"]("Pending B", "B", status=ReviewStatus.PENDING)
    world["add"]("Rejected B", "B", status=ReviewStatus.REJECTED)
    world["add"]("Beach B", "B", category=world["other_category"])
    world["add"]("Hike B", "B", type_=world["other_type"])

    alternatives = _find(db_session, world, original, minutes=120)

    assert [alternative.activity.id for alternative in alternatives] == [candidate.id]


def test_the_activity_itself_is_not_its_own_alternative(db_session, world):
    original = world["add"]("Museum A", "A")

    assert _find(db_session, world, original, minutes=120) == []


def test_activities_already_in_the_itinerary_are_not_proposed(db_session, world):
    original = world["add"]("Museum A", "A")
    planned = world["add"]("Gallery B", "B")  # the group does it later anyway
    free = world["add"]("Concert C", "C")
    itinerary_id = _itinerary(db_session, world, [original, planned])

    with_itinerary = _find(db_session, world, original, minutes=120, itinerary_id=itinerary_id)
    without = _find(db_session, world, original, minutes=120)

    assert [alternative.activity.id for alternative in with_itinerary] == [free.id]
    assert {alternative.activity.id for alternative in without} == {free.id, planned.id}


def test_another_activity_where_the_group_is_needs_no_travel(db_session, world):
    original = world["add"]("Museum A", "A")
    next_door = world["add"]("Gallery A", "A")

    [alternative] = _find(db_session, world, original, minutes=60)

    assert alternative.activity.id == next_door.id
    assert alternative.quickest.legs == ()


def test_alternatives_finished_sooner_come_first(db_session, world):
    original = world["add"]("Museum A", "A")
    at_b = world["add"]("Gallery B", "B", duration=60)  # reached sooner: 594 s + 60 min
    at_c = world["add"]("Gallery C", "C", duration=30)  # reached later: 794 s + 30 min

    alternatives = _find(db_session, world, original, minutes=120)

    assert [alternative.activity.id for alternative in alternatives] == [at_c.id, at_b.id]


def test_without_minutes_every_reachable_alternative_is_proposed(db_session, world):
    original = world["add"]("Museum A", "A")
    long_one = world["add"]("Long visit B", "B", duration=600)  # fits in no usual gap
    world["add"]("Gallery far away", "FAR")  # still out of reach

    [alternative] = _find(db_session, world, original)

    assert alternative.activity.id == long_one.id
    assert alternative.quickest.seconds == pytest.approx(594, abs=1)
    assert alternative.cheapest is not None  # with no time to run out of, both routes count


def test_activities_out_of_reach_are_not_proposed(db_session, world):
    original = world["add"]("Museum A", "A")
    world["add"]("Gallery far away", "FAR")

    assert _find(db_session, world, original, minutes=10_000) == []
