"""Seed more guides, seven destinations and a year of trips over what is already there.

`scripts/seed_catalog.py` runs it last, on every start of the deployed API, and it does its
work only once: the email of its first guide is the mark. The data is in
`scripts/history_data.py`; the trips come from a generator with a fixed seed, so every
database gets the same ones.

What `scripts/seed_trips.py` left under one author is shared among all the guides, so that
the reports compare several. Only what the seeds created is touched, and an itinerary that
someone is travelling or about to travel keeps its guide.
"""

import secrets
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import cycle
from random import Random

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.activity import Activity
from app.models.assignment import Assignment
from app.models.authorization import Authorization
from app.models.booking import Booking
from app.models.itinerary import Itinerary
from app.models.itinerary_approval import ItineraryApproval
from app.models.itinerary_composition import ItineraryComposition
from app.models.itinerary_validation import ItineraryValidation
from app.models.membership import Membership
from app.models.modification_request import ModificationRequest
from app.models.package import Package
from app.models.status import (
    ApprovalResult,
    AssignmentStatus,
    BookingStatus,
    ItineraryStatus,
    ModificationRequestStatus,
    ReviewStatus,
    VisitStatus,
)
from app.models.travel_group import TravelGroup
from app.models.user.admin import Admin
from app.models.user.guide import Guide
from app.models.user.tourist import Tourist
from app.models.user.user import User
from app.models.visit import Visit
from scripts.history_data import (
    EVENING,
    GROUPS,
    GUIDES,
    GUIDES_BY_CITY,
    MORE_HAVANA,
    NEW_CITIES,
    REQUESTS,
    TOURS,
    TRIP_COMMENTS,
    UPCOMING_GROUP,
    UPCOMING_IN_DAYS,
    UPCOMING_PACKAGE,
    VISIT_COMMENTS,
    Tour,
)
from scripts.seed_catalog import APP_GUIDE_EMAIL, CITIES
from scripts.seed_trips import (
    MANAGER_EMAIL,
    add_itinerary,
    add_package,
    add_places,
    days_ago,
    email_of,
    moment,
    user_by_email,
)
from scripts.trips_data import NEW_CITIES as FIRST_CITIES
from scripts.trips_data import PLACES, Route

AUTHOR_EMAIL = "yanet.guia@astarship.dev"
REVIEWER_EMAIL = "rosa.guia@astarship.dev"

# The emails are public, in this repository: the password is all that protects the accounts
MIN_PASSWORD_LENGTH = 12

DAY_START, LUNCH, EVENING_START = 9 * 60, 12 * 60 + 30, 20 * 60
BREAK_MINUTES = 30
BOOKED_BEFORE, RESOLVED_BEFORE = 10, 8

# How often a stop is skipped, by its effort level
SKIP_CHANCE = {1: 0.04, 2: 0.10, 3: 0.25}


@dataclass
class _Offer:
    """An approved itinerary a tourist can travel, with its stops in order."""

    itinerary: Itinerary
    stops: list[Activity]
    oldest_trip: int  # days ago; before that it was not approved yet


def guide_email(name: str) -> str:
    """Return the email of one of the seeded guides."""
    return f"{GUIDES[name][0]}.guia@astarship.dev"


def seed(db: Session) -> str:
    """Seed the guides, the destinations and the trips once, commit, and say what was done."""
    if user_by_email(db, guide_email(next(iter(GUIDES)))) is not None:
        return "History already seeded; nothing to do."
    app_guide = user_by_email(db, APP_GUIDE_EMAIL)
    manager = user_by_email(db, MANAGER_EMAIL)
    author = user_by_email(db, AUTHOR_EMAIL)
    reviewer = user_by_email(db, REVIEWER_EMAIL)
    admin = db.scalars(select(Admin).order_by(Admin.id).limit(1)).first()
    if None in (app_guide, manager, author, reviewer, admin):
        return "History not seeded: the catalog and its trips have to be there first."

    # One random password that is never kept: no one can log in as any of them
    password_hash = hash_password(secrets.token_urlsafe(32))
    guides = _add_guides(db, password_hash)
    _share_activities(db, app_guide.id, [author.id, reviewer.id, *guides.values()])
    _share_itineraries(db, author.id, [author.id, *guides.values()])

    for city in NEW_CITIES:
        writers = cycle(guides[name] for name in GUIDES_BY_CITY[city.destination])
        for place in city.places:
            add_places(db, [place], next(writers))
        add_package(
            db, city.package, city.destination, city.categories, admin.id, manager_id=manager.id
        )
    add_places(db, MORE_HAVANA, guides[GUIDES_BY_CITY["La Habana"][0]])

    for tour in TOURS:
        _add_tour(db, tour, guides, manager.id)
    travellers = _add_travellers(db, guides, password_hash)
    trips = _add_trips(db, travellers, admin.id, list(guides.values()))
    db.commit()
    return f"History of Cuba seeded: {len(TOURS)} itineraries and {trips} trips."


def open_guide_accounts(db: Session) -> str:
    """Give the seeded guides the password of SEED_GUIDES_PASSWORD, so that people can try them.

    It runs on every start, so changing the variable changes the password. Removing it leaves
    the last one in place.
    """
    password = get_settings().seed_guides_password
    if not password:
        return "Guide accounts closed: SEED_GUIDES_PASSWORD is not set."
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Guide accounts unchanged: use at least {MIN_PASSWORD_LENGTH} characters."
    emails = [AUTHOR_EMAIL, REVIEWER_EMAIL, *map(guide_email, GUIDES)]
    guides = db.scalars(
        select(User).join(Guide, Guide.id == User.id).where(User.email.in_(emails))
    ).all()
    # They share the hash, so it is checked once: each check is slow on purpose
    current = {guide.password_hash for guide in guides}
    if len(current) == 1 and verify_password(password, current.pop()):
        return "Guide accounts already open; nothing to do."
    password_hash = hash_password(password)
    for guide in guides:
        guide.password_hash = password_hash
    db.commit()
    return f"Guide accounts open: {len(guides)}."


def _add_guides(db: Session, password_hash: str) -> dict[str, int]:
    ids: dict[str, int] = {}
    for name, (_, specialty) in GUIDES.items():
        user = User(name=name, email=guide_email(name), password_hash=password_hash)
        db.add(user)
        db.flush()
        db.add(Guide(id=user.id, specialty=specialty))
        ids[name] = user.id
    db.flush()
    return ids


def _share_activities(db: Session, owner_id: int, guide_ids: list[int]) -> None:
    """Hand the activities the seeds gave to the app guide out to the other guides."""
    seeded = {
        plan.name
        for place in [*PLACES, *(p for city in [*CITIES, *FIRST_CITIES] for p in city.places)]
        for plan in place.activities
    }
    activities = db.scalars(
        select(Activity)
        .where(Activity.guide_id == owner_id, Activity.name.in_(seeded))
        .order_by(Activity.id)
    )
    for activity, guide_id in zip(activities, cycle(guide_ids), strict=False):
        activity.guide_id = guide_id
    db.flush()


def _share_itineraries(db: Session, owner_id: int, guide_ids: list[int]) -> None:
    """Hand the itineraries of the first author out, except the ones with a trip ahead.

    Their reviewer is none of these guides, so no one ends up having reviewed their own.
    """
    busy = select(Assignment.itinerary_id).where(Assignment.status != AssignmentStatus.FINISHED)
    itineraries = db.scalars(
        select(Itinerary)
        .where(Itinerary.guide_id == owner_id, Itinerary.id.not_in(busy))
        .order_by(Itinerary.id)
    )
    for itinerary, guide_id in zip(itineraries, cycle(guide_ids), strict=False):
        if guide_id == owner_id:
            continue
        itinerary.guide_id = guide_id
        _authorize(db, guide_id, itinerary.package_id, can_generate=True)
        db.execute(
            update(ModificationRequest)
            .where(
                ModificationRequest.itinerary_id == itinerary.id,
                ModificationRequest.guide_id == owner_id,
            )
            .values(guide_id=guide_id)
        )
    db.flush()


def _authorize(
    db: Session, guide_id: int, package_id: int, *, can_generate=False, can_validate=False
) -> None:
    """Let a guide generate or validate in a package, keeping what they could already do."""
    authorization = db.get(Authorization, (guide_id, package_id))
    if authorization is None:
        authorization = Authorization(
            guide_id=guide_id, package_id=package_id, can_generate=False, can_validate=False
        )
        db.add(authorization)
    authorization.can_generate = authorization.can_generate or can_generate
    authorization.can_validate = authorization.can_validate or can_validate
    db.flush()


def schedule(days: list[list[tuple[str, int]]]) -> list[tuple[int, time, str]]:
    """Give each activity (name, minutes) its day and start: lunch at noon, shows at night."""
    stops = []
    for day, activities in enumerate(days, start=1):
        minute = DAY_START
        for name, duration in activities:
            if name.startswith("Almuerzo"):
                minute = max(minute, LUNCH)
            elif name in EVENING:
                minute = max(minute, EVENING_START)
            stops.append((day, time(*divmod(minute, 60)), name))
            minute += duration + BREAK_MINUTES
    return stops


def shares(values: Iterable[str]) -> dict[str, int]:
    """Return the percentage of each value, whole numbers that add up to 100."""
    counts = Counter(values)
    total = sum(counts.values())
    result = {value: round(100 * count / total) for value, count in counts.items()}
    result[max(result, key=lambda value: result[value])] += 100 - sum(result.values())
    return result


def _add_tour(db: Session, tour: Tour, guides: dict[str, int], manager_id: int) -> None:
    """Add an itinerary and its reviews, unless an admin removed something it needs."""
    package = db.scalars(select(Package).where(Package.name == tour.package)).first()
    names = [name for day in tour.days for name in day]
    found = {
        activity.name: activity
        for activity in db.scalars(
            select(Activity)
            .where(Activity.name.in_(names), Activity.status == ReviewStatus.APPROVED)
            .order_by(Activity.id.desc())
        )
    }
    if package is None or len(found) != len(set(names)):
        return
    pair = [guides[name] for name in GUIDES_BY_CITY[package.destination]]
    author_id, reviewer_id = pair[tour.guide], pair[1 - tour.guide]
    _authorize(db, author_id, package.id, can_generate=True)
    _authorize(db, reviewer_id, package.id, can_validate=True)

    stops = schedule([[(name, found[name].duration) for name in day] for day in tour.days])
    route = Route(
        tour.package,
        tour.status,
        shares(found[name].activity_type_code for name in names),
        shares(found[name].category.name for name in names),
        stops,
    )
    itinerary = add_itinerary(
        db,
        route,
        package.id,
        [(day, start, found[name]) for day, start, name in stops],
        author_id,
        created_days_ago=tour.created_days_ago,
    )
    if tour.status is ItineraryStatus.PENDING:
        return
    db.add(
        ItineraryValidation(
            itinerary_id=itinerary.id,
            guide_id=reviewer_id,
            validation_date=moment(tour.created_days_ago - 2),
            result=tour.status is not ItineraryStatus.REJECTED,
            observations=tour.observations or "Horarios y esfuerzo bien repartidos.",
        )
    )
    if tour.status is ItineraryStatus.APPROVED:
        db.add(
            ItineraryApproval(
                itinerary_id=itinerary.id,
                manager_id=manager_id,
                approval_date=moment(tour.created_days_ago - 4),
                result=ApprovalResult.APPROVED,
            )
        )
    db.flush()


def _add_travellers(
    db: Session, guides: dict[str, int], password_hash: str
) -> dict[str, dict[int, int]]:
    """Add the groups with their tourists; return the age of each tourist id, by group."""
    result: dict[str, dict[int, int]] = {}
    for group_name, (guide, members) in GROUPS.items():
        group = TravelGroup(name=group_name, guide_id=guides[guide])
        users = [
            User(name=name, email=email_of(name), password_hash=password_hash) for name in members
        ]
        db.add_all([group, *users])
        db.flush()
        result[group_name] = dict(zip((user.id for user in users), members.values(), strict=True))
        db.add_all(Tourist(id=user_id, age=age) for user_id, age in result[group_name].items())
        db.flush()
        db.add_all(
            Membership(tourist_id=user_id, travel_group_id=group.id)
            for user_id in result[group_name]
        )
    db.flush()
    return result


def _offers(db: Session) -> list[_Offer]:
    """Return the approved itineraries of the seeds, whose approval date is known."""
    rows = db.execute(
        select(Itinerary, ItineraryApproval.approval_date)
        .join(ItineraryApproval, ItineraryApproval.itinerary_id == Itinerary.id)
        .join(User, User.id == ItineraryApproval.manager_id)
        .where(Itinerary.status == ItineraryStatus.APPROVED, User.email == MANAGER_EMAIL)
        .order_by(Itinerary.id)
    ).all()
    offers = []
    for itinerary, approval_date in rows:
        stops = db.scalars(
            select(Activity)
            .join(ItineraryComposition, ItineraryComposition.activity_id == Activity.id)
            .where(ItineraryComposition.itinerary_id == itinerary.id)
            .order_by(ItineraryComposition.order)
        )
        approved = (date.today() - approval_date.date()).days
        offers.append(_Offer(itinerary, list(stops), approved - BOOKED_BEFORE - 1))
    return offers


def _add_trips(
    db: Session, groups: dict[str, dict[int, int]], admin_id: int, guide_ids: list[int]
) -> int:
    """Give every new tourist several trips through the year and return how many there are."""
    random = Random(2026)
    offers = _offers(db)
    upcoming = [
        offer
        for offer in offers
        if db.get(Package, offer.itinerary.package_id).name == UPCOMING_PACKAGE
    ]
    # How much people like each activity, whatever its effort
    appeal = {
        activity_id: random.uniform(-0.5, 0.4)
        for activity_id in sorted({stop.id for offer in offers for stop in offer.stops})
    }
    trips: list[tuple[_Offer, int, int, int]] = []
    for group_name, members in groups.items():
        for tourist_id, age in members.items():
            booked = set()
            if group_name == UPCOMING_GROUP and upcoming:
                booked.add(upcoming[0].itinerary.package_id)
                _add_assignment(db, upcoming[0].itinerary, tourist_id, admin_id, -UPCOMING_IN_DAYS)
            start = random.randint(6, 50)
            while True:
                options = [
                    offer
                    for offer in offers
                    if offer.oldest_trip >= start and offer.itinerary.package_id not in booked
                ]
                if not options:
                    break
                offer = random.choice(options)
                booked.add(offer.itinerary.package_id)
                trips.append((offer, tourist_id, age, start))
                start += random.randint(25, 70)

    visits: list[Visit] = []
    requests: list[ModificationRequest] = []
    for offer, tourist_id, age, start in trips:
        assignment = _add_assignment(db, offer.itinerary, tourist_id, admin_id, start)
        marks = [_mark(random, stop, appeal[stop.id], age) for stop in offer.stops]
        rated = [mark for mark in marks if mark is not None]
        mean = sum(rated) / len(rated) if rated else 3
        assignment.rating = max(2, min(5, round(mean + random.uniform(-0.4, 0.4))))
        assignment.comment = random.choice(TRIP_COMMENTS[assignment.rating])
        for stop, mark in zip(offer.stops, marks, strict=True):
            visits.append(
                Visit(
                    itinerary_id=offer.itinerary.id,
                    tourist_id=tourist_id,
                    assignment_date=assignment.assignment_date,
                    activity_id=stop.id,
                    status=VisitStatus.SKIPPED if mark is None else VisitStatus.DONE,
                    rating=mark,
                    comment=random.choice(VISIT_COMMENTS[mark])
                    if mark is not None and random.random() < 0.3
                    else None,
                )
            )
        if random.random() < 0.18:
            requests.append(_request(random, offer, assignment, guide_ids))
    db.flush()
    db.add_all([*visits, *requests])
    db.flush()
    return len(trips)


def _mark(random: Random, activity: Activity, appeal: float, age: int) -> int | None:
    """Return the rating of a visit, or None if it was skipped; effort weighs on both."""
    tired = activity.effort_level > 1 and age >= 60
    if random.random() < SKIP_CHANCE[activity.effort_level] * (2 if tired else 1):
        return None
    score = 4.6 + appeal - 0.4 * (activity.effort_level - 1) - (0.4 if tired else 0)
    return max(1, min(5, round(random.gauss(score, 0.6))))


def _add_assignment(
    db: Session, itinerary: Itinerary, tourist_id: int, admin_id: int, start_days_ago: int
) -> Assignment:
    """Add a trip and its booking; a negative number of days ago is a trip still to come."""
    start = days_ago(start_days_ago)
    ahead = start_days_ago < 0
    booked = days_ago(BOOKED_BEFORE) if ahead else start - timedelta(days=BOOKED_BEFORE)
    assignment = Assignment(
        itinerary_id=itinerary.id,
        tourist_id=tourist_id,
        assignment_date=start,
        status=AssignmentStatus.ASSIGNED if ahead else AssignmentStatus.FINISHED,
        admin_id=admin_id,
    )
    db.add_all(
        [
            Booking(
                tourist_id=tourist_id,
                package_id=itinerary.package_id,
                booking_date=booked,
                requested_start_date=start,
                status=BookingStatus.ASSIGNED,
                itinerary_id=itinerary.id,
                resolved_date=booked + timedelta(days=BOOKED_BEFORE - RESOLVED_BEFORE),
            ),
            assignment,
        ]
    )
    return assignment


def _request(
    random: Random, offer: _Offer, assignment: Assignment, guide_ids: list[int]
) -> ModificationRequest:
    """Return a change asked for two days before the trip, about its hardest stop."""
    description, result = random.choice(REQUESTS)
    support = random.choice(guide_ids)
    request = ModificationRequest(
        itinerary_id=offer.itinerary.id,
        tourist_id=assignment.tourist_id,
        assignment_date=assignment.assignment_date,
        guide_id=offer.itinerary.guide_id,
        request_date=datetime.combine(assignment.assignment_date - timedelta(days=2), time(18)),
        description=description,
        status=ModificationRequestStatus.RESOLVED if result else ModificationRequestStatus.DENIED,
        result=result or "No era posible con los horarios de ese día.",
        support_guide_id=support
        if support != offer.itinerary.guide_id and random.random() < 0.5
        else None,
    )
    request.activities.append(max(offer.stops, key=lambda stop: stop.effort_level))
    return request
