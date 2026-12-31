"""Tests for multi-order pickup-and-delivery route optimisation."""

from __future__ import annotations

import itertools
import math
import random

import pytest

from courier_system.city_graph import Period
from courier_system.route_optimizer import (
    RouteTask,
    compare_optimizers,
    leg_metrics,
    optimize_route,
)
from courier_system.statistics import make_benchmark_tasks


def _brute_force(graph, start, tasks, capacity):
    """Enumerate every feasible stop order (small instances only)."""
    actions = []
    for i, task in enumerate(tasks):
        if not task.picked:
            actions.append(("P", i))
        actions.append(("D", i))
    best = math.inf
    cache: dict = {}
    for perm in itertools.permutations(actions):
        picked = {i for i, task in enumerate(tasks) if task.picked}
        delivered: set[int] = set()
        load = len(picked)
        loc = start
        total = 0.0
        feasible = True
        for kind, i in perm:
            task = tasks[i]
            if kind == "P":
                if i in picked or load >= capacity:
                    feasible = False
                    break
                picked.add(i)
                load += 1
                nxt = task.pickup
            else:
                if i not in picked or i in delivered:
                    feasible = False
                    break
                delivered.add(i)
                load -= 1
                nxt = task.delivery
            total += leg_metrics(graph, loc, nxt, cache)[0]
            loc = nxt
        if feasible and len(delivered) == len(tasks):
            best = min(best, total)
    return best


def _assert_valid_plan(graph, plan, start, tasks, capacity):
    by_id = {t.order_id: t for t in tasks}
    picked = {t.order_id for t in tasks if t.picked}
    delivered: set[str] = set()
    load = len(picked)
    assert load <= capacity
    prev = start
    total_time = 0.0
    total_distance = 0.0
    for stop in plan.stops:
        task = by_id[stop.order_id]
        if stop.kind == "pickup":
            assert stop.vertex == task.pickup
            assert stop.order_id not in picked, "pickup visited twice or after pickup"
            assert load < capacity, "pickup would exceed capacity"
            picked.add(stop.order_id)
            load += 1
        elif stop.kind == "delivery":
            assert stop.vertex == task.delivery
            assert stop.order_id in picked, "delivery before pickup"
            assert stop.order_id not in delivered, "delivery visited twice"
            delivered.add(stop.order_id)
            load -= 1
        else:
            pytest.fail(f"unknown stop kind {stop.kind}")
        assert 0 <= load <= capacity
        t, d = leg_metrics(graph, prev, stop.vertex)
        total_time += t
        total_distance += d
        prev = stop.vertex
    assert delivered == set(by_id), "every order must be delivered"
    for task in tasks:
        if task.picked:
            assert all(not (s.order_id == task.order_id and s.kind == "pickup")
                       for s in plan.stops), "picked orders have no pickup stop"
    assert plan.total_time_min == pytest.approx(total_time, abs=1e-9)
    assert plan.total_distance_km == pytest.approx(total_distance, abs=1e-9)


def _sample_tasks(graph, seed):
    rng = random.Random(seed)
    ids = [v.id for v in graph.vertices]
    tasks = []
    for i in range(3):
        pickup = rng.choice(ids)
        delivery = rng.choice(ids)
        while delivery == pickup:
            delivery = rng.choice(ids)
        tasks.append(RouteTask(f"T{i + 1}", pickup, delivery, picked=False))
    return tasks


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
@pytest.mark.parametrize("period", [Period.MORNING, Period.AFTERNOON, Period.NIGHT])
def test_exact_solver_is_optimal(graph, seed, period):
    graph.set_active_period(period)
    tasks = _sample_tasks(graph, seed)
    plan = optimize_route(graph, "W5", tasks, capacity=3, method="exact")
    assert plan.optimal is True
    assert plan.method == "exact-dp"
    assert plan.states_evaluated > 0
    _assert_valid_plan(graph, plan, "W5", tasks, 3)
    assert plan.total_time_min == pytest.approx(_brute_force(graph, "W5", tasks, 3), abs=1e-9)


@pytest.mark.parametrize("seed", [11, 12])
def test_exact_solver_with_capacity_one_matches_brute_force(graph, seed):
    rng = random.Random(seed)
    ids = [v.id for v in graph.vertices]
    tasks = []
    for i in range(2):
        pickup = rng.choice(ids)
        delivery = rng.choice(ids)
        while delivery == pickup:
            delivery = rng.choice(ids)
        tasks.append(RouteTask(f"C{i + 1}", pickup, delivery))
    plan = optimize_route(graph, "E4", tasks, capacity=1, method="exact")
    assert plan.optimal
    _assert_valid_plan(graph, plan, "E4", tasks, 1)
    assert len(plan.stops) == 4
    assert plan.total_time_min == pytest.approx(_brute_force(graph, "E4", tasks, 1), abs=1e-9)
    # With capacity 1 every pickup must be followed by its own delivery before the next pickup.
    load = 0
    current_order = None
    for stop in plan.stops:
        if stop.kind == "pickup":
            assert load == 0
            current_order = stop.order_id
            load = 1
        else:
            assert stop.order_id == current_order
            load = 0
    assert plan.stops[0].kind == "pickup"


def test_exact_solver_with_already_picked_orders(graph):
    tasks = [
        RouteTask("P1", "W1", "E10", picked=False),
        RouteTask("P2", "E3", "W12", picked=True),
        RouteTask("P3", "W4", "E9", picked=False),
    ]
    plan = optimize_route(graph, "W5", tasks, capacity=2, method="exact")
    assert plan.optimal
    _assert_valid_plan(graph, plan, "W5", tasks, 2)
    assert plan.total_time_min == pytest.approx(
        _brute_force(graph, "W5", tasks, 2), abs=1e-9)
    assert not any(s.order_id == "P2" and s.kind == "pickup" for s in plan.stops)
    assert sum(1 for s in plan.stops if s.order_id == "P2" and s.kind == "delivery") == 1
    assert len(plan.stops) == 5


def test_capacity_check_blocks_pickup_until_delivery(graph):
    tasks = [
        RouteTask("A", "W1", "E11"),
        RouteTask("B", "E3", "W12"),
        RouteTask("C", "W4", "E9"),
    ]
    plan = optimize_route(graph, "W5", tasks, capacity=2, method="exact")
    _assert_valid_plan(graph, plan, "W5", tasks, 2)
    load = 0
    max_load = 0
    for stop in plan.stops:
        load += 1 if stop.kind == "pickup" else -1
        max_load = max(max_load, load)
    assert max_load == 2


def test_empty_task_list_returns_empty_plan(graph):
    plan = optimize_route(graph, "W5", [], capacity=3, method="exact")
    assert plan.stops == []
    assert plan.total_time_min == 0.0
    assert plan.total_distance_km == 0.0
    assert plan.optimal is True
    sa_plan = optimize_route(graph, "W5", [], capacity=3, method="sa")
    assert sa_plan.stops == [] and sa_plan.optimal is False


def test_invalid_optimizer_inputs_raise(graph):
    # Initial load exceeds capacity.
    tasks = [RouteTask(f"L{i}", "W1", "E11", picked=True) for i in range(3)]
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", tasks, capacity=2, method="exact")
    # Duplicate order id.
    dup = [RouteTask("D1", "W1", "E11"), RouteTask("D1", "W3", "E9")]
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", dup, capacity=3, method="exact")
    # Pickup equal to delivery.
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", [RouteTask("S", "W1", "W1")], capacity=3, method="exact")
    # Unknown vertex.
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", [RouteTask("U", "W1", "Z99")], capacity=3, method="exact")
    with pytest.raises(ValueError):
        optimize_route(graph, "Z99", [], capacity=3, method="exact")
    # Bad capacity / method.
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", [], capacity=0, method="exact")
    with pytest.raises(ValueError):
        optimize_route(graph, "W5", [], capacity=3, method="genetic")


def test_simulated_annealing_is_feasible_deterministic_and_near_optimal(graph):
    graph.set_active_period(Period.MORNING)
    start, tasks = make_benchmark_tasks(graph, seed=7)
    exact = optimize_route(graph, start, tasks, capacity=3, method="exact")
    sa1 = optimize_route(graph, start, tasks, capacity=3, method="sa", seed=7, iterations=500)
    sa2 = optimize_route(graph, start, tasks, capacity=3, method="sa", seed=7, iterations=500)

    assert exact.optimal is True
    assert sa1.optimal is False
    assert sa1.method == "simulated-annealing"
    assert sa1.states_evaluated == 500
    _assert_valid_plan(graph, sa1, start, tasks, 3)
    assert sa1.total_time_min >= exact.total_time_min - 1e-9
    gap = (sa1.total_time_min - exact.total_time_min) / exact.total_time_min
    assert gap < 0.25, f"SA gap too large: {gap:.1%}"
    assert sa1.stops == sa2.stops
    assert sa1.total_time_min == pytest.approx(sa2.total_time_min, abs=1e-9)


def test_compare_optimizers(graph):
    start, tasks = make_benchmark_tasks(graph, seed=3)
    exact, sa = compare_optimizers(graph, start, tasks, capacity=len(tasks), seed=3)
    assert exact.optimal and not sa.optimal
    assert exact.total_time_min <= sa.total_time_min + 1e-9
    _assert_valid_plan(graph, exact, start, tasks, 3)
    _assert_valid_plan(graph, sa, start, tasks, 3)


def test_plan_is_recomputed_for_the_current_traffic_period(graph):
    tasks = [
        RouteTask("R1", "W1", "E10"),
        RouteTask("R2", "E3", "W12"),
        RouteTask("R3", "W4", "E9"),
    ]
    graph.set_active_period(Period.MORNING)
    morning = optimize_route(graph, "W5", tasks, capacity=3, method="exact")
    graph.set_active_period(Period.AFTERNOON)
    afternoon = optimize_route(graph, "W5", tasks, capacity=3, method="exact")
    graph.set_active_period(Period.NIGHT)
    night = optimize_route(graph, "W5", tasks, capacity=3, method="exact")

    for plan, period in ((morning, Period.MORNING), (afternoon, Period.AFTERNOON),
                         (night, Period.NIGHT)):
        graph.set_active_period(period)
        assert plan.total_time_min == pytest.approx(
            _brute_force(graph, "W5", tasks, 3), abs=1e-9)
        _assert_valid_plan(graph, plan, "W5", tasks, 3)
        # The reported total must use the active period's weights.
        legs = sum(leg_metrics(graph, a, b)[0] for a, b in zip(
            ["W5"] + [s.vertex for s in plan.stops[:-1]],
            [s.vertex for s in plan.stops]))
        assert plan.total_time_min == pytest.approx(legs, abs=1e-9)

    assert morning.total_time_min > night.total_time_min
