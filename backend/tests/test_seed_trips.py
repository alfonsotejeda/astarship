"""Tests for the itineraries and trips seeded over the starting catalog of Cuba."""

from collections import Counter
from math import cos, hypot, radians

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.itinerary import Itinerary
from app.models.package import Package
from app.models.status import ItineraryStatus
from app.models.user.admin import Admin
from app.models.user.user import User
from app.services import catalog as catalog_service
from app.services.itinerary_generator import category_quotas, type_quotas
from scripts import seed_catalog, seed_trips
from scripts.seed_catalog import CITIES
from scripts.seed_trips import MANAGER_EMAIL
from scripts.trips_data import GROUPS, HEMINGWAY, NEW_CITIES, PENDING_BOOKINGS, PLACES, ROUTES

ALL_CITIES = [*CITIES, *NEW_CITIES]
NEW_PLACES = [*PLACES, *(place for city in NEW_CITIES for place in city.places)]

PLANS = {
    plan.name: plan
    for place in [*NEW_PLACES, *(place for city in CITIES for place in city.places)]
    for plan in place.activities
}


@pytest.fixture
def catalog(db_session: Session) -> Session:
    """A database with an admin and the starting catalog, as production has before the trips."""
    user = User(name="Admin", email="admin@astarship.dev", password_hash="x")
    db_session.add(user)
    db_session.flush()
    db_session.add(Admin(id=user.id))
    db_session.commit()
    seed_catalog.seed(db_session)
    return db_session


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


@pytest.mark.parametrize("place", NEW_PLACES, ids=lambda place: place.name)
def test_every_place_lies_near_its_city(place):
    """Each address ends with its city, and the coordinates are near its center."""
    city = next(city for city in ALL_CITIES if place.address.endswith(city.destination))
    north = (place.latitude - city.center[0]) * 111.2
    east = (place.longitude - city.center[1]) * 111.2 * cos(radians(place.latitude))
    assert hypot(north, east) <= max(city.radius_km, 20)


@pytest.mark.parametrize("city", NEW_CITIES, ids=lambda city: city.destination)
def test_every_new_city_can_fill_a_balanced_itinerary(city):
    """As in the catalog: the generator's defaults need 3 visits, 3 excursions, 2 workshops."""
    plans = [plan for place in city.places for plan in place.activities]
    assert {plan.category for plan in plans} == set(city.categories)
    counts = Counter(plan.activity_type for plan in plans)
    assert counts["visita"] >= 3 and counts["excursion"] >= 3 and counts["taller"] >= 2, counts


def test_no_tourist_has_two_itineraries_of_a_package():
    """RN-04, counting the bookings that are still pending."""
    pairs = [(trip.tourist, route.package) for route in ROUTES for trip in route.trips]
    pairs += [(name, package) for name, package, _ in PENDING_BOOKINGS]
    assert len(pairs) == len(set(pairs))


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: f"{route.package}-{len(route.stops)}")
def test_every_route_is_balanced_and_fits_its_days(route):
    """The stops meet the percentages asked for, in order and without overlapping."""
    plans = [PLANS[name] for _, _, name in route.stops]
    types = Counter(plan.activity_type for plan in plans)
    categories = Counter(plan.category for plan in plans)
    assert sum(route.types.values()) == sum(route.categories.values()) == 100

    class Share:
        def __init__(self, key, value):
            self.activity_type_code = self.category_id = key
            self.value = value

    assert type_quotas([Share(*item) for item in route.types.items()], len(plans)) == types
    wanted = category_quotas([Share(*item) for item in route.categories.items()], len(plans))
    assert wanted == categories

    for (day, start, name), (next_day, next_start, _) in zip(
        route.stops, route.stops[1:], strict=False
    ):
        assert next_day in (day, day + 1)
        if next_day == day:
            end = start.hour * 60 + start.minute + PLANS[name].minutes
            assert end <= next_start.hour * 60 + next_start.minute, name
    for trip in route.trips:
        assert len(trip.stops) == len(route.stops)


def test_seed_fills_the_tourist_catalogue(catalog):
    """Every package is offered once its itineraries are approved (RN-09)."""
    assert catalog_service.list_catalog_packages(catalog) == []

    message = seed_trips.seed(catalog)

    assert message == f"Trips of Cuba seeded: {len(ROUTES)} itineraries."
    offered = {package.name: package for package in catalog_service.list_catalog_packages(catalog)}
    assert set(offered) == {city.package for city in ALL_CITIES} | {HEMINGWAY[0]}
    assert all(package.rating is not None for package in offered.values())
    statuses = Counter(catalog.scalars(select(Itinerary.status)))
    assert statuses == Counter(route.status for route in ROUTES)
    assert statuses[ItineraryStatus.VALIDATED] and statuses[ItineraryStatus.PENDING]
    assert _count(catalog, Assignment) == sum(len(route.trips) for route in ROUTES)


def test_seed_twice_changes_nothing(catalog):
    seed_trips.seed(catalog)
    before = [_count(catalog, model) for model in (User, Activity, Package, Itinerary)]

    assert seed_trips.seed(catalog) == "Trips already seeded; nothing to do."
    assert [_count(catalog, model) for model in (User, Activity, Package, Itinerary)] == before


def test_seed_without_the_catalog_adds_nothing(db_session):
    assert "catalog has to be there" in seed_trips.seed(db_session)
    assert _count(db_session, User) == 0


def test_seed_leaves_out_what_an_admin_removed(catalog):
    """Without the package or one of the activities, only those itineraries are missing."""
    catalog.execute(Package.__table__.delete().where(Package.destination == "Trinidad"))
    catalog.execute(Activity.__table__.delete().where(Activity.name == "Helado en Coppelia"))
    catalog.commit()

    seed_trips.seed(catalog)

    assert _count(catalog, Itinerary) == len(ROUTES) - 4


def test_no_one_can_log_in_as_the_seeded_people(catalog):
    existing = set(catalog.scalars(select(User.id)))
    seed_trips.seed(catalog)

    people = [user for user in catalog.scalars(select(User)) if user.id not in existing]
    assert len(people) == 3 + sum(len(members) for members in GROUPS.values())
    assert MANAGER_EMAIL in {user.email for user in people}
    for user in people:
        for guess in ("", "astarship123", user.email):
            assert not verify_password(guess, user.password_hash)
