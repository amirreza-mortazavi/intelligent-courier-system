"""Order data model.

An order has exactly two mandatory operations: pickup and delivery.
The status machine is::

    WAITING --assign--> ASSIGNED --pickup--> PICKED_UP --deliver--> DELIVERED

``OrderManager`` enforces these transitions, therefore a delivery can never
happen before its pickup.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class OrderStatus(str, Enum):
    WAITING = "Waiting"          # created, not yet assigned to a courier
    ASSIGNED = "Assigned"        # assigned, pickup not done yet
    PICKED_UP = "Picked up"      # parcel is on the courier's motorcycle
    DELIVERED = "Delivered"      # completed


@dataclass
class Order:
    """One delivery request."""

    order_id: str
    pickup: str                  # vertex id of the pickup location
    delivery: str                # vertex id of the delivery location
    creation_time: float         # simulation time in minutes
    assigned_courier: str | None = None
    status: OrderStatus = OrderStatus.WAITING
    assigned_time: float | None = None
    pickup_time: float | None = None
    delivery_time: float | None = None

    @property
    def is_active(self) -> bool:
        return self.status in (OrderStatus.ASSIGNED, OrderStatus.PICKED_UP)

    @property
    def is_completed(self) -> bool:
        return self.status is OrderStatus.DELIVERED

    @property
    def delivery_duration_min(self) -> float | None:
        """Time from order creation to delivery, or None if not delivered."""
        if self.status is not OrderStatus.DELIVERED or self.delivery_time is None:
            return None
        return self.delivery_time - self.creation_time

    @property
    def progress_label(self) -> str:
        if self.status is OrderStatus.ASSIGNED:
            return "Pickup pending"
        if self.status is OrderStatus.PICKED_UP:
            return "Delivery pending"
        return self.status.value
