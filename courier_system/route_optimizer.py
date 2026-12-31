"""Multi-order route optimisation: pickup-and-delivery problem (PDP).

A courier can carry at most ``capacity`` active orders.  Every order has two
stops: pickup and delivery.  A valid route must

* visit the pickup of an order before its delivery (precedence), and
* never carry more than ``capacity`` parcels (load constraint).

This is *not* a plain TSP: the set of mandatory stops depends on the current
order statuses, and precedence plus capacity constrain the stop order.

Two solvers are provided:

* ``exact``             -- dynamic programming over (location, picked, delivered).
                           Optimal for the small instance size of this project
                           (at most 3 orders -> at most 6 stops).  Used by the
                           running system.
* ``simulated-annealing`` -- local search from the course (PDF 4) with the
                           acceptance probability ``exp(-delta_cost / T)``.
                           Near-optimal heuristic, used for comparison.

Legs between consecutive stops use shortest paths under the *current* traffic
weights (A*), therefore a plan always reflects the current traffic period.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from functools import lru_cache

from .city_graph import CityGraph
from .courier import Stop
from .pathfinding import astar


# ---------------------------------------------------------------------------
# Public data types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RouteTask:
    """One remaining order for a courier route."""

    order_id: str
    pickup: str
    delivery: str
    picked: bool = False     # True: pickup is already done, only delivery remains


@dataclass
class RoutePlan:
    """Result of a route optimisation run."""

    stops: list[Stop]
    total_time_min: float
    total_distance_km: float
    method: str              # "exact-dp" or "simulated-annealing"
    optimal: bool
    elapsed_ms: float = 0.0
    states_evaluated: int = 0

    @property
    def method_label(self) -> str:
        return "Exact DP (optimal)" if self.method == "exact-dp" else "Simulated Annealing (heuristic)"


def leg_metrics(graph: CityGraph, start: str, goal: str,
                cache: dict[tuple[str, str], tuple[float, float]] | None = None,
                ) -> tuple[float, float]:
    """Shortest-path ``(time_min, distance_km)`` between two vertices.

    ``cache`` may be shared inside one decision to avoid repeated A* calls.
    It is only valid while the traffic weights do not change.
    """
    if start == goal:
        return 0.0, 0.0
    key = (start, goal)
    if cache is not None and key in cache:
        return cache[key]
    result = astar(graph, start, goal)
    if not result.found:
        raise ValueError(f"No route between {start} and {goal}")
    value = (result.cost_minutes, result.distance_km)
    if cache is not None:
        cache[key] = value
    return value


# ---------------------------------------------------------------------------
# Internal problem instance
# ---------------------------------------------------------------------------

class _Problem:
    """Pre-computed travel-time and distance matrices for one optimisation run.

    Location indices: 0 = start, 1 + 2i = pickup of task i, 2 + 2i = delivery.
    """

    def __init__(self, graph: CityGraph, start_vertex: str,
                 tasks: list[RouteTask], capacity: int,
                 leg_cache: dict[tuple[str, str], tuple[float, float]] | None = None) -> None:
        graph.validate_vertex(start_vertex)
        if capacity < 1:
            raise ValueError("Courier capacity must be at least 1")
        seen: set[str] = set()
        for task in tasks:
            graph.validate_vertex(task.pickup)
            graph.validate_vertex(task.delivery)
            if task.pickup == task.delivery:
                raise ValueError(f"Task {task.order_id}: pickup and delivery must differ")
            if task.order_id in seen:
                raise ValueError(f"Duplicate task for order {task.order_id}")
            seen.add(task.order_id)

        self.graph = graph
        self.start_vertex = start_vertex
        self.tasks = list(tasks)
        self.capacity = capacity
        self.k = len(tasks)

        self.initial_picked_mask = 0
        for i, task in enumerate(self.tasks):
            if task.picked:
                self.initial_picked_mask |= 1 << i
        if self.initial_picked_mask.bit_count() > capacity:
            raise ValueError("Initial load exceeds courier capacity")

        self.locations: list[str] = [start_vertex]
        for task in self.tasks:
            self.locations.extend([task.pickup, task.delivery])

        n = len(self.locations)
        self.time = [[0.0] * n for _ in range(n)]
        self.distance = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if i == j or self.locations[i] == self.locations[j]:
                    continue
                t, d = leg_metrics(graph, self.locations[i], self.locations[j], leg_cache)
                self.time[i][j] = t
                self.distance[i][j] = d

    def stop_for(self, action: tuple[str, int]) -> Stop:
        kind, i = action
        task = self.tasks[i]
        if kind == "P":
            return Stop(task.order_id, "pickup", task.pickup)
        return Stop(task.order_id, "delivery", task.delivery)


def _action_location(action: tuple[str, int]) -> int:
    kind, i = action
    return (1 + 2 * i) if kind == "P" else (2 + 2 * i)


# ---------------------------------------------------------------------------
# Exact solver: dynamic programming
# ---------------------------------------------------------------------------

def _solve_exact(prob: _Problem) -> RoutePlan:
    """Optimal solution by memoised dynamic programming.

    State: (current location index, picked bitmask, delivered bitmask).
    The load is ``popcount(picked) - popcount(delivered)``; a pickup transition
    is allowed only while ``load < capacity``.  The number of states is small
    (for 3 orders: at most 7 locations x 8 x 8), so exact search is fast and
    optimal.  A* is used for every leg, so the plan is optimal for the current
    traffic weights.
    """
    t0 = time.perf_counter()
    k = prob.k
    all_mask = (1 << k) - 1

    @lru_cache(maxsize=None)
    def solve(loc: int, picked: int, delivered: int) -> tuple[float, tuple]:
        if delivered == all_mask:
            return 0.0, ()
        load = picked.bit_count() - delivered.bit_count()
        best_cost = math.inf
        best_seq: tuple = ()
        for i in range(k):
            bit = 1 << i
            if not (picked & bit):
                if load >= prob.capacity:
                    continue
                nloc = 1 + 2 * i
                sub_cost, sub_seq = solve(nloc, picked | bit, delivered)
                if sub_cost == math.inf:
                    continue
                total = prob.time[loc][nloc] + sub_cost
                if total < best_cost - 1e-12:
                    best_cost = total
                    stop = Stop(prob.tasks[i].order_id, "pickup", prob.tasks[i].pickup)
                    best_seq = ((nloc, stop),) + sub_seq
            elif not (delivered & bit):
                nloc = 2 + 2 * i
                sub_cost, sub_seq = solve(nloc, picked, delivered | bit)
                if sub_cost == math.inf:
                    continue
                total = prob.time[loc][nloc] + sub_cost
                if total < best_cost - 1e-12:
                    best_cost = total
                    stop = Stop(prob.tasks[i].order_id, "delivery", prob.tasks[i].delivery)
                    best_seq = ((nloc, stop),) + sub_seq
        return best_cost, best_seq

    cost, seq = solve(0, prob.initial_picked_mask, 0)
    if cost == math.inf:
        raise ValueError("No feasible route for the given orders and capacity")

    stops: list[Stop] = []
    distance = 0.0
    prev_loc = 0
    for loc, stop in seq:
        stops.append(stop)
        distance += prob.distance[prev_loc][loc]
        prev_loc = loc

    return RoutePlan(
        stops=stops,
        total_time_min=cost,
        total_distance_km=distance,
        method="exact-dp",
        optimal=True,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        states_evaluated=solve.cache_info().currsize,
    )


# ---------------------------------------------------------------------------
# Heuristic solver: simulated annealing
# ---------------------------------------------------------------------------

def _random_feasible_sequence(prob: _Problem, rng: random.Random) -> tuple[tuple[str, int], ...]:
    """Build a random feasible stop sequence (respects precedence and capacity)."""
    picked = prob.initial_picked_mask
    delivered = 0
    load = picked.bit_count()
    needed = 2 * prob.k - picked.bit_count()
    sequence: list[tuple[str, int]] = []
    while len(sequence) < needed:
        options: list[tuple[str, int]] = []
        for i in range(prob.k):
            bit = 1 << i
            if not (picked & bit):
                if load < prob.capacity:
                    options.append(("P", i))
            elif not (delivered & bit):
                options.append(("D", i))
        if not options:
            raise ValueError("No feasible route for the given orders and capacity")
        action = rng.choice(options)
        kind, i = action
        bit = 1 << i
        if kind == "P":
            picked |= bit
            load += 1
        else:
            delivered |= bit
            load -= 1
        sequence.append(action)
    return tuple(sequence)


def _is_feasible(prob: _Problem, sequence: tuple[tuple[str, int], ...] | list[tuple[str, int]]) -> bool:
    picked = prob.initial_picked_mask
    delivered = 0
    load = picked.bit_count()
    expected = 2 * prob.k - picked.bit_count()
    if len(sequence) != expected:
        return False
    for kind, i in sequence:
        if not (0 <= i < prob.k):
            return False
        bit = 1 << i
        if kind == "P":
            if picked & bit or load >= prob.capacity:
                return False
            picked |= bit
            load += 1
        elif kind == "D":
            if not (picked & bit) or (delivered & bit):
                return False
            delivered |= bit
            load -= 1
        else:
            return False
    return delivered == (1 << prob.k) - 1


def _sequence_cost(prob: _Problem, sequence: tuple[tuple[str, int], ...]) -> float:
    total = 0.0
    prev = 0
    for action in sequence:
        loc = _action_location(action)
        total += prob.time[prev][loc]
        prev = loc
    return total


def _neighbor(prob: _Problem, sequence: tuple[tuple[str, int], ...],
              rng: random.Random) -> tuple[tuple[str, int], ...]:
    n = len(sequence)
    if n < 2:
        return sequence
    for _ in range(30):
        candidate = list(sequence)
        i, j = rng.sample(range(n), 2)
        if rng.random() < 0.5:
            candidate[i], candidate[j] = candidate[j], candidate[i]
        else:
            item = candidate.pop(i)
            candidate.insert(j, item)
        if _is_feasible(prob, candidate):
            return tuple(candidate)
    return sequence


def _solve_sa(prob: _Problem, seed: int, iterations: int,
              cooling_rate: float, initial_temperature: float | None) -> RoutePlan:
    """Simulated annealing over feasible stop sequences.

    A worse move (higher cost) is accepted with probability
    ``exp(-(new_cost - current_cost) / T)``, the minimisation form of the
    course formula ``P = e^(dE / T)`` for dE <= 0.  The temperature falls
    geometrically.  This solver is heuristic: it never guarantees optimality.
    """
    t0 = time.perf_counter()
    rng = random.Random(seed)
    current = _random_feasible_sequence(prob, rng)
    current_cost = _sequence_cost(prob, current)
    best, best_cost = current, current_cost

    if initial_temperature is None:
        temperature = max(1.0, 0.3 * current_cost)
    else:
        temperature = max(1e-6, float(initial_temperature))

    runs = max(1, int(iterations))
    for _ in range(runs):
        candidate = _neighbor(prob, current, rng)
        candidate_cost = _sequence_cost(prob, candidate)
        delta = candidate_cost - current_cost  # positive means worse
        if delta <= 0.0 or rng.random() < math.exp(-delta / temperature):
            current, current_cost = candidate, candidate_cost
            if current_cost < best_cost - 1e-12:
                best, best_cost = current, current_cost
        temperature *= cooling_rate

    stops: list[Stop] = []
    distance = 0.0
    prev = 0
    for action in best:
        loc = _action_location(action)
        stops.append(prob.stop_for(action))
        distance += prob.distance[prev][loc]
        prev = loc

    if not _is_feasible(prob, best):
        raise RuntimeError("Simulated annealing produced an infeasible route")

    return RoutePlan(
        stops=stops,
        total_time_min=_sequence_cost(prob, best),
        total_distance_km=distance,
        method="simulated-annealing",
        optimal=False,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        states_evaluated=runs,
    )


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def optimize_route(graph: CityGraph, start_vertex: str, tasks: list[RouteTask],
                   capacity: int, method: str = "exact",
                   leg_cache: dict[tuple[str, str], tuple[float, float]] | None = None,
                   *, seed: int = 0, iterations: int = 500,
                   cooling_rate: float = 0.985,
                   initial_temperature: float | None = None) -> RoutePlan:
    """Optimise the stop order for the given remaining tasks.

    Args:
        graph: city graph with the current traffic period (weights are read now).
        start_vertex: vertex where the courier starts its next leg.
        tasks: remaining orders of the courier (pickup done or not).
        capacity: maximum number of parcels on the motorcycle.
        method: ``"exact"`` (optimal DP) or ``"sa"`` (simulated annealing).
        leg_cache: optional cache shared by all A* leg searches of one decision.
    """
    if method not in ("exact", "sa"):
        raise ValueError("method must be 'exact' or 'sa'")
    prob = _Problem(graph, start_vertex, tasks, capacity, leg_cache)
    if prob.k == 0:
        return RoutePlan(stops=[], total_time_min=0.0, total_distance_km=0.0,
                         method="exact-dp" if method == "exact" else "simulated-annealing",
                         optimal=method == "exact", elapsed_ms=0.0, states_evaluated=0)
    if method == "exact":
        return _solve_exact(prob)
    return _solve_sa(prob, seed, iterations, cooling_rate, initial_temperature)


def compare_optimizers(graph: CityGraph, start_vertex: str, tasks: list[RouteTask],
                       capacity: int, seed: int = 0,
                       iterations: int = 500) -> list[RoutePlan]:
    """Run the exact solver and simulated annealing on the same instance."""
    return [
        optimize_route(graph, start_vertex, tasks, capacity, method="exact"),
        optimize_route(graph, start_vertex, tasks, capacity, method="sa",
                       seed=seed, iterations=iterations),
    ]
