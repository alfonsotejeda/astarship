"""Catalog service for the tourist-facing package catalogue (RN-09)."""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.attraction import Attraction
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_composition import ItineraryComposition
from app.models.package import Package
from app.models.status import ItineraryStatus, ReviewStatus
from app.models.user.user import User
from app.models.visit import Visit
from app.schemas.attraction import AttractionRead
from app.schemas.catalog import (
    CatalogDay,
    CatalogItinerary,
    CatalogPackage,
    CatalogPackageDetail,
    CatalogStop,
    EffortCounts,
)
from app.schemas.category import CategoryRead


@dataclass
class _PackageData:
    """Everything the catalogue shows of one offered package."""

    itineraries: list[CatalogItinerary]
    categories: list[CategoryRead]
    attractions: list[AttractionRead]
    rating: float | None


def list_catalog_packages(db: Session) -> list[CatalogPackage]:
    """List the approved packages that have at least one approved itinerary (RN-09)."""
    statement = (
        select(Package)
        .join(Itinerary, Itinerary.package_id == Package.id)
        .where(
            Package.status == ReviewStatus.APPROVED,
            Itinerary.status == ItineraryStatus.APPROVED,
        )
        .distinct()
        .order_by(Package.name, Package.id)
    )
    entries = _package_data(db, list(db.scalars(statement)))
    return [_to_package(package, data) for package, data in entries]


def get_catalog_package(db: Session, package_id: int) -> CatalogPackageDetail | None:
    """Return an offered package with its approved itineraries and attractions, or None."""
    package = db.get(Package, package_id)
    if package is None or package.status is not ReviewStatus.APPROVED:
        return None

    entries = _package_data(db, [package])
    if not entries:
        return None

    package, data = entries[0]
    return CatalogPackageDetail(
        **_to_package(package, data).model_dump(),
        itineraries=data.itineraries,
        attractions=data.attractions,
    )


def _to_package(package: Package, data: _PackageData) -> CatalogPackage:
    """Build the summary of a package from the approved itineraries that are offered."""
    day_counts = [len(itinerary.days) for itinerary in data.itineraries]
    return CatalogPackage(
        id=package.id,
        name=package.name,
        destination=package.destination,
        categories=data.categories,
        itinerary_count=len(data.itineraries),
        min_days=min(day_counts, default=0),
        max_days=max(day_counts, default=0),
        attraction_count=len(data.attractions),
        rating=data.rating,
    )


def _package_data(db: Session, packages: list[Package]) -> list[tuple[Package, _PackageData]]:
    """Load the approved itineraries, categories, attractions and ratings of the packages."""
    package_ids = [package.id for package in packages]
    if not package_ids:
        return []

    itineraries = list(
        db.scalars(
            select(Itinerary)
            .where(
                Itinerary.package_id.in_(package_ids),
                Itinerary.status == ItineraryStatus.APPROVED,
            )
            .order_by(Itinerary.id)
        )
    )
    by_package: dict[int, list[Itinerary]] = {package_id: [] for package_id in package_ids}
    for itinerary in itineraries:
        by_package[itinerary.package_id].append(itinerary)

    # RN-09: a package without an approved itinerary is not offered
    offered = [package for package in packages if by_package[package.id]]
    if not offered:
        return []

    itinerary_ids = [itinerary.id for itinerary in itineraries]
    rows = _compositions_by_itinerary(db, itinerary_ids)
    guide_names = _guide_names(db, [itinerary.guide_id for itinerary in itineraries])
    itinerary_ratings = _ratings_by_itinerary(db, itinerary_ids)
    package_ratings = _ratings_by_package(db, [package.id for package in offered])
    categories = _categories_by_package(db, [package.id for package in offered])
    attractions = _attractions_by_package(db, [package.id for package in offered])

    return [
        (
            package,
            _PackageData(
                itineraries=[
                    _to_itinerary(
                        itinerary,
                        rows.get(itinerary.id, []),
                        guide_names.get(itinerary.guide_id, ""),
                        itinerary_ratings.get(itinerary.id),
                    )
                    for itinerary in by_package[package.id]
                ],
                categories=categories.get(package.id, []),
                attractions=attractions.get(package.id, []),
                rating=package_ratings.get(package.id),
            ),
        )
        for package in offered
    ]


def _to_itinerary(
    itinerary: Itinerary,
    rows: list[tuple[ItineraryComposition, Activity, Attraction | None]],
    guide_name: str,
    rating: float | None,
) -> CatalogItinerary:
    """Build the catalogue view of an approved itinerary."""
    days: dict[int, list[tuple[ItineraryComposition, Activity, Attraction | None]]] = {}
    for row in rows:
        days.setdefault(row[0].day, []).append(row)

    return CatalogItinerary(
        id=itinerary.id,
        guide_name=guide_name,
        activity_count=len(rows),
        effort=_effort_counts(rows),
        rating=rating,
        days=[
            CatalogDay(
                day=day,
                # Itineraries have no start date yet: their days start on the creation date
                date=itinerary.creation_date + timedelta(days=day - 1),
                stops=[
                    _to_stop(composition, activity, attraction)
                    for composition, activity, attraction in days[day]
                ],
            )
            for day in sorted(days)
        ],
    )


def _to_stop(
    composition: ItineraryComposition,
    activity: Activity,
    attraction: Attraction | None,
) -> CatalogStop:
    """Build one stop of a catalogue itinerary day."""
    return CatalogStop(
        activity_id=activity.id,
        order=composition.order,
        start_time=composition.start_time,
        activity_name=activity.name,
        attraction_id=attraction.id if attraction is not None else None,
        attraction_name=attraction.name if attraction is not None else None,
        activity_type_code=activity.activity_type_code,
        effort_level=activity.effort_level,
        duration_minutes=activity.duration,
    )


def _effort_counts(
    rows: list[tuple[ItineraryComposition, Activity, Attraction | None]],
) -> EffortCounts:
    """Count the activities of each effort band, using the same bands as the frontend."""
    counts = EffortCounts(low=0, medium=0, high=0)
    for _, activity, _ in rows:
        if activity.effort_level <= 1:
            counts.low += 1
        elif activity.effort_level == 2:
            counts.medium += 1
        else:
            counts.high += 1
    return counts


def _compositions_by_itinerary(
    db: Session, itinerary_ids: list[int]
) -> dict[int, list[tuple[ItineraryComposition, Activity, Attraction | None]]]:
    """Return the stops of each itinerary ordered by day and order."""
    if not itinerary_ids:
        return {}

    statement = (
        select(ItineraryComposition, Activity, Attraction)
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .outerjoin(Attraction, Attraction.id == Activity.attraction_id)
        .where(ItineraryComposition.itinerary_id.in_(itinerary_ids))
        .order_by(
            ItineraryComposition.itinerary_id,
            ItineraryComposition.day,
            ItineraryComposition.order,
        )
    )
    rows: dict[int, list[tuple[ItineraryComposition, Activity, Attraction | None]]] = {}
    for composition, activity, attraction in db.execute(statement):
        rows.setdefault(composition.itinerary_id, []).append((composition, activity, attraction))
    return rows


def _guide_names(db: Session, guide_ids: list[int]) -> dict[int, str]:
    """Return the name of each guide; a guide id is also its user id."""
    if not guide_ids:
        return {}
    statement = select(User.id, User.name).where(User.id.in_(guide_ids))
    return dict(db.execute(statement).all())


def _ratings_by_itinerary(db: Session, itinerary_ids: list[int]) -> dict[int, float | None]:
    """Return each itinerary's mean of the trips' overall ratings."""
    if not itinerary_ids:
        return {}

    trips = _trip_ratings()
    statement = (
        select(trips.c.itinerary_id, func.avg(trips.c.rating))
        .where(trips.c.itinerary_id.in_(itinerary_ids))
        .group_by(trips.c.itinerary_id)
    )
    return {itinerary_id: _round_rating(rating) for itinerary_id, rating in db.execute(statement)}


def _ratings_by_package(db: Session, package_ids: list[int]) -> dict[int, float | None]:
    """Return each package's mean of the trips' overall ratings on its approved itineraries."""
    if not package_ids:
        return {}

    trips = _trip_ratings()
    statement = (
        select(Itinerary.package_id, func.avg(trips.c.rating))
        .join(trips, trips.c.itinerary_id == Itinerary.id)
        .where(
            Itinerary.package_id.in_(package_ids),
            Itinerary.status == ItineraryStatus.APPROVED,
        )
        .group_by(Itinerary.package_id)
    )
    return {package_id: _round_rating(rating) for package_id, rating in db.execute(statement)}


def _trip_ratings():
    """Return the overall rating of every trip: the mean of its rated visits.

    A trip is one tourist's assignment of an itinerary. Averaging trips (instead of
    individual visits) gives every tourist the same weight in the package's rating.
    """
    return (
        select(
            Visit.itinerary_id.label("itinerary_id"),
            func.avg(Visit.rating).label("rating"),
        )
        .where(Visit.status == "done", Visit.rating.is_not(None))
        .group_by(Visit.itinerary_id, Visit.tourist_id, Visit.assignment_date)
        .subquery()
    )


def _round_rating(rating: float | None) -> float | None:
    """Round an SQL average the same way the visit service does."""
    return None if rating is None else round(float(rating), 2)


def _categories_by_package(db: Session, package_ids: list[int]) -> dict[int, list[CategoryRead]]:
    """Return the categories assigned to each package, ordered by name."""
    if not package_ids:
        return {}

    statement = (
        select(Coverage.package_id, Category)
        .join(Category, Category.id == Coverage.category_id)
        .where(Coverage.package_id.in_(package_ids))
        .order_by(Coverage.package_id, Category.name)
    )
    categories: dict[int, list[CategoryRead]] = {package_id: [] for package_id in package_ids}
    for package_id, category in db.execute(statement):
        categories[package_id].append(CategoryRead.model_validate(category))
    return categories


def _attractions_by_package(db: Session, package_ids: list[int]) -> dict[int, list[AttractionRead]]:
    """Return the unique attractions visited by each package's approved itineraries."""
    if not package_ids:
        return {}

    statement = (
        select(Itinerary.package_id, Attraction)
        .join(ItineraryComposition, ItineraryComposition.itinerary_id == Itinerary.id)
        .join(Activity, Activity.id == ItineraryComposition.activity_id)
        .join(Attraction, Attraction.id == Activity.attraction_id)
        .where(
            Itinerary.package_id.in_(package_ids),
            Itinerary.status == ItineraryStatus.APPROVED,
        )
        .distinct()
        .order_by(Itinerary.package_id, Attraction.name)
    )
    attractions: dict[int, list[AttractionRead]] = {package_id: [] for package_id in package_ids}
    for package_id, attraction in db.execute(statement):
        attractions[package_id].append(AttractionRead.model_validate(attraction))
    return attractions
