"""Simulation engine: clock, courier movement, dynamic traffic and events.

The engine owns the simulation clock (in simulation minutes from 00:00 of
day 1) and coordinates the components:

* ``TrafficManager``  -- period and edge weights
* ``OrderManager``    -- orders and status transitions
* ``CourierManager``  -- the three couriers
* ``CourierAgent``    -- decides pickup / deliver / move / idle for each courier
* ``DispatchAgent``   -- chooses the courier for each new order

The engine is event driven inside :meth:`SimulationEngine.advance`: it jumps
from one event (edge arrival, traffic period boundary, automatic order
creation) to the next, so a large time jump is still fast and exact.

Time-dependent traffic:
* Every edge traversal stores the remaining travel time of the current edge.
* When the traffic period changes while a courier is on an edge, the driven
  fraction of the edge is kept and the remaining time is recomputed with the
  new weight.
* All future legs and the stop order of every active courier are replanned
  with the new weights.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass

from .city_graph import CityGraph, DirectedEdge, Period, build_city_graph
from .courier import Courier, CourierStatus
from .courier_manager import CourierManager
from .intelligent_agent import ActionKind, CourierAgent, DispatchAgent
from .order import Order, OrderStatus
from .order_manager import OrderManager
from .route_optimizer import RoutePlan
from .statistics import AlgorithmStats, StatisticsSnapshot, compute_statistics
from .traffic_manager import (
    DAY_MINUTES,
    DEFAULT_START_MINUTE,
    PERIOD_LABELS,
    TrafficManager,
    format_clock,
    time_until_period_change,
)

DEFAULT_SEED = 2026
MAX_AUTO_WAITING = 5      # auto generation pauses while this many orders wait


@dataclass(frozen=True)
class SimEvent:
    """One entry of the simulation event log."""

    time: float
    kind: str
    message: str


class SimulationEngine:
    """Coordinates the whole simulation and exposes a GUI-friendly API."""

    MAX_AUTO_WAITING = MAX_AUTO_WAITING

    def __init__(self, graph: CityGraph | None = None, seed: int = DEFAULT_SEED,
                 optimizer_method: str = "exact") -> None:
        if optimizer_method not in ("exact", "sa"):
            raise ValueError("optimizer_method must be 'exact' or 'sa'")
        self.graph: CityGraph = graph if graph is not None else build_city_graph()
        self.seed: int = int(seed)
        self.optimizer_method: str = optimizer_method
        self.auto_interval: float = 15.0

        self.traffic = TrafficManager(self.graph, DEFAULT_START_MINUTE)
        self.courier_manager = CourierManager(self.graph)
        self.orders = OrderManager(self.graph)
        self.dispatch_agent = DispatchAgent(self.graph)
        self.agents: dict[str, CourierAgent] = {}

        self.start_time: float = float(DEFAULT_START_MINUTE)
        self.now: float = self.start_time
        self.running: bool = False
        self.paused: bool = False
        self.auto_orders_enabled: bool = False
        self.next_auto_order_time: float | None = None

        self.algo_stats = AlgorithmStats()
        self._pending_events: deque[SimEvent] = deque(maxlen=5000)
        self._rng = random.Random(self.seed)
        self._settling: set[str] = set()
        self._vertex_ids = [v.id for v in self.graph.vertices]
        self._create_agents()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def _create_agents(self) -> None:
        self.agents = {
            c.courier_id: CourierAgent(c, self.graph, self.traffic, self.optimizer_method)
            for c in self.courier_manager.couriers
        }

    def _reset_runtime(self) -> None:
        self.traffic.reset(DEFAULT_START_MINUTE)
        self.courier_manager.reset()
        self.orders.reset()
        self._create_agents()
        self.now = self.start_time
        self.running = False
        self.paused = False
        self.auto_orders_enabled = False
        self.next_auto_order_time = None
        self.algo_stats.reset()
        self._pending_events.clear()
        self._rng = random.Random(self.seed)
        self._settling.clear()

    def start(self) -> bool:
        """Start the simulation.  Returns False if it is already running."""
        if self.running:
            return False
        self.running = True
        self.paused = False
        self._emit("info", "Simulation started")
        return True

    def pause(self) -> bool:
        """Pause a running simulation."""
        if not self.running:
            return False
        self.running = False
        self.paused = True
        self._emit("info", "Simulation paused")
        return True

    def resume(self) -> bool:
        """Resume a paused simulation."""
        if self.running or not self.paused:
            return False
        self.running = True
        self.paused = False
        self._emit("info", "Simulation resumed")
        return True

    def reset(self, seed: int | None = None) -> None:
        """Restore the initial state (clock, couriers, orders, RNG, statistics)."""
        if seed is not None:
            self.seed = int(seed)
        self._reset_runtime()
        self._emit("info", "Simulation reset")

    def set_optimizer_method(self, method: str) -> None:
        """Select the multi-order optimizer used for future plans."""
        if method not in ("exact", "sa"):
            raise ValueError("method must be 'exact' or 'sa'")
        self.optimizer_method = method
        for agent in self.agents.values():
            agent.optimizer_method = method
        self._emit("info", "Route optimizer set to " +
                   ("Exact DP (optimal)" if method == "exact" else "Simulated Annealing (heuristic)"))

    # ------------------------------------------------------------------
    # Basic properties
    # ------------------------------------------------------------------
    @property
    def couriers(self) -> list[Courier]:
        return self.courier_manager.couriers

    @property
    def clock_label(self) -> str:
        return format_clock(self.now)

    @property
    def period(self) -> Period:
        return self.traffic.period

    @property
    def period_label(self) -> str:
        return self.traffic.period_label

    @property
    def elapsed_min(self) -> float:
        return max(0.0, self.now - self.start_time)

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def _emit(self, kind: str, message: str) -> None:
        self._pending_events.append(SimEvent(self.now, kind, message))

    def drain_events(self) -> list[SimEvent]:
        """Return and clear the events produced since the last call."""
        events = list(self._pending_events)
        self._pending_events.clear()
        return events

    # ------------------------------------------------------------------
    # Orders
    # ------------------------------------------------------------------
    def create_order(self, pickup: str, delivery: str,
                     creation_time: float | None = None) -> Order:
        """Create an order and try to assign it immediately."""
        when = self.now if creation_time is None else float(creation_time)
        order = self.orders.create_order(pickup, delivery, when)
        self._emit("order", f"Order {order.order_id} created: {order.pickup} -> {order.delivery}")
        self._try_assign_order(order)
        return order

    def generate_random_orders(self, count: int = 1) -> list[Order]:
        """Create ``count`` random orders with the seeded generator (reproducible)."""
        if count < 1:
            return []
        created: list[Order] = []
        for _ in range(count):
            pickup = self._rng.choice(self._vertex_ids)
            delivery = pickup
            while delivery == pickup:
                delivery = self._rng.choice(self._vertex_ids)
            created.append(self.create_order(pickup, delivery))
        return created

    def set_auto_orders(self, enabled: bool,
                        interval_minutes: float | None = None) -> None:
        """Turn automatic random order generation on or off."""
        if interval_minutes is not None:
            if interval_minutes <= 0:
                raise ValueError("Auto order interval must be positive")
            self.auto_interval = float(interval_minutes)
        self.auto_orders_enabled = bool(enabled)
        if enabled:
            self.next_auto_order_time = self.now + self.auto_interval
            self._emit("info",
                       f"Auto order generation ON: 1 random order every {self.auto_interval:g} sim-min")
        else:
            self.next_auto_order_time = None
            self._emit("info", "Auto order generation OFF")

    def _generate_auto_order(self) -> None:
        if self.next_auto_order_time is None:
            self.next_auto_order_time = self.now + self.auto_interval
        if self.orders.waiting_count < self.MAX_AUTO_WAITING:
            self.generate_random_orders(1)
        # Schedule the next automatic order after the current event time.
        step = self.auto_interval
        if self.next_auto_order_time <= self.now + 1e-9:
            self.next_auto_order_time += step
        while self.next_auto_order_time <= self.now + 1e-9:
            self.next_auto_order_time += step

    # ------------------------------------------------------------------
    # Assignment
    # ------------------------------------------------------------------
    def _try_assign_order(self, order: Order) -> bool:
        """Ask the dispatch agent to assign one waiting order."""
        if order.status is not OrderStatus.WAITING:
            return False
        decision = self.dispatch_agent.decide(order, self.courier_manager.couriers,
                                              self.orders.orders)
        self.algo_stats.assignment_decisions += 1
        self.algo_stats.assignment_time_ms_total += decision.elapsed_ms
        if decision.courier_id is None or decision.selected is None:
            return False

        courier = self.courier_manager.get(decision.courier_id)
        self.orders.assign(order.order_id, courier.courier_id, self.now)
        courier.active_orders.append(order.order_id)
        agent = self.agents[courier.courier_id]
        self._replan_agent(agent, reason="assignment")
        eta = decision.selected.eta_minutes
        self._emit(
            "assign",
            f"Order {order.order_id} assigned to {courier.name} "
            f"(estimated delivery in {eta:.1f} min, cost {decision.selected.total_cost:.1f})")
        if not courier.is_moving:
            self._settle_courier(courier)
        return True

    def _try_assign_waiting(self) -> None:
        """Assign waiting orders (oldest first) while couriers have free capacity."""
        for order in self.orders.waiting_orders():
            if not any(c.remaining_capacity > 0 for c in self.courier_manager.couriers):
                break
            self._try_assign_order(order)

    def _replan_agent(self, agent: CourierAgent, reason: str = "plan") -> RoutePlan | None:
        plan = agent.replan(self.orders.orders)
        if plan is not None:
            self.algo_stats.plans += 1
            self.algo_stats.plan_time_ms_total += plan.elapsed_ms
            if plan.method == "simulated-annealing":
                self.algo_stats.sa_plans += 1
            else:
                self.algo_stats.exact_plans += 1
            self.algo_stats.last_plan_method = plan.method
            if reason == "traffic":
                self.algo_stats.traffic_replans += 1
        return plan

    # ------------------------------------------------------------------
    # Courier actions
    # ------------------------------------------------------------------
    def _settle_courier(self, courier: Courier) -> None:
        """Execute instant actions (pickup/deliver) and start the next move."""
        cid = courier.courier_id
        if cid in self._settling:
            return  # the outer settle loop of this courier will continue
        self._settling.add(cid)
        try:
            for _ in range(64):
                if courier.is_moving:
                    return
                agent = self.agents[cid]
                action = agent.choose_action(self.orders.orders)
                if action.kind is ActionKind.IDLE:
                    courier.status = CourierStatus.IDLE
                    return
                if action.kind is ActionKind.PICKUP:
                    if action.order_id is None:
                        raise RuntimeError("Pickup action without order id")
                    order = self.orders.confirm_pickup(action.order_id, cid, self.now)
                    self._pop_route_head(courier)
                    self._emit("pickup",
                               f"{courier.name} picked up {order.order_id} at {courier.current_vertex}")
                    continue
                if action.kind is ActionKind.DELIVER:
                    if action.order_id is None:
                        raise RuntimeError("Deliver action without order id")
                    order = self.orders.confirm_delivery(action.order_id, cid, self.now)
                    self._pop_route_head(courier)
                    courier.completed_deliveries += 1
                    if order.order_id in courier.active_orders:
                        courier.active_orders.remove(order.order_id)
                    duration = order.delivery_duration_min
                    duration_text = "?" if duration is None else f"{duration:.1f} min"
                    self._emit("deliver",
                               f"{courier.name} delivered {order.order_id} at {courier.current_vertex} "
                               f"(total delivery time {duration_text})")
                    # A freed capacity slot may allow waiting orders to start.
                    self._try_assign_waiting()
                    continue
                if action.kind is ActionKind.MOVE:
                    if action.edge is None:
                        raise RuntimeError("Move action without edge")
                    self._begin_move(courier, action.edge)
                    return
                raise RuntimeError(f"Unknown action kind: {action.kind}")
            raise RuntimeError("Courier settle loop did not finish")
        finally:
            self._settling.discard(cid)

    @staticmethod
    def _pop_route_head(courier: Courier) -> None:
        if courier.route:
            courier.route.pop(0)
        if courier.plan_paths:
            courier.plan_paths.pop(0)
        courier.current_path = []

    def _begin_move(self, courier: Courier, edge: DirectedEdge) -> None:
        weight = self.graph.travel_time(edge.start, edge.end)
        courier.moving_from = edge.start
        courier.moving_to = edge.end
        courier.edge_street_id = edge.street_id
        courier.edge_length_km = edge.length_km
        courier.edge_time_total = weight
        courier.edge_time_remaining = weight
        courier.edge_time_spent = 0.0
        courier.edge_progress = 0.0
        courier.status = CourierStatus.MOVING

    def _arrive(self, courier: Courier) -> None:
        """Finish the current edge and let the agent continue."""
        origin = courier.moving_from
        target = courier.moving_to
        if origin is None or target is None:
            raise RuntimeError("Arrival without a current edge")

        courier.current_vertex = target
        courier.total_distance_km += courier.edge_length_km
        courier.total_travel_time_min += courier.edge_time_spent

        # Remove the edge's origin from the leg path; the target is the new head.
        if courier.current_path and courier.current_path[0] == origin:
            courier.current_path.pop(0)
        if courier.current_path and courier.current_path[0] != target:
            courier.current_path = []

        courier.moving_from = None
        courier.moving_to = None
        courier.edge_street_id = None
        courier.edge_length_km = 0.0
        courier.edge_time_total = 0.0
        courier.edge_time_remaining = 0.0
        courier.edge_time_spent = 0.0
        courier.edge_progress = 0.0
        courier.status = CourierStatus.IDLE

        self._settle_courier(courier)

    # ------------------------------------------------------------------
    # Traffic
    # ------------------------------------------------------------------
    def _on_traffic_period_changed(self, new_period: Period) -> None:
        """Re-weight the current edge, replan active couriers, log the change."""
        self._emit("traffic", f"Traffic period changed to {PERIOD_LABELS[new_period]}")
        for courier in self.courier_manager.couriers:
            if courier.is_moving and courier.moving_from is not None and courier.moving_to is not None:
                fraction_done = min(1.0, max(0.0, courier.edge_progress))
                new_total = self.graph.travel_time(courier.moving_from, courier.moving_to)
                courier.edge_time_total = new_total
                courier.edge_time_remaining = max(0.0, (1.0 - fraction_done) * new_total)
                courier.edge_progress = fraction_done
            if courier.active_orders:
                agent = self.agents[courier.courier_id]
                self._replan_agent(agent, reason="traffic")
                self._emit("traffic", f"{courier.name}: remaining route replanned for the new traffic")

    def _advance_clock(self, delta: float) -> None:
        """Advance moving couriers and the clock by ``delta`` simulation minutes."""
        if delta <= 0.0:
            return
        for courier in self.courier_manager.couriers:
            if courier.is_moving:
                courier.edge_time_remaining = max(0.0, courier.edge_time_remaining - delta)
                courier.edge_time_spent += delta
                courier.edge_progress = (courier.edge_fraction()
                                         if courier.edge_time_total > 0.0 else 1.0)
                if courier.active_orders:
                    courier.busy_time_min += delta
        self.now += delta
        changed = self.traffic.set_time((self.now + 1e-7) % DAY_MINUTES)
        if changed:
            self._on_traffic_period_changed(self.traffic.period)

    def _process_arrivals(self) -> None:
        for courier in list(self.courier_manager.couriers):
            if courier.is_moving and courier.edge_time_remaining <= 1e-9:
                courier.edge_time_remaining = 0.0
                courier.edge_progress = 1.0
                self._arrive(courier)

    # ------------------------------------------------------------------
    # Time
    # ------------------------------------------------------------------
    def advance(self, minutes: float) -> None:
        """Advance the simulation by ``minutes`` simulation minutes.

        Works while the simulation is paused too (used by "jump to time").
        All edge arrivals, traffic changes and automatic orders inside the
        interval are processed in chronological order.
        """
        if minutes < 0:
            raise ValueError("Simulation time cannot move backwards")
        remaining = float(minutes)
        if remaining <= 0.0:
            return

        guard = 0
        while remaining > 1e-9:
            guard += 1
            if guard > 100000:
                raise RuntimeError("Simulation advance did not converge")

            # 1. Automatic order generation due at the current time.
            if (self.auto_orders_enabled and self.next_auto_order_time is not None
                    and self.now >= self.next_auto_order_time - 1e-9):
                self._generate_auto_order()
                continue

            # 2. Couriers standing at a vertex start their next action.
            for courier in self.courier_manager.couriers:
                if not courier.is_moving and courier.route:
                    self._settle_courier(courier)

            # 3. Next event boundary.
            step = remaining
            for courier in self.courier_manager.couriers:
                if courier.is_moving:
                    step = min(step, max(0.0, courier.edge_time_remaining))
            step = min(step, time_until_period_change(self.now))
            if self.auto_orders_enabled and self.next_auto_order_time is not None:
                step = min(step, max(0.0, self.next_auto_order_time - self.now))
            step = max(0.0, step)

            if step > 1e-12:
                self._advance_clock(step)
                remaining -= step
            else:
                # A zero-time event must be an arrival or a due auto order.
                arrivals_before = sum(1 for c in self.courier_manager.couriers
                                      if c.is_moving and c.edge_time_remaining <= 1e-9)
                self._process_arrivals()
                if arrivals_before == 0:
                    # Numerical tie: move a tiny slice forward to make progress.
                    tiny = min(remaining, 1e-6)
                    self._advance_clock(tiny)
                    remaining -= tiny
                    self._process_arrivals()
                    continue

            self._process_arrivals()

    def tick(self, real_seconds: float, speed: float) -> float:
        """Advance the simulation for a real-time GUI frame.

        Args:
            real_seconds: real time elapsed since the last frame (seconds).
            speed: simulation speed in simulated minutes per real second.

        Returns:
            The simulation minutes advanced.  Zero while not running
            (stopped or paused), which is how pause freezes the simulation.
        """
        if not self.running or real_seconds <= 0.0 or speed <= 0.0:
            return 0.0
        minutes = real_seconds * speed
        self.advance(minutes)
        return minutes

    def advance_to_clock(self, hour: int, minute: int) -> float:
        """Advance the simulation clock to the next occurrence of ``hour:minute``.

        Returns the advanced simulation minutes (0 if the clock already shows
        that time).  Events inside the interval are processed normally.
        """
        if not (0 <= hour < 24 and 0 <= minute < 60):
            raise ValueError("Invalid clock time")
        target = hour * 60 + minute
        current = self.now % DAY_MINUTES
        delta = (target - current) % DAY_MINUTES
        if delta <= 1e-9:
            return 0.0
        self.advance(delta)
        return delta

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------
    def statistics(self) -> StatisticsSnapshot:
        return compute_statistics(self)
