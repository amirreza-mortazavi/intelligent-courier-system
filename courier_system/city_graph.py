"""Physical city graph for the courier simulation.

The city has 24 vertices (intersections) and 36 physical streets:

* 27 two-way streets -> 54 directed edges
*  9 one-way streets ->  9 directed edges
* total              -> 63 directed edges

A ``Street`` is an undirected physical object.  ``CityGraph`` turns every street
into one or two ``DirectedEdge`` objects.  All other parts of the program
(traffic, search, optimisation, simulation, GUI) read the very same
``CityGraph`` instance, so the drawn map and the graph can never disagree.

>>> g = build_city_graph()
>>> len(g.vertices), len(g.streets), g.directed_edge_count
(24, 36, 63)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import ceil, hypot
from typing import Iterator

# ---------------------------------------------------------------------------
# Constants shared by the whole project
# ---------------------------------------------------------------------------

BASE_SPEED_KMH = 30.0
"""Courier base speed in km/h.  Travel time grows linearly with the traffic coefficient."""

PIXELS_PER_KM = 150.0
"""Scale of the visual map: 150 pixels on the canvas represent one kilometre."""

MAP_WIDTH = 1000.0
MAP_HEIGHT = 700.0


class Period(str, Enum):
    """The three traffic periods of a day."""

    MORNING = "morning"
    AFTERNOON = "afternoon"
    NIGHT = "night"


def compute_travel_time(length_km: float, coefficient: float,
                        base_speed_kmh: float = BASE_SPEED_KMH) -> float:
    """Return travel time in minutes.

    Formula (project specification, section 4)::

        Travel Time = (Street Length / Base Speed) * 60 * Traffic Coefficient
    """
    return (length_km / base_speed_kmh) * 60.0 * coefficient


# ---------------------------------------------------------------------------
# Static city data
# ---------------------------------------------------------------------------

# (vertex_id, name, x_pixel, y_pixel, district)
_VERTEX_DATA: tuple[tuple[str, str, float, float, str], ...] = (
    # --- West bank ---------------------------------------------------------
    ("W1", "NW Gate", 100, 70, "West Bank"),
    ("W2", "West Park", 255, 90, "West Bank"),
    ("W3", "Old Town", 150, 190, "West Bank"),
    ("W4", "University", 85, 320, "West Bank"),
    ("W5", "Hospital", 245, 285, "West Bank"),
    ("W6", "Museum", 140, 440, "West Bank"),
    ("W7", "Riverside North", 430, 175, "West Bank"),
    ("W8", "Bridge West", 430, 330, "West Bank"),
    ("W9", "Train Station", 330, 390, "West Bank"),
    ("W10", "Stadium", 420, 540, "West Bank"),
    ("W11", "Industrial West", 265, 610, "West Bank"),
    ("W12", "SW Market", 125, 565, "West Bank"),
    # --- East bank ---------------------------------------------------------
    ("E1", "Bridgehead East", 570, 160, "East Bank"),
    ("E2", "Downtown", 730, 95, "East Bank"),
    ("E3", "Airport Road", 930, 90, "East Bank"),
    ("E4", "Financial Center", 855, 215, "East Bank"),
    ("E5", "City Hall", 690, 270, "East Bank"),
    ("E6", "Bridge East Central", 570, 335, "East Bank"),
    ("E7", "East University", 920, 350, "East Bank"),
    ("E8", "Central Market", 680, 440, "East Bank"),
    ("E9", "Bus Terminal", 825, 430, "East Bank"),
    ("E10", "Tech Park", 905, 565, "East Bank"),
    ("E11", "Harbor", 720, 620, "East Bank"),
    ("E12", "East Residential", 570, 555, "East Bank"),
)

# Street table.
# (street_id, name, start, end, one_way, length_factor, is_bridge,
#  (morning, afternoon, night coefficients))
#
# ``length_factor`` stretches the straight-line distance between the two
# intersections (for example a curving street or a bridge approach).  It is
# always >= 1.0, so the Euclidean distance can never overestimate a road
# distance.  All three coefficients of every street are different from the
# other streets, and no coefficient is below 1.0 (free-flow traffic).
_STREET_DATA: tuple[tuple[str, str, str, str, bool, float, bool, tuple[float, float, float]], ...] = (
    # --- West bank streets (15) -------------------------------------------
    ("S01", "North Ring", "W1", "W2", False, 1.20, False, (1.35, 1.15, 1.05)),
    ("S02", "Gate Street", "W1", "W3", False, 1.05, False, (1.45, 1.20, 1.05)),
    ("S03", "Park Avenue", "W2", "W5", False, 1.10, False, (1.60, 1.30, 1.10)),
    ("S04", "University Road", "W3", "W4", False, 1.15, False, (1.70, 1.35, 1.10)),
    ("S05", "Museum Lane", "W3", "W6", False, 1.10, False, (1.30, 1.25, 1.05)),
    ("S06", "Hospital Lane", "W5", "W4", True, 1.00, False, (1.25, 1.40, 1.05)),
    ("S07", "Southwest Boulevard", "W4", "W6", False, 1.20, False, (1.50, 1.30, 1.10)),
    ("S08", "Riverside Drive North", "W5", "W7", False, 1.10, False, (1.85, 1.35, 1.10)),
    ("S09", "Station Road", "W5", "W9", False, 1.20, False, (1.75, 1.40, 1.10)),
    ("S10", "Museum Market Road", "W6", "W12", False, 1.05, False, (1.40, 1.55, 1.10)),
    ("S11", "Bridge Approach", "W9", "W8", True, 1.05, False, (1.90, 1.45, 1.10)),
    ("S12", "South Bank Road", "W8", "W10", False, 1.05, False, (1.55, 1.25, 1.05)),
    ("S13", "Market Station Road", "W9", "W12", False, 1.25, False, (1.65, 1.35, 1.10)),
    ("S14", "Stadium Road", "W10", "W11", True, 1.15, False, (1.20, 1.15, 1.00)),
    ("S15", "South Loop", "W11", "W12", False, 1.15, False, (1.30, 1.20, 1.00)),
    # --- River bridges (3) ------------------------------------------------
    ("S16", "North Bridge", "W7", "E1", False, 1.00, True, (1.95, 1.50, 1.15)),
    ("S17", "Central Bridge", "W8", "E6", False, 1.00, True, (2.10, 1.65, 1.15)),
    ("S18", "South Bridge", "W10", "E12", False, 1.00, True, (1.60, 1.35, 1.10)),
    # --- East bank streets (18) -------------------------------------------
    ("S19", "Downtown Avenue", "E1", "E2", False, 1.10, False, (1.80, 1.50, 1.15)),
    ("S20", "City Hall Road", "E1", "E5", False, 1.15, False, (1.55, 1.40, 1.10)),
    ("S21", "Airport Expressway", "E3", "E2", True, 1.05, False, (1.40, 1.30, 1.05)),
    ("S22", "Financial Road", "E2", "E4", False, 1.10, False, (1.70, 1.45, 1.10)),
    ("S23", "Airport Link", "E3", "E4", False, 1.20, False, (1.25, 1.20, 1.05)),
    ("S24", "Commerce Street", "E5", "E4", True, 1.05, False, (1.65, 1.50, 1.10)),
    ("S25", "University East Road", "E4", "E7", False, 1.15, False, (1.50, 1.35, 1.05)),
    ("S26", "Terminal Road", "E4", "E9", False, 1.10, False, (1.60, 1.40, 1.10)),
    ("S27", "Bridgehead Street", "E6", "E5", True, 1.10, False, (1.75, 1.45, 1.10)),
    ("S28", "Market Lane", "E8", "E5", True, 1.05, False, (1.45, 1.60, 1.10)),
    ("S29", "Riverside East", "E6", "E8", False, 1.20, False, (1.35, 1.25, 1.05)),
    ("S30", "South Riverside", "E6", "E12", False, 1.15, False, (1.30, 1.20, 1.05)),
    ("S31", "Campus Road", "E7", "E9", True, 1.10, False, (1.40, 1.32, 1.05)),
    ("S32", "Market Avenue", "E8", "E9", False, 1.15, False, (1.65, 1.55, 1.10)),
    ("S33", "Harbor Road", "E8", "E11", False, 1.20, False, (1.45, 1.35, 1.10)),
    ("S34", "Residential Street", "E12", "E8", True, 1.10, False, (1.50, 1.30, 1.05)),
    ("S35", "Tech Corridor", "E9", "E10", False, 1.15, False, (1.55, 1.35, 1.05)),
    ("S36", "Port Road", "E10", "E11", False, 1.20, False, (1.30, 1.25, 1.00)),
)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Vertex:
    """A city intersection with a position on the visual map."""

    id: str
    name: str
    x: float
    y: float
    district: str = ""

    @property
    def label(self) -> str:
        return f"{self.id} - {self.name}"


@dataclass(frozen=True)
class Street:
    """A physical street between two intersections.

    A two-way street is one physical street with two driving directions.
    ``coefficients`` holds the independent traffic coefficient for each period.
    """

    street_id: str
    name: str
    start: str
    end: str
    one_way: bool
    length_km: float
    coefficients: dict[Period, float]
    is_bridge: bool = False

    @property
    def direction_label(self) -> str:
        return f"{self.start} -> {self.end} only" if self.one_way else "Two-way"

    def coefficient(self, period: Period) -> float:
        return self.coefficients[period]

    def travel_time(self, period: Period, base_speed_kmh: float = BASE_SPEED_KMH) -> float:
        """Travel time in minutes in the given period (same in both directions)."""
        return compute_travel_time(self.length_km, self.coefficients[period], base_speed_kmh)


@dataclass(frozen=True)
class DirectedEdge:
    """One driving direction of a street (an arc of the directed graph)."""

    street_id: str
    name: str
    start: str
    end: str
    length_km: float
    one_way: bool


# ---------------------------------------------------------------------------
# City graph
# ---------------------------------------------------------------------------

class CityGraph:
    """Directed, weighted city graph plus the geometric map data.

    Weights are *travel times in minutes* and depend on the active traffic
    period.  The active period is set by :class:`~courier_system.traffic_manager.TrafficManager`
    through :meth:`set_active_period`; street lengths never change.
    """

    def __init__(self, vertices: list[Vertex], streets: list[Street]) -> None:
        self._vertices: dict[str, Vertex] = {v.id: v for v in vertices}
        if len(self._vertices) != len(vertices):
            raise ValueError("Duplicate vertex id")
        self._streets: tuple[Street, ...] = tuple(streets)
        self._street_by_id: dict[str, Street] = {s.street_id: s for s in streets}
        if len(self._street_by_id) != len(streets):
            raise ValueError("Duplicate street id")

        self._adj: dict[str, list[DirectedEdge]] = {vid: [] for vid in self._vertices}
        for s in streets:
            if s.start not in self._vertices or s.end not in self._vertices:
                raise ValueError(f"Street {s.street_id} references an unknown vertex")
            self._adj[s.start].append(
                DirectedEdge(s.street_id, s.name, s.start, s.end, s.length_km, s.one_way))
            if not s.one_way:
                self._adj[s.end].append(
                    DirectedEdge(s.street_id, s.name, s.end, s.start, s.length_km, s.one_way))

        # Preserve deterministic neighbour order for reproducible tie-breaking.
        for edges in self._adj.values():
            edges.sort(key=lambda e: (e.end, e.street_id))

        self._edge_index: dict[tuple[str, str], DirectedEdge] = {
            (e.start, e.end): e for edges in self._adj.values() for e in edges}

        if not self._streets:
            raise ValueError("A city needs at least one street")
        self.min_traffic_coefficient: float = min(
            min(s.coefficients.values()) for s in self._streets)
        self.active_period: Period = Period.MORNING

    # -- basic accessors ----------------------------------------------------
    @property
    def vertices(self) -> tuple[Vertex, ...]:
        return tuple(self._vertices.values())

    @property
    def streets(self) -> tuple[Street, ...]:
        return self._streets

    def vertex(self, vertex_id: str) -> Vertex:
        try:
            return self._vertices[vertex_id]
        except KeyError:
            raise ValueError(f"Unknown vertex: {vertex_id!r}") from None

    def validate_vertex(self, vertex_id: str) -> None:
        if vertex_id not in self._vertices:
            raise ValueError(f"Unknown vertex: {vertex_id!r}")

    def has_vertex(self, vertex_id: str) -> bool:
        return vertex_id in self._vertices

    def street(self, street_id: str) -> Street:
        if street_id not in self._street_by_id:
            raise ValueError(f"Unknown street: {street_id!r}")
        return self._street_by_id[street_id]

    def out_edges(self, vertex_id: str) -> tuple[DirectedEdge, ...]:
        if vertex_id not in self._adj:
            raise ValueError(f"Unknown vertex: {vertex_id!r}")
        return tuple(self._adj[vertex_id])

    def neighbors(self, vertex_id: str) -> tuple[str, ...]:
        return tuple(e.end for e in self.out_edges(vertex_id))

    def get_edge(self, start: str, end: str) -> DirectedEdge | None:
        """Return the directed edge start -> end, or None if driving is not allowed."""
        return self._edge_index.get((start, end))

    def has_edge(self, start: str, end: str) -> bool:
        return (start, end) in self._edge_index

    def iter_directed_edges(self) -> Iterator[DirectedEdge]:
        for edges in self._adj.values():
            yield from edges

    # -- counts -------------------------------------------------------------
    @property
    def vertex_count(self) -> int:
        return len(self._vertices)

    @property
    def street_count(self) -> int:
        return len(self._streets)

    @property
    def bidirectional_street_count(self) -> int:
        return sum(1 for s in self._streets if not s.one_way)

    @property
    def one_way_street_count(self) -> int:
        return sum(1 for s in self._streets if s.one_way)

    @property
    def directed_edge_count(self) -> int:
        return sum(len(edges) for edges in self._adj.values())

    # -- geometry -----------------------------------------------------------
    def euclidean_km(self, u: str, v: str) -> float:
        """Straight-line distance between two intersections in kilometres."""
        a = self.vertex(u)
        b = self.vertex(v)
        return hypot(a.x - b.x, a.y - b.y) / PIXELS_PER_KM

    def edge_length_km(self, u: str, v: str) -> float:
        edge = self.get_edge(u, v)
        if edge is None:
            raise ValueError(f"No drivable edge from {u} to {v}")
        return edge.length_km

    # -- traffic-dependent weights -----------------------------------------
    def set_active_period(self, period: Period) -> None:
        """Switch the traffic period used for all edge weights."""
        if not isinstance(period, Period):
            raise TypeError("period must be a Period")
        self.active_period = period

    def travel_time(self, u: str, v: str, period: Period | None = None) -> float:
        """Travel time in minutes for one directed edge.

        Uses the active traffic period unless ``period`` is given explicitly.
        """
        edge = self.get_edge(u, v)
        if edge is None:
            raise ValueError(f"No drivable edge from {u} to {v}")
        active = self.active_period if period is None else period
        street = self._street_by_id[edge.street_id]
        return compute_travel_time(edge.length_km, street.coefficients[active])

    def path_metrics(self, path: list[str] | tuple[str, ...],
                     period: Period | None = None) -> tuple[float, float]:
        """Return ``(travel_time_minutes, distance_km)`` of a vertex path."""
        if not path:
            raise ValueError("Path must contain at least one vertex")
        cost = 0.0
        distance = 0.0
        for u, v in zip(path, path[1:]):
            cost += self.travel_time(u, v, period)
            distance += self.edge_length_km(u, v)
        return cost, distance


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------

def build_city_graph() -> CityGraph:
    """Create the complete city graph from the static tables above."""
    vertices = [Vertex(vid, name, float(x), float(y), district)
                for vid, name, x, y, district in _VERTEX_DATA]
    coords = {v.id: (v.x, v.y) for v in vertices}

    streets: list[Street] = []
    for sid, name, start, end, one_way, factor, is_bridge, coeffs in _STREET_DATA:
        x1, y1 = coords[start]
        x2, y2 = coords[end]
        straight_km = hypot(x1 - x2, y1 - y2) / PIXELS_PER_KM
        # Round UP to the next 0.05 km.  Length is therefore never smaller than
        # the straight-line distance, which keeps the Euclidean heuristic
        # admissible (see ALGORITHMS.md).
        length_km = ceil(straight_km * factor * 20.0) / 20.0
        coefficients = {
            Period.MORNING: coeffs[0],
            Period.AFTERNOON: coeffs[1],
            Period.NIGHT: coeffs[2],
        }
        streets.append(Street(sid, name, start, end, one_way, length_km,
                              coefficients, is_bridge))

    return CityGraph(vertices, streets)
