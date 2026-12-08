"""Alternatives to an activity that can't take place at its time (RF-33).

The candidates are the approved activities of the same category and type. From the attraction
where the group is, one search per strategy finds the route to all of them at once. Given the
minutes the group has, only those it can reach and do in time are proposed; without them,
every reachable one is, so the guide sees the quickest even when it doesn't fit.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.itinerary_composition import ItineraryComposition
from app.models.status import ReviewStatus
from app.services.activity import select_for_read
from app.services.attraction_network import store as network_store
from app.services.attraction_network.routing import (
    DijkstraCostStrategy,
    DijkstraTimeStrategy,
    Route,
    RouteStrategy,
)


@dataclass(frozen=True)
class Alternative:
    """An activity that can replace the original, with the two ways of getting there."""

    activity: Activity
    quickest: Route
    cheapest: Route | None  # None when the cheapest route makes the group run out of time


class AlternativesService:
    """Proposes alternatives; the routes come from the strategies it is given (Strategy)."""

    def __init__(
        self,
        quickest: RouteStrategy | None = None,
        cheapest: RouteStrategy | None = None,
    ) -> None:
        """Take the strategies for the quickest and the cheapest route; Dijkstra by default."""
        self._quickest = quickest or DijkstraTimeStrategy()
        self._cheapest = cheapest or DijkstraCostStrategy()

    def find(
        self,
        db: Session,
        origin_id: int,
        activity: Activity,
        minutes: int | None = None,
        itinerary_id: int | None = None,
    ) -> list[Alternative]:
        """Return the alternatives to an activity from an attraction, the soonest finished first.

        Soonest finished means travelling the quickest way and then doing the activity: the
        first one is the quickest alternative, and if it doesn't fit in the minutes, none does.

        Args:
            db: Database session.
            origin_id: Attraction where the group is.
            activity: The activity that can't take place.
            minutes: Time the group has to travel to the alternative and do it. Without it,
                every alternative the group can reach is proposed, whatever it takes.
            itinerary_id: The itinerary the group follows, if any: its activities are already
                planned, so they are not proposed.
        """
        network = network_store.get_network(db)
        quickest_routes = self._quickest.routes_from(network, origin_id)
        cheapest_routes = self._cheapest.routes_from(network, origin_id)

        alternatives = []
        for candidate in _candidates(db, activity, itinerary_id):
            quickest = quickest_routes.get(candidate.attraction_id)
            if quickest is None:
                continue  # out of reach: no route joins the two attractions
            if minutes is not None and not _fits(quickest, candidate, minutes):
                continue  # not even the quickest way arrives in time
            cheapest = cheapest_routes[candidate.attraction_id]
            alternatives.append(
                Alternative(
                    activity=candidate,
                    quickest=quickest,
                    cheapest=cheapest
                    if minutes is None or _fits(cheapest, candidate, minutes)
                    else None,
                )
            )

        alternatives.sort(
            key=lambda alternative: (
                _finish_seconds(alternative.quickest, alternative.activity),
                alternative.activity.id,
            )
        )
        return alternatives


def _candidates(db: Session, activity: Activity, itinerary_id: int | None) -> list[Activity]:
    """Approved activities of the same category and type, other than the activity itself.

    Those already in the itinerary are left out too. They are read with everything ActivityRead
    shows, so returning them costs no extra queries.
    """
    statement = select_for_read().where(
        Activity.status == ReviewStatus.APPROVED,
        Activity.category_id == activity.category_id,
        Activity.activity_type_code == activity.activity_type_code,
        Activity.id != activity.id,
    )
    if itinerary_id is not None:
        # A subquery, so it is still one query however long the itinerary is
        planned = select(ItineraryComposition.activity_id).where(
            ItineraryComposition.itinerary_id == itinerary_id
        )
        statement = statement.where(Activity.id.not_in(planned))
    return list(db.scalars(statement))


def _finish_seconds(route: Route, candidate: Activity) -> float:
    """How long it takes to travel the route and then do the candidate."""
    return route.seconds + candidate.duration * 60


def _fits(route: Route, candidate: Activity, minutes: int) -> bool:
    """Whether travelling the route and then doing the candidate takes no more than the minutes."""
    return _finish_seconds(route, candidate) <= minutes * 60
