"""Tests for the physical city graph (graph construction and road rules)."""

from __future__ import annotations

import networkx as nx
import pytest

from courier_system.city_graph import (
    BASE_SPEED_KMH,
    MAP_HEIGHT,
    MAP_WIDTH,
    PIXELS_PER_KM,
    Period,
    build_city_graph,
    compute_travel_time,
)
from courier_system.pathfinding import ucs

from math import hypot


def test_exact_graph_specification(graph):
    assert graph.vertex_count == 24
    assert graph.street_count == 36
    assert graph.bidirectional_street_count == 27
    assert graph.one_way_street_count == 9
    # 27 * 2 + 9 = 63 directed edges
    assert graph.directed_edge_count == 63
    assert sum(1 for _ in graph.iter_directed_edges()) == 63


def test_unique_identifiers_and_coordinates(graph):
    vertex_ids = [v.id for v in graph.vertices]
    street_ids = [s.street_id for s in graph.streets]
    assert len(set(vertex_ids)) == 24
    assert len(set(street_ids)) == 36
    pairs = [(e.start, e.end) for e in graph.iter_directed_edges()]
    assert len(set(pairs)) == len(pairs)


def test_street_attributes_are_complete(graph):
    for street in graph.streets:
        assert street.name
        assert street.length_km > 0
        assert set(street.coefficients) == {Period.MORNING, Period.AFTERNOON, Period.NIGHT}
        for period in Period:
            coeff = street.coefficients[period]
            assert coeff >= 1.0, "below free-flow coefficient"
            expected = (street.length_km / BASE_SPEED_KMH) * 60.0 * coeff
            assert street.travel_time(period) == pytest.approx(expected)
        # Every street has its own traffic profile and its own set of three values.
        assert len(set(street.coefficients.values())) == 3, (
            f"{street.street_id} should have different coefficients per period")


def test_streets_have_distinct_traffic_profiles_and_varied_lengths(graph):
    profiles = {
        (s.coefficients[Period.MORNING], s.coefficients[Period.AFTERNOON],
         s.coefficients[Period.NIGHT])
        for s in graph.streets
    }
    assert len(profiles) == 36, "every street must have its own coefficient triple"
    lengths = [round(s.length_km, 2) for s in graph.streets]
    assert len(set(lengths)) >= 10, "street lengths should vary realistically"


def test_lengths_never_smaller_than_straight_line(graph):
    for street in graph.streets:
        a = graph.vertex(street.start)
        b = graph.vertex(street.end)
        straight_km = hypot(a.x - b.x, a.y - b.y) / PIXELS_PER_KM
        assert street.length_km >= straight_km - 1e-9


def test_coordinates_inside_canvas(graph):
    for vertex in graph.vertices:
        assert 0.0 <= vertex.x <= MAP_WIDTH
        assert 0.0 <= vertex.y <= MAP_HEIGHT
        assert vertex.district in ("West Bank", "East Bank")


def test_one_way_road_restrictions(graph):
    one_way = [s for s in graph.streets if s.one_way]
    assert len(one_way) == 9
    for street in one_way:
        assert graph.has_edge(street.start, street.end)
        assert not graph.has_edge(street.end, street.start), (
            f"{street.street_id} must not allow driving {street.end} -> {street.start}")
        assert graph.get_edge(street.start, street.end).one_way is True
    # Concrete example from the data table: Hospital Lane W5 -> W4 only.
    hospital_lane = graph.street("S06")
    assert hospital_lane.start == "W5" and hospital_lane.end == "W4"
    assert graph.has_edge("W5", "W4")
    assert not graph.has_edge("W4", "W5")


def test_bidirectional_road_behaviour(graph):
    two_way = [s for s in graph.streets if not s.one_way]
    assert len(two_way) == 27
    for street in two_way:
        forward = graph.get_edge(street.start, street.end)
        backward = graph.get_edge(street.end, street.start)
        assert forward is not None and backward is not None
        assert forward.street_id == backward.street_id == street.street_id
        assert forward.length_km == backward.length_km == street.length_km
        assert forward.one_way is False
        for period in Period:
            assert graph.travel_time(street.start, street.end, period) == pytest.approx(
                graph.travel_time(street.end, street.start, period))


def test_adjacency_is_consistent_with_directed_edges(graph):
    for edge in graph.iter_directed_edges():
        assert edge.end in graph.neighbors(edge.start)
        assert graph.get_edge(edge.start, edge.end) is edge
    assert sorted(graph.neighbors("W4")) == ["W3", "W6"]


def test_graph_is_strongly_connected(graph):
    for vertex in graph.vertices:
        seen = {vertex.id}
        stack = [vertex.id]
        while stack:
            node = stack.pop()
            for nxt in graph.neighbors(node):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        assert len(seen) == graph.vertex_count, f"{vertex.id} cannot reach every vertex"


def test_bridges_cross_the_river_and_other_streets_do_not(graph):
    bridges = [s for s in graph.streets if s.is_bridge]
    assert len(bridges) == 3
    for street in graph.streets:
        west_start = street.start.startswith("W")
        west_end = street.end.startswith("W")
        if street.is_bridge:
            assert west_start != west_end
        else:
            assert west_start == west_end, (
                f"non-bridge street {street.street_id} must stay on one river bank")
    # Without bridges the two banks are disconnected (the river is an obstacle).
    bank_edges = [(e.start, e.end) for e in graph.iter_directed_edges()
                  if not graph.street(e.street_id).is_bridge]
    adjacency: dict[str, list[str]] = {}
    for u, v in bank_edges:
        adjacency.setdefault(u, []).append(v)
    seen = {"W5"}
    stack = ["W5"]
    while stack:
        for nxt in adjacency.get(stack.pop(), []):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    assert all(v.startswith("W") for v in seen)
    assert len(seen) == 12


def test_unknown_ids_raise_value_error(graph):
    with pytest.raises(ValueError):
        graph.vertex("Z99")
    with pytest.raises(ValueError):
        graph.out_edges("Z99")
    with pytest.raises(ValueError):
        graph.travel_time("W1", "E11")   # no such single edge
    with pytest.raises(ValueError):
        graph.street("S99")
    with pytest.raises(ValueError):
        graph.path_metrics(["W1", "E11"])


def test_networkx_reference_matches_graph(graph):
    nx_graph = nx.DiGraph()
    for vertex in graph.vertices:
        nx_graph.add_node(vertex.id)
    for edge in graph.iter_directed_edges():
        nx_graph.add_edge(edge.start, edge.end, weight=graph.travel_time(edge.start, edge.end))
    assert nx_graph.number_of_nodes() == 24
    assert nx_graph.number_of_edges() == 63
    assert nx.is_strongly_connected(nx_graph)

    for start, goal in (("W11", "E10"), ("E3", "W12"), ("W4", "W5"), ("E7", "W1")):
        expected = nx.dijkstra_path_length(nx_graph, start, goal, weight="weight")
        result = ucs(graph, start, goal)
        assert result.found
        assert result.cost_minutes == pytest.approx(expected, rel=1e-9, abs=1e-9)


def test_builder_returns_independent_graphs():
    g1 = build_city_graph()
    g2 = build_city_graph()
    g1.set_active_period(Period.NIGHT)
    assert g2.active_period is Period.MORNING
    g1.set_active_period(Period.MORNING)
    assert compute_travel_time(1.5, 1.2) == pytest.approx((1.5 / 30.0) * 60.0 * 1.2)
