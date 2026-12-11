"""City service."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.city import City
from app.schemas.city import CityCreate


def list_cities(db: Session) -> list[City]:
    """Return every city, by name."""
    return list(db.scalars(select(City).order_by(City.name)))


def get_city(db: Session, city_id: int) -> City | None:
    """Return the city with that id, or None."""
    return db.get(City, city_id)


def find_city_by_name(db: Session, name: str) -> City | None:
    """Return the city with exactly that name, or None.

    A destination written by hand only links to a city when it is spelled the same.
    """
    return db.scalars(select(City).where(City.name == name)).first()


def create_city(db: Session, data: CityCreate) -> City:
    """Add a city.

    Raises:
        ValueError: If a city with the same name exists, ignoring case ("viñales").
    """
    clash = db.scalars(select(City).where(func.lower(City.name) == data.name.lower())).first()
    if clash is not None:
        raise ValueError(f"The city {clash.name} already exists")
    city = City(name=data.name)
    db.add(city)
    db.commit()
    db.refresh(city)
    return city
