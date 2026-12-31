"""End-to-end tests for the simulation engine (movement, traffic, reset, pause)."""

from __future__ import annotations

import math

import pytest

from courier_system.city_graph import Period
from courier_system.courier import CourierStatus
from courier_system.order import OrderStatus
from courier_system.order_manager import OrderError
from courier_system.simulation_engine import SimulationEngine
from courier_system.traffic_manager import DAY_MINUTES


def _run_until_delivered(engine, order_id, max_steps=240, step=1.0):
    for _ in range(max_steps):
        if engine.orders.get(order_id).status is OrderStatus.DELIVERED:
            return True
        engine.advance(step)
    return engine.orders.get(order_id).status is OrderStatus.DELIVERED


def _assert_paths_valid(engine):
    graph = engine.graph
    for courier in engine.couriers:
        for path in courier.plan_paths:
            assert len(path) >= 1
            assert path[0] in {v.id for v in graph.vertices}
            for u, v in zip(path, path[1:]):
                assert graph.has_edge(u, v), f"{courier.courier_id} planned missing edge {u}->{v}"
        if courier.is_moving:
            assert courier.moving_from is not None and courier.moving_to is not None
            assert graph.has_edge(courier.moving_from, courier.moving_to)
            assert 0.0 <= courier.edge_progress <= 1.0
            assert courier.edge_time_remaining >= -1e-9


def test_initial_state(engine):
    assert engine.now == pytest.approx(7 * 60)
    assert engine.period is Period.MORNING
    assert engine.graph.active_period is Period.MORNING
    assert engine.running is False and engine.paused is False
    assert engine.auto_orders_enabled is False
    assert len(engine.couriers) == 3
    assert [c.courier_id for c in engine.couriers] == ["C1", "C2", "C3"]
    assert [c.current_vertex for c in engine.couriers] == ["W5", "E4", "W11"]
    for courier in engine.couriers:
        assert courier.capacity == 3
        assert courier.active_orders == [] and courier.route == []
        assert courier.status is CourierStatus.IDLE
        assert courier.total_distance_km == 0.0 and courier.completed_deliveries == 0
    assert engine.orders.total_count == 0
    snap = engine.statistics()
    assert snap.total_orders == 0 and snap.average_delivery_time_min is None
    assert snap.total_distance_km == 0.0 and snap.utilization_overall == 0.0
    assert snap.algorithm.assignment_decisions == 0 and snap.algorithm.plans == 0


def test_single_order_full_lifecycle_and_statistics(engine):
    order = engine.create_order("W4", "E3")
    order_id = order.order_id
    assert order.status is OrderStatus.ASSIGNED
    assert order.assigned_courier in {"C1", "C2", "C3"}
    assert engine.algo_stats.assignment_decisions >= 1
    assert engine.algo_stats.plans >= 1
    assert engine.algo_stats.last_plan_method == "exact-dp"

    assert _run_until_delivered(engine, order_id), "order was not delivered in time"
    order = engine.orders.get(order_id)
    assert order.status is OrderStatus.DELIVERED
    assert order.creation_time == pytest.approx(7 * 60)
    assert order.assigned_time is not None and order.pickup_time is not None
    assert order.delivery_time is not None
    assert order.creation_time <= order.assigned_time <= order.pickup_time <= order.delivery_time
    assert order.delivery_duration_min == pytest.approx(order.delivery_time - order.creation_time)

    courier = engine.courier_manager.get(order.assigned_courier)
    assert order_id not in courier.active_orders
    assert courier.completed_deliveries == 1
    assert courier.route == []
    assert courier.total_distance_km > 0.0
    assert courier.total_travel_time_min > 0.0

    # Pickup event must come before the delivery event.
    events = engine.drain_events()
    pickup_index = next(i for i, e in enumerate(events)
                        if e.kind == "pickup" and order_id in e.message)
    delivery_index = next(i for i, e in enumerate(events)
                          if e.kind == "deliver" and order_id in e.message)
    assert pickup_index < delivery_index

    snap = engine.statistics()
    assert snap.total_orders == 1
    assert snap.completed_orders == 1
    assert snap.active_orders == 0 and snap.pending_orders == 0
    assert snap.average_delivery_time_min == pytest.approx(
        order.delivery_time - order.creation_time)
    assert snap.total_distance_km == pytest.approx(
        sum(c.total_distance_km for c in engine.couriers))
    assert sum(c.completed for c in snap.couriers) == 1
    assert 0.0 <= snap.utilization_overall <= 1.0
    assert snap.elapsed_min == pytest.approx(engine.now - engine.start_time)
    _assert_paths_valid(engine)


def test_courier_movement_interpolates_and_accumulates_stats(engine):
    order = engine.create_order("W1", "E11")
    courier = engine.courier_manager.get(order.assigned_courier)
    assert courier.is_moving, "an assigned courier should start driving immediately"

    engine.advance(0.1)
    assert courier.is_moving
    assert 0.0 < courier.edge_progress < 1.0
    x0, y0 = courier.position_px(engine.graph)
    a = engine.graph.vertex(courier.moving_from)
    b = engine.graph.vertex(courier.moving_to)
    # The animated position is an interpolation along the current street.
    assert min(a.x, b.x) - 1e-6 <= x0 <= max(a.x, b.x) + 1e-6
    assert min(a.y, b.y) - 1e-6 <= y0 <= max(a.y, b.y) + 1e-6
    assert courier.total_distance_km == pytest.approx(0.0)  # not at the end of the edge yet

    engine.advance(0.2)
    x1, y1 = courier.position_px(engine.graph)
    assert (x1, y1) != (x0, y0) or not courier.is_moving

    assert _run_until_delivered(engine, order.order_id)
    assert courier.total_distance_km > 0.0
    assert courier.total_travel_time_min > 0.0
    assert courier.total_travel_time_min <= engine.elapsed_min + 1e-6
    assert courier.is_moving is False
    assert courier.current_vertex == "E11"


def test_pickup_always_precedes_delivery_with_auto_orders(engine):
    engine.set_auto_orders(True, 5.0)
    for _ in range(60):
        engine.advance(1.0)
    events = engine.drain_events()
    picked: set[str] = set()
    delivered_count = 0
    for event in events:
        if event.kind == "pickup":
            order_id = event.message.split(" picked up ")[1].split(" ")[0]
            picked.add(order_id)
        elif event.kind == "deliver":
            order_id = event.message.split(" delivered ")[1].split(" ")[0]
            assert order_id in picked, "delivery before pickup in event log"
            picked.remove(order_id)
            delivered_count += 1
    assert delivered_count >= 3
    assert engine.orders.completed_count >= 3
    for order in engine.orders.completed_orders():
        assert order.pickup_time is not None and order.delivery_time is not None
        assert order.creation_time <= order.assigned_time <= order.pickup_time <= order.delivery_time
    for order in engine.orders.active_orders():
        if order.status is OrderStatus.ASSIGNED:
            assert order.pickup_time is None and order.delivery_time is None
        else:
            assert order.pickup_time is not None and order.delivery_time is None
    _assert_paths_valid(engine)


def test_reproducible_random_orders_and_reset(engine):
    first = [(o.order_id, o.pickup, o.delivery, o.creation_time)
             for o in engine.generate_random_orders(6)]
    engine.set_auto_orders(True, 10.0)
    engine.start()
    engine.advance(40.0)
    assert engine.now > 7 * 60
    engine.pause()
    engine.reset()
    engine.drain_events()

    assert engine.now == pytest.approx(7 * 60)
    again = [(o.order_id, o.pickup, o.delivery, o.creation_time)
             for o in engine.generate_random_orders(6)]
    assert again == first

    other = SimulationEngine(seed=2026)
    assert [(o.order_id, o.pickup, o.delivery) for o in other.generate_random_orders(6)] == [
        (oid, p, d) for oid, p, d, _ in first]
    different = SimulationEngine(seed=999)
    assert [(o.pickup, o.delivery) for o in different.generate_random_orders(6)] != [
        (p, d) for _, p, d, _ in first]


def test_reset_restores_the_complete_initial_state(engine):
    engine.generate_random_orders(5)
    engine.set_auto_orders(True, 8.0)
    engine.start()
    engine.advance(30.0)
    engine.pause()
    assert engine.now > 7 * 60 and engine.orders.total_count > 0

    engine.reset(seed=2026)

    assert engine.now == pytest.approx(7 * 60)
    assert engine.period is Period.MORNING
    assert engine.graph.active_period is Period.MORNING
    assert engine.running is False and engine.paused is False
    assert engine.auto_orders_enabled is False and engine.next_auto_order_time is None
    assert engine.orders.total_count == 0
    assert engine.orders.waiting_orders() == []
    assert len(engine.couriers) == 3
    for courier, home in zip(engine.couriers, ("W5", "E4", "W11")):
        assert courier.current_vertex == home
        assert courier.active_orders == [] and courier.route == []
        assert courier.plan_paths == [] and courier.current_path == []
        assert courier.moving_from is None and courier.moving_to is None
        assert courier.edge_time_remaining == 0.0 and courier.edge_progress == 0.0
        assert courier.status is CourierStatus.IDLE
        assert courier.total_distance_km == 0.0
        assert courier.total_travel_time_min == 0.0
        assert courier.busy_time_min == 0.0
        assert courier.completed_deliveries == 0
    assert list(engine.agents) == ["C1", "C2", "C3"]
    assert all(agent.last_plan is None for agent in engine.agents.values())
    stats = engine.algo_stats
    assert (stats.assignment_decisions, stats.plans, stats.exact_plans, stats.sa_plans,
            stats.traffic_replans, stats.last_plan_method) == (0, 0, 0, 0, 0, "-")
    events = engine.drain_events()
    assert len(events) == 1 and events[0].message == "Simulation reset"
    snap = engine.statistics()
    assert snap.total_orders == 0 and snap.completed_orders == 0
    assert snap.total_distance_km == 0.0 and snap.average_delivery_time_min is None


def test_start_pause_resume_and_real_time_tick(engine):
    # tick does nothing before Start.
    assert engine.tick(1.0, 10.0) == 0.0
    assert engine.now == pytest.approx(7 * 60)
    assert engine.pause() is False
    assert engine.resume() is False

    assert engine.start() is True
    assert engine.start() is False
    assert engine.running is True and engine.paused is False
    advanced = engine.tick(0.5, 10.0)
    assert advanced == pytest.approx(5.0)
    assert engine.now == pytest.approx(7 * 60 + 5)
    assert engine.tick(0.0, 10.0) == 0.0

    # Pause freezes real-time ticks.
    assert engine.pause() is True
    assert engine.pause() is False
    assert engine.running is False and engine.paused is True
    assert engine.tick(1.0, 10.0) == 0.0
    assert engine.now == pytest.approx(7 * 60 + 5)

    # Jumping the clock still works while paused.
    delta = engine.advance_to_clock(8, 0)
    assert delta == pytest.approx(55.0)
    assert engine.now == pytest.approx(8 * 60)

    # Resume continues from the paused state.
    assert engine.resume() is True
    assert engine.resume() is False
    assert engine.running is True and engine.paused is False
    assert engine.tick(1.0, 5.0) == pytest.approx(5.0)
    assert engine.now == pytest.approx(8 * 60 + 5)


def test_jump_to_clock_wraps_to_next_day_and_validates(engine):
    assert engine.advance_to_clock(7, 0) == 0.0
    assert engine.now == pytest.approx(7 * 60)
    assert engine.advance_to_clock(8, 0) == pytest.approx(60.0)
    assert engine.now == pytest.approx(8 * 60)
    assert engine.clock_label == "08:00"

    delta = engine.advance_to_clock(6, 59)
    expected = (24 * 60) - 8 * 60 + 6 * 60 + 59
    assert delta == pytest.approx(expected)
    assert engine.clock_label == "06:59"
    assert engine.period is Period.NIGHT
    assert int(engine.now // DAY_MINUTES) == 1  # second day

    with pytest.raises(ValueError):
        engine.advance_to_clock(24, 0)
    with pytest.raises(ValueError):
        engine.advance_to_clock(-1, 0)
    with pytest.raises(ValueError):
        engine.advance_to_clock(12, 60)
    with pytest.raises(ValueError):
        engine.advance(-1.0)


def test_traffic_period_change_replans_active_routes(engine):
    engine.set_auto_orders(True, 8.0)
    engine.advance_to_clock(10, 58)   # 07:00 -> 10:58, auto orders keep couriers busy
    engine.generate_random_orders(3)
    engine.advance(1.0)               # 10:59
    assert engine.now == pytest.approx(10 * 60 + 59)

    replans_before = engine.algo_stats.traffic_replans
    active_before = sum(len(c.active_orders) for c in engine.couriers)
    assert active_before > 0
    engine.drain_events()

    engine.advance(2.0)               # crosses 11:00 -> afternoon
    assert engine.now == pytest.approx(11 * 60 + 1)
    assert engine.period is Period.AFTERNOON
    assert engine.graph.active_period is Period.AFTERNOON
    assert engine.algo_stats.traffic_replans > replans_before

    messages = [event.message for event in engine.drain_events()]
    assert any("Traffic period changed" in m for m in messages)
    assert any("replanned" in m for m in messages)
    _assert_paths_valid(engine)


def test_edges_crossing_a_period_boundary_stay_consistent(engine):
    engine.set_auto_orders(True, 8.0)
    engine.advance_to_clock(10, 58)
    engine.generate_random_orders(2)
    engine.advance(0.5)
    replans_before = engine.algo_stats.traffic_replans

    # Advance in small steps across 11:00 while couriers are moving on edges.
    for _ in range(40):              # 40 * 0.25 = 10 sim-min -> 11:08
        engine.advance(0.25)
        for courier in engine.couriers:
            x, y = courier.position_px(engine.graph)
            assert math.isfinite(x) and math.isfinite(y)
            assert len(courier.active_orders) <= courier.capacity
        _assert_paths_valid(engine)
        snap = engine.statistics()
        assert snap.pending_orders + snap.active_orders + snap.completed_orders == snap.total_orders

    assert engine.now >= 11 * 60
    assert engine.period is Period.AFTERNOON
    assert engine.algo_stats.traffic_replans > replans_before
    for order in engine.orders.completed_orders():
        assert order.pickup_time is not None and order.assigned_time is not None
        assert order.assigned_time < order.pickup_time < order.delivery_time
        assert order.pickup_time <= 11 * 60 + 10  # sanity: timestamps are simulation time
    _assert_paths_valid(engine)


def test_auto_orders_spacing_and_toggle(engine):
    engine.set_auto_orders(True, 10.0)
    engine.advance(35.0)
    orders = list(engine.orders.orders.values())
    assert [o.creation_time for o in orders] == pytest.approx([430.0, 440.0, 450.0])
    assert engine.next_auto_order_time == pytest.approx(460.0)

    engine.set_auto_orders(False)
    count = engine.orders.total_count
    engine.advance(45.0)
    assert engine.orders.total_count == count

    with pytest.raises(ValueError):
        engine.set_auto_orders(True, 0)


def test_invalid_order_creation_leaves_state_unchanged(engine):
    with pytest.raises(OrderError):
        engine.create_order("W1", "W1")
    with pytest.raises(OrderError):
        engine.create_order("W1", "Z99")
    with pytest.raises(OrderError):
        engine.create_order("Z99", "E1")
    assert engine.orders.total_count == 0
    assert engine.now == pytest.approx(7 * 60)
    assert all(c.active_orders == [] for c in engine.couriers)


def test_long_random_run_invariants_and_statistics(engine):
    engine.set_auto_orders(True, 7.0)
    for _ in range(80):
        engine.advance(1.5)
        for courier in engine.couriers:
            assert len(courier.active_orders) <= courier.capacity
            carried = sum(1 for oid in courier.active_orders
                          if engine.orders.get(oid).status is OrderStatus.PICKED_UP)
            assert carried <= courier.capacity
        _assert_paths_valid(engine)
        for order in engine.orders.completed_orders():
            assert order.pickup_time is not None and order.delivery_time is not None
            assert order.delivery_time >= order.pickup_time >= order.assigned_time

    snap = engine.statistics()
    assert snap.completed_orders >= 5
    assert snap.total_orders == len(engine.orders.orders)
    assert snap.pending_orders == engine.orders.waiting_count
    assert snap.active_orders == engine.orders.active_count
    assert snap.completed_orders == engine.orders.completed_count
    assert snap.pending_orders + snap.active_orders + snap.completed_orders == snap.total_orders
    assert snap.completed_orders == sum(c.completed_deliveries for c in engine.couriers)
    assert snap.total_distance_km == pytest.approx(
        sum(c.total_distance_km for c in engine.couriers))
    assert snap.total_travel_time_min == pytest.approx(
        sum(c.total_travel_time_min for c in engine.couriers))
    completed = engine.orders.completed_orders()
    assert snap.average_delivery_time_min == pytest.approx(
        sum(o.delivery_duration_min for o in completed) / len(completed))
    elapsed = engine.now - engine.start_time
    for row, courier in zip(snap.couriers, engine.couriers):
        expected_util = min(1.0, courier.busy_time_min / elapsed) if elapsed > 0 else 0.0
        assert row.utilization == pytest.approx(expected_util)
        assert 0.0 <= row.utilization <= 1.0
        assert row.active_orders == len(courier.active_orders)
    assert 0.0 <= snap.utilization_overall <= 1.0
    assert snap.algorithm.assignment_decisions >= snap.total_orders
    assert snap.algorithm.plans >= snap.completed_orders


def test_simulated_annealing_optimizer_mode_runs_end_to_end(engine):
    engine.set_optimizer_method("sa")
    engine.set_auto_orders(True, 8.0)
    engine.advance(150.0)
    snap = engine.statistics()
    assert snap.algorithm.sa_plans > 0
    assert snap.algorithm.last_plan_method == "simulated-annealing"
    assert snap.completed_orders >= 3
    for order in engine.orders.completed_orders():
        assert order.pickup_time is not None and order.delivery_time is not None
        assert order.pickup_time <= order.delivery_time
    for courier in engine.couriers:
        assert len(courier.active_orders) <= courier.capacity
    _assert_paths_valid(engine)

    with pytest.raises(ValueError):
        engine.set_optimizer_method("greedy")

    # Drain the queue, then switch back to the exact optimizer.
    engine.set_auto_orders(False)
    engine.advance(180.0)
    assert engine.orders.waiting_count == 0
    engine.set_optimizer_method("exact")
    order = engine.create_order("W1", "E2")
    # The assigned courier may already stand on the pickup vertex, so the
    # pickup can be executed instantly (status PICKED_UP right after creation).
    assert order.status in (OrderStatus.ASSIGNED, OrderStatus.PICKED_UP)
    assert order.assigned_courier is not None
    assert engine.algo_stats.last_plan_method == "exact-dp"
    assert _run_until_delivered(engine, order.order_id)
    order = engine.orders.get(order.order_id)
    assert order.pickup_time is not None and order.delivery_time is not None
    assert order.pickup_time <= order.delivery_time
