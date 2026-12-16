"""Seed itineraries, trips and more places of Cuba on top of the starting catalog.

`scripts/seed_catalog.py` runs it after the catalog, on every start of the deployed API, and
like the catalog it does its work only once. Without an approved itinerary the tourist's
catalogue offers no package at all (RN-09), so this is what makes a new deployment usable.
The data is in `scripts/trips_data.py`.

The people here are made up and no one can log in as them: each password is random and is
never kept. The email of the operations manager is the mark that the trips were seeded.

An admin may have renamed or deleted part of the catalog by then. An itinerary that lacks its
package or any of its activities is left out, together with its trips, and the rest goes on.
"""

import secrets
import unicodedata
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.attraction import Attraction
from app.models.authorization import Authorization
from app.models.booking import Booking
from app.models.category import Category
from app.models.coverage import Coverage
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.package_validation import PackageValidation
from app.models.proportion_category import ProportionCategory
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
from scripts.seed_catalog import APP_GUIDE_EMAIL, Place, Plan
from scripts.trips_data import (
    GREEN_HAVANA,
    GROUPS,
    HEMINGWAY,
    NEW_CITIES,
    PENDING_ACTIVITIES,
    PENDING_BOOKINGS,
    PLACES,
    REJECTION,
    ROUTES,
    Route,
    Trip,
)

MANAGER_EMAIL = "operaciones@astarship.dev"

# Days ago of each step; the approvals come before the booking of the oldest trip
PACKAGE_REVIEWED, CREATED, VALIDATED, APPROVED = 75, 70, 68, 66
RECENTLY_CREATED, RECENTLY_VALIDATED = 3, 1

Stops = list[tuple[int, time, Activity]]


def seed(db: Session) -> str:
    """Seed the places, itineraries and trips once, commit, and say what was done."""
    if user_by_email(db, MANAGER_EMAIL) is not None:
        return "Trips already seeded; nothing to do."
    app_guide = user_by_email(db, APP_GUIDE_EMAIL)
    admin = db.scalars(select(Admin).order_by(Admin.id).limit(1)).first()
    if app_guide is None or admin is None:
        return "Trips not seeded: the catalog has to be there first."

    manager = _new_user(db, "Teresa Núñez", MANAGER_EMAIL)
    author = _new_user(db, "Yanet Morales", "yanet.guia@astarship.dev")
    reviewer = _new_user(db, "Rosa Díaz", "rosa.guia@astarship.dev")
    db.add_all(
        [
            OperationsManager(id=manager.id),
            Guide(id=author.id, specialty="Historia y patrimonio"),
            Guide(id=reviewer.id, specialty="Naturaleza y senderismo"),
        ]
    )
    db.flush()
    tourists = _add_groups(db, author.id)
    add_places(db, [*PLACES, *(p for city in NEW_CITIES for p in city.places)], app_guide.id)
    _add_pending_activities(db, author.id)
    for city in NEW_CITIES:
        add_package(
            db, city.package, city.destination, city.categories, admin.id, manager_id=manager.id
        )
    add_package(db, HEMINGWAY[0], "La Habana", HEMINGWAY[1], admin.id, manager_id=manager.id)
    add_package(db, GREEN_HAVANA[0], "La Habana", GREEN_HAVANA[1], admin.id, manager_id=None)

    authorized: set[int] = set()
    added = 0
    for route in ROUTES:
        package = _package(db, route.package)
        stops = [(day, start, _activity(db, name)) for day, start, name in route.stops]
        if package is None or any(activity is None for _, _, activity in stops):
            continue
        if package.id not in authorized:
            authorized.add(package.id)
            db.add_all(
                [
                    Authorization(guide_id=author.id, package_id=package.id, can_generate=True),
                    Authorization(guide_id=reviewer.id, package_id=package.id, can_validate=True),
                ]
            )
        itinerary = add_itinerary(db, route, package.id, stops, author.id)
        _add_reviews(db, itinerary, reviewer.id, manager.id)
        for trip in route.trips:
            _add_trip(db, itinerary, trip, tourists[trip.tourist], admin.id, stops)
        added += 1
    _add_pending_bookings(db, tourists)
    db.commit()
    return f"Trips of Cuba seeded: {added} itineraries."


def user_by_email(db: Session, email: str) -> User | None:
    """Return the user with that email, or None."""
    return db.scalars(select(User).where(User.email == email)).first()


def _package(db: Session, name: str) -> Package | None:
    return db.scalars(select(Package).where(Package.name == name)).first()


def _activity(db: Session, name: str) -> Activity | None:
    """Return the approved activity with that name, or None if an admin removed it."""
    return db.scalars(
        select(Activity)
        .where(Activity.name == name, Activity.status == ReviewStatus.APPROVED)
        .order_by(Activity.id)
    ).first()


def _category_ids(db: Session) -> dict[str, int]:
    return {category.name: category.id for category in db.scalars(select(Category))}


def days_ago(days: int) -> date:
    """Return the date that many days ago."""
    return date.today() - timedelta(days=days)


def moment(days: int) -> datetime:
    """Return ten in the morning, that many days ago."""
    return datetime.combine(days_ago(days), time(10), tzinfo=UTC)


def _new_user(db: Session, name: str, email: str) -> User:
    """Add a user whose random password is never kept, so no one can log in as them."""
    user = User(name=name, email=email, password_hash=hash_password(secrets.token_urlsafe(32)))
    db.add(user)
    db.flush()
    return user


def email_of(name: str) -> str:
    """Turn «Óscar Peña» into oscar.pena.viaje@astarship.dev."""
    plain = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
    return f"{plain.lower().replace(' ', '.')}.viaje@astarship.dev"


def _add_groups(db: Session, guide_id: int) -> dict[str, int]:
    """Add the travel groups with their tourists and return the id of each tourist by name."""
    tourists: dict[str, int] = {}
    for group_name, members in GROUPS.items():
        group = TravelGroup(name=group_name, guide_id=guide_id)
        db.add(group)
        db.flush()
        for name, age in members.items():
            user = _new_user(db, name, email_of(name))
            db.add(Tourist(id=user.id, age=age))
            db.flush()
            db.add(Membership(tourist_id=user.id, travel_group_id=group.id))
            tourists[name] = user.id
    db.flush()
    return tourists


def add_places(db: Session, places: list[Place], guide_id: int) -> None:
    """Add the attractions and activities that are not there yet."""
    categories = _category_ids(db)
    for place in places:
        # The same name may exist in another city, so the latitude has to match too
        attraction = db.scalars(
            select(Attraction).where(
                Attraction.name == place.name,
                func.abs(Attraction.latitude - place.latitude) < 0.05,
            )
        ).first()
        if attraction is None:
            attraction = Attraction(
                name=place.name,
                address=place.address,
                latitude=place.latitude,
                longitude=place.longitude,
            )
            db.add(attraction)
            db.flush()
        for plan in place.activities:
            if plan.category in categories and _activity(db, plan.name) is None:
                db.add(
                    _new_activity(
                        plan,
                        categories[plan.category],
                        attraction.id,
                        guide_id,
                        ReviewStatus.APPROVED,
                    )
                )
    db.flush()


def _add_pending_activities(db: Session, guide_id: int) -> None:
    """Add the activities that wait for an admin to review them."""
    categories = _category_ids(db)
    for place_name, plan in PENDING_ACTIVITIES:
        attraction = db.scalars(select(Attraction).where(Attraction.name == place_name)).first()
        if attraction is not None and plan.category in categories:
            db.add(
                _new_activity(
                    plan, categories[plan.category], attraction.id, guide_id, ReviewStatus.PENDING
                )
            )
    db.flush()


def _new_activity(
    plan: Plan, category_id: int, attraction_id: int, guide_id: int, status: ReviewStatus
) -> Activity:
    return Activity(
        name=plan.name,
        effort_level=plan.effort,
        duration=plan.minutes,
        status=status,
        activity_type_code=plan.activity_type,
        category_id=category_id,
        guide_id=guide_id,
        attraction_id=attraction_id,
    )


def add_package(
    db: Session,
    name: str,
    destination: str,
    category_names: list[str],
    admin_id: int,
    manager_id: int | None,
) -> None:
    """Add a package, approved by the manager; without a manager it waits for one."""
    if _package(db, name) is not None:
        return
    package = Package(
        name=name,
        destination=destination,
        admin_id=admin_id,
        status=ReviewStatus.PENDING if manager_id is None else ReviewStatus.APPROVED,
    )
    db.add(package)
    db.flush()
    categories = _category_ids(db)
    db.add_all(
        Coverage(category_id=categories[category], package_id=package.id)
        for category in category_names
        if category in categories
    )
    if manager_id is not None:
        db.add(
            PackageValidation(
                package_id=package.id,
                manager_id=manager_id,
                validation_date=moment(PACKAGE_REVIEWED),
                result=ValidationResult.APPROVED,
            )
        )
    db.flush()


def add_itinerary(
    db: Session,
    route: Route,
    package_id: int,
    stops: Stops,
    guide_id: int,
    created_days_ago: int | None = None,
) -> Itinerary:
    """Add an itinerary with its parameters and stops; by default the approved ones are older."""
    if created_days_ago is None:
        approved = route.status is ItineraryStatus.APPROVED
        created_days_ago = CREATED if approved else RECENTLY_CREATED
    created = days_ago(created_days_ago)
    itinerary = Itinerary(
        creation_date=created,
        submitted_date=created,
        status=route.status,
        activity_count=len(stops),
        package_id=package_id,
        guide_id=guide_id,
    )
    db.add(itinerary)
    db.flush()
    categories = _category_ids(db)
    db.add_all(
        ProportionType(itinerary_id=itinerary.id, activity_type_code=code, value=value)
        for code, value in route.types.items()
    )
    db.add_all(
        ProportionCategory(itinerary_id=itinerary.id, category_id=categories[name], value=value)
        for name, value in route.categories.items()
        if name in categories
    )
    db.add_all(
        ItineraryComposition(
            itinerary_id=itinerary.id, activity_id=activity.id, day=day, order=order, start_time=at
        )
        for order, (day, at, activity) in enumerate(stops, start=1)
    )
    db.flush()
    return itinerary


def _add_reviews(db: Session, itinerary: Itinerary, guide_id: int, manager_id: int) -> None:
    """Add the guide's validation and the manager's approval that the status implies."""
    if itinerary.status is ItineraryStatus.PENDING:
        return
    approved = itinerary.status is ItineraryStatus.APPROVED
    rejected = itinerary.status is ItineraryStatus.REJECTED
    db.add(
        ItineraryValidation(
            itinerary_id=itinerary.id,
            guide_id=guide_id,
            validation_date=moment(VALIDATED if approved else RECENTLY_VALIDATED),
            result=not rejected,
            observations=REJECTION if rejected else "Buen ritmo y buen reparto del esfuerzo.",
        )
    )
    if approved:
        db.add(
            ItineraryApproval(
                itinerary_id=itinerary.id,
                manager_id=manager_id,
                approval_date=moment(APPROVED),
                result=ApprovalResult.APPROVED,
            )
        )
    db.flush()


def _add_trip(
    db: Session, itinerary: Itinerary, trip: Trip, tourist_id: int, admin_id: int, stops: Stops
) -> None:
    """Add a finished trip with its booking, the visit to each stop and the change asked for."""
    start = days_ago(trip.days_ago)
    db.add(
        Booking(
            tourist_id=tourist_id,
            package_id=itinerary.package_id,
            booking_date=start - timedelta(days=10),
            requested_start_date=start,
            status=BookingStatus.ASSIGNED,
            itinerary_id=itinerary.id,
            resolved_date=start - timedelta(days=8),
        )
    )
    db.add(
        Assignment(
            itinerary_id=itinerary.id,
            tourist_id=tourist_id,
            assignment_date=start,
            status=AssignmentStatus.FINISHED,
            admin_id=admin_id,
            rating=trip.rating,
            comment=trip.comment,
        )
    )
    db.flush()
    db.add_all(
        Visit(
            itinerary_id=itinerary.id,
            tourist_id=tourist_id,
            assignment_date=start,
            activity_id=activity.id,
            status=VisitStatus.SKIPPED if mark == "-" else VisitStatus.DONE,
            rating=None if mark == "-" else int(mark),
        )
        for (_, _, activity), mark in zip(stops, trip.stops, strict=True)
    )
    if trip.request is not None:
        request = ModificationRequest(
            itinerary_id=itinerary.id,
            tourist_id=tourist_id,
            assignment_date=start,
            guide_id=itinerary.guide_id,
            request_date=datetime.combine(start - timedelta(days=2), time(18)),
            description=trip.request.description,
            status=trip.request.status,
            result=trip.request.result,
        )
        request.activities.append(stops[trip.request.stop][2])
        db.add(request)
    db.flush()


def _add_pending_bookings(db: Session, tourists: dict[str, int]) -> None:
    """Add the bookings that wait for an admin to assign them an itinerary."""
    for name, package_name, days in PENDING_BOOKINGS:
        package = _package(db, package_name)
        if package is not None:
            db.add(
                Booking(
                    tourist_id=tourists[name],
                    package_id=package.id,
                    booking_date=date.today(),
                    requested_start_date=date.today() + timedelta(days=days),
                    status=BookingStatus.PENDING,
                )
            )
    db.flush()
