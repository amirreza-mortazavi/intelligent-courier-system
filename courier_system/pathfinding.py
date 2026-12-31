"""Graph search algorithms: BFS, Uniform Cost Search and A*.

All three algorithms follow the graph-search scheme of the course (PDF 3:
Open/Closed lists, repeated-state handling) and count how many states they
expand.  Edge weights are travel times in minutes under the current traffic
period.
"""

from __future__ import annotations

import heapq
import time
from collections import deque
from dataclasses import dataclass

from .city_graph import BASE_SPEED_KMH, CityGraph


@dataclass
class SearchResult:
    """Result and measurements of one search run."""

    algorithm: str
    found: bool
    path: list[str]
    cost_minutes: float
    distance_km: float
    expanded: int          # nodes removed from the frontier
    generated: int         # nodes inserted into the frontier
    max_frontier: int      # largest frontier size seen
    elapsed_ms: float

    @property
    def hops(self) -> int:
        return max(0, len(self.path) - 1)


def _empty_result(algorithm: str, expanded: int, generated: int,
                  max_frontier: int, t0: float) -> SearchResult:
    return SearchResult(
        algorithm=algorithm, found=False, path=[],
        cost_minutes=float("inf"), distance_km=float("inf"),
        expanded=expanded, generated=generated, max_frontier=max_frontier,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0)


def _reconstruct(parent: dict[str, str | None], start: str, goal: str) -> list[str]:
    path: list[str] = []
    node: str | None = goal
    while node is not None:
        path.append(node)
        node = parent[node]
    path.reverse()
    if not path or path[0] != start:
        raise RuntimeError("Broken parent chain")
    return path


def heuristic_minutes(graph: CityGraph, node: str, goal: str) -> float:
    """Admissible and consistent heuristic: free-flow straight-line travel time.

    ``h(n) = euclidean_km(n, goal) / 30 km/h * 60 * minimum traffic coefficient``

    Every street is at least as long as the straight line between its
    endpoints, and every traffic coefficient is at least the global minimum
    coefficient.  Therefore ``h(n)`` never overestimates the real travel time
    and never drops by more than the cost of one edge along that edge.
    """
    if node == goal:
        return 0.0
    return (graph.euclidean_km(node, goal) / BASE_SPEED_KMH) * 60.0 * graph.min_traffic_coefficient


# ---------------------------------------------------------------------------
# Breadth-First Search
# ---------------------------------------------------------------------------

def bfs(graph: CityGraph, start: str, goal: str) -> SearchResult:
    """Breadth-First Search: FIFO queue, every street counts as one step.

    Complete and optimal for the number of streets (hops) when all step costs
    are equal.  The reported cost is the actual travel time of the found path.
    """
    graph.validate_vertex(start)
    graph.validate_vertex(goal)
    t0 = time.perf_counter()
    if start == goal:
        return SearchResult("BFS", True, [start], 0.0, 0.0, 1, 1, 1,
                            (time.perf_counter() - t0) * 1000.0)

    parent: dict[str, str | None] = {start: None}
    frontier: deque[str] = deque([start])
    expanded = 0
    generated = 1
    max_frontier = 1

    while frontier:
        node = frontier.popleft()
        expanded += 1
        if node == goal:
            break
        for edge in graph.out_edges(node):
            nxt = edge.end
            if nxt in parent:
                continue
            parent[nxt] = node
            frontier.append(nxt)
            generated += 1
            max_frontier = max(max_frontier, len(frontier))

    if goal not in parent:
        return _empty_result("BFS", expanded, generated, max_frontier, t0)

    path = _reconstruct(parent, start, goal)
    cost, distance = graph.path_metrics(path)
    return SearchResult("BFS", True, path, cost, distance, expanded, generated,
                        max_frontier, (time.perf_counter() - t0) * 1000.0)


# ---------------------------------------------------------------------------
# Uniform Cost Search
# ---------------------------------------------------------------------------

def ucs(graph: CityGraph, start: str, goal: str) -> SearchResult:
    """Uniform Cost Search (Dijkstra): expands the node with the lowest g(n).

    Complete and optimal for non-negative edge costs; here every edge cost is
    a positive travel time.
    """
    graph.validate_vertex(start)
    graph.validate_vertex(goal)
    t0 = time.perf_counter()
    if start == goal:
        return SearchResult("UCS", True, [start], 0.0, 0.0, 1, 1, 1,
                            (time.perf_counter() - t0) * 1000.0)

    counter = 0
    frontier: list[tuple[float, int, str]] = [(0.0, counter, start)]
    best_g: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    closed: set[str] = set()
    expanded = 0
    generated = 1
    max_frontier = 1

    while frontier:
        g, _, node = heapq.heappop(frontier)
        if node in closed:
            continue
        closed.add(node)
        expanded += 1
        if node == goal:
            break
        for edge in graph.out_edges(node):
            nxt = edge.end
            if nxt in closed:
                continue
            new_g = g + graph.travel_time(node, nxt)
            if new_g < best_g.get(nxt, float("inf")) - 1e-12:
                best_g[nxt] = new_g
                parent[nxt] = node
                counter += 1
                heapq.heappush(frontier, (new_g, counter, nxt))
                generated += 1
                max_frontier = max(max_frontier, len(frontier))

    if goal not in closed:
        return _empty_result("UCS", expanded, generated, max_frontier, t0)

    path = _reconstruct(parent, start, goal)
    cost, distance = graph.path_metrics(path)
    return SearchResult("UCS", True, path, cost, distance, expanded, generated,
                        max_frontier, (time.perf_counter() - t0) * 1000.0)


# ---------------------------------------------------------------------------
# A*
# ---------------------------------------------------------------------------

def astar(graph: CityGraph, start: str, goal: str) -> SearchResult:
    """A* search: expands the node with the lowest f(n) = g(n) + h(n).

    With the admissible and consistent heuristic used here, A* is complete and
    optimal and never expands a node twice (closed set is safe).
    """
    graph.validate_vertex(start)
    graph.validate_vertex(goal)
    t0 = time.perf_counter()
    if start == goal:
        return SearchResult("A*", True, [start], 0.0, 0.0, 1, 1, 1,
                            (time.perf_counter() - t0) * 1000.0)

    start_h = heuristic_minutes(graph, start, goal)
    counter = 0
    # Tie-break on the smaller h (deeper node) to expand fewer nodes.
    frontier: list[tuple[float, float, int, str]] = [(start_h, start_h, counter, start)]
    best_g: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    closed: set[str] = set()
    expanded = 0
    generated = 1
    max_frontier = 1

    while frontier:
        f, _, _, node = heapq.heappop(frontier)
        if node in closed:
            continue
        closed.add(node)
        expanded += 1
        if node == goal:
            break
        g = best_g[node]
        for edge in graph.out_edges(node):
            nxt = edge.end
            if nxt in closed:
                continue
            new_g = g + graph.travel_time(node, nxt)
            if new_g < best_g.get(nxt, float("inf")) - 1e-12:
                best_g[nxt] = new_g
                parent[nxt] = node
                h = heuristic_minutes(graph, nxt, goal)
                counter += 1
                heapq.heappush(frontier, (new_g + h, h, counter, nxt))
                generated += 1
                max_frontier = max(max_frontier, len(frontier))

    if goal not in closed:
        return _empty_result("A*", expanded, generated, max_frontier, t0)

    path = _reconstruct(parent, start, goal)
    cost, distance = graph.path_metrics(path)
    return SearchResult("A*", True, path, cost, distance, expanded, generated,
                        max_frontier, (time.perf_counter() - t0) * 1000.0)


def compare_pathfinding(graph: CityGraph, start: str, goal: str) -> list[SearchResult]:
    """Run BFS, UCS and A* on the same query and return their measurements."""
    return [bfs(graph, start, goal), ucs(graph, start, goal), astar(graph, start, goal)]
