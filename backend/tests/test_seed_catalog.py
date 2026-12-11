"""Tests for the starting catalog of Cuba that the deployment seeds."""

from collections import Counter
from math import asin, cos, radians, sin, sqrt

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import verify_password
from app.models.activity import Activity
from app.models.attraction import Attraction
from app.models.city import City
from app.models.coverage import Coverage
from app.models.package import Package
from app.models.status import ReviewStatus
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.user import User
from scripts import seed_catalog
from scripts.seed_catalog import APP_GUIDE_EMAIL, CITIES


@pytest.fixture
def admin_user(db_session: Session) -> User:
    """An admin already in the database, as in production before the seed."""
    user = User(name="Admin", email="admin@astarship.dev", password_hash="x")
    db_session.add(user)
    db_session.flush()
    db_session.add(Admin(id=user.id))
    db_session.commit()
    return user


@pytest.fixture
def seed_admin_env():
    """Set the seed admin settings for one test and restore them afterwards."""
    settings = get_settings()
    saved = settings.seed_admin_email, settings.seed_admin_password
    settings.seed_admin_email = "equipo@astarship.dev"
    settings.seed_admin_password = "una-clave-larga"
    yield settings
    settings.seed_admin_email, settings.seed_admin_password = saved


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Haversine distance in km."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


@pytest.mark.parametrize("city", CITIES, ids=lambda city: city.destination)
def test_every_place_lies_near_its_city(city):
    """A wrong geocoding result lands in another town; the radius catches it."""
    for place in city.places:
        distance = _km(city.center, (place.latitude, place.longitude))
        assert distance <= city.radius_km, f"{place.name} is {distance:.1f} km away"
        assert place.address.endswith(city.destination)


@pytest.mark.parametrize("city", CITIES, ids=lambda city: city.destination)
def test_every_city_can_fill_a_balanced_itinerary(city):
    """Each package can meet the generator's default balance with activities of its city."""
    plans = [plan for place in city.places for plan in place.activities]
    for category in city.categories:
        assert any(plan.category == category for plan in plans), category
    covered = [plan for plan in plans if plan.category in city.categories]
    # The generator's defaults: 8 activities, 40 % visits, 35 % excursions, 25 % workshops
    counts = Counter(plan.activity_type for plan in covered)
    assert counts["visita"] >= 3 and counts["excursion"] >= 3 and counts["taller"] >= 2, counts


def test_seed_creates_the_catalog_owned_by_the_first_admin(db_session, admin_user):
    message = seed_catalog.seed(db_session)

    assert "seeded" in message
    packages = db_session.scalars(select(Package).order_by(Package.id)).all()
    assert [package.destination for package in packages] == ["La Habana", "Trinidad", "Viñales"]
    assert all(package.status == ReviewStatus.APPROVED for package in packages)
    assert all(package.admin_id == admin_user.id for package in packages)
    assert _count(db_session, Coverage) == sum(len(city.categories) for city in CITIES)

    places = sum(len(city.places) for city in CITIES)
    plans = sum(len(place.activities) for city in CITIES for place in city.places)
    assert _count(db_session, Attraction) == places
    activities = db_session.scalars(select(Activity)).all()
    assert len(activities) == plans
    assert all(activity.status == ReviewStatus.APPROVED for activity in activities)

    guide = db_session.scalars(select(User).where(User.email == APP_GUIDE_EMAIL)).one()
    assert db_session.get(Guide, guide.id) is not None
    assert {activity.guide_id for activity in activities} == {guide.id}


def test_seed_puts_attractions_and_packages_in_their_city(db_session, admin_user):
    seed_catalog.seed(db_session)

    for package in db_session.scalars(select(Package)):
        assert db_session.get(City, package.city_id).name == package.destination
    for attraction in db_session.scalars(select(Attraction)):
        assert attraction.address.endswith(db_session.get(City, attraction.city_id).name)


def test_seed_twice_changes_nothing(db_session, admin_user):
    seed_catalog.seed(db_session)
    db_session.execute(Package.__table__.delete().where(Package.destination == "Trinidad"))
    db_session.commit()

    message = seed_catalog.seed(db_session)

    assert message == "Catalog already seeded; nothing to do."
    # What an admin deleted stays deleted
    assert _count(db_session, Package) == 2


def test_seed_without_an_admin_seeds_nothing(db_session):
    message = seed_catalog.seed(db_session)

    assert "no admin" in message
    assert _count(db_session, User) == 0
    assert _count(db_session, Activity) == 0


def test_seed_creates_the_admin_of_the_environment(db_session, seed_admin_env):
    seed_catalog.seed(db_session)

    user = db_session.scalars(select(User).where(User.email == "equipo@astarship.dev")).one()
    assert verify_password("una-clave-larga", user.password_hash)
    assert db_session.get(Admin, user.id) is not None
    packages = db_session.scalars(select(Package)).all()
    assert {package.admin_id for package in packages} == {user.id}


def test_seed_never_makes_an_existing_user_admin(db_session, seed_admin_env, admin_user):
    db_session.add(User(name="Turista", email="equipo@astarship.dev", password_hash="x"))
    db_session.commit()

    seed_catalog.seed(db_session)

    user = db_session.scalars(select(User).where(User.email == "equipo@astarship.dev")).one()
    assert db_session.get(Admin, user.id) is None
    packages = db_session.scalars(select(Package)).all()
    assert {package.admin_id for package in packages} == {admin_user.id}


def test_app_guide_cannot_log_in(db_session, admin_user):
    seed_catalog.seed(db_session)

    guide = db_session.scalars(select(User).where(User.email == APP_GUIDE_EMAIL)).one()
    for guess in ("", "astarship123", APP_GUIDE_EMAIL):
        assert not verify_password(guess, guide.password_hash)
