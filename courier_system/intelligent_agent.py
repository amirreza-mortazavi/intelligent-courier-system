"""Intelligent agents of the courier system.

Mapping to the course (PDF 2, "Intelligent Agents"):

* :class:`CourierAgent` is a **model-based, goal-based (utility-driven) agent**.
  It perceives the courier, the order statuses and the traffic period, keeps
  an internal model (current plan and paths) and chooses one action at a time:
  move along an edge, pick up an order, deliver an order, or stay idle.
  Its deliberation uses two separate services: the multi-order route
  optimiser (:mod:`route_optimizer`) and the shortest-path search
  (:mod:`pathfinding`).

* :class:`DispatchAgent` is the **utility-based dispatcher**.  It observes all
  couriers, the order queue and the traffic state, and selects the courier
  with the best utility cost (:mod:`courier_assignment`).

The simulation engine executes the chosen actions and advances time; the
agents never modify the GUI or the simulation clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from .city_graph import CityGraph, DirectedEdge
from .courier import Courier, Stop
from .courier_assignment import AssignmentDecision, CourierAssigner
from .order import Order, OrderStatus
from .pathfinding import astar
from .route_optimizer import RoutePlan, RouteTask, optimize_route
from .traffic_manager import TrafficManager


class ActionKind(str, Enum):
    PICKUP = "pickup"
    DELIVER = "deliver"
    MOVE = "move"
    IDLE = "idle"


@dataclass(frozen=True)
class CourierAction:
    """One action selected by a courier agent."""

    kind: ActionKind
    order_id: str | None = None
    edge: DirectedEdge | None = None

    def describe(self) -> str:
        if self.kind is ActionKind.MOVE and self.edge is not None:
            return f"move {self.edge.start} -> {self.edge.end} via {self.edge.street_id}"
        if self.kind is ActionKind.IDLE:
            return "idle"
        return f"{self.kind.value} {self.order_id}"


class CourierAgent:
    """Decision making of a single courier."""

    def __init__(self, courier: Courier, graph: CityGraph,
                 traffic: TrafficManager, optimizer_method: str = "exact") -> None:
        self.courier = courier
        self.graph = graph
        self.traffic = traffic
        self.optimizer_method = optimizer_method
        self.last_plan: RoutePlan | None = None

    # -- perception / model -------------------------------------------------
    def plan_start_vertex(self) -> str:
        """Where the next leg begins: the current vertex, or the edge's end."""
        if self.courier.is_moving and self.courier.moving_to is not None:
            return self.courier.moving_to
        return self.courier.current_vertex

    def current_load(self, orders: Mapping[str, Order]) -> int:
        """Number of parcels currently carried by this courier."""
        return sum(
            1 for oid in self.courier.active_orders
            if oid in orders and orders[oid].status is OrderStatus.PICKED_UP
        )

    # -- planning -----------------------------------------------------------
    def _build_plan_paths(self) -> None:
        """Compute the A* vertex path for every planned leg (for execution and display)."""
        courier = self.courier
        paths: list[list[str]] = []
        vertex = self.plan_start_vertex()
        for stop in courier.route:
            result = astar(self.graph, vertex, stop.vertex)
            if not result.found:
                raise RuntimeError(f"No route from {vertex} to {stop.vertex}")
            paths.append(result.path)
            vertex = stop.vertex
        courier.plan_paths = paths

    def replan(self, orders: Mapping[str, Order]) -> RoutePlan | None:
        """Recompute the complete remaining stop order and its leg paths.

        Called after a new assignment, after a delivery frees capacity and
        whenever the traffic period changes.  Already serviced stops are not
        part of the plan because order statuses determine the remaining stops.
        """
        courier = self.courier
        active = [
            orders[oid] for oid in courier.active_orders
            if oid in orders and orders[oid].status is not OrderStatus.DELIVERED
        ]
        courier.current_path = []
        if not active:
            courier.route = []
            courier.plan_paths = []
            self.last_plan = None
            return None

        tasks = [
            RouteTask(o.order_id, o.pickup, o.delivery,
                      picked=o.status is OrderStatus.PICKED_UP)
            for o in active
        ]
        plan = optimize_route(
            self.graph,
            self.plan_start_vertex(),
            tasks,
            courier.capacity,
            method=self.optimizer_method,
        )
        courier.route = list(plan.stops)
        self._build_plan_paths()
        self.last_plan = plan
        return plan

    # -- acting -------------------------------------------------------------
    def choose_action(self, orders: Mapping[str, Order]) -> CourierAction:
        """Select the next action from the current state (one step at a time)."""
        courier = self.courier

        if courier.is_moving:
            edge = self.graph.get_edge(courier.moving_from or "", courier.moving_to or "")
            if edge is None:
                raise RuntimeError("Courier is moving along an unknown edge")
            return CourierAction(ActionKind.MOVE, edge=edge)

        # Drop stale stops defensively (the engine keeps them in sync).
        while courier.route:
            stop = courier.route[0]
            order = orders.get(stop.order_id)
            stale = (
                order is None
                or order.status is OrderStatus.DELIVERED
                or (stop.kind == "pickup" and order.status is OrderStatus.PICKED_UP)
            )
            if not stale:
                break
            courier.route.pop(0)
            if courier.plan_paths:
                courier.plan_paths.pop(0)
            courier.current_path = []

        if not courier.route:
            return CourierAction(ActionKind.IDLE)

        stop: Stop = courier.route[0]
        if stop.vertex == courier.current_vertex:
            if stop.kind == "pickup":
                if self.current_load(orders) >= courier.capacity:
                    raise RuntimeError(
                        f"{courier.name} cannot pick up {stop.order_id}: capacity reached")
                return CourierAction(ActionKind.PICKUP, order_id=stop.order_id)
            return CourierAction(ActionKind.DELIVER, order_id=stop.order_id)

        # Drive one edge of the current leg.
        path = courier.current_path
        if len(path) < 2 or path[0] != courier.current_vertex:
            result = astar(self.graph, courier.current_vertex, stop.vertex)
            if not result.found:
                raise RuntimeError(f"No route from {courier.current_vertex} to {stop.vertex}")
            courier.current_path = result.path
            path = courier.current_path
        edge = self.graph.get_edge(path[0], path[1])
        if edge is None:
            raise RuntimeError(f"No drivable edge {path[0]} -> {path[1]}")
        return CourierAction(ActionKind.MOVE, edge=edge)


class DispatchAgent:
    """Utility-based dispatcher for incoming orders."""

    def __init__(self, graph: CityGraph) -> None:
        self.assigner = CourierAssigner(graph)

    def decide(self, order: Order, couriers: list[Courier],
               orders_by_id: dict[str, Order]) -> AssignmentDecision:
        """Select the best courier for ``order`` (or none when all are full)."""
        return self.assigner.choose(couriers, order, orders_by_id)
