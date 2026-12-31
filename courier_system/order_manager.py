"""Order manager: creation, validation and status transitions."""

from __future__ import annotations

from .city_graph import CityGraph
from .order import Order, OrderStatus


class OrderError(ValueError):
    """Base class for invalid order operations."""


class InvalidOrderTransition(OrderError):
    """Raised when an operation does not match the order's current status."""


class OrderManager:
    """Stores all orders and enforces the pickup-before-delivery rule."""

    def __init__(self, graph: CityGraph) -> None:
        self._graph = graph
        self.orders: dict[str, Order] = {}
        self._next_number = 1

    def reset(self) -> None:
        """Remove all orders and restart order numbering."""
        self.orders.clear()
        self._next_number = 1

    # -- creation -----------------------------------------------------------
    def create_order(self, pickup: str, delivery: str, creation_time: float,
                     order_id: str | None = None) -> Order:
        """Create a new waiting order.

        Raises:
            OrderError: unknown vertex, pickup equal to delivery, duplicate id.
        """
        if not self._graph.has_vertex(pickup):
            raise OrderError(f"Unknown pickup vertex: {pickup!r}")
        if not self._graph.has_vertex(delivery):
            raise OrderError(f"Unknown delivery vertex: {delivery!r}")
        if pickup == delivery:
            raise OrderError("Pickup and delivery must be different locations")
        if creation_time < 0:
            raise OrderError("Creation time cannot be negative")

        if order_id is None:
            order_id = f"O{self._next_number:03d}"
            self._next_number += 1
        else:
            if not order_id or order_id in self.orders:
                raise OrderError(f"Invalid or duplicate order id: {order_id!r}")

        order = Order(order_id=order_id, pickup=pickup, delivery=delivery,
                      creation_time=float(creation_time))
        self.orders[order_id] = order
        return order

    # -- transitions --------------------------------------------------------
    def assign(self, order_id: str, courier_id: str, now: float) -> Order:
        order = self.get(order_id)
        if order.status is not OrderStatus.WAITING:
            raise InvalidOrderTransition(
                f"Order {order_id} is {order.status.value} and cannot be assigned")
        if not courier_id:
            raise OrderError("Courier id is required")
        order.assigned_courier = courier_id
        order.assigned_time = float(now)
        order.status = OrderStatus.ASSIGNED
        return order

    def confirm_pickup(self, order_id: str, courier_id: str, now: float) -> Order:
        """Mark the parcel as picked up.  Only the assigned courier may do this."""
        order = self.get(order_id)
        if order.status is not OrderStatus.ASSIGNED:
            raise InvalidOrderTransition(
                f"Order {order_id} cannot be picked up from status {order.status.value}")
        if order.assigned_courier != courier_id:
            raise InvalidOrderTransition(
                f"Order {order_id} belongs to {order.assigned_courier}, not {courier_id}")
        order.pickup_time = float(now)
        order.status = OrderStatus.PICKED_UP
        return order

    def confirm_delivery(self, order_id: str, courier_id: str, now: float) -> Order:
        """Mark the parcel as delivered.  Requires status PICKED_UP."""
        order = self.get(order_id)
        if order.status is not OrderStatus.PICKED_UP:
            if order.status is OrderStatus.ASSIGNED:
                raise InvalidOrderTransition(
                    f"Order {order_id} must be picked up before it can be delivered")
            raise InvalidOrderTransition(
                f"Order {order_id} cannot be delivered from status {order.status.value}")
        if order.assigned_courier != courier_id:
            raise InvalidOrderTransition(
                f"Order {order_id} belongs to {order.assigned_courier}, not {courier_id}")
        order.delivery_time = float(now)
        order.status = OrderStatus.DELIVERED
        return order

    # -- queries ------------------------------------------------------------
    def get(self, order_id: str) -> Order:
        try:
            return self.orders[order_id]
        except KeyError:
            raise OrderError(f"Unknown order: {order_id!r}") from None

    def waiting_orders(self) -> list[Order]:
        """Waiting orders, oldest first (ties broken by id)."""
        waiting = [o for o in self.orders.values() if o.status is OrderStatus.WAITING]
        waiting.sort(key=lambda o: (o.creation_time, o.order_id))
        return waiting

    def active_orders(self, courier_id: str | None = None) -> list[Order]:
        """Orders that are assigned or picked up (not yet delivered)."""
        result = [o for o in self.orders.values() if o.is_active]
        if courier_id is not None:
            result = [o for o in result if o.assigned_courier == courier_id]
        return result

    def picked_orders(self, courier_id: str | None = None) -> list[Order]:
        result = [o for o in self.orders.values() if o.status is OrderStatus.PICKED_UP]
        if courier_id is not None:
            result = [o for o in result if o.assigned_courier == courier_id]
        return result

    def completed_orders(self) -> list[Order]:
        return [o for o in self.orders.values() if o.is_completed]

    # -- counters -----------------------------------------------------------
    @property
    def total_count(self) -> int:
        return len(self.orders)

    @property
    def waiting_count(self) -> int:
        return sum(1 for o in self.orders.values() if o.status is OrderStatus.WAITING)

    @property
    def active_count(self) -> int:
        return sum(1 for o in self.orders.values() if o.is_active)

    @property
    def completed_count(self) -> int:
        return sum(1 for o in self.orders.values() if o.is_completed)

    @property
    def average_delivery_time_min(self) -> float | None:
        durations = [o.delivery_duration_min for o in self.completed_orders()]
        durations = [d for d in durations if d is not None]
        if not durations:
            return None
        return sum(durations) / len(durations)
