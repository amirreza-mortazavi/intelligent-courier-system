"""Courier manager: owns the three couriers of the simulation."""

from __future__ import annotations

from .city_graph import CityGraph
from .courier import Courier, CourierStatus

# Exactly three couriers.  They start in different districts so that the
# dispatch agent has a real choice.  Each courier can hold three active orders.
COURIER_CAPACITY = 3
COURIER_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("C1", "Courier 1", "#e11d48", "W5"),    # Hospital (west bank)
    ("C2", "Courier 2", "#2563eb", "E4"),    # Financial Center (east bank)
    ("C3", "Courier 3", "#d97706", "W11"),   # Industrial West (south-west)
)


class CourierManager:
    """Creates and resets the couriers."""

    def __init__(self, graph: CityGraph) -> None:
        self._graph = graph
        self.couriers: list[Courier] = []
        self.reset()

    def reset(self) -> None:
        self.couriers = [
            Courier(courier_id=cid, name=name, color=color,
                    current_vertex=start, capacity=COURIER_CAPACITY)
            for cid, name, color, start in COURIER_SPECS
        ]

    def get(self, courier_id: str) -> Courier:
        for courier in self.couriers:
            if courier.courier_id == courier_id:
                return courier
        raise KeyError(f"Unknown courier: {courier_id!r}")

    def __iter__(self):
        return iter(self.couriers)

    def __len__(self) -> int:
        return len(self.couriers)

    @property
    def total_distance_km(self) -> float:
        return sum(c.total_distance_km for c in self.couriers)

    @property
    def total_completed_deliveries(self) -> int:
        return sum(c.completed_deliveries for c in self.couriers)

    def free_couriers(self) -> list[Courier]:
        return [c for c in self.couriers if c.remaining_capacity > 0]

    def status(self, courier: Courier) -> CourierStatus:
        return CourierStatus.MOVING if courier.is_moving else CourierStatus.IDLE
