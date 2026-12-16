"""Seed the starting catalog of Cuba: attractions, activities and one package per city.

It runs on every start of the deployed API, before uvicorn:

    alembic upgrade head && python -m scripts.seed_catalog && uvicorn app.main:app ...

and does its work only once. The catalog belongs to an app guide who doesn't exist: no one
knows its password, so no one can log in with it. Its email is the mark that the catalog was
already seeded. Once it is there, the seed leaves everything alone, so whatever the admins
delete or rename later stays that way.

The packages need an admin. With ``SEED_ADMIN_EMAIL`` and ``SEED_ADMIN_PASSWORD`` set, the
seed creates that admin if it is missing, and the packages are its. Otherwise they belong to
the first admin in the database. With no admin at all, nothing is seeded and the next start
tries again.

`scripts/seed_trips.py` and `scripts/seed_history.py` follow it, with more places, the
itineraries and the trips.

With ``SEED_GUIDES_PASSWORD`` set (12 characters or more), the guides of those two seeds can
log in with it. Without it, their accounts stay closed.

A failure never stops the API from starting: the seed rolls back, says why and exits.

Coordinates come from OpenStreetMap (Nominatim) and Wikipedia, checked against each other.
Each address ends with the city, the same text as the destination of its package.
"""

import secrets
import sys
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (  # noqa: F401  every model, as in migrations/env.py, so relationships resolve
    activity_validation,
    assignment,
    authorization,
    booking,
    itinerary,
    itinerary_approval,
    itinerary_composition,
    itinerary_validation,
    membership,
    modification_request,
    package_validation,
    proportion_category,
    proportion_type,
    travel_group,
    visit,
)
from app.models.activity import Activity
from app.models.activity_type import ActivityType
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.package import Package
from app.models.status import ReviewStatus
from app.models.user import operations_manager, tourist  # noqa: F401
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.user import User

APP_GUIDE_NAME = "Guía de Astarship"
APP_GUIDE_EMAIL = "catalogo@astarship.dev"

# Effort levels of an activity
LOW, MEDIUM, HIGH = 1, 2, 3

ACTIVITY_TYPES = {"visita": "Visita", "excursion": "Excursión", "taller": "Taller"}


@dataclass(frozen=True)
class Plan:
    """An activity: name, category, type code, effort level and minutes."""

    name: str
    category: str
    activity_type: str
    effort: int
    minutes: int


@dataclass(frozen=True)
class Place:
    """An attraction and the activities that take place there."""

    name: str
    address: str
    latitude: float
    longitude: float
    activities: list[Plan]


@dataclass(frozen=True)
class City:
    """A destination, its approved package and its attractions.

    ``center`` and ``radius_km`` are only there to check the coordinates: every place has to
    be within that distance of the center.
    """

    destination: str
    package: str
    categories: list[str]
    center: tuple[float, float]
    radius_km: float
    places: list[Place] = field(default_factory=list)


HAVANA = City(
    destination="La Habana",
    package="La Habana clásica",
    categories=["Historia", "Cultura", "Gastronomía"],
    center=(23.1360, -82.3600),
    radius_km=15,
    places=[
        Place(
            "Capitolio Nacional",
            "Paseo del Prado, Centro Habana, La Habana",
            23.13528,
            -82.35944,
            [Plan("Visita guiada al Capitolio", "Historia", "visita", LOW, 90)],
        ),
        Place(
            "Castillo de los Tres Reyes del Morro",
            "Carretera de La Cabaña, Habana del Este, La Habana",
            23.150464,
            -82.356664,
            [
                Plan("Recorrido por el Castillo del Morro", "Historia", "visita", MEDIUM, 90),
                Plan("Atardecer sobre la bahía", "Naturaleza", "visita", LOW, 60),
            ],
        ),
        Place(
            "Fortaleza de San Carlos de La Cabaña",
            "Carretera de La Cabaña, Habana del Este, La Habana",
            23.146268,
            -82.349282,
            [Plan("Ceremonia del cañonazo de las nueve", "Historia", "visita", LOW, 60)],
        ),
        Place(
            "Plaza de Armas",
            "Calle Obispo esquina a Tacón, La Habana Vieja, La Habana",
            23.14016,
            -82.349522,
            [Plan("Paseo por las plazas de La Habana Vieja", "Historia", "excursion", MEDIUM, 150)],
        ),
        Place(
            "Plaza de la Catedral",
            "Calle Empedrado, La Habana Vieja, La Habana",
            23.140877,
            -82.351644,
            [Plan("Visita a la Catedral de La Habana", "Cultura", "visita", LOW, 45)],
        ),
        Place(
            "Plaza Vieja",
            "Calle Mercaderes esquina a Brasil, La Habana Vieja, La Habana",
            23.136075,
            -82.350025,
            [Plan("Cata de cerveza artesanal en la Plaza Vieja", "Gastronomía", "taller", LOW, 60)],
        ),
        Place(
            "Museo de la Revolución",
            "Calle Refugio 1, La Habana Vieja, La Habana",
            23.14156,
            -82.356688,
            [Plan("Visita al Museo de la Revolución", "Historia", "visita", LOW, 120)],
        ),
        Place(
            "Museo Nacional de Bellas Artes",
            "Calle Trocadero entre Zulueta y Monserrate, La Habana Vieja, La Habana",
            23.140222,
            -82.357194,
            [Plan("Arte cubano en Bellas Artes", "Cultura", "visita", LOW, 120)],
        ),
        Place(
            "Gran Teatro de La Habana Alicia Alonso",
            "Paseo del Prado 458, Centro Habana, La Habana",
            23.136828,
            -82.359604,
            [Plan("Función del Ballet Nacional de Cuba", "Cultura", "visita", LOW, 150)],
        ),
        Place(
            "Callejón de Hamel",
            "Calle Hamel, Cayo Hueso, Centro Habana, La Habana",
            23.138719,
            -82.375338,
            [
                Plan("Rumba de domingo en el Callejón de Hamel", "Cultura", "visita", MEDIUM, 120),
                Plan("Taller de percusión afrocubana", "Cultura", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "Plaza de la Revolución",
            "Avenida Paseo, Plaza de la Revolución, La Habana",
            23.131375,
            -82.394334,
            [
                Plan(
                    "Recorrido en coche clásico hasta la Plaza de la Revolución",
                    "Historia",
                    "excursion",
                    LOW,
                    120,
                )
            ],
        ),
        Place(
            "Hotel Nacional de Cuba",
            "Calle 21 esquina a O, Vedado, La Habana",
            23.143199,
            -82.380692,
            [Plan("Mojito en los jardines del Hotel Nacional", "Gastronomía", "visita", LOW, 60)],
        ),
        Place(
            "Fábrica de Arte Cubano",
            "Calle 26 esquina a 11, Vedado, La Habana",
            23.12767,
            -82.409652,
            [Plan("Noche en la Fábrica de Arte Cubano", "Cultura", "visita", LOW, 180)],
        ),
        Place(
            "El Floridita",
            "Calle Obispo 557 esquina a Monserrate, La Habana Vieja, La Habana",
            23.137317,
            -82.357324,
            [
                Plan("Daiquirí en El Floridita", "Gastronomía", "visita", LOW, 45),
                Plan("Ruta de Hemingway por La Habana Vieja", "Historia", "excursion", MEDIUM, 150),
            ],
        ),
        Place(
            "La Bodeguita del Medio",
            "Calle Empedrado 207, La Habana Vieja, La Habana",
            23.140839,
            -82.352279,
            [
                Plan("Mojito en La Bodeguita del Medio", "Gastronomía", "visita", LOW, 45),
                Plan("Clase de coctelería cubana", "Gastronomía", "taller", LOW, 90),
            ],
        ),
        Place(
            "La Guarida",
            "Calle Concordia 418, Centro Habana, La Habana",
            23.13834,
            -82.368335,
            [Plan("Cena en La Guarida", "Gastronomía", "visita", LOW, 120)],
        ),
        Place(
            "Sloppy Joe's",
            "Calle Zulueta 252 esquina a Ánimas, La Habana Vieja, La Habana",
            23.139419,
            -82.358184,
            [Plan("Almuerzo en Sloppy Joe's", "Gastronomía", "visita", LOW, 75)],
        ),
        Place(
            "Heladería Coppelia",
            "Calle 23 esquina a L, Vedado, La Habana",
            23.139062,
            -82.384277,
            [Plan("Helado en Coppelia", "Gastronomía", "visita", LOW, 45)],
        ),
    ],
)

TRINIDAD = City(
    destination="Trinidad",
    package="Trinidad colonial",
    categories=["Historia", "Cultura", "Naturaleza", "Gastronomía"],
    center=(21.8052, -79.9845),
    radius_km=20,
    places=[
        Place(
            "Plaza Mayor",
            "Plaza Mayor, centro histórico, Trinidad",
            21.805187,
            -79.984476,
            [
                Plan(
                    "Paseo por el centro histórico de Trinidad",
                    "Historia",
                    "excursion",
                    MEDIUM,
                    120,
                )
            ],
        ),
        Place(
            "Museo Romántico",
            "Calle Fernando Hernández Echerri 52, Trinidad",
            21.805531,
            -79.98433,
            [Plan("Visita al Museo Romántico", "Cultura", "visita", LOW, 60)],
        ),
        Place(
            "Convento de San Francisco de Asís",
            "Calle Piro Guinart 59, Trinidad",
            21.8063,
            -79.984891,
            [Plan("Subida al campanario de San Francisco", "Historia", "visita", MEDIUM, 45)],
        ),
        Place(
            "Palacio Cantero",
            "Calle Simón Bolívar 423, Trinidad",
            21.804817,
            -79.985615,
            [Plan("Museo Histórico Municipal y su mirador", "Historia", "visita", LOW, 60)],
        ),
        Place(
            "Casa de la Música",
            "Calle Juan Manuel Márquez, escalinata de la Plaza Mayor, Trinidad",
            21.805592,
            -79.983341,
            [
                Plan("Noche de salsa en la escalinata", "Cultura", "visita", MEDIUM, 120),
                Plan("Clase de salsa", "Cultura", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "La Canchánchara",
            "Calle Rubén Martínez Villena 90, Trinidad",
            21.806171,
            -79.985379,
            [
                Plan("Canchánchara con música en vivo", "Gastronomía", "visita", LOW, 45),
                Plan(
                    "Taller de canchánchara: miel, limón y aguardiente",
                    "Gastronomía",
                    "taller",
                    LOW,
                    45,
                ),
            ],
        ),
        Place(
            "Playa Ancón",
            "Península de Ancón, Casilda, Trinidad",
            21.73163,
            -79.995618,
            [Plan("Día de playa en Ancón", "Naturaleza", "excursion", LOW, 240)],
        ),
        Place(
            "Torre Manaca Iznaga",
            "Carretera a Condado, Manaca Iznaga, Trinidad",
            21.842344,
            -79.866525,
            [Plan("Subida a la Torre Manaca Iznaga", "Historia", "visita", MEDIUM, 60)],
        ),
        Place(
            "Valle de los Ingenios",
            "Condado, Valle de los Ingenios, Trinidad",
            21.86729,
            -79.837948,
            [
                Plan(
                    "Excursión a caballo por el Valle de los Ingenios",
                    "Naturaleza",
                    "excursion",
                    MEDIUM,
                    180,
                )
            ],
        ),
        Place(
            "Topes de Collantes",
            "Parque Natural Topes de Collantes, Trinidad",
            21.915878,
            -80.017715,
            [Plan("Senderismo al Salto del Caburní", "Naturaleza", "excursion", HIGH, 240)],
        ),
    ],
)

VINALES = City(
    destination="Viñales",
    package="Valle de Viñales",
    categories=["Naturaleza", "Cultura", "Gastronomía"],
    center=(22.6166, -83.7090),
    radius_km=25,
    places=[
        Place(
            "Parque José Martí",
            "Calle Salvador Cisneros, centro del pueblo, Viñales",
            22.616606,
            -83.709035,
            [Plan("Paseo por el pueblo de Viñales", "Cultura", "visita", LOW, 60)],
        ),
        Place(
            "Mirador de Los Jazmines",
            "Carretera a Viñales, Los Jazmines, Viñales",
            22.596367,
            -83.723726,
            [Plan("Vista del valle desde Los Jazmines", "Naturaleza", "visita", LOW, 45)],
        ),
        Place(
            "Mural de la Prehistoria",
            "Carretera Viñales - Pons, Valle de Dos Hermanas, Viñales",
            22.619519,
            -83.742853,
            [Plan("Visita al Mural de la Prehistoria", "Cultura", "visita", LOW, 45)],
        ),
        Place(
            "Cueva del Indio",
            "Carretera a Puerto Esperanza, San Vicente, Viñales",
            22.66854,
            -83.70706,
            [Plan("Paseo en bote por la Cueva del Indio", "Naturaleza", "excursion", LOW, 60)],
        ),
        Place(
            "Gran Caverna de Santo Tomás",
            "Carretera a El Moncada, El Moncada, Viñales",
            22.547596,
            -83.843016,
            [
                Plan(
                    "Espeleología en la Gran Caverna de Santo Tomás",
                    "Naturaleza",
                    "excursion",
                    HIGH,
                    150,
                )
            ],
        ),
        Place(
            "Finca Agroecológica El Paraíso",
            "Carretera al Cementerio, Viñales",
            22.62502,
            -83.691489,
            [
                Plan("Almuerzo campesino en El Paraíso", "Gastronomía", "visita", LOW, 90),
                Plan("Taller de agricultura ecológica", "Naturaleza", "taller", LOW, 60),
            ],
        ),
        Place(
            "Casa del Veguero",
            "Carretera a Viñales, km 25, Viñales",
            22.607937,
            -83.712133,
            [
                Plan(
                    "Ruta a caballo entre vegas de tabaco", "Naturaleza", "excursion", MEDIUM, 180
                ),
                Plan("Cómo se tuerce un puro", "Cultura", "taller", LOW, 60),
            ],
        ),
    ],
)

CITIES = [HAVANA, TRINIDAD, VINALES]


def main() -> None:
    """Seed the catalog and its trips; a failure is reported but never stops the API."""
    from scripts import seed_history, seed_trips  # here, because they import this module

    steps = (
        ("Catalog", seed),
        ("Trips", seed_trips.seed),
        ("History", seed_history.seed),
        ("Guide access", seed_history.open_guide_accounts),
    )
    for name, step in steps:
        db = SessionLocal()
        try:
            print(step(db))
        except Exception as error:  # the API has to start even if the seed breaks
            db.rollback()
            print(f"{name} seed failed, nothing was saved: {error!r}", file=sys.stderr)
        finally:
            db.close()


def seed(db: Session) -> str:
    """Seed the environment admin and the catalog, commit, and say what was done."""
    admin = _environment_admin(db)
    if _app_guide(db) is not None:
        db.commit()
        return "Catalog already seeded; nothing to do."
    if admin is None:
        admin = db.scalars(select(Admin).order_by(Admin.id).limit(1)).first()
    if admin is None:
        return (
            "Catalog not seeded: there is no admin to own the packages. "
            "Set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD, or create an admin."
        )
    _seed_catalog(db, admin.id)
    db.commit()
    return "Catalog of Cuba seeded: La Habana, Trinidad and Viñales."


def _environment_admin(db: Session) -> Admin | None:
    """Return the admin of SEED_ADMIN_EMAIL, created with SEED_ADMIN_PASSWORD if missing.

    A user who already has that email keeps their account as it is: the seed never makes an
    existing user an admin.
    """
    settings = get_settings()
    if not settings.seed_admin_email or not settings.seed_admin_password:
        return None
    user = db.scalars(select(User).where(User.email == settings.seed_admin_email)).first()
    if user is not None:
        return db.get(Admin, user.id)
    user = User(
        name=settings.seed_admin_name,
        email=settings.seed_admin_email,
        password_hash=hash_password(settings.seed_admin_password),
    )
    db.add(user)
    db.flush()
    admin = Admin(id=user.id)
    db.add(admin)
    db.flush()
    return admin


def _app_guide(db: Session) -> User | None:
    return db.scalars(select(User).where(User.email == APP_GUIDE_EMAIL)).first()


def _seed_catalog(db: Session, admin_id: int) -> None:
    """Add the app guide, the attractions, the activities and the packages."""
    # A random password that is never kept: no one can log in as this guide
    guide = User(
        name=APP_GUIDE_NAME,
        email=APP_GUIDE_EMAIL,
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(guide)
    db.flush()
    db.add(Guide(id=guide.id, specialty="Catálogo de Cuba"))

    # The base catalog comes from the migrations; created here only if it is missing
    for code, name in ACTIVITY_TYPES.items():
        if db.get(ActivityType, code) is None:
            db.add(ActivityType(code=code, name=name))
    names = {name for city in CITIES for name in city.categories}
    names |= {
        plan.category for city in CITIES for place in city.places for plan in place.activities
    }
    categories = {name: _category(db, name) for name in sorted(names)}

    for city in CITIES:
        for place in city.places:
            attraction = Attraction(
                name=place.name,
                address=place.address,
                latitude=place.latitude,
                longitude=place.longitude,
            )
            db.add(attraction)
            db.flush()
            db.add_all(
                Activity(
                    name=plan.name,
                    effort_level=plan.effort,
                    duration=plan.minutes,
                    status=ReviewStatus.APPROVED,
                    activity_type_code=plan.activity_type,
                    category_id=categories[plan.category].id,
                    guide_id=guide.id,
                    attraction_id=attraction.id,
                )
                for plan in place.activities
            )
        package = Package(
            name=city.package,
            destination=city.destination,
            admin_id=admin_id,
            status=ReviewStatus.APPROVED,
        )
        db.add(package)
        db.flush()
        db.add_all(
            Coverage(category_id=categories[name].id, package_id=package.id)
            for name in city.categories
        )
    db.flush()


def _category(db: Session, name: str) -> Category:
    found = db.scalars(select(Category).where(Category.name == name)).first()
    if found is None:
        found = Category(name=name)
        db.add(found)
        db.flush()
    return found


if __name__ == "__main__":
    main()
