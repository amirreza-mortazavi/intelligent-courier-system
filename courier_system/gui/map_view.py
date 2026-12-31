"""Interactive city map: roads, traffic, routes, orders and animated couriers.

The map is drawn directly from the same ``CityGraph`` used by the search and
simulation code, so every vertex, street, traffic colour and route matches the
graph data exactly.  The drawing is vector based (QPainter) with pan/zoom.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from ..city_graph import MAP_HEIGHT, MAP_WIDTH, CityGraph, Period
from ..order import Order, OrderStatus
from ..simulation_engine import SimulationEngine
from ..traffic_manager import PERIOD_LABELS, format_duration
from .theme import (
    DELIVERY_COLOR,
    LAND_COLOR,
    NEUTRAL_ROAD,
    PARK_COLOR,
    PICKUP_COLOR,
    RIVER_COLOR,
    RIVER_EDGE_COLOR,
    ROAD_CASING,
    TRAFFIC_HIGH,
    TRAFFIC_LOW,
    TRAFFIC_LOW_LIMIT,
    TRAFFIC_MEDIUM,
    TRAFFIC_MEDIUM_LIMIT,
)

# Decorative green areas (logical map coordinates).  They are only scenery;
# they never change the graph or its distances.
_GREEN_AREAS: tuple[tuple[tuple[float, float], ...], ...] = (
    ((165, 25), (335, 25), (355, 55), (300, 68), (180, 68), (150, 45)),
    ((182, 152), (228, 162), (238, 214), (198, 230), (172, 198)),
    ((292, 468), (355, 498), (338, 548), (282, 552), (262, 505)),
    ((738, 138), (818, 128), (852, 162), (802, 190), (735, 180)),
    ((770, 520), (822, 545), (802, 585), (750, 580), (752, 540)),
    ((612, 455), (655, 470), (648, 505), (610, 495)),
)


def traffic_color(coefficient: float) -> QColor:
    """Colour of a road under the current traffic coefficient."""
    if coefficient <= TRAFFIC_LOW_LIMIT:
        return QColor(TRAFFIC_LOW)
    if coefficient <= TRAFFIC_MEDIUM_LIMIT:
        return QColor(TRAFFIC_MEDIUM)
    return QColor(TRAFFIC_HIGH)


def _point_segment_distance(p: QPointF, a: QPointF, b: QPointF) -> float:
    abx, aby = b.x() - a.x(), b.y() - a.y()
    denom = abx * abx + aby * aby
    if denom <= 1e-12:
        return math.hypot(p.x() - a.x(), p.y() - a.y())
    t = ((p.x() - a.x()) * abx + (p.y() - a.y()) * aby) / denom
    t = max(0.0, min(1.0, t))
    return math.hypot(p.x() - (a.x() + t * abx), p.y() - (a.y() + t * aby))


class CityMapView(QWidget):
    """Custom-painted map widget with selection and hover support."""

    streetSelected = Signal(str)     # street id or "" on clear
    courierSelected = Signal(str)    # courier id or "" on clear
    vertexSelected = Signal(str)     # vertex id or "" on clear
    hoverInfo = Signal(str)

    def __init__(self, engine: SimulationEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.graph: CityGraph = engine.graph

        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._press_pos: QPointF | None = None
        self._pan_origin = QPointF(0.0, 0.0)
        self._dragged = False

        self._hover_street_id: str | None = None
        self._hover_vertex_id: str | None = None
        self._hover_courier_id: str | None = None
        self._last_hover_text = ""

        self.selected_street_id: str | None = None
        self.selected_courier_id: str | None = None
        self.selected_order_id: str | None = None
        self.show_traffic_colors = True
        self.show_order_markers = True

        self.setMouseTracking(True)
        self.setMinimumSize(620, 440)
        self.setFocusPolicy(Qt.StrongFocus)

    # ------------------------------------------------------------------
    # Coordinate transforms
    # ------------------------------------------------------------------
    def _fit_scale(self) -> float:
        w = max(1, self.width())
        h = max(1, self.height())
        margin = 10.0
        return min((w - 2 * margin) / MAP_WIDTH, (h - 2 * margin) / MAP_HEIGHT)

    def _to_screen(self, x: float, y: float) -> QPointF:
        s = self._fit_scale() * self._zoom
        cx = self.width() / 2.0 + self._pan.x()
        cy = self.height() / 2.0 + self._pan.y()
        return QPointF(cx + (x - MAP_WIDTH / 2.0) * s,
                       cy + (y - MAP_HEIGHT / 2.0) * s)

    def _to_logical(self, pos: QPointF) -> tuple[float, float]:
        s = self._fit_scale() * self._zoom
        cx = self.width() / 2.0 + self._pan.x()
        cy = self.height() / 2.0 + self._pan.y()
        return ((pos.x() - cx) / s + MAP_WIDTH / 2.0,
                (pos.y() - cy) / s + MAP_HEIGHT / 2.0)

    def _vertex_screen(self, vertex_id: str) -> QPointF:
        v = self.graph.vertex(vertex_id)
        return self._to_screen(v.x, v.y)

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self.update()

    # ------------------------------------------------------------------
    # Hit testing
    # ------------------------------------------------------------------
    def _courier_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 19.0
        for courier in self.engine.couriers:
            x, y = courier.position_px(self.graph)
            p = self._to_screen(x, y)
            d = math.hypot(pos.x() - p.x(), pos.y() - p.y())
            if d <= best_dist:
                best_dist = d
                best_id = courier.courier_id
        return best_id

    def _vertex_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 13.0
        for vertex in self.graph.vertices:
            p = self._to_screen(vertex.x, vertex.y)
            d = math.hypot(pos.x() - p.x(), pos.y() - p.y())
            if d <= best_dist:
                best_dist = d
                best_id = vertex.id
        return best_id

    def _street_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 7.5
        for street in self.graph.streets:
            a = self._vertex_screen(street.start)
            b = self._vertex_screen(street.end)
            d = _point_segment_distance(pos, a, b)
            if d <= best_dist:
                best_dist = d
                best_id = street.street_id
        return best_id

    # ------------------------------------------------------------------
    # Mouse interaction
    # ------------------------------------------------------------------
    def wheelEvent(self, event) -> None:
        direction = event.angleDelta().y()
        if direction == 0:
            return
        factor = 1.15 if direction > 0 else 1.0 / 1.15
        new_zoom = min(4.0, max(1.0, self._zoom * factor))
        if abs(new_zoom - self._zoom) < 1e-6:
            return
        if new_zoom <= 1.0:
            self.reset_view()
            return
        cursor = event.position()
        lx, ly = self._to_logical(cursor)
        self._zoom = new_zoom
        s = self._fit_scale() * new_zoom
        cx_new = cursor.x() - (lx - MAP_WIDTH / 2.0) * s
        cy_new = cursor.y() - (ly - MAP_HEIGHT / 2.0) * s
        self._pan = QPointF(cx_new - self.width() / 2.0,
                            cy_new - self.height() / 2.0)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position()
            self._pan_origin = QPointF(self._pan)
            self._dragged = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        if self._press_pos is not None and (event.buttons() & Qt.LeftButton):
            dx = pos.x() - self._press_pos.x()
            dy = pos.y() - self._press_pos.y()
            if self._dragged or abs(dx) > 3.0 or abs(dy) > 3.0:
                self._dragged = True
                self._pan = QPointF(self._pan_origin.x() + dx,
                                    self._pan_origin.y() + dy)
                self.update()
            return
        self._update_hover(pos)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._press_pos is not None:
            dragged = self._dragged
            self._press_pos = None
            self._dragged = False
            if not dragged:
                self._handle_click(event.position())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        self.reset_view()
        event.accept()

    def leaveEvent(self, event) -> None:
        self._hover_street_id = None
        self._hover_vertex_id = None
        self._hover_courier_id = None
        self._last_hover_text = ""
        self.hoverInfo.emit("")
        self.unsetCursor()
        self.update()
        super().leaveEvent(event)

    def _handle_click(self, pos: QPointF) -> None:
        courier_id = self._courier_at(pos)
        if courier_id is not None:
            self.streetSelected.emit("")
            self.courierSelected.emit(courier_id)
            return
        street_id = self._street_at(pos)
        if street_id is not None:
            self.courierSelected.emit("")
            self.streetSelected.emit(street_id)
            return
        vertex_id = self._vertex_at(pos)
        if vertex_id is not None:
            self.courierSelected.emit("")
            self.streetSelected.emit("")
            self.vertexSelected.emit(vertex_id)
            return
        self.courierSelected.emit("")
        self.streetSelected.emit("")
        self.vertexSelected.emit("")

    def _update_hover(self, pos: QPointF) -> None:
        courier_id = self._courier_at(pos)
        street_id = None if courier_id else self._street_at(pos)
        vertex_id = None if (courier_id or street_id) else self._vertex_at(pos)
        self._hover_courier_id = courier_id
        self._hover_street_id = street_id
        self._hover_vertex_id = vertex_id
        self.setCursor(Qt.PointingHandCursor if (courier_id or street_id or vertex_id)
                       else Qt.ArrowCursor)
        text = self._hover_text(courier_id, street_id, vertex_id)
        if text != self._last_hover_text:
            self._last_hover_text = text
            self.hoverInfo.emit(text)
        self.update()

    def _hover_text(self, courier_id: str | None, street_id: str | None,
                    vertex_id: str | None) -> str:
        if courier_id is not None:
            courier = self.engine.courier_manager.get(courier_id)
            state = "En route" if courier.is_moving else "Idle"
            return (f"{courier.name} ({state}) · orders {len(courier.active_orders)}/{courier.capacity}"
                    f" · at {courier.current_vertex}")
        if street_id is not None:
            street = self.graph.street(street_id)
            period = self.engine.period
            coeff = street.coefficient(period)
            travel = street.travel_time(period)
            direction = f"one-way {street.start} → {street.end}" if street.one_way else "two-way"
            return (f"{street.street_id} · {street.name} · {direction} · {street.length_km:.2f} km"
                    f" · {period.value} coefficient {coeff:.2f} · travel time {travel:.1f} min")
        if vertex_id is not None:
            vertex = self.graph.vertex(vertex_id)
            return f"{vertex.label} · {vertex.district}"
        return ""

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.fillRect(self.rect(), QColor(LAND_COLOR))

        s_fit = self._fit_scale()
        s = s_fit * self._zoom

        self._paint_districts(painter, s)
        self._paint_streets(painter, s_fit, s)
        self._paint_routes(painter, s_fit, s)
        # The legend card sits above roads and routes, but below the entities so
        # a courier or marker near the bottom-left (e.g. W11) stays visible on it.
        self._paint_legend(painter)
        if self.show_order_markers:
            self._paint_order_markers(painter)
        self._paint_vertices(painter, s)
        self._paint_couriers(painter, s_fit)
        painter.end()

    # -- scenery --------------------------------------------------------
    def _paint_districts(self, painter: QPainter, s: float) -> None:
        # Green areas
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(PARK_COLOR))
        for polygon in _GREEN_AREAS:
            painter.drawPolygon(QPolygonF([self._to_screen(x, y) for x, y in polygon]))

        # River polygon with a gentle curve
        left: list[QPointF] = []
        right: list[QPointF] = []
        y = -30
        while y <= MAP_HEIGHT + 30:
            center = 500.0 + 12.0 * math.sin(y / 140.0) + 5.0 * math.sin(y / 53.0)
            half = 36.0 + 4.0 * math.sin(y / 95.0)
            left.append(self._to_screen(center - half, y))
            right.append(self._to_screen(center + half, y))
            y += 18
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(RIVER_COLOR))
        painter.drawPolygon(QPolygonF(left + list(reversed(right))))
        pen = QPen(QColor(RIVER_EDGE_COLOR), max(1.0, 1.4 * s))
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPolyline(QPolygonF(left))
        painter.drawPolyline(QPolygonF(right))

        # Water ripple lines
        ripple_pen = QPen(QColor(255, 255, 255, 110), max(1.0, 1.2 * s))
        painter.setPen(ripple_pen)
        for y0 in (215, 245, 430, 460):
            pts = [self._to_screen(500.0 + 2.0 * math.sin(y0 / 140.0) + dx, y0 - 4.0 + 0.06 * dx)
                   for dx in (-16, -8, 0, 8, 16)]
            painter.drawPolyline(QPolygonF(pts))

        # District labels
        painter.setPen(QColor(71, 85, 105, 120))
        font = QFont("Segoe UI", max(8, int(10 * min(1.5, self._zoom))))
        font.setBold(True)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 3.0)
        painter.setFont(font)
        p = self._to_screen(365, 676)
        painter.drawText(QRectF(p.x() - 90, p.y() - 10, 180, 20), Qt.AlignCenter, "WEST BANK")
        p = self._to_screen(800, 678)
        painter.drawText(QRectF(p.x() - 90, p.y() - 10, 180, 20), Qt.AlignCenter, "EAST BANK")

        # River label (rotated)
        painter.save()
        p = self._to_screen(505, 240)
        painter.translate(p)
        painter.rotate(-90)
        rfont = QFont("Segoe UI", max(7, int(9 * min(1.4, self._zoom))))
        rfont.setItalic(True)
        rfont.setLetterSpacing(QFont.AbsoluteSpacing, 2.0)
        painter.setFont(rfont)
        painter.setPen(QColor(59, 130, 246, 150))
        painter.drawText(QRectF(-60, -8, 120, 16), Qt.AlignCenter, "CITY RIVER")
        painter.restore()

    # -- streets --------------------------------------------------------
    def _paint_streets(self, painter: QPainter, s_fit: float, s: float) -> None:
        period = self.engine.period
        base_width = max(2.3, min(6.4, 4.0 * s))
        arrow_size = max(5.0, min(9.0, 6.2 * (s / 0.85) ** 0.5))

        for street in self.graph.streets:
            a = self._vertex_screen(street.start)
            b = self._vertex_screen(street.end)
            selected = street.street_id == self.selected_street_id
            hovered = street.street_id == self._hover_street_id
            coeff = street.coefficient(period)
            if self.show_traffic_colors:
                color = traffic_color(coeff)
            else:
                color = QColor(NEUTRAL_ROAD)

            width = base_width * (1.45 if selected else 1.18 if hovered else 1.0)

            # Selection / hover glow
            if selected:
                painter.setPen(QPen(QColor(14, 165, 233, 150), width + 9.0,
                                    Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(a, b)
            elif hovered:
                painter.setPen(QPen(QColor(14, 165, 233, 80), width + 6.0,
                                    Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(a, b)

            # Casing
            casing_width = width + (3.8 if street.is_bridge else 1.7)
            casing_color = QColor("#3f4a5a") if street.is_bridge else QColor(71, 85, 105, 95)
            painter.setPen(QPen(casing_color, casing_width, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(a, b)

            # Road surface (traffic colour)
            painter.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(a, b)

            # One-way arrows
            if street.one_way:
                dx = b.x() - a.x()
                dy = b.y() - a.y()
                length = math.hypot(dx, dy)
                if length > 1e-6:
                    ux, uy = dx / length, dy / length
                    px, py = -uy, ux
                    positions = (0.32, 0.5, 0.68) if (selected or hovered) else (0.5,)
                    for t in positions:
                        cx = a.x() + dx * t
                        cy = a.y() + dy * t
                        size = arrow_size * (1.15 if selected else 1.0)
                        tip = QPointF(cx + ux * size * 0.65, cy + uy * size * 0.65)
                        left_pt = QPointF(cx - ux * size * 0.55 + px * size * 0.62,
                                          cy - uy * size * 0.55 + py * size * 0.62)
                        right_pt = QPointF(cx - ux * size * 0.55 - px * size * 0.62,
                                           cy - uy * size * 0.55 - py * size * 0.62)
                        # White halo for contrast, then a dark chevron.
                        painter.setPen(QPen(QColor(255, 255, 255, 230), 3.6,
                                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                        painter.drawLine(left_pt, tip)
                        painter.drawLine(right_pt, tip)
                        painter.setPen(QPen(QColor("#0f172a"), 1.9,
                                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                        painter.drawLine(left_pt, tip)
                        painter.drawLine(right_pt, tip)

    # -- planned routes -------------------------------------------------
    def _draw_polyline(self, painter: QPainter, points: list[QPointF],
                       color: QColor, width: float, alpha: int,
                       style: Qt.PenStyle = Qt.SolidLine) -> None:
        if len(points) < 2:
            return
        polygon = QPolygonF(points)
        # White casing keeps the route readable on top of coloured traffic lines.
        casing = QPen(QColor(255, 255, 255, 205 if alpha >= 180 else 130), width + 3.2,
                      style, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(casing)
        painter.setBrush(Qt.NoBrush)
        painter.drawPolyline(polygon)
        pen = QPen(QColor(color.red(), color.green(), color.blue(), alpha), width,
                   style, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(polygon)

    def _vertex_path_points(self, path: list[str]) -> list[QPointF]:
        return [self._vertex_screen(vid) for vid in path]

    def _paint_routes(self, painter: QPainter, s_fit: float, s: float) -> None:
        for courier in self.engine.couriers:
            if not courier.route:
                continue
            color = QColor(courier.color)
            selected = courier.courier_id == self.selected_courier_id
            strong = 250 if selected else 220
            weak = 215 if selected else 150
            current_width = 5.0 if selected else 4.0
            future_width = 4.2 if selected else 3.0
            legs = courier.plan_paths

            # Planned future legs (after the current leg)
            for i in range(1, len(legs)):
                self._draw_polyline(painter, self._vertex_path_points(legs[i]),
                                    color, future_width, weak, Qt.DashLine)

            # Current leg
            if courier.is_moving and courier.moving_from and courier.moving_to:
                x, y = courier.position_px(self.graph)
                points = [self._to_screen(x, y)]
                target_added = False
                if legs:
                    leg = legs[0]
                    if courier.moving_to in leg:
                        start_index = leg.index(courier.moving_to)
                        for vid in leg[start_index:]:
                            points.append(self._vertex_screen(vid))
                        target_added = True
                if not target_added:
                    points.append(self._vertex_screen(courier.moving_to))
                self._draw_polyline(painter, points, color, current_width, strong, Qt.SolidLine)
            elif legs:
                self._draw_polyline(painter, self._vertex_path_points(legs[0]),
                                    color, current_width, strong, Qt.SolidLine)

            # Small stop markers for the planned stops
            for stop in courier.route:
                p = self._vertex_screen(stop.vertex)
                painter.setPen(QPen(QColor("#ffffff"), 1.6))
                painter.setBrush(color)
                painter.drawEllipse(p, 4.2 if selected else 3.4, 4.2 if selected else 3.4)

    # -- orders ---------------------------------------------------------
    def _paint_order_markers(self, painter: QPainter) -> None:
        groups: dict[str, list[tuple[Order, str]]] = {}
        for order in self.engine.orders.orders.values():
            if order.status is OrderStatus.DELIVERED:
                continue
            if order.status is OrderStatus.PICKED_UP:
                kinds = ("delivery",)
            else:
                kinds = ("pickup", "delivery")
            for kind in kinds:
                vid = order.pickup if kind == "pickup" else order.delivery
                groups.setdefault(vid, []).append((order, kind))

        if not groups:
            return

        marker_radius = 9.0
        letter_font = QFont("Segoe UI", 8)
        letter_font.setBold(True)
        id_font = QFont("Segoe UI", 7)

        for vid, items in groups.items():
            items.sort(key=lambda it: (it[0].order_id, it[1]))
            n = len(items)
            vertex_p = self._vertex_screen(vid)
            ring = 22.0 + 3.4 * min(n, 8)

            for idx, (order, kind) in enumerate(items):
                if n == 1:
                    angle = math.radians(-55.0)
                else:
                    angle = math.radians(-90.0 + 360.0 * idx / n)
                m = QPointF(vertex_p.x() + ring * math.cos(angle),
                            vertex_p.y() + ring * math.sin(angle))
                base_color = QColor(PICKUP_COLOR if kind == "pickup" else DELIVERY_COLOR)

                # Highlight ring for the selected order
                if order.order_id == self.selected_order_id:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(251, 191, 36, 170))
                    painter.drawEllipse(m, marker_radius + 4.0, marker_radius + 4.0)

                fill = QColor(base_color)
                if order.status is OrderStatus.WAITING:
                    fill.setAlpha(150)
                if order.status is OrderStatus.PICKED_UP and kind == "delivery":
                    fill = QColor("#6d28d9") if False else fill

                painter.setPen(QPen(QColor("#ffffff"), 2.0))
                painter.setBrush(fill)
                painter.drawEllipse(m, marker_radius, marker_radius)

                painter.setFont(letter_font)
                painter.setPen(QColor("#ffffff"))
                painter.drawText(QRectF(m.x() - marker_radius, m.y() - marker_radius,
                                        2 * marker_radius, 2 * marker_radius),
                                 Qt.AlignCenter, "P" if kind == "pickup" else "D")

                painter.setFont(id_font)
                painter.setPen(QColor(30, 41, 59, 210))
                painter.drawText(QRectF(m.x() - 22, m.y() + marker_radius - 1, 44, 12),
                                 Qt.AlignHCenter | Qt.AlignTop, order.order_id)

    # -- vertices -------------------------------------------------------
    def _paint_vertices(self, painter: QPainter, s: float) -> None:
        radius = max(4.2, min(9.0, 6.0 * (s / 0.85) ** 0.6))
        for vertex in self.graph.vertices:
            p = self._vertex_screen(vertex.id)
            hovered = vertex.id == self._hover_vertex_id
            painter.setPen(QPen(QColor("#0ea5e9") if hovered else QColor("#334155"),
                                2.0 if hovered else 1.5))
            painter.setBrush(QBrush(QColor("#ffffff")))
            painter.drawEllipse(p, radius, radius)

            id_font = QFont("Segoe UI", 7)
            id_font.setBold(True)
            painter.setFont(id_font)
            painter.setPen(QColor(30, 41, 59, 215))
            painter.drawText(QRectF(p.x() + radius + 1, p.y() - radius - 11, 34, 12),
                             Qt.AlignLeft | Qt.AlignVCenter, vertex.id)

            if self._zoom >= 1.35:
                name_font = QFont("Segoe UI", 7)
                painter.setFont(name_font)
                painter.setPen(QColor(71, 85, 105, 220))
                painter.drawText(QRectF(p.x() + radius + 1, p.y() + radius - 1, 120, 12),
                                 Qt.AlignLeft | Qt.AlignTop, vertex.name)

    # -- couriers -------------------------------------------------------
    def _paint_couriers(self, painter: QPainter, s_fit: float) -> None:
        r = 13.0
        for courier in self.engine.couriers:
            x, y = courier.position_px(self.graph)
            p = self._to_screen(x, y)
            selected = courier.courier_id == self.selected_courier_id
            hovered = courier.courier_id == self._hover_courier_id
            color = QColor(courier.color)

            # Soft glow for the highlighted courier
            if selected:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(color.red(), color.green(), color.blue(), 60))
                painter.drawEllipse(p, r + 8.0, r + 8.0)

            # Drop shadow
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(15, 23, 42, 50))
            painter.drawEllipse(QPointF(p.x(), p.y() + 2.5), r + 1.0, r + 1.0)

            # Body
            ring_color = QColor("#fbbf24") if selected else QColor("#ffffff")
            if hovered and not selected:
                ring_color = QColor("#bae6fd")
            painter.setPen(QPen(ring_color, 3.2 if selected else 2.4))
            painter.setBrush(color)
            painter.drawEllipse(p, r, r)

            # Name label
            font = QFont("Segoe UI", 8)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(p.x() - r, p.y() - r, 2 * r, 2 * r),
                             Qt.AlignCenter, courier.courier_id)

            # Direction chevron while moving
            if courier.is_moving and courier.moving_from and courier.moving_to:
                a = self._vertex_screen(courier.moving_from)
                b = self._vertex_screen(courier.moving_to)
                dx, dy = b.x() - a.x(), b.y() - a.y()
                length = math.hypot(dx, dy)
                if length > 1e-6:
                    ux, uy = dx / length, dy / length
                    px, py = -uy, ux
                    tip = QPointF(p.x() + ux * (r + 9.0), p.y() + uy * (r + 9.0))
                    base = QPointF(p.x() + ux * (r + 1.5), p.y() + uy * (r + 1.5))
                    left_pt = QPointF(base.x() + px * 4.2, base.y() + py * 4.2)
                    right_pt = QPointF(base.x() - px * 4.2, base.y() - py * 4.2)
                    painter.setPen(QPen(QColor("#0f172a"), 1.0))
                    painter.setBrush(QColor("#ffffff"))
                    painter.drawPolygon(QPolygonF([tip, left_pt, right_pt]))

            # Active orders badge above the marker
            badge_text = f"{len(courier.active_orders)}/{courier.capacity}"
            badge_rect = QRectF(p.x() - 15.0, p.y() - r - 20.0, 30.0, 14.0)
            painter.setPen(QPen(color, 1.2))
            painter.setBrush(QColor(255, 255, 255, 235))
            painter.drawRoundedRect(badge_rect, 7.0, 7.0)
            badge_font = QFont("Segoe UI", 7)
            badge_font.setBold(True)
            painter.setFont(badge_font)
            painter.setPen(QColor("#0f172a"))
            painter.drawText(badge_rect, Qt.AlignCenter, badge_text)

    # -- legend ---------------------------------------------------------
    def _paint_legend(self, painter: QPainter) -> None:
        w, h = self.width(), self.height()
        box_w, box_h = 262.0, 92.0
        x0 = 12.0
        y0 = h - box_h - 12.0
        if w < 420 or h < 320:
            return
        rect = QRectF(x0, y0, box_w, box_h)
        painter.setPen(QPen(QColor(203, 213, 225), 1.0))
        painter.setBrush(QColor(255, 255, 255, 232))
        painter.drawRoundedRect(rect, 9.0, 9.0)

        title_font = QFont("Segoe UI", 7)
        title_font.setBold(True)
        title_font.setLetterSpacing(QFont.AbsoluteSpacing, 1.0)
        painter.setFont(title_font)
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x0 + 12, y0 + 7, 200, 12), Qt.AlignLeft | Qt.AlignVCenter, "LEGEND")

        # Row 1: traffic colours + one-way arrow
        row1_y = y0 + 31.0
        samples = (
            (QColor(TRAFFIC_LOW), "Low ≤1.25"),
            (QColor(TRAFFIC_MEDIUM), "Medium ≤1.60"),
            (QColor(TRAFFIC_HIGH), "High >1.60"),
        )
        label_font = QFont("Segoe UI", 7)
        painter.setFont(label_font)
        x = x0 + 12.0
        for color, text in samples:
            painter.setPen(QPen(color, 4.5, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(x, row1_y), QPointF(x + 16, row1_y))
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(x + 20, row1_y - 7, 70, 14),
                             Qt.AlignLeft | Qt.AlignVCenter, text)
            x += 82.0

        # Row 2: pickup / delivery / one-way arrow
        row2_y = y0 + 55.0
        x = x0 + 19.0
        painter.setPen(QPen(QColor("#ffffff"), 1.2))
        painter.setBrush(QColor(PICKUP_COLOR))
        painter.drawEllipse(QPointF(x, row2_y), 6.0, 6.0)
        painter.setPen(QColor("#ffffff"))
        lf = QFont("Segoe UI", 6)
        lf.setBold(True)
        painter.setFont(lf)
        painter.drawText(QRectF(x - 6, row2_y - 6, 12, 12), Qt.AlignCenter, "P")
        painter.setFont(label_font)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(x + 10, row2_y - 7, 40, 14), Qt.AlignLeft | Qt.AlignVCenter, "Pickup")

        x += 64.0
        painter.setPen(QPen(QColor("#ffffff"), 1.2))
        painter.setBrush(QColor(DELIVERY_COLOR))
        painter.drawEllipse(QPointF(x, row2_y), 6.0, 6.0)
        painter.setFont(lf)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(x - 6, row2_y - 6, 12, 12), Qt.AlignCenter, "D")
        painter.setFont(label_font)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(x + 10, row2_y - 7, 44, 14), Qt.AlignLeft | Qt.AlignVCenter, "Delivery")

        # One-way arrow sample (chevron)
        x += 72.0
        painter.setPen(QPen(QColor("#0f172a"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        tip = QPointF(x + 9, row2_y)
        painter.drawLine(QPointF(x, row2_y - 4.5), tip)
        painter.drawLine(QPointF(x, row2_y + 4.5), tip)
        painter.setFont(label_font)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(x + 13, row2_y - 7, 60, 14),
                         Qt.AlignLeft | Qt.AlignVCenter, "One-way")

        # Row 3: couriers
        row3_y = y0 + 76.0
        x = x0 + 12.0
        painter.setFont(label_font)
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x, row3_y - 7, 52, 14), Qt.AlignLeft | Qt.AlignVCenter, "Couriers:")
        x += 52.0
        for courier in self.engine.couriers:
            painter.setPen(QPen(QColor("#ffffff"), 1.2))
            painter.setBrush(QColor(courier.color))
            painter.drawEllipse(QPointF(x + 6, row3_y), 6.5, 6.5)
            painter.setFont(lf)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(x - 0.5, row3_y - 6.5, 13, 13), Qt.AlignCenter,
                             courier.courier_id)
            painter.setFont(label_font)
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(x + 15, row3_y - 7, 52, 14),
                             Qt.AlignLeft | Qt.AlignVCenter, courier.name)
            x += 68.0
