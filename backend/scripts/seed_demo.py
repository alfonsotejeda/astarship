"""Fill an empty local database with demo data for every role and screen.

Run it from `backend/` once the migrations are applied:

    uv run python -m scripts.seed_demo

Every user logs in with the password `astarship123`:

    admin@astarship.dev    admin
    jefe@astarship.dev     operations manager
    guia@astarship.dev     guide who generates the itineraries
    guia2@astarship.dev    guide who validates them
    turista@astarship.dev  tourist on a trip that starts today
    marco@, elena@ and pedro@astarship.dev, more tourists

Three attractions in a line, so the quickest and the cheapest route differ (RF-33):

    Museo de la Ciudad --1100 m-- Plaza de Armas --200 m-- Galería B

With the project's tariff (on foot up to 1200 m, taxi beyond), Museo -> Galería B is a taxi
of about 10 min and 3.95 USD, or about 22 min on foot through the Plaza, free.

The approved itinerary starts day 1 at the Museo at 09:00 and goes on at 12:00, so if the
visit can't take place the window is 12:00 - 09:00 - 30 min of break = 150 min. Of the
activities that could replace it, only the concert at Galería B and the model room at the
Museo itself fit: the others are too long, of another type or of another category.

Dates are relative to the day the seed runs: the tourist's trip starts that day, so the
"Hoy" screen only shows it while the trip lasts (two days). Seed again to move it.
"""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (  # noqa: F401  every model, so that their relationships resolve
    activity_validation,
    proportion_category,
)
from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.authorization import Authorization
from app.models.booking import Booking
from app.models.category import Category
from app.models.city import City
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.package_validation import PackageValidation
from app.models.proportion_type import ProportionType
from app.models.status import (
    ApprovalResult,
    AssignmentStatus,
    BookingStatus,
    ItineraryStatus,
    ReviewStatus,
    ValidationResult,
    VisitStatus,
)
from app.models.travel_group import TravelGroup
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.operations_manager import OperationsManager
from app.models.user.tourist import Tourist
from app.models.user.user import User
from app.models.visit import Visit

# Meters in a degree of latitude, on the sphere of radius 6 371 000 m the network uses
METERS_PER_DEGREE = 111_194.9266
LATITUDE, LONGITUDE = 23.1300, -82.3800
PASSWORD = "astarship123"


def main() -> None:
    """Seed the demo, refusing to touch production or a database that already has users."""
    if get_settings().environment == "production":
        raise SystemExit("This seed is for local databases; refusing to run in production.")
    db = SessionLocal()
    try:
        if db.query(User).count():
            raise SystemExit("The database already has users; seed an empty one.")
        _seed(db)
        db.commit()
    finally:
        db.close()
    print(
        "Seeded. Log in as admin@, jefe@, guia@, guia2@ or turista@astarship.dev "
        f"with the password {PASSWORD}"
    )


def _seed(db: Session) -> None:
    """Add every demo record to the session."""
    today = date.today()

    def days_ago(days: int) -> date:
        return today - timedelta(days=days)

    def moment(days: int, hour: int = 10) -> datetime:
        """A timestamp the given days ago, so validations and approvals keep their order."""
        return datetime.combine(days_ago(days), time(hour), tzinfo=UTC)

    # --- People ---------------------------------------------------------------------------
    admin = _user(db, "Admin", "admin@astarship.dev")
    manager = _user(db, "Jefe de operaciones", "jefe@astarship.dev")
    guide = _user(db, "Guía", "guia@astarship.dev")
    validator = _user(db, "Rosa Díaz", "guia2@astarship.dev")
    lucia = _user(db, "Lucía Gómez", "turista@astarship.dev")
    marco = _user(db, "Marco Ruiz", "marco@astarship.dev")
    elena = _user(db, "Elena Soto", "elena@astarship.dev")
    pedro = _user(db, "Pedro Valdés", "pedro@astarship.dev")
    db.add_all(
        [
            Admin(id=admin.id),
            OperationsManager(id=manager.id),
            Guide(id=guide.id, specialty="Historia de La Habana"),
            Guide(id=validator.id, specialty="Arte y museos"),
            Tourist(id=lucia.id, age=34),
            Tourist(id=marco.id, age=41),
            Tourist(id=elena.id, age=29),
            Tourist(id=pedro.id, age=52),
        ]
    )

    # --- Catalog: types, categories, attractions and activities ---------------------------
    # The base catalog comes from the migrations; created here only if they were skipped
    visit = _activity_type(db, "visita", "Visita")
    workshop = _activity_type(db, "taller", "Taller")
    culture = _category(db, "Cultura")
    food = _category(db, "Gastronomía")

    museum = _attraction("Museo de la Ciudad", "Plaza de Armas, La Habana Vieja", meters_north=0)
    square = _attraction("Plaza de Armas", "Calle Tacón, La Habana Vieja", meters_north=1100)
    gallery = _attraction("Galería B", "Calle Obispo, La Habana Vieja", meters_north=1300)
    # The demo's attractions are in La Habana, so its package offers them in the generator
    havana_city = _city(db, "La Habana")
    for attraction in (museum, square, gallery):
        attraction.city_id = havana_city.id
    db.add_all([museum, square, gallery])
    db.flush()

    def activity(name, attraction, activity_type, category, duration) -> Activity:
        return Activity(
            name=name,
            effort_level=2,
            duration=duration,
            status=ReviewStatus.APPROVED,
            activity_type_code=activity_type.code,
            category_id=category.id,
            guide_id=guide.id,
            attraction_id=attraction.id,
        )

    museum_visit = activity("Visita al Museo de la Ciudad", museum, visit, culture, 90)
    ceramics = activity("Taller de cerámica", square, workshop, culture, 60)
    tapas = activity("Ruta de tapas por Obispo", square, visit, food, 60)
    concert = activity("Concierto en la Galería B", gallery, visit, culture, 90)
    db.add_all(
        [
            museum_visit,
            ceramics,
            tapas,
            # Alternatives to the museum visit: same type and category, and they fit in 150 min
            concert,
            activity("Sala de maquetas del Museo", museum, visit, culture, 45),
            # Same type and category, but too long for the window
            activity("Maratón fotográfico de La Habana", gallery, visit, culture, 240),
        ]
    )

    # --- Packages: one approved, one waiting for the manager, one rejected ----------------
    havana = Package(
        name="La Habana colonial",
        destination="La Habana",
        city_id=havana_city.id,
        admin_id=admin.id,
        status=ReviewStatus.APPROVED,
    )
    vinales = Package(
        name="Viñales, valle y tabaco",
        destination="Viñales",
        admin_id=admin.id,
        status=ReviewStatus.PENDING,
    )
    trinidad = Package(
        name="Trinidad en un día",
        destination="Trinidad",
        admin_id=admin.id,
        status=ReviewStatus.REJECTED,
    )
    db.add_all([havana, vinales, trinidad])
    db.flush()
    db.add_all(
        Coverage(package_id=package.id, category_id=category.id)
        for package, category in (
            (havana, culture),
            (havana, food),
            (vinales, food),
            (trinidad, culture),
        )
    )
    db.add_all(
        [
            # The guide generates the itineraries and the validator reviews them (RF-13)
            Authorization(guide_id=guide.id, package_id=havana.id, can_generate=True),
            Authorization(guide_id=validator.id, package_id=havana.id, can_validate=True),
            Authorization(guide_id=guide.id, package_id=vinales.id, can_generate=True),
            PackageValidation(
                package_id=havana.id,
                manager_id=manager.id,
                validation_date=moment(30),
                result=ValidationResult.APPROVED,
            ),
            PackageValidation(
                package_id=trinidad.id,
                manager_id=manager.id,
                validation_date=moment(5),
                result=ValidationResult.REJECTED,
                observations="Un día no alcanza: falta cubrir la categoría Gastronomía.",
            ),
        ]
    )

    # --- Itineraries of La Habana: approved, validated and pending ------------------------
    def itinerary(status, created, stops, proportions) -> Itinerary:
        """Add an itinerary of La Habana with its stops (activity, day, order, start)."""
        new = Itinerary(
            creation_date=days_ago(created),
            submitted_date=days_ago(created),
            status=status,
            activity_count=len(stops),
            package_id=havana.id,
            guide_id=guide.id,
        )
        db.add(new)
        db.flush()
        # The proportions the guide asked for when generating it, as the detail screen shows
        db.add_all(
            ProportionType(itinerary_id=new.id, activity_type_code=code, value=value)
            for code, value in proportions
        )
        db.add_all(
            ItineraryComposition(
                itinerary_id=new.id,
                activity_id=stop.id,
                day=day,
                order=order,
                start_time=start_time,
            )
            for stop, day, order, start_time in stops
        )
        return new

    approved = itinerary(
        ItineraryStatus.APPROVED,
        created=45,
        stops=[
            (museum_visit, 1, 1, time(9)),
            (ceramics, 1, 2, time(12)),
            (tapas, 2, 3, time(10)),
        ],
        proportions=[(visit.code, 70), (workshop.code, 30)],
    )
    validated = itinerary(
        ItineraryStatus.VALIDATED,
        created=3,
        stops=[(concert, 1, 1, time(10)), (ceramics, 1, 2, time(13))],
        proportions=[(visit.code, 50), (workshop.code, 50)],
    )
    # The pending one waits for the validator, so it has no validation yet
    itinerary(
        ItineraryStatus.PENDING,
        created=1,
        stops=[(museum_visit, 1, 1, time(9)), (tapas, 1, 2, time(12))],
        proportions=[(visit.code, 100)],
    )
    db.add_all(
        [
            # Approved: validated by the guide, then approved by the manager (RF-13, RF-14)
            ItineraryValidation(
                itinerary_id=approved.id,
                guide_id=validator.id,
                validation_date=moment(44),
                result=True,
            ),
            ItineraryApproval(
                itinerary_id=approved.id,
                manager_id=manager.id,
                approval_date=moment(43),
                result=ApprovalResult.APPROVED,
            ),
            # Validated: waits for the manager
            ItineraryValidation(
                itinerary_id=validated.id,
                guide_id=validator.id,
                validation_date=moment(2),
                result=True,
                observations="Buen equilibrio entre visitas y talleres.",
            ),
        ]
    )

    # --- Tourists: a group, their bookings and their trips --------------------------------
    group = TravelGroup(name="Grupo Habana diciembre", guide_id=guide.id)
    db.add(group)
    db.flush()
    db.add_all(
        Membership(tourist_id=tourist.id, travel_group_id=group.id)
        for tourist in (lucia, marco, elena)
    )
    db.add_all(
        [
            Booking(
                tourist_id=lucia.id,
                package_id=havana.id,
                booking_date=days_ago(10),
                status=BookingStatus.ASSIGNED,
                itinerary_id=approved.id,
                resolved_date=days_ago(9),
            ),
            Booking(
                tourist_id=marco.id,
                package_id=havana.id,
                booking_date=days_ago(40),
                status=BookingStatus.ASSIGNED,
                itinerary_id=approved.id,
                resolved_date=days_ago(38),
            ),
            # Waits for the admin to assign it an itinerary (catalog request)
            Booking(
                tourist_id=elena.id,
                package_id=havana.id,
                booking_date=days_ago(2),
                status=BookingStatus.PENDING,
                requested_start_date=today + timedelta(days=7),
                preferred_itinerary_id=approved.id,
            ),
            Booking(
                tourist_id=pedro.id,
                package_id=havana.id,
                booking_date=days_ago(6),
                status=BookingStatus.REJECTED,
                resolved_date=days_ago(5),
                rejection_reason="No quedan plazas para esas fechas.",
            ),
        ]
    )

    # Lucía's trip starts today; she has already done the first stop
    lucia_trip = Assignment(
        itinerary_id=approved.id,
        tourist_id=lucia.id,
        assignment_date=today,
        status=AssignmentStatus.IN_PROGRESS,
        admin_id=admin.id,
    )
    # Marco's trip finished a month ago, rated, with every stop rated or skipped
    marco_trip = Assignment(
        itinerary_id=approved.id,
        tourist_id=marco.id,
        assignment_date=days_ago(30),
        status=AssignmentStatus.FINISHED,
        admin_id=admin.id,
        rating=5,
        comment="Muy buen guía; el taller fue lo mejor del viaje.",
    )
    db.add_all([lucia_trip, marco_trip])
    db.flush()

    def visited(trip, stop, status, rating=None, comment=None) -> Visit:
        return Visit(
            itinerary_id=trip.itinerary_id,
            tourist_id=trip.tourist_id,
            assignment_date=trip.assignment_date,
            activity_id=stop.id,
            status=status,
            rating=rating,
            comment=comment,
        )

    db.add_all(
        [
            visited(lucia_trip, museum_visit, VisitStatus.DONE, 4),
            visited(marco_trip, museum_visit, VisitStatus.DONE, 4),
            visited(marco_trip, ceramics, VisitStatus.DONE, 5, "Aprendí muchísimo."),
            visited(marco_trip, tapas, VisitStatus.SKIPPED),
        ]
    )

    # Lucía asks her guide to change the workshop (RF-30)
    request = ModificationRequest(
        itinerary_id=lucia_trip.itinerary_id,
        tourist_id=lucia_trip.tourist_id,
        assignment_date=lucia_trip.assignment_date,
        guide_id=guide.id,
        description="¿Podemos cambiar el taller de cerámica? Tengo alergia a la arcilla.",
    )
    request.activities.append(ceramics)
    db.add(request)


def _user(db: Session, name: str, email: str) -> User:
    """Add a user with the demo password and return it with its id."""
    user = User(name=name, email=email, password_hash=hash_password(PASSWORD))
    db.add(user)
    db.flush()
    return user


def _activity_type(db: Session, code: str, name: str) -> ActivityType:
    found = db.get(ActivityType, code)
    if found is None:
        found = ActivityType(code=code, name=name)
        db.add(found)
    return found


def _category(db: Session, name: str) -> Category:
    found = db.scalars(select(Category).where(Category.name == name)).one_or_none()
    if found is None:
        found = Category(name=name)
        db.add(found)
        db.flush()
    return found


def _city(db: Session, name: str) -> City:
    found = db.scalars(select(City).where(City.name == name)).one_or_none()
    if found is None:
        found = City(name=name)
        db.add(found)
        db.flush()
    return found


def _attraction(name: str, address: str, meters_north: float) -> Attraction:
    """Place an attraction the given meters north of the first one."""
    return Attraction(
        name=name,
        address=address,
        latitude=LATITUDE + meters_north / METERS_PER_DEGREE,
        longitude=LONGITUDE,
    )


if __name__ == "__main__":
    main()
