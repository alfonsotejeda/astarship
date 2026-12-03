"""Attraction service."""

from math import floor

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.attraction import Attraction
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
    return [
        _connection(network, edge.target, edge.travel, split_minutes([edge.travel.seconds])[0])
        for edge in network.edges_from(attraction_id)
    ]


def find_alternatives(
    db: Session, attraction_id: int, activity: Activity, minutes: int
) -> list[AttractionAlternative]:
    """Return the alternatives to an activity from an attraction, the soonest reached first."""
    network = network_store.get_network(db)
    return [
        AttractionAlternative(
            activity=ActivityRead.model_validate(alternative.activity),
            quickest=_route(network, alternative.quickest),
            cheapest=alternative.cheapest and _route(network, alternative.cheapest),
        )
        for alternative in AlternativesService().find(db, attraction_id, activity, minutes)
    ]


def split_minutes(seconds: list[float]) -> list[int]:
    """Round the legs of a route to whole minutes so that they add up to the rounded total.

    Each leg is rounded down, and the minutes still missing to reach the rounded total go,
    one each, to the legs that lost the most in that rounding (largest remainder method).
    A leg never shows less than one minute; only then may the sum go over the total.
    """
    exact = [leg / 60 for leg in seconds]
    minutes = [floor(leg) for leg in exact]
    missing = round(sum(exact)) - sum(minutes)
    lost_most = sorted(range(len(exact)), key=lambda i: exact[i] - minutes[i], reverse=True)
    for i in lost_most[:missing]:
        minutes[i] += 1
    return [max(1, leg) for leg in minutes]


def _connection(
    network: AttractionNetwork, target: int, travel: Travel, minutes: int
) -> AttractionConnection:
    """A travel to the target attraction, rounded for display."""
    return AttractionConnection(
        attraction_id=target,
        name=network.node(target).name,
        meters=round(travel.meters),
        minutes=minutes,
        cost=round(travel.cost, 2),
        mode=travel.mode,
    )


def _route(network: AttractionNetwork, route: Route) -> AttractionRoute:
    """A route with its totals, each leg as the connection to the next stop.

    The minutes of the route are those of its legs added up, so what the guide sees adds up.
    """
    leg_minutes = split_minutes([leg.seconds for leg in route.legs])
    return AttractionRoute(
        minutes=sum(leg_minutes),
        cost=round(route.cost, 2),
        meters=round(route.meters),
        legs=[
            _connection(network, stop, travel, minutes)
            for stop, travel, minutes in zip(route.stops[1:], route.legs, leg_minutes, strict=True)
        ],
    )


def create_attraction(db: Session, data: AttractionCreate) -> Attraction:
    """Create and persist a new attraction."""
    attraction = Attraction(**data.model_dump())
    db.add(attraction)
    db.commit()
    network_store.invalidate()
    db.refresh(attraction)
    return attraction


def update_attraction(db: Session, attraction: Attraction, data: AttractionUpdate) -> Attraction:
    """Apply partial updates to an existing attraction."""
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
