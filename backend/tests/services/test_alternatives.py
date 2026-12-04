"""Tests for the alternatives to an activity that can't take place (RF-33)."""

from math import degrees

import pytest

from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.status import ReviewStatus
from app.schemas.user import GuideCreate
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
    }


def _find(db_session, world, activity, minutes, origin="A"):
    origin_id = world["attractions"][origin].id
    return AlternativesService().find(db_session, origin_id, activity, minutes)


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


def test_another_activity_where_the_group_is_needs_no_travel(db_session, world):
    original = world["add"]("Museum A", "A")
    next_door = world["add"]("Gallery A", "A")

    [alternative] = _find(db_session, world, original, minutes=60)

    assert alternative.activity.id == next_door.id
    assert alternative.quickest.legs == ()


def test_alternatives_reached_sooner_come_first(db_session, world):
    original = world["add"]("Museum A", "A")
    at_c = world["add"]("Gallery C", "C")  # 794 s: taxi to B and back on foot
    at_b = world["add"]("Gallery B", "B")  # 594 s by taxi

    alternatives = _find(db_session, world, original, minutes=120)

    assert [alternative.activity.id for alternative in alternatives] == [at_b.id, at_c.id]


def test_activities_out_of_reach_are_not_proposed(db_session, world):
    original = world["add"]("Museum A", "A")
    world["add"]("Gallery far away", "FAR")

    assert _find(db_session, world, original, minutes=10_000) == []
