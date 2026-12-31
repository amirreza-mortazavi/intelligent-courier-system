"""Tests for utility-based courier assignment."""

from __future__ import annotations

import pytest

from courier_system.courier import Courier
from courier_system.courier_assignment import CourierAssigner
from courier_system.order import OrderStatus
from courier_system.order_manager import OrderManager
from courier_system.route_optimizer import leg_metrics


def _courier(cid, vertex):
    return Courier(courier_id=cid, name=f"Courier {cid[-1]}", color="#2563eb",
                   current_vertex=vertex, capacity=3)


def _add_active_order(manager, courier, order_id, pickup, delivery, picked=False, now=420):
    manager.create_order(pickup, delivery, now, order_id=order_id)
    manager.assign(order_id, courier.courier_id, now)
    if picked:
        manager.confirm_pickup(order_id, courier.courier_id, now)
    courier.active_orders.append(order_id)
    return manager.get(order_id)


def test_full_capacity_makes_courier_infeasible_and_order_waits(graph):
    manager = OrderManager(graph)
    couriers = [_courier("C1", "W5"), _courier("C2", "E5"), _courier("C3", "W11")]
    for courier in couriers:
        for k in range(3):
            _add_active_order(manager, courier, f"{courier.courier_id}-{k}", "W1", "E11")
    new_order = manager.create_order("W2", "E2", 420)

    assigner = CourierAssigner(graph)
    decision = assigner.choose(couriers, new_order, manager.orders)

    assert decision.courier_id is None
    assert decision.selected is None
    assert len(decision.options) == 3
    assert all(not option.feasible for option in decision.options)
    assert all("capacity" in option.reason.lower() for option in decision.options)
    assert decision.elapsed_ms >= 0.0
    # The order stays waiting and no courier was mutated.
    assert new_order.status is OrderStatus.WAITING
    assert all(len(c.active_orders) == 3 for c in couriers)


def test_nearest_courier_at_capacity_is_not_selected(graph):
    manager = OrderManager(graph)
    c1 = _courier("C1", "W1")   # at the pickup vertex, but full
    c2 = _courier("C2", "W11")  # far away, has capacity
    for k in range(3):
        _add_active_order(manager, c1, f"F{k}", "E9", "E10")
    new_order = manager.create_order("W1", "W3", 420)

    decision = CourierAssigner(graph).choose([c1, c2], new_order, manager.orders)
    options = {o.courier_id: o for o in decision.options}
    assert options["C1"].feasible is False
    assert options["C2"].feasible is True
    assert decision.courier_id == "C2"
    assert decision.selected is options["C2"]


def test_loaded_courier_loses_to_idle_courier_at_same_position(graph):
    manager = OrderManager(graph)
    c1 = _courier("C1", "W5")
    c2 = _courier("C2", "W5")
    # C1 already carries two picked-up parcels with far-away destinations.
    _add_active_order(manager, c1, "OC1", "E9", "E10", picked=True)
    _add_active_order(manager, c1, "OC2", "E10", "E11", picked=True)
    new_order = manager.create_order("W1", "W2", 420)

    decision = CourierAssigner(graph).choose([c1, c2], new_order, manager.orders)
    options = {o.courier_id: o for o in decision.options}

    assert options["C1"].feasible and options["C2"].feasible
    assert options["C1"].active_orders_before == 2
    assert options["C2"].active_orders_before == 0
    # Same position: the idle courier wins because of commitments and workload.
    assert decision.courier_id == "C2"
    assert options["C2"].total_cost < options["C1"].total_cost
    # C1 can still deliver the new order first, so the ETA can be equal;
    # the extra work and the workload penalty make C1 worse overall.
    assert options["C1"].eta_minutes >= options["C2"].eta_minutes - 1e-9
    assert options["C1"].added_work_minutes > options["C2"].added_work_minutes
    assert options["C1"].workload_penalty == pytest.approx(6.0)
    assert options["C2"].workload_penalty == pytest.approx(0.0)

    # For the empty courier the ETA is exactly the two-leg trip via the pickup.
    expected_eta = (leg_metrics(graph, "W5", "W1")[0]
                    + leg_metrics(graph, "W1", "W2")[0])
    assert options["C2"].eta_minutes == pytest.approx(expected_eta, abs=1e-6)
    assert options["C2"].plan.stops[0].kind == "pickup"
    assert options["C2"].plan.stops[0].order_id == new_order.order_id


def test_assignment_cost_formula_and_determinism(graph):
    manager = OrderManager(graph)
    couriers = [_courier("C1", "W5"), _courier("C2", "E4"), _courier("C3", "W11")]
    _add_active_order(manager, couriers[0], "OA", "W3", "E5")
    new_order = manager.create_order("W2", "E9", 420)
    assigner = CourierAssigner(graph)

    decision = assigner.choose(couriers, new_order, manager.orders)
    assert len(decision.options) == 3
    feasible = [o for o in decision.options if o.feasible]
    assert decision.selected is not None
    assert decision.courier_id == decision.selected.courier_id
    assert decision.selected.total_cost == min(o.total_cost for o in feasible)
    for option in feasible:
        expected = (option.eta_minutes
                    + assigner.ADDED_WORK_WEIGHT * option.added_work_minutes
                    + assigner.WORKLOAD_WEIGHT * option.active_orders_before)
        assert option.total_cost == pytest.approx(expected, abs=1e-9)
        assert option.plan is not None
        assert option.eta_minutes > 0.0
        assert option.added_work_minutes >= 0.0
    assert decision.selected.active_orders_before == len(couriers[0].active_orders)

    # Evaluation never mutates orders or couriers.
    assert new_order.status is OrderStatus.WAITING
    assert new_order.assigned_courier is None
    assert [len(c.active_orders) for c in couriers] == [1, 0, 0]

    again = assigner.choose(couriers, new_order, manager.orders)
    assert again.courier_id == decision.courier_id
    assert again.selected.total_cost == pytest.approx(decision.selected.total_cost, abs=1e-9)


def test_eta_accounts_for_position_and_existing_commitments(graph):
    manager = OrderManager(graph)
    c1 = _courier("C1", "W11")
    _add_active_order(manager, c1, "OX", "W11", "W12", picked=False)
    new_order = manager.create_order("W1", "W2", 420)

    option = CourierAssigner(graph).evaluate(c1, new_order, manager.orders)
    assert option.feasible
    start = "W11"
    lower_bound = (leg_metrics(graph, start, new_order.pickup)[0]
                   + leg_metrics(graph, new_order.pickup, new_order.delivery)[0])
    assert option.eta_minutes >= lower_bound - 1e-9
    # The new order eventually appears as a delivery stop in the candidate plan.
    assert any(stop.order_id == new_order.order_id and stop.kind == "delivery"
               for stop in option.plan.stops)
    # Existing order OX must still be delivered in the candidate plan as well.
    assert any(stop.order_id == "OX" and stop.kind == "delivery"
               for stop in option.plan.stops)


def test_moving_courier_plan_starts_at_edge_target(graph):
    manager = OrderManager(graph)
    courier = _courier("C1", "W9")
    courier.moving_from = "W9"
    courier.moving_to = "W8"
    new_order = manager.create_order("W8", "W3", 420)
    option = CourierAssigner(graph).evaluate(courier, new_order, manager.orders)
    assert option.feasible
    # The courier is between W9 and W8: the plan starts at W8.
    expected_direct = leg_metrics(graph, "W8", "W3")[0]  # pickup at W8, then W3
    assert option.eta_minutes == pytest.approx(expected_direct, abs=1e-6)


def test_waiting_order_is_assigned_when_capacity_frees(engine):
    for _ in range(10):
        engine.create_order("W1", "E11")
    assert engine.orders.total_count == 10
    assert engine.orders.waiting_count >= 1
    waiting = engine.orders.waiting_orders()
    tenth = waiting[0]
    assert tenth.status is OrderStatus.WAITING
    assert tenth.assigned_time is None

    for _ in range(80):
        engine.advance(5.0)
        for courier in engine.couriers:
            assert len(courier.active_orders) <= courier.capacity
        if tenth.status is OrderStatus.DELIVERED:
            break

    tenth = engine.orders.get(tenth.order_id)
    assert tenth.status is OrderStatus.DELIVERED
    assert tenth.assigned_time is not None
    assert tenth.creation_time <= tenth.assigned_time <= tenth.pickup_time <= tenth.delivery_time
    assert len(engine.orders.waiting_orders()) == 0
    assert all(engine.orders.get(o.order_id).is_completed for o in engine.orders.orders.values())


def test_capacity_is_never_exceeded_during_random_order_flow(engine):
    engine.set_auto_orders(True, 6.0)
    for _ in range(90):
        engine.advance(1.5)
        for courier in engine.couriers:
            assert len(courier.active_orders) <= courier.capacity
            carried = sum(
                1 for oid in courier.active_orders
                if engine.orders.get(oid).status is OrderStatus.PICKED_UP)
            assert carried <= courier.capacity
            assert 0 <= courier.remaining_capacity <= courier.capacity
            for oid in courier.active_orders:
                order = engine.orders.get(oid)
                assert order.assigned_courier == courier.courier_id
                assert order.status in (OrderStatus.ASSIGNED, OrderStatus.PICKED_UP)
        for order in engine.orders.completed_orders():
            assert order.pickup_time is not None and order.delivery_time is not None
            assert order.delivery_time >= order.pickup_time >= order.assigned_time

    snapshot = engine.statistics()
    assert snapshot.pending_orders + snapshot.active_orders + snapshot.completed_orders == snapshot.total_orders
    assert snapshot.completed_orders > 0
