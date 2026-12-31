"""Display-only helpers for the reference city map overlay.

The desktop application uses ``assets/reference_city_map.png`` as the visual
foundation of the main map view.  This module contains everything the map view
needs to place the *real* graph and simulation state on top of that image:

* locating and loading the image through a project-relative path (with a clear
  error message when the file is missing or unreadable),
* projecting the graph's logical 1000 x 700 canvas onto the image while
  preserving the aspect ratio,
* colours and labels for traffic conditions, one-way arrows, order task
  markers, courier activity and planned routes.

Nothing here changes simulation data or duplicates business logic.  Every
value comes from the same ``CityGraph``, ``Order`` and ``Courier`` objects that
the search, optimization and simulation code use.

The reference artwork does not have the same street network as the graph
table (see README section 4).  The graph therefore stays authoritative for all
distances, travel times and routes, and the overlay is projected into the
image frame.  The registration is a pure display transform.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from PySide6.QtGui import QColor, QImage

from ..city_graph import MAP_HEIGHT, MAP_WIDTH, PIXELS_PER_KM, CityGraph, Period, Street
from ..courier import Courier, Stop
from ..order import Order, OrderStatus
from .theme import (
    TRAFFIC_HIGH,
    TRAFFIC_LOW,
    TRAFFIC_LOW_LIMIT,
    TRAFFIC_MEDIUM,
    TRAFFIC_MEDIUM_LIMIT,
)

REFERENCE_MAP_FILENAME = "reference_city_map.png"
REFERENCE_MAP_RELATIVE_PATH = Path("assets") / REFERENCE_MAP_FILENAME
REFERENCE_MAP_SIZE: tuple[int, int] = (1536, 1024)
"""Native pixel size of ``reference_city_map.png`` (used while it is missing)."""

PROJECTION_PADDING_PX = 20.0
"""Free border (image pixels) around the projected logical graph canvas."""

TOP_CARD_RESERVE_RATIO = 0.195
"""Share of the image height kept free above the overlay for the live cards.

The info card (top-left) and the traffic card (top-right) are painted over
the reference image.  The logical graph starts below that band so no
intersection marker is ever hidden behind a card at the default view.
"""

#: Display data for the three traffic periods (label, clock range, accent).
PERIOD_DISPLAY: tuple[tuple[Period, str, str, str], ...] = (
    (Period.MORNING, "Morning", "07:00–11:00", "#f59e0b"),
    (Period.AFTERNOON, "Afternoon", "11:00–18:00", "#ea580c"),
    (Period.NIGHT, "Night", "18:00–07:00", "#4f46e5"),
)

TASK_STATE_LABELS: dict[str, str] = {
    "waiting": "Waiting for a courier",
    "pending": "Assigned, pickup pending",
    "active": "In transit, delivery pending",
    "completed": "Completed",
}


# ---------------------------------------------------------------------------
# Reference image loading
# ---------------------------------------------------------------------------

def project_root() -> Path:
    """Project folder, resolved from this module (independent of the cwd)."""
    return Path(__file__).resolve().parents[2]


def reference_map_path() -> Path:
    """Absolute path of the reference city map inside the project folder."""
    return project_root() / REFERENCE_MAP_RELATIVE_PATH


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(project_root().resolve()).as_posix()
    except ValueError:
        return str(path)


@dataclass(frozen=True)
class ReferenceMapImage:
    """Result of loading the reference map: an image or a readable error."""

    path: Path
    image: QImage | None
    error: str = ""

    @property
    def available(self) -> bool:
        return self.image is not None and not self.image.isNull()

    @property
    def width(self) -> int:
        return self.image.width() if self.available else REFERENCE_MAP_SIZE[0]

    @property
    def height(self) -> int:
        return self.image.height() if self.available else REFERENCE_MAP_SIZE[1]


def load_reference_map(path: Path | None = None) -> ReferenceMapImage:
    """Load the reference map image and report a clear error on failure."""
    target = Path(path) if path is not None else reference_map_path()
    shown = _display_path(target)
    if not target.exists():
        return ReferenceMapImage(
            target, None,
            f"Reference city map image not found: {shown}. "
            "The live graph is shown on a plain background. "
            "Restore the image file and restart the application.")
    if not target.is_file():
        return ReferenceMapImage(
            target, None,
            f"Reference city map path is not a file: {shown}. "
            "The live graph is shown on a plain background.")
    image = QImage(str(target))
    if image.isNull():
        return ReferenceMapImage(
            target, None,
            f"Reference city map image could not be read: {shown}. "
            "The file may be damaged or not a supported image format. "
            "The live graph is shown on a plain background.")
    return ReferenceMapImage(target, image)


# ---------------------------------------------------------------------------
# Projection: logical graph canvas -> reference image pixels
# ---------------------------------------------------------------------------

class MapProjection:
    """Uniform-scale mapping from the logical graph canvas to image pixels."""

    def __init__(self, image_width: float, image_height: float,
                 padding: float = PROJECTION_PADDING_PX,
                 top_reserve: float = TOP_CARD_RESERVE_RATIO,
                 graph_width: float = MAP_WIDTH, graph_height: float = MAP_HEIGHT) -> None:
        self.image_width = float(image_width)
        self.image_height = float(image_height)
        top_pad = padding + top_reserve * self.image_height
        usable_w = max(1.0, self.image_width - 2.0 * padding)
        usable_h = max(1.0, self.image_height - top_pad - padding)
        self.scale = min(usable_w / graph_width, usable_h / graph_height)
        self.offset_x = (self.image_width - graph_width * self.scale) / 2.0
        self.offset_y = top_pad + (usable_h - graph_height * self.scale) / 2.0

    def to_map(self, x: float, y: float) -> tuple[float, float]:
        """Logical graph pixel -> reference image pixel."""
        return self.offset_x + x * self.scale, self.offset_y + y * self.scale

    def to_logical(self, mx: float, my: float) -> tuple[float, float]:
        """Reference image pixel -> logical graph pixel (inverse mapping)."""
        return (mx - self.offset_x) / self.scale, (my - self.offset_y) / self.scale

    def km_px(self) -> float:
        """Length of one kilometre in reference image pixels."""
        return PIXELS_PER_KM * self.scale


def projection_for(reference_map: ReferenceMapImage) -> MapProjection:
    """Projection that fits the logical graph into the loaded image frame."""
    return MapProjection(reference_map.width, reference_map.height)


# ---------------------------------------------------------------------------
# Traffic conditions
# ---------------------------------------------------------------------------

def traffic_color(coefficient: float) -> QColor:
    """Road colour for a traffic coefficient (same thresholds as the legend)."""
    if coefficient <= TRAFFIC_LOW_LIMIT:
        return QColor(TRAFFIC_LOW)
    if coefficient <= TRAFFIC_MEDIUM_LIMIT:
        return QColor(TRAFFIC_MEDIUM)
    return QColor(TRAFFIC_HIGH)


def traffic_level(coefficient: float) -> str:
    """Name of the traffic level used by ``traffic_color``."""
    if coefficient <= TRAFFIC_LOW_LIMIT:
        return "low"
    if coefficient <= TRAFFIC_MEDIUM_LIMIT:
        return "medium"
    return "high"


def average_coefficient(graph: CityGraph, period: Period) -> float:
    """Mean traffic coefficient of all streets in one period."""
    streets = graph.streets
    if not streets:
        return 0.0
    return sum(s.coefficient(period) for s in streets) / len(streets)


def graph_summary(graph: CityGraph) -> dict[str, float]:
    """Counts and total length shown in the live map card (from the graph)."""
    return {
        "vertices": graph.vertex_count,
        "streets": graph.street_count,
        "directed_edges": graph.directed_edge_count,
        "two_way": graph.bidirectional_street_count,
        "one_way": graph.one_way_street_count,
        "bridges": sum(1 for s in graph.streets if s.is_bridge),
        "total_length_km": round(sum(s.length_km for s in graph.streets), 2),
    }


def street_label(street: Street) -> str:
    """Compact street label: ID, direction symbol and length."""
    symbol = "→" if street.one_way else "↔"
    return f"{street.street_id} {symbol} {street.length_km:.2f} km"


# ---------------------------------------------------------------------------
# One-way arrows
# ---------------------------------------------------------------------------

def chevron_points(ax: float, ay: float, bx: float, by: float,
                   t: float, size: float) -> tuple[tuple[float, float], ...]:
    """Points of a chevron at fraction ``t`` along ``a -> b`` pointing to ``b``.

    Returns ``(tip, left_wing, right_wing)``.  ``size`` is the chevron height in
    the same coordinate space as the two points.
    """
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    if length <= 1e-9:
        return (ax, ay), (ax, ay), (ax, ay)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    cx, cy = ax + dx * t, ay + dy * t
    tip = (cx + ux * size * 0.62, cy + uy * size * 0.62)
    wing_x = cx - ux * size * 0.55
    wing_y = cy - uy * size * 0.55
    left = (wing_x + px * size * 0.62, wing_y + py * size * 0.62)
    right = (wing_x - px * size * 0.62, wing_y - py * size * 0.62)
    return tip, left, right


def one_way_arrows(projection: MapProjection, graph: CityGraph, street: Street,
                   positions: Sequence[float] = (0.32, 0.68),
                   size: float = 12.0) -> list[tuple[tuple[float, float], ...]]:
    """Chevrons for a one-way street in reference image pixels.

    Two-way streets return an empty list: they have no direction arrow.
    """
    if not street.one_way:
        return []
    a = graph.vertex(street.start)
    b = graph.vertex(street.end)
    ax, ay = projection.to_map(a.x, a.y)
    bx, by = projection.to_map(b.x, b.y)
    return [chevron_points(ax, ay, bx, by, t, size) for t in positions]


# ---------------------------------------------------------------------------
# Order task markers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TaskMarker:
    """One pickup or delivery task drawn on the map."""

    order_id: str
    vertex: str
    kind: str      # "pickup" or "delivery"
    state: str     # "waiting" | "pending" | "active" | "completed"


def order_task_markers(orders: Iterable[Order]) -> list[TaskMarker]:
    """Map every order to its visible tasks and their progress state.

    * Waiting order      -> pickup and delivery are ``waiting``
    * Assigned order     -> pickup and delivery are ``pending``
    * Picked-up order    -> delivery is ``active`` (pickup is already done)
    * Delivered order    -> delivery is ``completed``
    """
    markers: list[TaskMarker] = []
    for order in sorted(orders, key=lambda o: o.order_id):
        status = order.status
        if status is OrderStatus.WAITING:
            markers.append(TaskMarker(order.order_id, order.pickup, "pickup", "waiting"))
            markers.append(TaskMarker(order.order_id, order.delivery, "delivery", "waiting"))
        elif status is OrderStatus.ASSIGNED:
            markers.append(TaskMarker(order.order_id, order.pickup, "pickup", "pending"))
            markers.append(TaskMarker(order.order_id, order.delivery, "delivery", "pending"))
        elif status is OrderStatus.PICKED_UP:
            markers.append(TaskMarker(order.order_id, order.delivery, "delivery", "active"))
        else:  # DELIVERED
            markers.append(TaskMarker(order.order_id, order.delivery, "delivery", "completed"))
    return markers


# ---------------------------------------------------------------------------
# Courier activity and routes
# ---------------------------------------------------------------------------

def carried_parcels(courier: Courier, orders: Mapping[str, Order]) -> int:
    """Number of picked-up parcels the courier is carrying right now."""
    return sum(
        1 for oid in courier.active_orders
        if oid in orders and orders[oid].status is OrderStatus.PICKED_UP
    )


def courier_activity(courier: Courier, orders: Mapping[str, Order]) -> tuple[str, str]:
    """Human-readable activity label and badge state of a courier.

    Derived from the real courier state: moving, load and remaining stops.
    """
    if courier.is_moving:
        if carried_parcels(courier, orders) > 0:
            return "Delivering", "delivering"
        return "To pickup", "moving"
    if courier.active_orders:
        return "At stop", "serving"
    return "Idle", "idle"


def courier_display_position(projection: MapProjection, graph: CityGraph,
                             courier: Courier) -> tuple[float, float]:
    """Courier position in reference image pixels (interpolated while moving).

    The projection is affine, so projecting ``Courier.position_px`` places the
    courier at the same fraction of the current street that the simulation
    uses.
    """
    x, y = courier.position_px(graph)
    return projection.to_map(x, y)


@dataclass(frozen=True)
class CourierRouteGeometry:
    """Route geometry of one courier in reference image pixels."""

    active: tuple[tuple[float, float], ...]
    """Current leg: courier position followed by the remaining vertices."""
    future: tuple[tuple[tuple[float, float], ...], ...]
    """Planned later legs (one polyline per remaining stop)."""
    stops: tuple[tuple[float, float, Stop], ...]
    """Planned stops with their positions in image pixels."""


def courier_route_geometry(projection: MapProjection, graph: CityGraph,
                           courier: Courier) -> CourierRouteGeometry:
    """Project the courier's real planned paths (``plan_paths``) into image pixels.

    The current leg starts at the courier's live position and follows the
    vertices of the first planned path from the next vertex on.  Later legs are
    returned as separate polylines so the view can draw them dashed.
    """
    def vertex_point(vertex_id: str) -> tuple[float, float]:
        vertex = graph.vertex(vertex_id)
        return projection.to_map(vertex.x, vertex.y)

    def path_points(path: Sequence[str]) -> tuple[tuple[float, float], ...]:
        return tuple(vertex_point(v) for v in path)

    legs = courier.plan_paths
    future = tuple(path_points(leg) for leg in legs[1:])
    active: list[tuple[float, float]] = []

    if courier.is_moving and courier.moving_from and courier.moving_to:
        active.append(courier_display_position(projection, graph, courier))
        if legs:
            leg = legs[0]
            if courier.moving_to in leg:
                start_index = leg.index(courier.moving_to)
                active.extend(vertex_point(v) for v in leg[start_index:])
            else:
                active.append(vertex_point(courier.moving_to))
        else:
            active.append(vertex_point(courier.moving_to))
    elif legs:
        active.extend(path_points(legs[0]))

    stops = tuple((*vertex_point(stop.vertex), stop) for stop in courier.route)
    return CourierRouteGeometry(tuple(active), future, stops)


def route_stop_summary(courier: Courier) -> str:
    """One-line summary of the remaining stops of a courier."""
    if not courier.route:
        return "No remaining stops"
    return " → ".join(stop.label for stop in courier.route)
