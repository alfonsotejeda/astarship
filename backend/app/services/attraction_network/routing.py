"""Best routes over the attraction network (RF-33).

Dijkstra from one origin finds the best route to every attraction it can reach in a single
pass, so all the alternatives to an activity are compared with one search (PA-10).
"""

import heapq
from collections.abc import Callable
from dataclasses import dataclass
from math import inf
from typing import Protocol

from app.services.attraction_network.graph import AttractionNetwork
from app.services.attraction_network.tariff import Travel

# The two numbers of a travel the search minimizes: the first decides, the second breaks ties
Weight = Callable[[Travel], tuple[float, float]]

_NOTHING = (0.0, 0.0)
_UNREACHED = (inf, inf)


@dataclass(frozen=True)
class Route:
    """How to go from the origin to an attraction: the attractions it passes and each travel."""

    stops: tuple[int, ...]  # attraction ids, from the origin to the destination
    legs: tuple[Travel, ...]  # legs[i] goes from stops[i] to stops[i + 1]

    @property
    def seconds(self) -> float:
        """Total duration of the route, in seconds."""
        return sum(leg.seconds for leg in self.legs)

    @property
    def cost(self) -> float:
        """Total cost of the route."""
        return sum(leg.cost for leg in self.legs)

    @property
    def meters(self) -> float:
        """Total distance of the route, in meters."""
        return sum(leg.meters for leg in self.legs)


def shortest_routes(network: AttractionNetwork, origin: int, weight: Weight) -> dict[int, Route]:
    """Return the route of least weight from the origin to every attraction it can reach.

    The origin is included, with a route that has no legs. Attractions out of reach are left
    out, and so is everything when the origin is not in the network.
    """
    if network.node(origin) is None:
        return {}

    best = {origin: _NOTHING}  # the least weight found so far to each attraction
    came_from: dict[int, tuple[int, Travel]] = {}  # the attraction before it, and the travel
    done: set[int] = set()  # attractions whose weight can no longer improve
    pending = [(_NOTHING, origin)]  # heap of (weight so far, attraction), the least on top

    while pending:
        so_far, current = heapq.heappop(pending)
        if current in done:
            continue  # an outdated entry: a lighter one already settled it
        done.add(current)

        for edge in network.edges_from(current):
            through_current = _add(so_far, weight(edge.travel))
            if through_current < best.get(edge.target, _UNREACHED):
                best[edge.target] = through_current
                came_from[edge.target] = (current, edge.travel)
                heapq.heappush(pending, (through_current, edge.target))

    return {destination: _route_to(destination, came_from) for destination in done}


def _add(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] + b[0], a[1] + b[1])


def _route_to(destination: int, came_from: dict[int, tuple[int, Travel]]) -> Route:
    """Walk back from the destination to the origin, following where each attraction came from."""
    stops = [destination]
    legs: list[Travel] = []
    while stops[-1] in came_from:
        previous, travel = came_from[stops[-1]]
        stops.append(previous)
        legs.append(travel)
    return Route(stops=tuple(reversed(stops)), legs=tuple(reversed(legs)))


class RouteStrategy(Protocol):
    """How to find the routes from an attraction; the alternatives service only knows this."""

    def routes_from(self, network: AttractionNetwork, origin: int) -> dict[int, Route]:
        """Return the best route from the origin to every attraction it can reach."""
        ...


class DijkstraTimeStrategy:
    """The quickest route to each attraction, the cheapest among equally quick; the default."""

    def routes_from(self, network: AttractionNetwork, origin: int) -> dict[int, Route]:
        """Return the quickest route from the origin to each attraction."""
        return shortest_routes(network, origin, lambda travel: (travel.seconds, travel.cost))


class DijkstraCostStrategy:
    """The cheapest route to each attraction, the quickest among equally cheap."""

    def routes_from(self, network: AttractionNetwork, origin: int) -> dict[int, Route]:
        """Return the cheapest route from the origin to each attraction."""
        return shortest_routes(network, origin, lambda travel: (travel.cost, travel.seconds))
