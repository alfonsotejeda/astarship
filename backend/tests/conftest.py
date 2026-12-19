"""Shared pytest fixtures."""

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import UTC, date, datetime, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps.auth import get_current_user, get_optional_user
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.membership import Membership
from app.models.proportion_category import ProportionCategory
from app.models.proportion_type import ProportionType
from app.models.status import ApprovalResult, ItineraryStatus, ReviewStatus
from app.models.travel_group import TravelGroup
from app.models.user.admin import Admin
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.authorization import AuthorizationUpsert
from app.schemas.itinerary import ItineraryCreate
from app.schemas.itinerary_composition import ItineraryCompositionCreate
from app.schemas.package import PackageCreate
from app.schemas.user import AdminCreate, GuideCreate, OperationsManagerCreate, TouristCreate
from app.services import authorization as authorization_service
from app.services import itinerary as itinerary_service
from app.services import itinerary_composition as composition_service
from app.services import package as package_service
from app.services import user as user_service
from app.services.attraction_network import store as network_store


def pytest_configure() -> None:
    """Hash test passwords with the minimum bcrypt cost; the production one takes ~0.5 s each."""
    get_settings().bcrypt_rounds = 4


def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign key enforcement on every SQLite connection of the test engine."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture(autouse=True)
def _no_cached_network() -> None:
    """The attraction network outlives requests in memory; every test starts without one."""
    network_store.invalidate()


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """In-memory SQLite session with a fresh schema for each test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", _set_sqlite_pragma)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def _test_admin() -> User:
    """Admin the `client` calls as; `client` stores it, since what it creates is in its name."""
    return User(id=0, name="Root", email="root@example.com", password_hash="", admin=Admin(id=0))


@pytest.fixture
def admin_viewer() -> User:
    """User who sees every activity (RNF-10), for service calls that need someone watching."""
    return _test_admin()


@pytest.fixture
def anonymous_client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient without credentials, with the database pointed at the test session."""
    app.dependency_overrides[get_db] = lambda: db_session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(anonymous_client: TestClient, db_session: Session) -> TestClient:
    """TestClient authenticated as an admin; use `as_user` to call as someone else.

    The admin is stored because a package records the admin who creates it (from the token).
    """
    db_session.add(_test_admin())
    db_session.commit()
    app.dependency_overrides[get_current_user] = _test_admin
    app.dependency_overrides[get_optional_user] = _test_admin
    return anonymous_client


@pytest.fixture
def as_user(
    client: TestClient, db_session: Session
) -> Callable[[int], AbstractContextManager[None]]:
    """Return a context manager that makes the client call as the stored user with that id."""

    @contextmanager
    def acting_as(user_id: int) -> Generator[None, None, None]:
        caller = lambda: db_session.get(User, user_id)  # noqa: E731
        app.dependency_overrides[get_current_user] = caller
        app.dependency_overrides[get_optional_user] = caller
        try:
            yield
        finally:
            app.dependency_overrides[get_current_user] = _test_admin
            app.dependency_overrides[get_optional_user] = _test_admin

    return acting_as


@pytest.fixture
def itinerary_owners(db_session: Session) -> dict[str, int]:
    """Package and guide authorized to generate it, required to create an itinerary."""
    admin = user_service.create_user(
        db_session,
        AdminCreate(name="Owen", role="admin", email="owen@example.com", password="x"),
    )
    package = package_service.create_package(
        db_session, PackageCreate(name="Andes", destination="Peru", admin_id=admin.id)
    )
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Gil", role="guide", email="gil@example.com", password="x", specialty="History"
        ),
    )
    authorization_service.create_authorization(
        db_session, package.id, guide.id, AuthorizationUpsert(can_generate=True)
    )
    return {"package_id": package.id, "guide_id": guide.id}


@pytest.fixture
def approve_activity(client: TestClient, as_user):
    """Return a function that approves an activity through the validation endpoint."""
    reviewer: dict[str, int] = {}

    def approve(activity_id: int) -> None:
        if "id" not in reviewer:
            reviewer["id"] = client.post(
                "/api/users",
                json={
                    "name": "Reviewer",
                    "role": "admin",
                    "email": "reviewer@example.com",
                    "password": "x",
                },
            ).json()["id"]
        with as_user(reviewer["id"]):
            response = client.post(
                f"/api/activities/{activity_id}/validations", json={"result": "approved"}
            )
        assert response.status_code == 201

    return approve


@pytest.fixture
def create_itinerary(db_session: Session, itinerary_owners) -> Callable[..., int]:
    """Return a function that stores an itinerary of the authorized guide and returns its id."""

    def create(activity_count: int = 2, status: ItineraryStatus = ItineraryStatus.PENDING) -> int:
        data = ItineraryCreate(
            creation_date=date(2026, 1, 1), activity_count=activity_count, **itinerary_owners
        )
        itinerary = itinerary_service.create_itinerary(db_session, data)
        itinerary.status = status
        db_session.commit()
        return itinerary.id

    return create


@pytest.fixture
def itinerary_of(db_session: Session) -> Callable[[int], int]:
    """Return a function that stores an itinerary of the given guide and returns its id.

    Unlike `create_itinerary` it creates no guide, so a test that already has one can use it.
    Call it once per test: it authorizes the guide on the package.
    """
    admin = user_service.create_user(
        db_session,
        AdminCreate(name="Planner", role="admin", email="planner@example.com", password="x"),
    )
    package = package_service.create_package(
        db_session, PackageCreate(name="Andes", destination="Peru", admin_id=admin.id)
    )

    def create(guide_id: int) -> int:
        authorization_service.create_authorization(
            db_session, package.id, guide_id, AuthorizationUpsert(can_generate=True)
        )
        data = ItineraryCreate(
            creation_date=date(2026, 1, 1),
            activity_count=2,
            package_id=package.id,
            guide_id=guide_id,
        )
        return itinerary_service.create_itinerary(db_session, data).id

    return create


@pytest.fixture
def insert_activity(db_session: Session) -> Callable[..., Activity]:
    """Return a function that stores an activity along with everything it references."""
    category = Category(name="Hiking routes")
    activity_type = ActivityType(code="hike", name="Hike")
    attraction = Attraction(name="Sierra", address="Road 1", latitude=20.0, longitude=-76.0)
    guide = user_service.create_user(
        db_session,
        GuideCreate(
            name="Hugo", role="guide", email="hugo@example.com", password="x", specialty="Trails"
        ),
    )
    db_session.add_all([category, activity_type, attraction])
    db_session.flush()

    def insert(name: str = "Hiking") -> Activity:
        activity = Activity(
            name=name,
            effort_level=3,
            duration=60,
            activity_type_code=activity_type.code,
            category_id=category.id,
            guide_id=guide.id,
            attraction_id=attraction.id,
        )
        db_session.add(activity)
        db_session.commit()
        return activity

    return insert


@pytest.fixture
def rc2_data(db_session: Session, itinerary_owners, insert_activity) -> dict[str, object]:
    """Activities of every effort level in approved, pending and out-of-range itineraries."""
    peak = insert_activity("Peak")
    water_category = Category(name="Water")
    boat_type = ActivityType(code="boat", name="Boat")
    db_session.add_all([water_category, boat_type])
    db_session.flush()

    forest = Activity(
        name="Forest",
        effort_level=2,
        duration=30,
        activity_type_code=peak.activity_type_code,
        category_id=peak.category_id,
        guide_id=peak.guide_id,
        attraction_id=peak.attraction_id,
    )
    river = Activity(
        name="River",
        effort_level=1,
        duration=45,
        activity_type_code=boat_type.code,
        category_id=water_category.id,
        guide_id=peak.guide_id,
        attraction_id=peak.attraction_id,
    )
    db_session.add_all([forest, river])
    db_session.commit()

    andes_id = itinerary_owners["package_id"]
    admin_id = package_service.get_package(db_session, andes_id).admin_id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    ).id

    def add_itinerary(
        package_id: int, created: date, status: ItineraryStatus, activity_ids: list[int]
    ) -> int:
        itinerary = itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=created,
                activity_count=len(activity_ids),
                package_id=package_id,
                guide_id=itinerary_owners["guide_id"],
            ),
        )
        itinerary.status = status
        db_session.commit()
        for order, activity_id in enumerate(activity_ids, start=1):
            composition_service.create_composition(
                db_session,
                itinerary.id,
                activity_id,
                ItineraryCompositionCreate(order=order, day=1, start_time=time(9, 0)),
            )
        return itinerary.id

    first = add_itinerary(
        andes_id, date(2026, 1, 10), ItineraryStatus.APPROVED, [peak.id, forest.id]
    )
    second = add_itinerary(
        andes_id, date(2026, 2, 10), ItineraryStatus.APPROVED, [peak.id, river.id]
    )
    pending = add_itinerary(andes_id, date(2026, 2, 11), ItineraryStatus.PENDING, [peak.id])
    alps = add_itinerary(alps_id, date(2026, 3, 10), ItineraryStatus.APPROVED, [river.id])
    last = add_itinerary(
        andes_id, date(2026, 3, 15), ItineraryStatus.APPROVED, [peak.id, forest.id]
    )
    return {
        "andes_id": andes_id,
        "alps_id": alps_id,
        "peak_id": peak.id,
        "forest_id": forest.id,
        "river_id": river.id,
        "hiking_category_id": peak.category_id,
        "water_category_id": water_category.id,
        "itineraries": [first, second, pending, alps, last],
    }


@pytest.fixture
def rc3_data(db_session, itinerary_owners):
    """Three itineraries reviewed by one guide and one manager in different months."""
    andes_id, guide_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = package_service.get_package(db_session, andes_id).admin_id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    ).id

    def create_itinerary(package_id: int, created: date, status: ItineraryStatus) -> int:
        itinerary = itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=created,
                activity_count=2,
                package_id=package_id,
                guide_id=guide_id,
            ),
        )
        itinerary.status = status
        db_session.commit()
        return itinerary.id

    first = create_itinerary(andes_id, date(2026, 1, 1), ItineraryStatus.APPROVED)
    second = create_itinerary(andes_id, date(2026, 2, 1), ItineraryStatus.PENDING)
    third = create_itinerary(alps_id, date(2026, 3, 1), ItineraryStatus.PENDING)

    reviewer = user_service.create_user(
        db_session,
        GuideCreate(
            name="Rosa", role="guide", email="rosa@example.com", password="x", specialty="Nature"
        ),
    )
    manager = user_service.create_user(
        db_session,
        OperationsManagerCreate(
            name="Marta", role="operations_manager", email="marta@example.com", password="x"
        ),
    )

    db_session.add_all(
        [
            ItineraryValidation(
                itinerary_id=first,
                guide_id=reviewer.id,
                validation_date=datetime(2026, 1, 15, 9, tzinfo=UTC),
                result=True,
            ),
            ItineraryValidation(
                itinerary_id=second,
                guide_id=reviewer.id,
                validation_date=datetime(2026, 2, 10, 9, tzinfo=UTC),
                result=False,
                observations="Fix the pace",
            ),
            ItineraryApproval(
                itinerary_id=first,
                manager_id=manager.id,
                approval_date=datetime(2026, 2, 20, 9, tzinfo=UTC),
                result=ApprovalResult.APPROVED,
                observations="Looks good",
            ),
            ItineraryApproval(
                itinerary_id=third,
                manager_id=manager.id,
                approval_date=datetime(2026, 3, 5, 9, tzinfo=UTC),
                result=ApprovalResult.REJECTED,
                observations="Too long",
            ),
        ]
    )
    db_session.commit()

    return {
        "itineraries": [first, second, third],
        "packages": {"andes": andes_id, "alps": alps_id},
        "reviewer_id": reviewer.id,
        "manager_id": manager.id,
    }


@pytest.fixture
def rc4_data(db_session, itinerary_owners):
    """Two itineraries, two travel groups and visits covering every RC-4 outcome.

    Ada and Ben belong to Alpha and are assigned to the first itinerary; Cleo belongs
    to Beta and is assigned to the second one. The three shared activities are one per
    effort band, so the report can be checked row by row, by effort and by filter.
    """
    package_id, guide_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = package_service.get_package(db_session, package_id).admin_id

    itineraries = [
        itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=date(2026, 1, index + 1),
                activity_count=3,
                package_id=package_id,
                guide_id=guide_id,
            ),
        ).id
        for index in range(2)
    ]

    category = Category(name="RC4 routes")
    activity_type = ActivityType(code="rc4", name="RC4")
    attraction = Attraction(name="RC4 place", address="Road 1", latitude=20.0, longitude=-76.0)
    db_session.add_all([category, activity_type, attraction])
    db_session.flush()
    activities = {}
    for name, effort in (("Canyon", 1), ("Museum", 2), ("Peak", 3)):
        activity = Activity(
            name=name,
            effort_level=effort,
            duration=60,
            activity_type_code=activity_type.code,
            category_id=category.id,
            guide_id=guide_id,
            attraction_id=attraction.id,
        )
        db_session.add(activity)
        db_session.flush()
        activities[name] = activity

    for itinerary_id in itineraries:
        for order, activity in enumerate(activities.values(), start=1):
            db_session.add(
                ItineraryComposition(
                    itinerary_id=itinerary_id,
                    activity_id=activity.id,
                    order=order,
                    day=1,
                    start_time=time(hour=8 + order),
                )
            )

    alpha = TravelGroup(name="Alpha", guide_id=guide_id)
    beta = TravelGroup(name="Beta", guide_id=guide_id)
    db_session.add_all([alpha, beta])
    db_session.flush()

    tourists = {}
    for name, group, age in (("Ada", alpha, 30), ("Ben", alpha, 31), ("Cleo", beta, 32)):
        tourist = user_service.create_user(
            db_session,
            TouristCreate(
                name=name,
                role="tourist",
                email=f"{name.lower()}@example.com",
                password="x",
                age=age,
            ),
        )
        db_session.add(Membership(tourist_id=tourist.id, travel_group_id=group.id))
        tourists[name] = tourist

    assignment_date = date(2026, 2, 1)
    for itinerary_id, tourist in (
        (itineraries[0], tourists["Ada"]),
        (itineraries[0], tourists["Ben"]),
        (itineraries[1], tourists["Cleo"]),
    ):
        db_session.add(
            Assignment(
                itinerary_id=itinerary_id,
                tourist_id=tourist.id,
                assignment_date=assignment_date,
                admin_id=admin_id,
            )
        )
    db_session.commit()

    def add_visit(itinerary_index, tourist_name, activity_name, status, rating=None):
        visit = Visit(
            itinerary_id=itineraries[itinerary_index],
            tourist_id=tourists[tourist_name].id,
            assignment_date=assignment_date,
            activity_id=activities[activity_name].id,
            status=status,
            rating=rating,
        )
        db_session.add(visit)
        db_session.commit()
        return visit

    # Canyon (low) is always rated highly; Museum and Peak have skips and low ratings.
    add_visit(0, "Ada", "Canyon", "done", 5)
    add_visit(0, "Ben", "Canyon", "done", 4)
    add_visit(0, "Ada", "Museum", "done", 3)
    add_visit(0, "Ben", "Museum", "skipped")
    add_visit(0, "Ada", "Peak", "done", 2)
    add_visit(0, "Ben", "Peak", "skipped")
    add_visit(1, "Cleo", "Canyon", "done", 5)
    add_visit(1, "Cleo", "Museum", "skipped")

    return {
        "itineraries": itineraries,
        "groups": {"alpha": alpha.id, "beta": beta.id},
        "activities": {name: activity.id for name, activity in activities.items()},
        "tourists": {name: tourist.id for name, tourist in tourists.items()},
        "assignment_date": assignment_date,
        "add_visit": add_visit,
    }


@pytest.fixture
def visit_scenario(
    db_session: Session,
    itinerary_owners: dict[str, int],
    insert_activity: Callable[..., Activity],
) -> dict:
    """An itinerary with two activities assigned to two tourists, plus rows for edge cases."""
    admin = user_service.create_user(
        db_session,
        AdminCreate(name="Boss", role="admin", email="visit-boss@example.com", password="x"),
    )
    tourists = [
        user_service.create_user(
            db_session,
            TouristCreate(
                name=name,
                role="tourist",
                email=f"visit-{name.lower()}@example.com",
                password="x",
                age=30,
            ),
        )
        for name in ("Ada", "Bob", "Eve")
    ]
    itinerary = itinerary_service.create_itinerary(
        db_session,
        ItineraryCreate(creation_date=date(2026, 1, 1), activity_count=2, **itinerary_owners),
    )
    activities = [insert_activity(name) for name in ("Museum", "Hike", "Outside")]
    # Only the first two activities belong to the itinerary.
    for order, activity in enumerate(activities[:2], start=1):
        composition_service.create_composition(
            db_session,
            itinerary.id,
            activity.id,
            ItineraryCompositionCreate(order=order, day=1, start_time=time(8 + order)),
        )
    # Ada and Bob have the itinerary assigned on the same date; Eve does not.
    assignment_date = date(2026, 3, 1)
    for tourist in tourists[:2]:
        db_session.add(
            Assignment(
                itinerary_id=itinerary.id,
                tourist_id=tourist.id,
                assignment_date=assignment_date,
                admin_id=admin.id,
            )
        )
    db_session.commit()
    return {
        "itinerary_id": itinerary.id,
        "tourist_id": tourists[0].id,
        "other_tourist_id": tourists[1].id,
        "stranger_id": tourists[2].id,
        "admin_id": admin.id,
        "assignment_date": assignment_date,
        "activity_ids": [a.id for a in activities[:2]],
        "outside_activity_id": activities[2].id,
    }


@pytest.fixture
def rating_scenario(db_session: Session, visit_scenario: dict, itinerary_owners) -> dict:
    """Visits of the visit scenario rated over a two-day trip; the museum is Gil's activity."""
    museum_id, hike_id = visit_scenario["activity_ids"]
    museum = db_session.get(Activity, museum_id)
    museum.guide_id = itinerary_owners["guide_id"]
    hike = db_session.get(ItineraryComposition, (visit_scenario["itinerary_id"], hike_id))
    hike.day = 2
    trip = {
        "itinerary_id": visit_scenario["itinerary_id"],
        "assignment_date": visit_scenario["assignment_date"],
    }
    db_session.add_all(
        [
            Visit(
                **trip,
                tourist_id=visit_scenario["tourist_id"],
                activity_id=museum_id,
                status="done",
                rating=5,
                comment="Great",
            ),
            Visit(
                **trip,
                tourist_id=visit_scenario["tourist_id"],
                activity_id=hike_id,
                status="skipped",
            ),
            Visit(
                **trip,
                tourist_id=visit_scenario["other_tourist_id"],
                activity_id=hike_id,
                status="done",
                rating=2,
            ),
        ]
    )
    db_session.commit()
    hugo = db_session.scalars(
        select(User).where(User.email == "hugo@example.com")
    ).one()
    return {
        **visit_scenario,
        "guide_id": itinerary_owners["guide_id"],
        "other_guide_id": hugo.id,
        "museum_id": museum_id,
        "hike_id": hike_id,
    }


@pytest.fixture
def rc5_data(db_session, itinerary_owners):
    """Two packages with three itineraries whose parametrization and coverage differ."""
    andes_id, guide_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    admin_id = package_service.get_package(db_session, andes_id).admin_id
    alps_id = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    ).id

    types = {
        code: ActivityType(code=code, name=name)
        for code, name in (("visita", "Visita"), ("excursion", "Excursión"), ("taller", "Taller"))
    }
    categories = {name: Category(name=name) for name in ("History", "Nature", "Art")}
    attraction = Attraction(name="RC5 place", address="Road 1", latitude=20.0, longitude=-76.0)
    db_session.add_all([*types.values(), *categories.values(), attraction])
    db_session.flush()
    for package_id, names in ((andes_id, ("History", "Nature")), (alps_id, ("Art",))):
        for name in names:
            db_session.add(Coverage(category_id=categories[name].id, package_id=package_id))

    activities = {}
    for name, code, category, effort in (
        ("Museum", "visita", "History", 1),
        ("Hike", "excursion", "Nature", 3),
        ("Workshop", "taller", "History", 2),
        ("Gallery", "visita", "Art", 1),
    ):
        activity = Activity(
            name=name,
            effort_level=effort,
            duration=60,
            activity_type_code=code,
            category_id=categories[category].id,
            guide_id=guide_id,
            attraction_id=attraction.id,
        )
        db_session.add(activity)
        db_session.flush()
        activities[name] = activity

    def create_itinerary(package_id, status, creation_date, activity_count):
        itinerary = itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=creation_date,
                activity_count=activity_count,
                package_id=package_id,
                guide_id=guide_id,
            ),
        )
        itinerary.status = status
        db_session.commit()
        return itinerary.id

    def plan(itinerary_id, stops, type_values, category_values):
        for order, (name, start) in enumerate(stops, start=1):
            db_session.add(
                ItineraryComposition(
                    itinerary_id=itinerary_id,
                    activity_id=activities[name].id,
                    order=order,
                    day=1,
                    start_time=start,
                )
            )
        for code, value in type_values.items():
            db_session.add(
                ProportionType(itinerary_id=itinerary_id, activity_type_code=code, value=value)
            )
        for name, value in category_values.items():
            db_session.add(
                ProportionCategory(
                    itinerary_id=itinerary_id, category_id=categories[name].id, value=value
                )
            )

    first = create_itinerary(andes_id, ItineraryStatus.APPROVED, date(2026, 1, 10), 3)
    plan(
        first,
        [("Museum", time(9)), ("Hike", time(10)), ("Workshop", time(11))],
        {"visita": 33, "excursion": 33, "taller": 34},
        {"History": 67, "Nature": 33},
    )
    second = create_itinerary(alps_id, ItineraryStatus.PENDING, date(2026, 2, 10), 2)
    plan(
        second,
        [("Gallery", time(9)), ("Hike", time(18))],
        {"visita": 50, "excursion": 50},
        {"Art": 100},
    )
    third = create_itinerary(andes_id, ItineraryStatus.VALIDATED, date(2026, 3, 10), 1)
    plan(
        third,
        [("Museum", time(9))],
        {"visita": 100},
        {"History": 100, "Nature": 50},
    )

    tourist = user_service.create_user(
        db_session,
        TouristCreate(name="Ada", role="tourist", email="ada@example.com", password="x", age=30),
    )
    db_session.add(
        Assignment(
            itinerary_id=third,
            tourist_id=tourist.id,
            assignment_date=date(2026, 3, 10),
            admin_id=admin_id,
        )
    )
    db_session.commit()

    return {
        "packages": {"andes": andes_id, "alps": alps_id},
        "categories": {name: category.id for name, category in categories.items()},
        "itineraries": {"first": first, "second": second, "third": third},
    }


@pytest.fixture
def catalog_data(db_session: Session, itinerary_owners: dict[str, int]) -> dict[str, object]:
    """An offered package with approved itineraries, categories, attractions and ratings.

    It also stores the packages RN-09 must hide: one not validated and one approved
    without any approved itinerary.
    """
    package_id, guide_id = itinerary_owners["package_id"], itinerary_owners["guide_id"]
    package = package_service.get_package(db_session, package_id)
    package.status = ReviewStatus.APPROVED
    admin_id = package.admin_id

    nature = Category(name="Nature")
    culture = Category(name="Culture")
    activity_type = ActivityType(code="catalog", name="Catalog")
    sierra = Attraction(name="Sierra", address="Road 1", latitude=20.0, longitude=-76.0)
    museum_place = Attraction(name="Museum", address="Road 2", latitude=21.0, longitude=-75.0)
    db_session.add_all([nature, culture, activity_type, sierra, museum_place])
    db_session.flush()
    db_session.add_all(
        [
            Coverage(category_id=nature.id, package_id=package_id),
            Coverage(category_id=culture.id, package_id=package_id),
        ]
    )

    def add_activity(name: str, effort: int, attraction: Attraction) -> Activity:
        activity = Activity(
            name=name,
            effort_level=effort,
            duration=90,
            activity_type_code=activity_type.code,
            category_id=nature.id,
            guide_id=guide_id,
            attraction_id=attraction.id,
        )
        db_session.add(activity)
        db_session.flush()
        return activity

    museum_visit = add_activity("Museum visit", 1, museum_place)
    hike = add_activity("Peak hike", 3, sierra)
    walk = add_activity("City walk", 2, sierra)

    def add_itinerary(
        creation_date: date,
        status: ItineraryStatus,
        package: int = package_id,
    ) -> int:
        itinerary = itinerary_service.create_itinerary(
            db_session,
            ItineraryCreate(
                creation_date=creation_date,
                activity_count=3,
                package_id=package,
                guide_id=guide_id,
            ),
        )
        itinerary.status = status
        db_session.commit()
        return itinerary.id

    offered = add_itinerary(date(2026, 10, 1), ItineraryStatus.APPROVED)
    db_session.add_all(
        [
            ItineraryComposition(
                itinerary_id=offered,
                activity_id=museum_visit.id,
                order=2,
                day=1,
                start_time=time(11),
            ),
            ItineraryComposition(
                itinerary_id=offered, activity_id=walk.id, order=1, day=1, start_time=time(9)
            ),
            ItineraryComposition(
                itinerary_id=offered, activity_id=hike.id, order=1, day=2, start_time=time(8)
            ),
        ]
    )
    second = add_itinerary(date(2026, 10, 5), ItineraryStatus.APPROVED)
    db_session.add(
        ItineraryComposition(
            itinerary_id=second, activity_id=walk.id, order=1, day=1, start_time=time(10)
        )
    )
    pending = add_itinerary(date(2026, 10, 6), ItineraryStatus.PENDING)
    db_session.add(
        ItineraryComposition(
            itinerary_id=pending, activity_id=hike.id, order=1, day=1, start_time=time(10)
        )
    )
    db_session.commit()

    validated_package = package_service.create_package(
        db_session, PackageCreate(name="Alps", destination="Swiss", admin_id=admin_id)
    )
    add_itinerary(date(2026, 10, 7), ItineraryStatus.APPROVED, validated_package.id)
    empty_package = package_service.create_package(
        db_session, PackageCreate(name="Baltic", destination="Estonia", admin_id=admin_id)
    )
    empty_package.status = ReviewStatus.APPROVED
    add_itinerary(date(2026, 10, 8), ItineraryStatus.PENDING, empty_package.id)
    db_session.commit()

    ada = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ada", role="tourist", email="catalog-ada@example.com", password="x", age=30
        ),
    )
    ben = user_service.create_user(
        db_session,
        TouristCreate(
            name="Ben", role="tourist", email="catalog-ben@example.com", password="x", age=31
        ),
    )
    first_trip = date(2026, 11, 1)
    second_trip = date(2026, 11, 2)
    db_session.add_all(
        [
            Assignment(
                itinerary_id=offered,
                tourist_id=ada.id,
                assignment_date=first_trip,
                admin_id=admin_id,
            ),
            Assignment(
                itinerary_id=offered,
                tourist_id=ben.id,
                assignment_date=second_trip,
                admin_id=admin_id,
            ),
        ]
    )
    db_session.add_all(
        [
            Visit(
                itinerary_id=offered,
                tourist_id=ada.id,
                assignment_date=first_trip,
                activity_id=museum_visit.id,
                status="done",
                rating=5,
            ),
            Visit(
                itinerary_id=offered,
                tourist_id=ada.id,
                assignment_date=first_trip,
                activity_id=walk.id,
                status="done",
                rating=3,
            ),
            Visit(
                itinerary_id=offered,
                tourist_id=ben.id,
                assignment_date=second_trip,
                activity_id=museum_visit.id,
                status="done",
                rating=2,
            ),
        ]
    )
    db_session.commit()

    return {
        "package_id": package_id,
        "offered_itinerary_id": offered,
        "second_itinerary_id": second,
        "pending_itinerary_id": pending,
        "validated_package_id": validated_package.id,
        "empty_package_id": empty_package.id,
        "category_ids": {"nature": nature.id, "culture": culture.id},
        "attraction_ids": {"sierra": sierra.id, "museum": museum_place.id},
    }
