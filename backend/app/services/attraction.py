"""Attraction service."""

from collections.abc import Sequence
from math import floor

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.attraction import Attraction
from app.models.city import City
from app.models.user.user import User
from app.schemas.activity import ActivityRead
from app.schemas.attraction import (
    AttractionAlternative,
    AttractionConnection,
    AttractionCreate,
    AttractionDetail,
    AttractionRead,
    AttractionRoute,
    AttractionSummary,
    AttractionUpdate,
)
from app.services.activity import select_for_read, visible_to
from app.services.alternatives import AlternativesService
from app.services.attraction_network import store as network_store
from app.services.attraction_network.graph import AttractionNetwork
from app.services.attraction_network.routing import Route
from app.services.attraction_network.tariff import Travel


def list_attractions(db: Session) -> list[Attraction]:
    """Return all attractions ordered by id."""
    return list(db.scalars(select(Attraction).order_by(Attraction.id)))


def get_attraction(db: Session, attraction_id: int) -> Attraction | None:
    """Return an attraction by id, or None if it doesn't exist."""
    return db.get(Attraction, attraction_id)


def list_summaries(db: Session, viewer: User) -> list[AttractionSummary]:
    """Return every attraction with how many activities the user can see there, ordered by id."""
    return [
        AttractionSummary(
            **AttractionRead.model_validate(attraction).model_dump(), activity_count=count
        )
        for attraction, count in activities_count_by_attractions(db, viewer)
    ]


def get_summary(db: Session, attraction: Attraction, viewer: User) -> AttractionSummary:
    """Return the attraction with how many activities the user can see there."""
    count = db.scalar(
        select(func.count(Activity.id)).where(
            Activity.attraction_id == attraction.id, visible_to(viewer)
        )
    )
    return AttractionSummary(
        **AttractionRead.model_validate(attraction).model_dump(), activity_count=count or 0
    )


def get_detail(db: Session, attraction: Attraction, viewer: User) -> AttractionDetail:
    """Return the attraction with the activities the user can see and its connections."""
    activities = activities_by_attraction(db, attraction.id, viewer)
    return AttractionDetail(
        **AttractionRead.model_validate(attraction).model_dump(),
        activity_count=len(activities),
        activities=[ActivityRead.model_validate(activity) for activity in activities],
        connections=connections_of(db, attraction.id),
    )


def connections_of(db: Session, attraction_id: int) -> list[AttractionConnection]:
    """Return the connections of an attraction in the network, quickest first."""
    network = network_store.get_network(db)
    # Each connection is rounded on its own: they are separate trips, not the legs of a route
    return [
        connection
        for edge in network.edges_from(attraction_id)
        for connection in _connections(network, [edge.target], [edge.travel])
    ]


def find_alternatives(
    db: Session,
    attraction_id: int,
    activity: Activity,
    minutes: int | None = None,
    itinerary_id: int | None = None,
) -> list[AttractionAlternative]:
    """Return the alternatives to an activity from an attraction, the soonest finished first.

    Without minutes, every reachable one is returned. With an itinerary, the activities
    already in it are not proposed.
    """
    network = network_store.get_network(db)
    return [
        AttractionAlternative(
            activity=ActivityRead.model_validate(alternative.activity),
            quickest=_route(network, alternative.quickest),
            cheapest=alternative.cheapest and _route(network, alternative.cheapest),
        )
        for alternative in AlternativesService().find(
            db, attraction_id, activity, minutes, itinerary_id
        )
    ]


def split_rounded(values: list[float], unit: float = 1) -> list[int]:
    """Round the legs of a route to whole units so that they add up to the rounded total.

    Each leg is rounded down, and the units still missing to reach the rounded total go,
    one each, to the legs that lost the most in that rounding (largest remainder method).
    """
    exact = [value / unit for value in values]
    whole = [floor(value) for value in exact]
    missing = round(sum(exact)) - sum(whole)
    lost_most = sorted(range(len(exact)), key=lambda i: exact[i] - whole[i], reverse=True)
    for i in lost_most[:missing]:
        whole[i] += 1
    return whole


def split_minutes(seconds: list[float]) -> list[int]:
    """The legs in whole minutes, adding up to the total; never less than one minute a leg.

    Only a leg under half a minute can make the sum go over the total.
    """
    return [max(1, minutes) for minutes in split_rounded(seconds, unit=60)]


def _connections(
    network: AttractionNetwork, stops: Sequence[int], travels: Sequence[Travel]
) -> list[AttractionConnection]:
    """Each travel as the connection to its stop, rounded so that they add up to the totals."""
    minutes = split_minutes([travel.seconds for travel in travels])
    meters = split_rounded([travel.meters for travel in travels])
    cents = split_rounded([travel.cost for travel in travels], unit=0.01)
    return [
        AttractionConnection(
            attraction_id=stop,
            name=network.node(stop).name,
            meters=leg_meters,
            minutes=leg_minutes,
            cost=leg_cents / 100,
            mode=travel.mode,
        )
        for stop, travel, leg_minutes, leg_meters, leg_cents in zip(
            stops, travels, minutes, meters, cents, strict=True
        )
    ]


def _route(network: AttractionNetwork, route: Route) -> AttractionRoute:
    """A route with its totals, each leg as the connection to the next stop.

    The totals are those of the legs added up, so what the guide sees adds up.
    """
    legs = _connections(network, route.stops[1:], route.legs)
    return AttractionRoute(
        minutes=sum(leg.minutes for leg in legs),
        cost=round(sum(leg.cost for leg in legs), 2),
        meters=sum(leg.meters for leg in legs),
        legs=legs,
    )


def _check_city(db: Session, city_id: int | None) -> None:
    """Raise LookupError if a city was picked that does not exist."""
    if city_id is not None and db.get(City, city_id) is None:
        raise LookupError("City not found")


def create_attraction(db: Session, data: AttractionCreate) -> Attraction:
    """Create and persist a new attraction; LookupError if its city does not exist."""
    _check_city(db, data.city_id)
    attraction = Attraction(**data.model_dump())
    db.add(attraction)
    db.commit()
    network_store.invalidate()
    db.refresh(attraction)
    return attraction


def update_attraction(db: Session, attraction: Attraction, data: AttractionUpdate) -> Attraction:
    """Apply partial updates to an existing attraction; LookupError if its city does not exist."""
    _check_city(db, data.city_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(attraction, field, value)
    db.commit()
    network_store.invalidate()
    db.refresh(attraction)
    return attraction


def delete_attraction(db: Session, attraction: Attraction) -> None:
    """Delete an attraction."""
    if attraction.activities:
        raise ValueError("Attraction still has activities")
    db.delete(attraction)
    db.commit()
    network_store.invalidate()


def activities_by_attraction(db: Session, attraction_id: int, viewer: User) -> list[Activity]:
    """Return the activities of an attraction that the user can see, ordered by name."""
    if db.get(Attraction, attraction_id) is None:
        raise LookupError("Attraction not found")
    statement = (
        select_for_read()
        .where(Activity.attraction_id == attraction_id, visible_to(viewer))
        .order_by(Activity.name)
    )
    return list(db.scalars(statement))


def activities_count_by_attractions(db: Session, viewer: User) -> list[tuple[Attraction, int]]:
    """Return every attraction with how many of its activities the user can see, including zero."""
    # The condition goes in the join, not in a WHERE: a WHERE would drop the attractions whose
    # activities are all hidden, instead of counting zero for them
    rows = db.execute(
        select(Attraction, func.count(Activity.id))
        .outerjoin(Activity, and_(Activity.attraction_id == Attraction.id, visible_to(viewer)))
        .group_by(Attraction.id)
        .order_by(Attraction.id)
    )
    return [(attraction, count) for attraction, count in rows]
