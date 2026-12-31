"""Tests for statistics aggregation and the algorithm benchmarks."""

from __future__ import annotations

import pytest

from courier_system.city_graph import Period
from courier_system.statistics import (
    benchmark_optimizer,
    benchmark_pathfinding,
    make_benchmark_tasks,
)
from courier_system.traffic_manager import format_clock


def test_benchmark_pathfinding_returns_all_algorithms(graph):
    results = benchmark_pathfinding(graph, "W11", "E10")
    assert [r.algorithm for r in results] == ["BFS", "UCS", "A*"]
    assert all(r.found for r in results)
    ucs_r, astar_r = results[1], results[2]
    assert astar_r.cost_minutes == pytest.approx(ucs_r.cost_minutes, abs=1e-9)
    assert astar_r.expanded <= ucs_r.expanded


def test_make_benchmark_tasks_is_deterministic_and_valid(graph):
    start1, tasks1 = make_benchmark_tasks(graph, seed=7)
    start2, tasks2 = make_benchmark_tasks(graph, seed=7)
    assert start1 == start2 == "W5"
    assert [(t.order_id, t.pickup, t.delivery) for t in tasks1] == [
        (t.order_id, t.pickup, t.delivery) for t in tasks2]
    assert len(tasks1) == 3
    for task in tasks1:
        assert graph.has_vertex(task.pickup) and graph.has_vertex(task.delivery)
        assert task.pickup != task.delivery
        assert task.picked is False


def test_benchmark_optimizer_compares_exact_and_sa(graph):
    graph.set_active_period(Period.MORNING)
    bench = benchmark_optimizer(graph, seed=7, iterations=500)
    assert bench["start_vertex"] == "W5"
    assert len(bench["tasks"]) == 3
    exact, sa = bench["plans"]
    assert exact.method == "exact-dp" and exact.optimal is True
    assert sa.method == "simulated-annealing" and sa.optimal is False
    assert len(exact.stops) == 6 and len(sa.stops) == 6
    assert exact.total_time_min <= sa.total_time_min + 1e-9
    assert exact.elapsed_ms >= 0.0 and sa.elapsed_ms >= 0.0
    assert sa.states_evaluated == 500

    again = benchmark_optimizer(graph, seed=7, iterations=500)
    exact2, sa2 = again["plans"]
    assert exact2.stops == exact.stops
    assert exact2.total_time_min == pytest.approx(exact.total_time_min, abs=1e-9)
    assert sa2.stops == sa.stops
    assert sa2.total_time_min == pytest.approx(sa.total_time_min, abs=1e-9)


def test_format_clock_used_by_dashboard():
    assert format_clock(420) == "07:00"
    assert format_clock(18 * 60 + 5) == "18:05"
    assert format_clock(24 * 60 + 7 * 60) == "07:00"
