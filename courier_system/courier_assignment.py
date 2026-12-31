"""Order-to-courier assignment (utility-based decision).

The dispatcher does not choose the geometrically closest courier.  For each
courier that still has capacity it builds the courier's current work list plus
the new order and computes the optimal pickup-and-delivery plan.  The
estimated delivery time (ETA) of the *new* order then already accounts for

* the courier's current position,
* all existing pickup and delivery commitments,
* the courier's capacity, and
* the current traffic weights.

The final cost adds a share of the extra work the new order causes and a
workload penalty per existing active order.  This keeps the load balanced.

    J(courier, order) = ETA_new + 0.25 * added_work + 3.0 * active_orders

The courier with the smallest ``J`` gets the order.  If every courier is at
capacity the order stays WAITING and is assigned as soon as a slot is free.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .city_graph import CityGraph
from .courier import Courier
from .order import Order, OrderStatus
from .route_optimizer import RoutePlan, RouteTask, leg_metrics, optimize_route


@dataclass
class AssignmentOption:
    """Evaluation of one courier as a candidate for a new order."""

    courier_id: str
    feasible: bool
    reason: str
    eta_minutes: float | None = None
    added_work_minutes: float | None = None
    workload_penalty: float = 0.0
    total_cost: float | None = None
    plan: RoutePlan | None = None
    active_orders_before: int = 0


@dataclass
class AssignmentDecision:
    """Result of a dispatch decision including all candidate evaluations."""

    order_id: str
    courier_id: str | None
    selected: AssignmentOption | None
    options: list[AssignmentOption] = field(default_factory=list)
    elapsed_ms: float = 0.0


class CourierAssigner:
    """Evaluates couriers with an optimal route plan and picks the best one."""

    WORKLOAD_WEIGHT = 3.0      # minutes-equivalent per existing active order
    ADDED_WORK_WEIGHT = 0.25   # share of the extra work caused by the new order

    def __init__(self, graph: CityGraph) -> None:
        self.graph = graph

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def plan_start_vertex(courier: Courier) -> str:
        """Vertex where the courier can begin its next leg.

        A courier that is driving along an edge cannot turn around; its plan
        starts when it reaches the end of that edge.
        """
        if courier.is_moving and courier.moving_to is not None:
            return courier.moving_to
        return courier.current_vertex

    def _eta_for_new_order(self, start: str, plan: RoutePlan, order_id: str,
                           cache: dict[tuple[str, str], tuple[float, float]]) -> float:
        """Estimated minutes from now until the new order is delivered."""
        prev = start
        cumulative = 0.0
        for stop in plan.stops:
            leg_time, _ = leg_metrics(self.graph, prev, stop.vertex, cache)
            cumulative += leg_time
            if stop.kind == "delivery" and stop.order_id == order_id:
                return cumulative
            prev = stop.vertex
        raise RuntimeError(f"New order {order_id} is missing from the plan")

    # -- evaluation ---------------------------------------------------------
    def evaluate(self, courier: Courier, new_order: Order,
                 orders_by_id: dict[str, Order],
                 leg_cache: dict[tuple[str, str], tuple[float, float]] | None = None,
                 ) -> AssignmentOption:
        """Evaluate one courier for the new order (never mutates any state)."""
        active_before = len(courier.active_orders)
        if active_before >= courier.capacity:
            return AssignmentOption(
                courier_id=courier.courier_id, feasible=False,
                reason=f"At capacity ({active_before}/{courier.capacity} active orders)",
                active_orders_before=active_before)

        cache = {} if leg_cache is None else leg_cache
        start = self.plan_start_vertex(courier)

        active_orders = [orders_by_id[oid] for oid in courier.active_orders
                         if oid in orders_by_id
                         and orders_by_id[oid].status is not OrderStatus.DELIVERED]
        existing_tasks = [
            RouteTask(o.order_id, o.pickup, o.delivery,
                      picked=o.status is OrderStatus.PICKED_UP)
            for o in active_orders
        ]
        new_task = RouteTask(new_order.order_id, new_order.pickup,
                             new_order.delivery, picked=False)

        baseline_minutes = 0.0
        if existing_tasks:
            baseline = optimize_route(self.graph, start, existing_tasks,
                                      courier.capacity, method="exact", leg_cache=cache)
            baseline_minutes = baseline.total_time_min

        plan = optimize_route(self.graph, start, existing_tasks + [new_task],
                              courier.capacity, method="exact", leg_cache=cache)

        eta = self._eta_for_new_order(start, plan, new_order.order_id, cache)
        added_work = max(0.0, plan.total_time_min - baseline_minutes)
        workload_penalty = self.WORKLOAD_WEIGHT * active_before
        total_cost = eta + self.ADDED_WORK_WEIGHT * added_work + workload_penalty

        return AssignmentOption(
            courier_id=courier.courier_id,
            feasible=True,
            reason="Feasible",
            eta_minutes=eta,
            added_work_minutes=added_work,
            workload_penalty=workload_penalty,
            total_cost=total_cost,
            plan=plan,
            active_orders_before=active_before,
        )

    def choose(self, couriers: list[Courier], new_order: Order,
               orders_by_id: dict[str, Order],
               leg_cache: dict[tuple[str, str], tuple[float, float]] | None = None,
               ) -> AssignmentDecision:
        """Return the best feasible courier, or ``courier_id=None`` if all are full."""
        t0 = time.perf_counter()
        cache = {} if leg_cache is None else leg_cache
        options = [self.evaluate(c, new_order, orders_by_id, cache) for c in couriers]
        feasible = [o for o in options if o.feasible and o.total_cost is not None]
        if feasible:
            # Deterministic tie-break by courier id.
            best = min(feasible, key=lambda o: (o.total_cost, o.courier_id))
            decision = AssignmentDecision(new_order.order_id, best.courier_id, best,
                                          options, 0.0)
        else:
            decision = AssignmentDecision(new_order.order_id, None, None, options, 0.0)
        decision.elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return decision
