"""Tests for BFS, Uniform Cost Search, A* and the heuristic."""

from __future__ import annotations

import networkx as nx
import pytest

from courier_system.city_graph import Period
from courier_system.pathfinding import (
    astar,
    bfs,
    compare_pathfinding,
    heuristic_minutes,
    ucs,
)
from tests.conftest import make_tiny_graph


def _nx_graph(graph, period: Period) -> nx.DiGraph:
    nxg = nx.DiGraph()
    for vertex in graph.vertices:
        nxg.add_node(vertex.id)
    for edge in graph.iter_directed_edges():
        nxg.add_edge(edge.start, edge.end, weight=graph.travel_time(edge.start, edge.end, period))
    return nxg


def test_all_algorithms_find_valid_paths(graph):
    for period in Period:
        graph.set_active_period(period)
        for start, goal in (("W11", "E10"), ("E3", "W12"), ("W1", "E11"), ("W4", "W5")):
            for result in (bfs(graph, start, goal), ucs(graph, start, goal),
                           astar(graph, start, goal)):
                assert result.found is True
                assert result.path[0] == start
                assert result.path[-1] == goal
                for u, v in zip(result.path, result.path[1:]):
                    assert graph.has_edge(u, v), f"{result.algorithm} used missing edge {u}->{v}"
                assert result.cost_minutes > 0.0
                assert result.distance_km > 0.0
                assert result.expanded >= 1
                assert result.generated >= result.expanded
                assert result.max_frontier >= 1
                assert result.elapsed_ms >= 0.0


def test_one_way_streets_are_respected(graph):
    # There is no direct W4 -> W5 edge (Hospital Lane is W5 -> W4 only).
    assert not graph.has_edge("W4", "W5")
    for result in (bfs(graph, "W4", "W5"), ucs(graph, "W4", "W5"), astar(graph, "W4", "W5")):
        assert result.found
        for u, v in zip(result.path, result.path[1:]):
            assert graph.has_edge(u, v)
        assert not any(u == "W4" and v == "W5" for u, v in zip(result.path, result.path[1:]))
    # The other direction may use the direct one-way street.
    direct = ucs(graph, "W5", "W4")
    assert direct.path == ["W5", "W4"]
    assert direct.hops == 1


def test_bfs_minimises_hops_for_all_pairs(graph):
    nxg = _nx_graph(graph, Period.MORNING)
    for start in [v.id for v in graph.vertices]:
        lengths = nx.single_source_shortest_path_length(nxg, start)
        for goal, hops in lengths.items():
            if start == goal:
                continue
            result = bfs(graph, start, goal)
            assert result.found
            assert result.hops == hops, f"BFS {start}->{goal}: {result.hops} != {hops}"


def test_ucs_and_astar_are_optimal_for_all_pairs_and_periods(graph):
    for period in Period:
        graph.set_active_period(period)
        for start_v in graph.vertices:
            start = start_v.id
            for goal_v in graph.vertices:
                goal = goal_v.id
                if start == goal:
                    continue
                u = ucs(graph, start, goal)
                a = astar(graph, start, goal)
                assert u.found and a.found
                assert a.cost_minutes == pytest.approx(u.cost_minutes, abs=1e-9), (
                    f"A* cost differs from UCS for {start}->{goal} in {period}")
                assert a.distance_km == pytest.approx(u.distance_km, abs=1e-9)
                # Shortest path distance in hops for BFS comparison
                b = bfs(graph, start, goal)
                assert b.hops <= u.hops


def test_ucs_matches_networkx_dijkstra_and_astar_expands_less_or_equal(graph):
    for period in Period:
        graph.set_active_period(period)
        nxg = _nx_graph(graph, period)
        for start, goal in (("W11", "E10"), ("E3", "W12"), ("W4", "W5"), ("E7", "W1"),
                            ("W1", "E11"), ("E10", "W7")):
            expected = nx.dijkstra_path_length(nxg, start, goal, weight="weight")
            u = ucs(graph, start, goal)
            a = astar(graph, start, goal)
            assert u.cost_minutes == pytest.approx(expected, abs=1e-9)
            assert a.cost_minutes == pytest.approx(expected, abs=1e-9)
            assert a.expanded <= u.expanded, (
                f"A* expanded more states than UCS for {start}->{goal} ({period})")


def test_heuristic_admissibility_and_consistency(graph):
    vertices = [v.id for v in graph.vertices]
    for period in Period:
        graph.set_active_period(period)
        true_costs = {}
        for start in vertices:
            for goal in vertices:
                if start == goal:
                    continue
                true_costs[(start, goal)] = ucs(graph, start, goal).cost_minutes
        # Admissibility: 0 <= h(n) <= h*(n)
        for (start, goal), true_cost in true_costs.items():
            h = heuristic_minutes(graph, start, goal)
            assert h >= 0.0
            assert h <= true_cost + 1e-9, f"h({start},{goal})={h} > h*={true_cost}"
        # Consistency: h(n) <= c(n, n') + h(n')
        for edge in graph.iter_directed_edges():
            cost = graph.travel_time(edge.start, edge.end)
            for goal in vertices:
                h_u = heuristic_minutes(graph, edge.start, goal)
                h_v = heuristic_minutes(graph, edge.end, goal)
                assert h_u <= cost + h_v + 1e-9
        assert heuristic_minutes(graph, "W5", "W5") == 0.0


def test_start_equals_goal_all_algorithms(graph):
    for algorithm in (bfs, ucs, astar):
        result = algorithm(graph, "W5", "W5")
        assert result.found
        assert result.path == ["W5"]
        assert result.cost_minutes == 0.0
        assert result.distance_km == 0.0
        assert result.hops == 0


def test_unreachable_vertex_is_reported_safely():
    tiny = make_tiny_graph()
    for algorithm in (bfs, ucs, astar):
        result = algorithm(tiny, "A", "C")
        assert result.found is False
        assert result.path == []
        # A can reach B, and B can reach A (two-way street).
        assert algorithm(tiny, "A", "B").found is True
    with pytest.raises(ValueError):
        bfs(tiny, "A", "Z")
    with pytest.raises(ValueError):
        ucs(tiny, "Z", "A")
    with pytest.raises(ValueError):
        astar(tiny, "A", "Z")


def test_compare_pathfinding_results(graph):
    results = compare_pathfinding(graph, "W11", "E10")
    assert [r.algorithm for r in results] == ["BFS", "UCS", "A*"]
    bfs_r, ucs_r, astar_r = results
    assert all(r.found for r in results)
    # Travel time: UCS and A* are optimal; BFS only minimises hops.
    assert ucs_r.cost_minutes <= bfs_r.cost_minutes + 1e-9
    assert astar_r.cost_minutes == pytest.approx(ucs_r.cost_minutes, abs=1e-9)
    assert bfs_r.hops <= ucs_r.hops
    assert astar_r.expanded <= ucs_r.expanded


def test_a_star_is_deterministic(graph):
    first = astar(graph, "W1", "E11")
    second = astar(graph, "W1", "E11")
    assert first.path == second.path
    assert first.cost_minutes == second.cost_minutes
    assert first.expanded == second.expanded


def test_weights_follow_active_period(graph):
    # Choose a long morning-congested route: the optimal path can change with traffic.
    graph.set_active_period(Period.MORNING)
    morning = astar(graph, "W4", "E3")
    graph.set_active_period(Period.NIGHT)
    night = astar(graph, "W4", "E3")
    assert morning.found and night.found
    assert night.cost_minutes < morning.cost_minutes
