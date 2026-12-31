"""Courier data model.

A courier is the physical actor (motorcycle + rider).  Its decision making is
implemented separately in :mod:`courier_system.intelligent_agent`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .city_graph import CityGraph


class CourierStatus(str, Enum):
    IDLE = "Idle"
    MOVING = "En route"


@dataclass(frozen=True)
class Stop:
    """One service stop of a courier's route."""

    order_id: str
    kind: str          # "pickup" or "delivery"
    vertex: str

    @property
    def label(self) -> str:
        marker = "Pickup" if self.kind == "pickup" else "Delivery"
        return f"{marker} {self.order_id} @ {self.vertex}"


@dataclass
class Courier:
    """State of one courier.

    ``active_orders`` holds the ids of assigned orders that are not yet
    delivered.  ``route`` is the remaining ordered list of pickup/delivery
    stops, ``plan_paths`` the planned vertex path for each stop and
    ``current_path`` the remaining vertices of the leg being driven now.
    """

    courier_id: str
    name: str
    color: str
    current_vertex: str
    capacity: int = 3
    status: CourierStatus = CourierStatus.IDLE

    active_orders: list[str] = field(default_factory=list)
    route: list[Stop] = field(default_factory=list)
    plan_paths: list[list[str]] = field(default_factory=list)
    current_path: list[str] = field(default_factory=list)

    # Current edge traversal (for animation and time-dependent traffic).
    moving_from: str | None = None
    moving_to: str | None = None
    edge_street_id: str | None = None
    edge_length_km: float = 0.0
    edge_time_total: float = 0.0
    edge_time_remaining: float = 0.0
    edge_time_spent: float = 0.0
    edge_progress: float = 0.0          # fraction of the edge already driven

    # Cumulative statistics.
    total_distance_km: float = 0.0
    total_travel_time_min: float = 0.0
    busy_time_min: float = 0.0
    completed_deliveries: int = 0

    # -- capacity -----------------------------------------------------------
    @property
    def assigned_count(self) -> int:
        """Number of active (assigned or picked up) orders."""
        return len(self.active_orders)

    @property
    def remaining_capacity(self) -> int:
        return max(0, self.capacity - len(self.active_orders))

    @property
    def is_moving(self) -> bool:
        return self.moving_to is not None

    def edge_fraction(self) -> float:
        if self.edge_time_total <= 0:
            return 0.0
        return min(1.0, max(0.0, 1.0 - self.edge_time_remaining / self.edge_time_total))

    # -- drawing ------------------------------------------------------------
    def position_px(self, graph: CityGraph) -> tuple[float, float]:
        """Current position on the map in pixels (interpolated while moving)."""
        current = graph.vertex(self.current_vertex)
        if self.moving_from is None or self.moving_to is None:
            return current.x, current.y
        a = graph.vertex(self.moving_from)
        b = graph.vertex(self.moving_to)
        t = min(1.0, max(0.0, self.edge_progress))
        return a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t
