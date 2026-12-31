"""Tests for orders and the order manager (creation, validation, transitions)."""

from __future__ import annotations

import pytest

from courier_system.order import OrderStatus
from courier_system.order_manager import InvalidOrderTransition, OrderError, OrderManager


def test_new_order_is_waiting(graph):
    manager = OrderManager(graph)
    order = manager.create_order("W1", "E11", 7 * 60)
    assert order.order_id == "O001"
    assert order.pickup == "W1" and order.delivery == "E11"
    assert order.creation_time == 7 * 60
    assert order.status is OrderStatus.WAITING
    assert order.assigned_courier is None
    assert order.assigned_time is None and order.pickup_time is None and order.delivery_time is None
    assert order.is_active is False and order.is_completed is False
    assert manager.create_order("W2", "E2", 7 * 60).order_id == "O002"


@pytest.mark.parametrize("pickup, delivery", [
    ("Z99", "E11"),
    ("W1", "Z99"),
    ("W5", "W5"),
])
def test_invalid_locations_are_rejected(graph, pickup, delivery):
    manager = OrderManager(graph)
    with pytest.raises(OrderError):
        manager.create_order(pickup, delivery, 7 * 60)
    assert manager.total_count == 0


def test_duplicate_or_invalid_order_id_is_rejected(graph):
    manager = OrderManager(graph)
    manager.create_order("W1", "E11", 420, order_id="X1")
    with pytest.raises(OrderError):
        manager.create_order("W2", "E2", 420, order_id="X1")
    with pytest.raises(OrderError):
        manager.create_order("W2", "E2", 420, order_id="")
    with pytest.raises(OrderError):
        manager.create_order("W2", "E2", -1)


def test_full_valid_transition_sequence(graph):
    manager = OrderManager(graph)
    order = manager.create_order("W1", "E11", 7 * 60)
    manager.assign(order.order_id, "C1", 7 * 60 + 1)
    assert order.status is OrderStatus.ASSIGNED
    assert order.assigned_courier == "C1" and order.assigned_time == 7 * 60 + 1
    manager.confirm_pickup(order.order_id, "C1", 7 * 60 + 5)
    assert order.status is OrderStatus.PICKED_UP and order.pickup_time == 7 * 60 + 5
    manager.confirm_delivery(order.order_id, "C1", 7 * 60 + 20)
    assert order.status is OrderStatus.DELIVERED and order.delivery_time == 7 * 60 + 20
    assert order.is_completed and not order.is_active
    assert order.delivery_duration_min == pytest.approx(20.0)


def test_delivery_before_pickup_is_impossible(graph):
    manager = OrderManager(graph)
    order = manager.create_order("W1", "E11", 420)
    # Waiting orders cannot be delivered or picked up.
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_delivery("O001", "C1", 421)
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_pickup("O001", "C1", 421)
    manager.assign("O001", "C1", 421)
    # Assigned but not picked up: delivery must fail and leave the status unchanged.
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_delivery("O001", "C1", 422)
    assert order.status is OrderStatus.ASSIGNED
    assert order.delivery_time is None


def test_wrong_courier_and_repeated_operations_are_rejected(graph):
    manager = OrderManager(graph)
    manager.create_order("W1", "E11", 420)
    manager.assign("O001", "C1", 421)
    with pytest.raises(InvalidOrderTransition):
        manager.assign("O001", "C2", 422)         # cannot reassign
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_pickup("O001", "C2", 422)  # wrong courier
    manager.confirm_pickup("O001", "C1", 423)
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_pickup("O001", "C1", 424)  # already picked up
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_delivery("O001", "C2", 425)  # wrong courier
    manager.confirm_delivery("O001", "C1", 426)
    with pytest.raises(InvalidOrderTransition):
        manager.confirm_delivery("O001", "C1", 427)  # already delivered
    with pytest.raises(OrderError):
        manager.get("O999")


def test_waiting_queue_order_and_queries(graph):
    manager = OrderManager(graph)
    o2 = manager.create_order("W1", "E11", 500)
    o1 = manager.create_order("W2", "E2", 430)
    o3 = manager.create_order("W3", "E3", 500)
    assert [o.order_id for o in manager.waiting_orders()] == [o1.order_id, o2.order_id, o3.order_id]
    manager.assign(o1.order_id, "C1", 501)
    manager.confirm_pickup(o1.order_id, "C1", 502)
    manager.confirm_delivery(o1.order_id, "C1", 520)
    manager.assign(o2.order_id, "C2", 521)
    assert manager.waiting_count == 1
    assert manager.active_count == 1
    assert manager.completed_count == 1
    assert manager.total_count == 3
    assert [o.order_id for o in manager.active_orders()] == [o2.order_id]
    assert [o.order_id for o in manager.active_orders("C2")] == [o2.order_id]
    assert manager.active_orders("C1") == []
    assert [o.order_id for o in manager.picked_orders()] == []
    assert manager.average_delivery_time_min == pytest.approx(520.0 - 430.0)
    assert o1.progress_label == "Delivered"
    assert o2.progress_label == "Pickup pending"


def test_average_delivery_time_none_without_deliveries(graph):
    manager = OrderManager(graph)
    assert manager.average_delivery_time_min is None
    manager.create_order("W1", "E11", 420)
    assert manager.average_delivery_time_min is None


def test_order_manager_reset(graph):
    manager = OrderManager(graph)
    manager.create_order("W1", "E11", 420)
    manager.create_order("W2", "E2", 420)
    manager.reset()
    assert manager.total_count == 0
    order = manager.create_order("W3", "E3", 420)
    assert order.order_id == "O001"
