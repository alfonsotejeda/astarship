"""Tests for the best routes over the attraction network."""

from math import degrees

import pytest

from app.services.attraction_network.graph import AttractionNetwork, Node
from app.services.attraction_network.routing import DijkstraCostStrategy, DijkstraTimeStrategy
from app.services.attraction_network.tariff import EARTH_RADIUS_M, TravelMode


def _node(node_id: int, meters_north: float) -> Node:
    """An attraction that many meters north of the first one, all on the same meridian."""
    latitude = 23.0 + degrees(meters_north / EARTH_RADIUS_M)
    return Node(id=node_id, name=f"Attraction {node_id}", latitude=latitude, longitude=-82.0)


# The example worked by hand: C is 1100 m from A (on foot), B is 1300 m from A (by taxi)
# and only 200 m beyond C (on foot)
A = _node(1, 0)
B = _node(2, 1300)
C = _node(3, 1100)
FAR = _node(4, 60_000)  # more than 50 km from all of them


@pytest.fixture
def network():
    return AttractionNetwork([A, B, C, FAR])


def _modes(route):
    return [leg.mode for leg in route.legs]


def test_quickest_route_takes_a_taxi_past_the_destination_and_walks_back(network):
    route = DijkstraTimeStrategy().routes_from(network, A.id)[C.id]

    assert route.stops == (A.id, B.id, C.id)
    assert _modes(route) == [TravelMode.TAXI, TravelMode.WALK]
    assert route.seconds == pytest.approx(794)  # 594 by taxi + 200 on foot, not 1100 direct
    assert route.cost == pytest.approx(3.95)


def test_quickest_route_goes_direct_when_nothing_beats_it(network):
    route = DijkstraTimeStrategy().routes_from(network, A.id)[B.id]

    assert route.stops == (A.id, B.id)
    assert route.seconds == pytest.approx(594)


def test_cheapest_route_walks_through_another_attraction(network):
    route = DijkstraCostStrategy().routes_from(network, A.id)[B.id]

    assert route.stops == (A.id, C.id, B.id)
    assert _modes(route) == [TravelMode.WALK, TravelMode.WALK]
    assert route.cost == 0
    assert route.seconds == pytest.approx(1300)  # free, but slower than the 594 s by taxi
    assert route.meters == pytest.approx(1300)


def test_the_origin_is_reached_without_moving(network):
    route = DijkstraTimeStrategy().routes_from(network, A.id)[A.id]

    assert route.stops == (A.id,)
    assert route.legs == ()
    assert route.seconds == 0


def test_attractions_out_of_reach_have_no_route(network):
    routes = DijkstraTimeStrategy().routes_from(network, A.id)

    assert set(routes) == {A.id, B.id, C.id}


def test_an_origin_outside_the_network_reaches_nothing(network):
    assert DijkstraTimeStrategy().routes_from(network, 999) == {}
