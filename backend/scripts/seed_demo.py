"""Fill an empty local database with a small demo of RF-33 (alternatives to an activity).

Run it from `backend/` once the migrations are applied:

    uv run python -m scripts.seed_demo

Three attractions in a line, so the quickest and the cheapest route differ:

    Museo de la Ciudad --1100 m-- Plaza de Armas --200 m-- Galería B

With the project's tariff (on foot up to 1200 m, taxi beyond), Museo -> Galería B is a taxi
of about 10 min and 3.95 USD, or about 22 min on foot through the Plaza, free.

The guide's itinerary starts day 1 at the Museo at 09:00 and goes on at 12:00, so if the
visit can't take place the window is 12:00 - 09:00 - 30 min of break = 150 min. Of the
activities that could replace it, only the concert at Galería B and the model room at the
Museo itself fit: the others are too long, of another type or of another category.
"""

from datetime import date, time

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (  # noqa: F401  every model, so that their relationships resolve
    activity_validation,
    assignment,
    booking,
    coverage,
    itinerary_approval,
    itinerary_validation,
    membership,
    modification_request,
    proportion_category,
    proportion_type,
    travel_group,
)
from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.attraction import Attraction
from app.models.authorization import Authorization
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.proportion_type import ProportionType
from app.models.status import ItineraryStatus, ReviewStatus
from app.models.user import operations_manager, tourist  # noqa: F401
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.user import User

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
    print(f"Seeded. Log in as guia@astarship.dev or admin@astarship.dev / {PASSWORD}")


def _seed(db: Session) -> None:
    """Add every demo record to the session."""
    visit = ActivityType(code="visita", name="Visita")
    workshop = ActivityType(code="taller", name="Taller")
    culture = Category(name="Cultura")
    food = Category(name="Gastronomía")
    db.add_all([visit, workshop, culture, food])

    admin = User(name="Admin", email="admin@astarship.dev", password_hash=hash_password(PASSWORD))
    guide = User(name="Guía", email="guia@astarship.dev", password_hash=hash_password(PASSWORD))
    db.add_all([admin, guide])
    db.flush()
    db.add_all([Admin(id=admin.id), Guide(id=guide.id, specialty="Historia de La Habana")])

    museum = _attraction("Museo de la Ciudad", "Plaza de Armas, La Habana Vieja", meters_north=0)
    square = _attraction("Plaza de Armas", "Calle Tacón, La Habana Vieja", meters_north=1100)
    gallery = _attraction("Galería B", "Calle Obispo, La Habana Vieja", meters_north=1300)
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
    db.add_all(
        [
            museum_visit,
            ceramics,
            tapas,
            # Alternatives to the museum visit: same type and category, and they fit in 150 min
            activity("Concierto en la Galería B", gallery, visit, culture, 90),
            activity("Sala de maquetas del Museo", museum, visit, culture, 45),
            # Same type and category, but too long for the window
            activity("Maratón fotográfico de La Habana", gallery, visit, culture, 240),
        ]
    )

    package = Package(
        name="La Habana colonial",
        destination="La Habana",
        admin_id=admin.id,
        status=ReviewStatus.APPROVED,
    )
    db.add(package)
    db.flush()
    db.add(Authorization(guide_id=guide.id, package_id=package.id, can_generate=True))
    db.add_all(Coverage(package_id=package.id, category_id=c.id) for c in (culture, food))

    itinerary = Itinerary(
        creation_date=date.today(),
        status=ItineraryStatus.APPROVED,
        activity_count=3,
        package_id=package.id,
        guide_id=guide.id,
    )
    db.add(itinerary)
    db.flush()
    # The proportions the guide asked for when generating it, as the detail screen shows them
    db.add_all(
        ProportionType(itinerary_id=itinerary.id, activity_type_code=code, value=value)
        for code, value in ((visit.code, 70), (workshop.code, 30))
    )
    stops = [
        (museum_visit, 1, 1, time(9)),
        (ceramics, 1, 2, time(12)),
        (tapas, 2, 3, time(10)),
    ]
    db.add_all(
        ItineraryComposition(
            itinerary_id=itinerary.id,
            activity_id=stop.id,
            day=day,
            order=order,
            start_time=start_time,
        )
        for stop, day, order, start_time in stops
    )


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
