"""Tests for the guides, destinations and year of trips seeded over the first trips."""

from collections import Counter
from datetime import date, time
from math import cos, hypot, radians

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.booking import Booking
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_validation import ItineraryValidation
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.status import AssignmentStatus, ItineraryStatus
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.user import User
from app.models.visit import Visit
from app.services import catalog as catalog_service
from scripts import seed_catalog, seed_history, seed_trips
from scripts.history_data import (
    EVENING,
    GROUPS,
    GUIDES,
    GUIDES_BY_CITY,
    MORE_HAVANA,
    NEW_CITIES,
    TOURS,
)
from scripts.seed_catalog import CITIES
from scripts.trips_data import GROUPS as FIRST_GROUPS
from scripts.trips_data import NEW_CITIES as FIRST_CITIES
from scripts.trips_data import PLACES

NEW_PLACES = [*MORE_HAVANA, *(place for city in NEW_CITIES for place in city.places)]
ALL_PLANS = [
    plan
    for place in [
        *PLACES,
        *NEW_PLACES,
        *(place for city in [*CITIES, *FIRST_CITIES] for place in city.places),
    ]
    for plan in place.activities
]
PLANS = {plan.name: plan for plan in ALL_PLANS}


@pytest.fixture
def trips(db_session: Session) -> Session:
    """A database with the catalog and the first trips, as production has."""
    user = User(name="Admin", email="admin@astarship.dev", password_hash="x")
    db_session.add(user)
    db_session.flush()
    db_session.add(Admin(id=user.id))
    db_session.commit()
    seed_catalog.seed(db_session)
    seed_trips.seed(db_session)
    return db_session


@pytest.fixture
def guides_password(monkeypatch):
    """Return a function that sets SEED_GUIDES_PASSWORD."""

    def set_password(value: str | None) -> None:
        monkeypatch.setattr(get_settings(), "seed_guides_password", value)

    return set_password


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


@pytest.mark.parametrize("place", NEW_PLACES, ids=lambda place: place.name)
def test_every_place_lies_near_its_city(place):
    city = next(city for city in [*CITIES, *NEW_CITIES] if place.address.endswith(city.destination))
    north = (place.latitude - city.center[0]) * 111.2
    east = (place.longitude - city.center[1]) * 111.2 * cos(radians(place.latitude))
    assert hypot(north, east) <= max(city.radius_km, 20)


@pytest.mark.parametrize("city", NEW_CITIES, ids=lambda city: city.destination)
def test_every_new_city_can_fill_a_balanced_itinerary(city):
    plans = [plan for place in city.places for plan in place.activities]
    assert {plan.category for plan in plans} == set(city.categories)
    counts = Counter(plan.activity_type for plan in plans)
    assert counts["visita"] >= 3 and counts["excursion"] >= 3 and counts["taller"] >= 2, counts


def test_names_are_unique():
    """The tours find their activities by name, and the emails come from the names."""
    assert len(ALL_PLANS) == len(PLANS)
    assert set(PLANS) >= EVENING
    people = [name for _, members in GROUPS.values() for name in members]
    people += [name for members in FIRST_GROUPS.values() for name in members]
    assert len(people) == len(set(people))


@pytest.mark.parametrize("tour", TOURS, ids=lambda tour: f"{tour.package}-{tour.created_days_ago}")
def test_every_tour_fits_its_days(tour):
    names = [name for day in tour.days for name in day]
    assert len(names) == len(set(names))
    stops = seed_history.schedule(
        [[(name, PLANS[name].minutes) for name in day] for day in tour.days]
    )
    last_day, free_from = 0, 0
    for day, start, name in stops:
        minute = start.hour * 60 + start.minute
        assert day != last_day or minute >= free_from
        last_day, free_from = day, minute + PLANS[name].minutes
        assert free_from < 24 * 60
        assert name in EVENING or free_from <= 21 * 60, f"{name} ends too late"


def test_schedule_waits_for_lunch_and_for_the_night():
    stops = seed_history.schedule([[("Almuerzo criollo", 60), ("Noche en El Mejunje", 60)]])
    assert stops == [(1, time(12, 30), "Almuerzo criollo"), (1, time(20), "Noche en El Mejunje")]


def test_shares_add_up_to_100():
    assert seed_history.shares("aab") == {"a": 67, "b": 33}
    assert sum(seed_history.shares("abcdefg").values()) == 100


def test_the_reports_have_many_guides_and_no_one_reviews_their_own(trips: Session):
    seed_history.seed(trips)
    names = dict(trips.execute(select(Guide.id, User.name).join(User, User.id == Guide.id)).all())
    authors = Counter(names[i] for i in trips.scalars(select(Itinerary.guide_id)))
    owners = Counter(names[i] for i in trips.scalars(select(Activity.guide_id)))
    assert set(authors) == {*GUIDES, "Yanet Morales"}
    assert min(authors.values()) >= 2 and min(owners.values()) >= 5
    assert set(owners) >= set(GUIDES)
    own = select(ItineraryValidation).join(
        Itinerary, Itinerary.id == ItineraryValidation.itinerary_id
    )
    assert trips.scalars(own.where(Itinerary.guide_id == ItineraryValidation.guide_id)).all() == []
    assert _count(trips, Itinerary) == 17 + len(TOURS)


def test_the_trips_follow_the_rules(trips: Session):
    before = _count(trips, Assignment)
    seed_history.seed(trips)
    assignments = trips.scalars(select(Assignment)).all()
    assert len(assignments) - before >= 70

    approved = dict(
        trips.execute(select(ItineraryApproval.itinerary_id, ItineraryApproval.approval_date)).all()
    )
    bookings = {(b.tourist_id, b.package_id): b for b in trips.scalars(select(Booking))}
    last: dict[int, date] = {}
    for trip in sorted(assignments, key=lambda trip: trip.assignment_date):
        itinerary = trips.get(Itinerary, trip.itinerary_id)
        booking = bookings[trip.tourist_id, itinerary.package_id]
        assert itinerary.status is ItineraryStatus.APPROVED
        assert approved[itinerary.id].date() <= booking.booking_date <= trip.assignment_date
        assert (trip.assignment_date - last.get(trip.tourist_id, date.min)).days > 3
        last[trip.tourist_id] = trip.assignment_date
        assert (trip.rating is not None) == (trip.status is AssignmentStatus.FINISHED)
    # Spread over the year, not all together
    assert len({trip.assignment_date.month for trip in assignments}) >= 9


def test_ratings_fall_with_the_effort(trips: Session):
    seed_history.seed(trips)
    rows = trips.execute(
        select(Activity.effort_level, func.avg(Visit.rating))
        .join(Visit, Visit.activity_id == Activity.id)
        .group_by(Activity.effort_level)
        .order_by(Activity.effort_level)
    ).all()
    means = [mean for _, mean in rows]
    assert len(means) == 3 and means == sorted(means, reverse=True)


def test_it_only_runs_once(trips: Session):
    seed_history.seed(trips)
    models = (User, Activity, Itinerary, Assignment, Visit, ModificationRequest)
    before = [_count(trips, model) for model in models]
    assert "already seeded" in seed_history.seed(trips)
    assert [_count(trips, model) for model in models] == before


def test_it_needs_the_first_trips(db_session: Session):
    assert "not seeded" in seed_history.seed(db_session)
    assert _count(db_session, User) == 0


def test_activities_of_other_guides_keep_their_owner(trips: Session):
    """Only what the seeds left in the hands of the app guide is shared out."""
    someone = User(name="Otro guía", email="otro@example.com", password_hash="x")
    trips.add(someone)
    trips.flush()
    trips.add(Guide(id=someone.id, specialty="Historia"))
    activity = trips.scalars(select(Activity).order_by(Activity.id)).first()
    activity.guide_id = someone.id
    trips.commit()
    seed_history.seed(trips)
    trips.refresh(activity)
    assert activity.guide_id == someone.id


def test_a_renamed_package_only_loses_its_own_tours(trips: Session):
    package = trips.scalars(select(Package).where(Package.name == "La Habana clásica")).one()
    package.name = "Otro nombre"
    trips.commit()
    seed_history.seed(trips)
    lost = sum(tour.package == "La Habana clásica" for tour in TOURS)
    assert _count(trips, Itinerary) == 17 + len(TOURS) - lost


def test_the_new_destinations_reach_the_tourist_catalogue(trips: Session):
    seed_history.seed(trips)
    shown = {package.destination for package in catalog_service.list_catalog_packages(trips)}
    assert shown >= {city.destination for city in NEW_CITIES}
    assert set(GUIDES_BY_CITY) >= {city.destination for city in NEW_CITIES}


def test_guide_accounts_stay_closed_without_a_password(trips: Session, guides_password):
    seed_history.seed(trips)
    hashes = trips.scalars(select(User.password_hash).order_by(User.id)).all()
    for password in (None, "", "corta"):
        guides_password(password)
        seed_history.open_guide_accounts(trips)
    assert trips.scalars(select(User.password_hash).order_by(User.id)).all() == hashes


def test_the_variable_opens_only_the_seeded_guides(trips: Session, guides_password):
    seed_history.seed(trips)
    other = User(
        name="Otro guía", email="otro@example.com", password_hash=hash_password("la-suya-propia")
    )
    trips.add(other)
    trips.flush()
    trips.add(Guide(id=other.id, specialty="Historia"))
    trips.commit()

    for password in ("una-clave-de-prueba", "otra-clave-de-prueba"):
        guides_password(password)
        assert seed_history.open_guide_accounts(trips) == "Guide accounts open: 8."
        assert "already open" in seed_history.open_guide_accounts(trips)
        opened = {
            user.name
            for user in trips.scalars(select(User))
            if user.password_hash != "x" and verify_password(password, user.password_hash)
        }
        assert opened == {*GUIDES, "Yanet Morales", "Rosa Díaz"}
