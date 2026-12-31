"""Tests for the courier agent and the dispatch agent."""

from __future__ import annotations

import pytest

from courier_system.courier import Courier, Stop
from courier_system.courier_assignment import CourierAssigner
from courier_system.intelligent_agent import ActionKind, CourierAgent, DispatchAgent
from courier_system.order import OrderStatus
from courier_system.order_manager import OrderManager
from courier_system.traffic_manager import TrafficManager


def _agent_setup(graph, clock=8 * 60):
    traffic = TrafficManager(graph, clock)
    manager = OrderManager(graph)
    courier = Courier(courier_id="C1", name="Courier 1", color="#e11d48",
                      current_vertex="W5", capacity=3)
    agent = CourierAgent(courier, graph, traffic)
    return traffic, manager, courier, agent


def test_agent_is_idle_without_route(graph):
    traffic, manager, courier, agent = _agent_setup(graph)
    action = agent.choose_action(manager.orders)
    assert action.kind is ActionKind.IDLE
    assert agent.replan(manager.orders) is None
    assert courier.route == [] and courier.plan_paths == []
    assert agent.last_plan is None


def test_agent_pickup_move_and_delivery_actions(graph):
    traffic, manager, courier, agent = _agent_setup(graph)
    manager.create_order("W5", "W1", 8 * 60)
    manager.assign("O001", "C1", 8 * 60)
    courier.active_orders.append("O001")

    plan = agent.replan(manager.orders)
    assert plan is not None and plan.optimal and plan.method == "exact-dp"
    assert courier.route == [Stop("O001", "pickup", "W5"), Stop("O001", "delivery", "W1")]
    assert len(courier.plan_paths) == 2
    assert courier.plan_paths[0] == ["W5"]
    assert courier.plan_paths[1][0] == "W5" and courier.plan_paths[1][-1] == "W1"

    # The courier stands on the pickup vertex -> pickup action.
    action = agent.choose_action(manager.orders)
    assert action.kind is ActionKind.PICKUP and action.order_id == "O001"

    # The engine would execute the pickup and remove the serviced stop.
    manager.confirm_pickup("O001", "C1", 8 * 60)
    courier.route.pop(0)
    courier.plan_paths.pop(0)
    courier.current_path = []

    # Next action: drive along a valid edge towards W1.
    action = agent.choose_action(manager.orders)
    assert action.kind is ActionKind.MOVE and action.edge is not None
    assert action.edge.start == "W5"
    assert graph.has_edge(action.edge.start, action.edge.end)
    assert courier.current_path[0] == "W5" and courier.current_path[-1] == "W1"
    assert len(courier.current_path) >= 2

    # Arriving at W1 makes the agent request the delivery action.
    courier.current_vertex = "W1"
    courier.current_path = ["W1"]
    action = agent.choose_action(manager.orders)
    assert action.kind is ActionKind.DELIVER and action.order_id == "O001"


def test_agent_uses_selected_optimizer_method(graph):
    traffic, manager, courier, agent = _agent_setup(graph)
    manager.create_order("W5", "E10", 8 * 60)
    manager.assign("O001", "C1", 8 * 60)
    courier.active_orders.append("O001")

    agent.optimizer_method = "sa"
    plan = agent.replan(manager.orders)
    assert plan is not None
    assert plan.method == "simulated-annealing"
    assert plan.optimal is False
    assert courier.route[-1] == Stop("O001", "delivery", "E10")
    assert courier.route[0] == Stop("O001", "pickup", "W5")


def test_agent_replan_uses_new_traffic_weights(graph):
    traffic, manager, courier, agent = _agent_setup(graph, clock=8 * 60)
    manager.create_order("W5", "E10", 8 * 60)
    manager.assign("O001", "C1", 8 * 60)
    courier.active_orders.append("O001")

    morning_plan = agent.replan(manager.orders)
    assert morning_plan is not None
    morning_cost = morning_plan.total_time_min

    traffic.set_time(21 * 60)  # night period
    night_plan = agent.replan(manager.orders)
    assert night_plan is not None
    assert agent.last_plan is night_plan
    assert night_plan.total_time_min < morning_cost
    assert night_plan.optimal


def test_agent_drops_stale_stops_safely(graph):
    traffic, manager, courier, agent = _agent_setup(graph)
    manager.create_order("W5", "W1", 8 * 60)
    manager.assign("O001", "C1", 8 * 60)
    manager.confirm_pickup("O001", "C1", 8 * 60)
    # Route still contains the pickup even though the order is already picked up.
    courier.route = [Stop("O001", "pickup", "W5")]
    action = agent.choose_action(manager.orders)
    assert action.kind is ActionKind.IDLE
    assert courier.route == []


def test_agent_capacity_guard_for_pickup(graph):
    traffic, manager, courier, agent = _agent_setup(graph)
    # Three parcels are already on the motorcycle.
    for i in range(3):
        oid = f"P{i}"
        manager.create_order("W2", "E2", 8 * 60, order_id=oid)
        manager.assign(oid, "C1", 8 * 60)
        manager.confirm_pickup(oid, "C1", 8 * 60)
        courier.active_orders.append(oid)
    # A fourth pickup is requested at the current vertex: the agent must refuse.
    manager.create_order("W5", "W3", 8 * 60, order_id="NEW")
    manager.assign("NEW", "C1", 8 * 60)
    courier.active_orders.append("NEW")
    courier.route = [Stop("NEW", "pickup", "W5")]
    with pytest.raises(RuntimeError, match="capacity"):
        agent.choose_action(manager.orders)


def test_dispatch_agent_matches_assigner_decision(graph):
    manager = OrderManager(graph)
    couriers = [
        Courier("C1", "Courier 1", "#e11d48", "W5", capacity=3),
        Courier("C2", "Courier 2", "#2563eb", "E4", capacity=3),
        Courier("C3", "Courier 3", "#d97706", "W11", capacity=3),
    ]
    order = manager.create_order("W2", "E9", 8 * 60)
    dispatch = DispatchAgent(graph)
    dispatch_decision = dispatch.decide(order, couriers, manager.orders)
    assigner_decision = CourierAssigner(graph).choose(couriers, order, manager.orders)
    assert dispatch_decision.courier_id == assigner_decision.courier_id
    assert dispatch_decision.selected is not None
    assert dispatch_decision.selected.total_cost == pytest.approx(
        assigner_decision.selected.total_cost)
    # Oldest waiting order is still untouched after a dry-run decision.
    assert order.status is OrderStatus.WAITING
