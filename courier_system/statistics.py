"""Statistics dashboard data and algorithm benchmarks."""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .city_graph import CityGraph
from .order import OrderStatus
from .pathfinding import SearchResult, compare_pathfinding
from .route_optimizer import RoutePlan, RouteTask, compare_optimizers

if TYPE_CHECKING:  # pragma: no cover
    from .simulation_engine import SimulationEngine


@dataclass
class AlgorithmStats:
    """Counters of the live AI decisions made by the simulation."""

    assignment_decisions: int = 0
    assignment_time_ms_total: float = 0.0
    plans: int = 0
    exact_plans: int = 0
    sa_plans: int = 0
    plan_time_ms_total: float = 0.0
    traffic_replans: int = 0
    last_plan_method: str = "-"

    def reset(self) -> None:
        self.assignment_decisions = 0
        self.assignment_time_ms_total = 0.0
        self.plans = 0
        self.exact_plans = 0
        self.sa_plans = 0
        self.plan_time_ms_total = 0.0
        self.traffic_replans = 0
        self.last_plan_method = "-"

    @property
    def avg_assignment_ms(self) -> float:
        if self.assignment_decisions == 0:
            return 0.0
        return self.assignment_time_ms_total / self.assignment_decisions

    @property
    def avg_plan_ms(self) -> float:
        if self.plans == 0:
            return 0.0
        return self.plan_time_ms_total / self.plans


@dataclass
class CourierStats:
    courier_id: str
    name: str
    color: str
    status: str
    location: str
    active_orders: int
    load: int
    capacity: int
    completed: int
    distance_km: float
    travel_time_min: float
    busy_time_min: float
    utilization: float
    route: list[str] = field(default_factory=list)


@dataclass
class StatisticsSnapshot:
    sim_time: float
    elapsed_min: float
    total_orders: int
    completed_orders: int
    pending_orders: int
    active_orders: int
    average_delivery_time_min: float | None
    total_distance_km: float
    total_travel_time_min: float
    utilization_overall: float
    couriers: list[CourierStats]
    algorithm: AlgorithmStats


def utilization(courier, elapsed_min: float) -> float:
    """Share of the elapsed simulation time in which the courier held orders."""
    if elapsed_min <= 0.0:
        return 0.0
    return min(1.0, max(0.0, courier.busy_time_min / elapsed_min))


def compute_statistics(engine: "SimulationEngine") -> StatisticsSnapshot:
    """Build the dashboard snapshot from the current engine state."""
    elapsed = max(0.0, engine.now - engine.start_time)
    order_manager = engine.orders
    courier_manager = engine.courier_manager

    rows: list[CourierStats] = []
    for courier in courier_manager.couriers:
        load = sum(
            1 for oid in courier.active_orders
            if oid in order_manager.orders
            and order_manager.orders[oid].status is OrderStatus.PICKED_UP
        )
        rows.append(CourierStats(
            courier_id=courier.courier_id,
            name=courier.name,
            color=courier.color,
            status=courier.status.value,
            location=courier.current_vertex,
            active_orders=len(courier.active_orders),
            load=load,
            capacity=courier.capacity,
            completed=courier.completed_deliveries,
            distance_km=courier.total_distance_km,
            travel_time_min=courier.total_travel_time_min,
            busy_time_min=courier.busy_time_min,
            utilization=utilization(courier, elapsed),
            route=[stop.label for stop in courier.route],
        ))

    count = len(courier_manager.couriers)
    overall = 0.0
    if elapsed > 0.0 and count > 0:
        overall = min(1.0, sum(c.busy_time_min for c in courier_manager.couriers)
                      / (elapsed * count))

    return StatisticsSnapshot(
        sim_time=engine.now,
        elapsed_min=elapsed,
        total_orders=order_manager.total_count,
        completed_orders=order_manager.completed_count,
        pending_orders=order_manager.waiting_count,
        active_orders=order_manager.active_count,
        average_delivery_time_min=order_manager.average_delivery_time_min,
        total_distance_km=courier_manager.total_distance_km,
        total_travel_time_min=sum(c.total_travel_time_min for c in courier_manager.couriers),
        utilization_overall=overall,
        couriers=rows,
        algorithm=replace(engine.algo_stats),
    )


# ---------------------------------------------------------------------------
# Benchmarks for the "Algorithm Lab" tab
# ---------------------------------------------------------------------------

def benchmark_pathfinding(graph: CityGraph, start: str, goal: str) -> list[SearchResult]:
    """Compare BFS, UCS and A* from ``start`` to ``goal`` (current traffic)."""
    return compare_pathfinding(graph, start, goal)


def make_benchmark_tasks(graph: CityGraph, seed: int = 7,
                         count: int = 3) -> tuple[str, list[RouteTask]]:
    """Deterministic pickup-and-delivery instance for optimizer comparison."""
    rng = random.Random(seed)
    vertex_ids = [v.id for v in graph.vertices]
    start_vertex = "W5"
    tasks: list[RouteTask] = []
    for i in range(count):
        pickup = rng.choice(vertex_ids)
        delivery = rng.choice(vertex_ids)
        while delivery == pickup:
            delivery = rng.choice(vertex_ids)
        tasks.append(RouteTask(f"B{i + 1}", pickup, delivery, picked=False))
    return start_vertex, tasks


def benchmark_optimizer(graph: CityGraph, seed: int = 7,
                        iterations: int = 500) -> dict:
    """Compare the exact DP and simulated annealing on a fixed 3-order instance."""
    start_vertex, tasks = make_benchmark_tasks(graph, seed)
    plans: list[RoutePlan] = compare_optimizers(
        graph, start_vertex, tasks, capacity=len(tasks), seed=seed,
        iterations=iterations)
    return {
        "start_vertex": start_vertex,
        "tasks": tasks,
        "plans": plans,
        "capacity": len(tasks),
    }
