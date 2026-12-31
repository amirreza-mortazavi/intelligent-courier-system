"""Interactive city map: the reference image with a live simulation overlay.

The map view paints ``assets/reference_city_map.png`` as its base layer and
places the real graph and simulation state on top of it:

* all 24 intersections and 36 streets of the ``CityGraph``,
* one-way chevrons, street labels (ID, length, direction) and traffic colours
  taken from the coefficients of the active traffic period,
* planned and active courier routes (from ``Courier.plan_paths``),
* pickup / delivery markers for waiting, pending, in-transit and completed
  tasks,
* the three couriers at their live, interpolated positions.

All geometry comes from :mod:`courier_system.gui.reference_map`, which is a
pure display transform over the real graph and simulation objects.  The view
never computes routes, assignments or movement itself.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QToolButton, QWidget

from ..city_graph import MAP_HEIGHT, MAP_WIDTH, PIXELS_PER_KM, CityGraph
from ..simulation_engine import SimulationEngine
from .reference_map import (
    PERIOD_DISPLAY,
    TASK_STATE_LABELS,
    CourierRouteGeometry,
    MapProjection,
    TaskMarker,
    average_coefficient,
    courier_activity,
    courier_display_position,
    courier_route_geometry,
    graph_summary,
    load_reference_map,
    one_way_arrows,
    order_task_markers,
    projection_for,
    route_stop_summary,
    street_label,
    traffic_color,
)
from .theme import (
    COMPLETED_COLOR,
    DELIVERY_COLOR,
    LAND_COLOR,
    NEUTRAL_ROAD,
    PICKUP_COLOR,
    SELECTION_COLOR,
)

MAP_MARGIN = 6.0

# Sizes of the panels baked into the reference artwork (image pixels).  The
# live cards grow to at least these sizes so they cover the static artwork.
_BAKED_STATS = (427.0, 212.0)
_BAKED_TRAFFIC = (416.0, 187.0)
_BAKED_LEGEND = (369.0, 373.0)
_BAKED_SCALE = (404.0, 80.0)

_CARD_MIN_INFO = (296.0, 130.0)
_CARD_MIN_TRAFFIC = (296.0, 120.0)
_CARD_MIN_LEGEND = (296.0, 214.0)
_CARD_MIN_SCALE = (238.0, 46.0)


def _font(px: int, bold: bool = False, spacing: float = 0.0) -> QFont:
    font = QFont("Segoe UI")
    font.setPixelSize(px)
    font.setBold(bold)
    if spacing:
        font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return font


def _draw_path_text(painter: QPainter, cx: float, cy: float, text: str,
                    font: QFont, fill: QColor,
                    halo: QColor | None = None, halo_width: float = 2.8) -> None:
    """Draw text centred on (cx, cy) with an optional light halo."""
    path = QPainterPath()
    path.addText(0.0, 0.0, font, text)
    bounds = path.boundingRect()
    path.translate(cx - bounds.center().x(), cy - bounds.center().y())
    if halo is not None and halo_width > 0.0:
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(halo, halo_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(path)
    painter.setPen(Qt.NoPen)
    painter.setBrush(fill)
    painter.drawPath(path)


def _rounded(painter: QPainter, rect: QRectF, radius: float,
             fill: QColor, border: QColor | None = None, border_width: float = 1.0) -> None:
    painter.setBrush(fill)
    if border is None:
        painter.setPen(Qt.NoPen)
    else:
        painter.setPen(QPen(border, border_width))
    painter.drawRoundedRect(rect, radius, radius)


def _clamp(value: float, low: float, high: float) -> float:
    if high < low:
        return low
    return max(low, min(high, value))


def _point_segment_distance(p: QPointF, a: QPointF, b: QPointF) -> float:
    abx, aby = b.x() - a.x(), b.y() - a.y()
    denom = abx * abx + aby * aby
    if denom <= 1e-12:
        return math.hypot(p.x() - a.x(), p.y() - a.y())
    t = ((p.x() - a.x()) * abx + (p.y() - a.y()) * aby) / denom
    t = max(0.0, min(1.0, t))
    return math.hypot(p.x() - (a.x() + t * abx), p.y() - (a.y() + t * aby))


class CityMapView(QWidget):
    """Reference city map widget with live overlay, selection and hover."""

    streetSelected = Signal(str)     # street id or "" on clear
    courierSelected = Signal(str)    # courier id or "" on clear
    vertexSelected = Signal(str)     # vertex id or "" on clear
    orderSelected = Signal(str)      # order id or "" on clear
    hoverInfo = Signal(str)

    def __init__(self, engine: SimulationEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.graph: CityGraph = engine.graph

        self.reference_map = load_reference_map()
        self.projection: MapProjection = projection_for(self.reference_map)
        self._img_w = float(self.reference_map.width)
        self._img_h = float(self.reference_map.height)

        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._press_pos: QPointF | None = None
        self._pan_origin = QPointF(0.0, 0.0)
        self._dragged = False

        self._hover_street_id: str | None = None
        self._hover_vertex_id: str | None = None
        self._hover_courier_id: str | None = None
        self._hover_order_id: str | None = None
        self._last_hover_text = ""

        self.selected_street_id: str | None = None
        self.selected_courier_id: str | None = None
        self.selected_order_id: str | None = None
        self.show_traffic_colors = True
        self.show_order_markers = True
        self.show_street_labels = True
        self.show_routes = True

        self.setMouseTracking(True)
        self.setMinimumSize(560, 380)
        self.setFocusPolicy(Qt.StrongFocus)

        self._tool_buttons: list[QToolButton] = []
        for text, tip, slot in (
            ("+", "Zoom in", lambda: self.zoom_by(1.25)),
            ("−", "Zoom out", lambda: self.zoom_by(0.8)),
            ("Fit", "Reset zoom and pan (or double-click the map)", self.reset_view),
        ):
            button = QToolButton(self)
            button.setObjectName("mapToolButton")
            button.setText(text)
            button.setToolTip(tip)
            button.setFixedSize(34, 32)
            button.setCursor(Qt.PointingHandCursor)
            button.setAutoRaise(False)
            button.clicked.connect(slot)
            self._tool_buttons.append(button)

    # ------------------------------------------------------------------
    # Coordinate transforms (reference image pixels <-> widget pixels)
    # ------------------------------------------------------------------
    def _fit_scale(self) -> float:
        w = max(1, self.width())
        h = max(1, self.height())
        return min((w - 2.0 * MAP_MARGIN) / self._img_w,
                   (h - 2.0 * MAP_MARGIN) / self._img_h)

    def _to_screen(self, mx: float, my: float) -> QPointF:
        s = self._fit_scale() * self._zoom
        cx = self.width() / 2.0 + self._pan.x()
        cy = self.height() / 2.0 + self._pan.y()
        return QPointF(cx + (mx - self._img_w / 2.0) * s,
                       cy + (my - self._img_h / 2.0) * s)

    def _to_map(self, pos: QPointF) -> tuple[float, float]:
        s = self._fit_scale() * self._zoom
        cx = self.width() / 2.0 + self._pan.x()
        cy = self.height() / 2.0 + self._pan.y()
        return ((pos.x() - cx) / s + self._img_w / 2.0,
                (pos.y() - cy) / s + self._img_h / 2.0)

    def _vertex_screen(self, vertex_id: str) -> QPointF:
        vertex = self.graph.vertex(vertex_id)
        mx, my = self.projection.to_map(vertex.x, vertex.y)
        return self._to_screen(mx, my)

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self.update()

    def zoom_by(self, factor: float) -> None:
        self._zoom_at(factor, QPointF(self.width() / 2.0, self.height() / 2.0))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        x = self.width() - 44
        y = max(150, self.height() // 2 - 52)
        for index, button in enumerate(self._tool_buttons):
            button.move(x, y + index * 36)
            button.raise_()

    # ------------------------------------------------------------------
    # Hit testing
    # ------------------------------------------------------------------
    def _courier_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 20.0
        for courier in self.engine.couriers:
            mx, my = courier_display_position(self.projection, self.graph, courier)
            p = self._to_screen(mx, my)
            d = math.hypot(pos.x() - p.x(), pos.y() - p.y())
            if d <= best_dist:
                best_dist = d
                best_id = courier.courier_id
        return best_id

    def _vertex_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 14.0
        for vertex in self.graph.vertices:
            p = self._vertex_screen(vertex.id)
            d = math.hypot(pos.x() - p.x(), pos.y() - p.y())
            if d <= best_dist:
                best_dist = d
                best_id = vertex.id
        return best_id

    def _street_at(self, pos: QPointF) -> str | None:
        best_id: str | None = None
        best_dist = 8.0
        for street in self.graph.streets:
            a = self._vertex_screen(street.start)
            b = self._vertex_screen(street.end)
            d = _point_segment_distance(pos, a, b)
            if d <= best_dist:
                best_dist = d
                best_id = street.street_id
        return best_id

    def _order_marker_at(self, pos: QPointF) -> TaskMarker | None:
        best: TaskMarker | None = None
        best_dist = 13.0
        for marker, p in self._order_markers():
            d = math.hypot(pos.x() - p.x(), pos.y() - p.y())
            if d <= best_dist:
                best_dist = d
                best = marker
        return best

    # ------------------------------------------------------------------
    # Mouse interaction
    # ------------------------------------------------------------------
    def _zoom_at(self, factor: float, cursor: QPointF) -> None:
        new_zoom = min(4.0, max(1.0, self._zoom * factor))
        if abs(new_zoom - self._zoom) < 1e-6:
            return
        if new_zoom <= 1.0:
            self.reset_view()
            return
        mx, my = self._to_map(cursor)
        self._zoom = new_zoom
        s = self._fit_scale() * new_zoom
        cx = cursor.x() - (mx - self._img_w / 2.0) * s
        cy = cursor.y() - (my - self._img_h / 2.0) * s
        self._pan = QPointF(cx - self.width() / 2.0, cy - self.height() / 2.0)
        self.update()

    def wheelEvent(self, event) -> None:
        direction = event.angleDelta().y()
        if direction == 0:
            return
        factor = 1.15 if direction > 0 else 1.0 / 1.15
        self._zoom_at(factor, event.position())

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
        self._hover_order_id = None
        self._last_hover_text = ""
        self.hoverInfo.emit("")
        self.unsetCursor()
        self.update()
        super().leaveEvent(event)

    def _emit_click(self, kind: str, value: str) -> None:
        """Clear every selection signal except ``kind``, then emit ``kind``.

        The signal of the clicked kind is not cleared first, so the window can
        still toggle a courier off when its selected marker is clicked again.
        """
        for name, signal in (("street", self.streetSelected),
                             ("courier", self.courierSelected),
                             ("vertex", self.vertexSelected),
                             ("order", self.orderSelected)):
            if name != kind:
                signal.emit("")
        {"street": self.streetSelected, "courier": self.courierSelected,
         "vertex": self.vertexSelected, "order": self.orderSelected}[kind].emit(value)

    def _handle_click(self, pos: QPointF) -> None:
        courier_id = self._courier_at(pos)
        if courier_id is not None:
            self._emit_click("courier", courier_id)
            return
        marker = self._order_marker_at(pos)
        if marker is not None:
            self._emit_click("order", marker.order_id)
            return
        vertex_id = self._vertex_at(pos)
        if vertex_id is not None:
            self._emit_click("vertex", vertex_id)
            return
        street_id = self._street_at(pos)
        if street_id is not None:
            self._emit_click("street", street_id)
            return
        self._emit_click("", "")

    def _update_hover(self, pos: QPointF) -> None:
        marker = self._order_marker_at(pos)
        courier_id = None if marker else self._courier_at(pos)
        vertex_id = None if (marker or courier_id) else self._vertex_at(pos)
        street_id = (None if (marker or courier_id or vertex_id)
                     else self._street_at(pos))
        self._hover_order_id = marker.order_id if marker else None
        self._hover_courier_id = courier_id
        self._hover_street_id = street_id
        self._hover_vertex_id = vertex_id
        self.setCursor(Qt.PointingHandCursor
                       if (marker or courier_id or street_id or vertex_id)
                       else Qt.ArrowCursor)
        text = self._hover_text(marker, courier_id, street_id, vertex_id)
        if text != self._last_hover_text:
            self._last_hover_text = text
            self.hoverInfo.emit(text)
        self.update()

    def _hover_text(self, marker: TaskMarker | None, courier_id: str | None,
                    street_id: str | None, vertex_id: str | None) -> str:
        if marker is not None:
            order = self.engine.orders.orders.get(marker.order_id)
            assigned = "not assigned"
            if order is not None and order.assigned_courier:
                assigned = self.engine.courier_manager.get(order.assigned_courier).name
            kind = "Pickup" if marker.kind == "pickup" else "Delivery"
            state = TASK_STATE_LABELS.get(marker.state, marker.state)
            return (f"Order {marker.order_id} · {kind} at {marker.vertex} · "
                    f"{state} · {assigned}")
        if courier_id is not None:
            courier = self.engine.courier_manager.get(courier_id)
            label, _ = courier_activity(courier, self.engine.orders.orders)
            if courier.is_moving and courier.moving_from and courier.moving_to:
                pct = int(round(courier.edge_progress * 100.0))
                where = f"on {courier.moving_from} → {courier.moving_to} ({pct}%)"
            else:
                vertex = self.graph.vertex(courier.current_vertex)
                where = f"at {vertex.id} · {vertex.name}"
            return (f"{courier.name} · {label} · {where} · "
                    f"orders {len(courier.active_orders)}/{courier.capacity} · "
                    f"{route_stop_summary(courier)}")
        if street_id is not None:
            street = self.graph.street(street_id)
            period = self.engine.period
            coeff = street.coefficient(period)
            travel = street.travel_time(period)
            direction = (f"one-way {street.start} → {street.end}"
                         if street.one_way else "two-way")
            return (f"{street.street_id} · {street.name} · {direction} · "
                    f"{street.length_km:.2f} km · {period.value} coefficient "
                    f"×{coeff:.2f} · travel time {travel:.1f} min")
        if vertex_id is not None:
            vertex = self.graph.vertex(vertex_id)
            out_count = len(self.graph.out_edges(vertex.id))
            return (f"{vertex.label} · {vertex.district} · "
                    f"{out_count} outgoing streets")
        return ""

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing
                               | QPainter.TextAntialiasing
                               | QPainter.SmoothPixmapTransform, True)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 13.0, 13.0)
        painter.setClipPath(clip)

        s = self._fit_scale() * self._zoom
        painter.fillRect(self.rect(), QColor(LAND_COLOR))

        if self.reference_map.available:
            top_left = self._to_screen(0.0, 0.0)
            bottom_right = self._to_screen(self._img_w, self._img_h)
            painter.drawImage(QRectF(top_left, bottom_right), self.reference_map.image)
            # A very light wash keeps the live overlay readable on the photo.
            painter.fillRect(QRectF(top_left, bottom_right), QColor(248, 250, 252, 16))
        else:
            self._paint_fallback_background(painter)

        self._paint_streets(painter, s)
        if self.show_routes:
            self._paint_routes(painter, s)
        if self.reference_map.available:
            self._paint_cards(painter)
        if self.show_order_markers:
            self._paint_order_markers(painter)
        self._paint_vertices(painter, s)
        self._paint_couriers(painter, s)
        if not self.reference_map.available:
            self._paint_error_banner(painter)
        painter.end()

    def _paint_fallback_background(self, painter: QPainter) -> None:
        """Plain background used when the reference image is missing."""
        tl = self._to_screen(0.0, 0.0)
        br = self._to_screen(self._img_w, self._img_h)
        _rounded(painter, QRectF(tl, br), 10.0, QColor("#f8fafc"),
                 QColor("#cbd5e1"), 1.2)
        grid_pen = QPen(QColor("#e2e8f0"), 1.0)
        painter.setPen(grid_pen)
        for gx in range(0, int(MAP_WIDTH) + 1, 100):
            mx, _ = self.projection.to_map(gx, 0.0)
            a = self._to_screen(mx, 0.0)
            b = self._to_screen(mx, self._img_h)
            painter.drawLine(a, b)
        for gy in range(0, int(MAP_HEIGHT) + 1, 100):
            _, my = self.projection.to_map(0.0, gy)
            a = self._to_screen(0.0, my)
            b = self._to_screen(self._img_w, my)
            painter.drawLine(a, b)

    # -- streets --------------------------------------------------------
    def _paint_streets(self, painter: QPainter, s: float) -> None:
        period = self.engine.period
        line_w = max(3.0, min(11.0, 5.6 * s / 0.56))
        arrow_size = max(6.5, min(13.0, 10.0)) / max(0.25, s)

        for street in self.graph.streets:
            a = self._vertex_screen(street.start)
            b = self._vertex_screen(street.end)
            selected = street.street_id == self.selected_street_id
            hovered = street.street_id == self._hover_street_id
            coeff = street.coefficient(period)
            color = (traffic_color(coeff) if self.show_traffic_colors
                     else QColor(NEUTRAL_ROAD))
            width = line_w * (1.45 if selected else 1.18 if hovered else 1.0)

            if selected:
                painter.setPen(QPen(QColor(37, 99, 235, 150), width + 9.0,
                                    Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(a, b)
            elif hovered:
                painter.setPen(QPen(QColor(37, 99, 235, 85), width + 6.5,
                                    Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(a, b)

            # White casing keeps every road readable on the photo.
            casing = width + (4.6 if street.is_bridge else 3.2)
            painter.setPen(QPen(QColor(255, 255, 255, 205 if not street.is_bridge
                                       else 235), casing, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(a, b)

            painter.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(a, b)

            # One-way streets: red chevrons in the allowed direction.
            if street.one_way:
                positions = (0.28, 0.5, 0.72) if (selected or hovered) else (0.36, 0.64)
                for chevron in one_way_arrows(self.projection, self.graph, street,
                                              positions, arrow_size):
                    points = [self._to_screen(x, y) for x, y in chevron]
                    tip, left, right = points
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(QColor(255, 255, 255, 235), max(2.6, line_w * 0.62),
                                        Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    painter.drawLine(left, tip)
                    painter.drawLine(right, tip)
                    painter.setPen(QPen(QColor("#b91c1c"), max(1.5, line_w * 0.36),
                                        Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    painter.drawLine(left, tip)
                    painter.drawLine(right, tip)

        if self.show_street_labels and s >= 0.40:
            self._paint_street_labels(painter, s)

    def _paint_street_labels(self, painter: QPainter, s: float) -> None:
        """Compact pill labels (street ID, direction symbol, length, traffic dot).

        Labels that would overlap another label are skipped to keep the map
        readable; the road still shows its details on hover and on click.
        """
        period = self.engine.period
        font = _font(9, bold=True)
        metrics = QFontMetricsF(font)
        placed: list[QRectF] = []
        bounds = QRectF(self.rect()).adjusted(2.0, 2.0, -2.0, -2.0)
        for street in self.graph.streets:
            a = self._vertex_screen(street.start)
            b = self._vertex_screen(street.end)
            if math.hypot(b.x() - a.x(), b.y() - a.y()) < 52.0:
                continue
            text = street_label(street)
            text_w = metrics.horizontalAdvance(text)
            width = text_w + 30.0
            height = 17.0
            chosen: QRectF | None = None
            for t in (0.5, 0.4, 0.6, 0.32, 0.68):
                cx = a.x() + (b.x() - a.x()) * t
                cy = a.y() + (b.y() - a.y()) * t
                rect = QRectF(cx - width / 2.0, cy - height / 2.0, width, height)
                if not bounds.contains(rect):
                    continue
                inflated = rect.adjusted(-2.0, -2.0, 2.0, 2.0)
                if any(inflated.intersects(other) for other in placed):
                    continue
                chosen = rect
                break
            if chosen is None:
                continue
            placed.append(chosen)
            _rounded(painter, chosen, 8.0, QColor(255, 255, 255, 232),
                     QColor(203, 213, 225, 225), 1.0)
            coeff = street.coefficient(period)
            dot_color = (traffic_color(coeff) if self.show_traffic_colors
                         else QColor(NEUTRAL_ROAD))
            painter.setPen(QPen(QColor("#ffffff"), 1.0))
            painter.setBrush(dot_color)
            painter.drawEllipse(QPointF(chosen.left() + 10.0,
                                        chosen.center().y()), 3.6, 3.6)
            painter.setFont(font)
            painter.setPen(QColor("#b91c1c") if street.one_way else QColor("#1e293b"))
            painter.drawText(QRectF(chosen.left() + 17.0, chosen.top(),
                                    chosen.width() - 21.0, chosen.height()),
                             Qt.AlignLeft | Qt.AlignVCenter, text)

    # -- routes ---------------------------------------------------------
    def _draw_polyline(self, painter: QPainter, points: list[QPointF],
                       color: QColor, width: float, alpha: int,
                       style: Qt.PenStyle = Qt.SolidLine) -> None:
        if len(points) < 2:
            return
        painter.setBrush(Qt.NoBrush)
        casing = QPen(QColor(255, 255, 255, 200 if alpha >= 180 else 110),
                      width + 3.4, style, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(casing)
        for first, second in zip(points, points[1:]):
            painter.drawLine(first, second)
        pen = QPen(QColor(color.red(), color.green(), color.blue(), alpha),
                   width, style, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        for first, second in zip(points, points[1:]):
            painter.drawLine(first, second)

    def _route_geometry(self, courier) -> CourierRouteGeometry:
        return courier_route_geometry(self.projection, self.graph, courier)

    def _paint_routes(self, painter: QPainter, s: float) -> None:
        any_selected = self.selected_courier_id is not None
        for courier in self.engine.couriers:
            geometry = self._route_geometry(courier)
            if not geometry.active and not geometry.future and not geometry.stops:
                continue
            color = QColor(courier.color)
            selected = courier.courier_id == self.selected_courier_id
            dimmed = any_selected and not selected
            active_alpha = 110 if dimmed else (255 if selected else 235)
            future_alpha = 80 if dimmed else (220 if selected else 165)
            active_width = 5.6 if selected else 4.4
            future_width = 4.2 if selected else 3.2

            for leg in geometry.future:
                points = [self._to_screen(x, y) for x, y in leg]
                self._draw_polyline(painter, points, color, future_width,
                                    future_alpha, Qt.DashLine)

            if geometry.active:
                points = [self._to_screen(x, y) for x, y in geometry.active]
                self._draw_polyline(painter, points, color, active_width,
                                    active_alpha, Qt.SolidLine)

            # Planned stops of the remaining route.
            for x, y, _stop in geometry.stops:
                p = self._to_screen(x, y)
                radius = 5.4 if selected else 4.4
                painter.setPen(QPen(QColor(255, 255, 255, 240), 1.8))
                painter.setBrush(color)
                painter.drawEllipse(p, radius, radius)

    # -- order task markers ---------------------------------------------
    def _order_markers(self) -> list[tuple[TaskMarker, QPointF]]:
        tasks = order_task_markers(self.engine.orders.orders.values())
        groups: dict[str, list[TaskMarker]] = {}
        for marker in tasks:
            groups.setdefault(marker.vertex, []).append(marker)
        rank = {"active": 0, "pending": 1, "waiting": 2, "completed": 3}
        result: list[tuple[TaskMarker, QPointF]] = []
        for vertex_id, items in groups.items():
            items.sort(key=lambda m: (rank.get(m.state, 9), m.order_id, m.kind))
            base = self._vertex_screen(vertex_id)
            count = len(items)
            ring = 26.0 + 2.0 * min(count, 10)
            for index, marker in enumerate(items):
                if count == 1:
                    angle = math.radians(-55.0)
                else:
                    angle = math.radians(-90.0 + 360.0 * index / count)
                radius = ring + (6.5 if marker.state == "completed" else 0.0)
                result.append((marker, QPointF(base.x() + radius * math.cos(angle),
                                               base.y() + radius * math.sin(angle))))
        return result

    def _paint_order_markers(self, painter: QPainter) -> None:
        markers = self._order_markers()
        if not markers:
            return
        orders = self.engine.orders.orders
        couriers = self.engine.courier_manager
        id_font = _font(8, bold=True)
        letter_font = _font(9, bold=True)
        halo = QColor(255, 255, 255, 235)

        for marker, p in sorted(markers, key=lambda item: 0 if item[0].state == "completed" else 1):
            base = QColor(PICKUP_COLOR if marker.kind == "pickup" else DELIVERY_COLOR)
            selected = marker.order_id == self.selected_order_id
            hovered = marker.order_id == self._hover_order_id
            order = orders.get(marker.order_id)

            if marker.state == "completed":
                radius = 8.0
                if selected:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(250, 204, 21, 160))
                    painter.drawEllipse(p, radius + 4.2, radius + 4.2)
                painter.setPen(QPen(QColor(255, 255, 255, 225), 1.8))
                painter.setBrush(QColor(COMPLETED_COLOR))
                painter.setOpacity(0.92)
                painter.drawEllipse(p, radius, radius)
                painter.setOpacity(1.0)
                check = QPen(QColor("#ffffff"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(check)
                painter.setBrush(Qt.NoBrush)
                painter.drawLine(QPointF(p.x() - 4.0, p.y() + 0.2),
                                 QPointF(p.x() - 1.0, p.y() + 3.2))
                painter.drawLine(QPointF(p.x() - 1.0, p.y() + 3.2),
                                 QPointF(p.x() + 4.2, p.y() - 3.0))
                continue

            radius = 10.5
            if selected:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(SELECTION_COLOR))
                painter.drawEllipse(p, radius + 5.0, radius + 5.0)
            elif hovered:
                painter.setPen(QPen(QColor(255, 255, 255, 220), 2.0))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(p, radius + 4.0, radius + 4.0)

            if marker.state == "waiting":
                painter.setPen(QPen(base, 2.1, Qt.DashLine))
                painter.setBrush(QColor(255, 255, 255, 240))
            elif marker.state == "pending":
                painter.setPen(QPen(base, 2.3))
                painter.setBrush(QColor(base.red(), base.green(), base.blue(), 46))
            else:  # active delivery
                if order is not None and order.assigned_courier:
                    courier_color = QColor(couriers.get(order.assigned_courier).color)
                    painter.setPen(QPen(QColor(courier_color.red(), courier_color.green(),
                                               courier_color.blue(), 80), 7.0))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawEllipse(p, radius + 2.6, radius + 2.6)
                painter.setPen(QPen(QColor(255, 255, 255), 2.3))
                painter.setBrush(base)

            painter.drawEllipse(p, radius, radius)
            letter_color = (QColor("#ffffff") if marker.state == "active"
                            else (base.darker(125) if marker.state == "waiting" else base.darker(118)))
            _draw_path_text(painter, p.x(), p.y(),
                            "P" if marker.kind == "pickup" else "D",
                            letter_font, letter_color,
                            halo=(halo if marker.state == "active" else None), halo_width=0.0)

            _draw_path_text(painter, p.x(), p.y() + radius + 9.0, marker.order_id,
                            id_font, QColor("#0f172a"), halo, 2.6)

    # -- vertices -------------------------------------------------------
    def _paint_vertices(self, painter: QPainter, s: float) -> None:
        radius = 7.5 * _clamp((s / 0.56) ** 0.3, 0.88, 1.32)
        id_font = _font(10, bold=True)
        name_font = _font(9, bold=False)
        halo = QColor(255, 255, 255, 240)
        for vertex in self.graph.vertices:
            p = self._vertex_screen(vertex.id)
            hovered = vertex.id == self._hover_vertex_id

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(15, 23, 42, 60))
            painter.drawEllipse(QPointF(p.x(), p.y() + 2.0), radius + 1.0, radius + 1.0)

            if hovered:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(37, 99, 235, 80))
                painter.drawEllipse(p, radius + 6.0, radius + 6.0)

            painter.setPen(QPen(QColor("#2563eb") if hovered else QColor("#0f172a"),
                                2.8 if hovered else 2.0))
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(p, radius, radius)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#2563eb") if hovered else QColor("#334155"))
            painter.drawEllipse(p, radius * 0.32, radius * 0.32)

            # Vertex ID next to the marker (halo keeps it readable on the photo).
            id_w = QFontMetricsF(id_font).horizontalAdvance(vertex.id)
            _draw_path_text(painter, p.x() + radius + 5.0 + id_w / 2.0,
                            p.y() - radius - 8.0, vertex.id, id_font,
                            QColor("#0f172a"), halo, 3.0)

            if hovered or self._zoom >= 1.5:
                _draw_path_text(painter, p.x() + radius + 5.0,
                                p.y() + radius + 8.5, vertex.name, name_font,
                                QColor("#1e293b"), halo, 2.6)

    # -- couriers -------------------------------------------------------
    def _paint_couriers(self, painter: QPainter, s: float) -> None:
        orders = self.engine.orders.orders
        base_r = 15.0 * _clamp((s / 0.56) ** 0.22, 0.92, 1.15)
        id_font = _font(11, bold=True)
        badge_font = _font(9, bold=True)
        white_halo = QColor(255, 255, 255, 235)
        for courier in self.engine.couriers:
            mx, my = courier_display_position(self.projection, self.graph, courier)
            p = self._to_screen(mx, my)
            selected = courier.courier_id == self.selected_courier_id
            hovered = courier.courier_id == self._hover_courier_id
            color = QColor(courier.color)

            if selected or hovered:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(color.red(), color.green(), color.blue(),
                                        75 if selected else 45))
                painter.drawEllipse(p, base_r + 9.0, base_r + 9.0)

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(15, 23, 42, 70))
            painter.drawEllipse(QPointF(p.x(), p.y() + 2.6), base_r + 1.2, base_r + 1.2)

            ring = QColor(SELECTION_COLOR) if selected else (
                QColor("#bfdbfe") if hovered else QColor("#ffffff"))
            painter.setPen(QPen(ring, 3.2 if selected else 2.8))
            painter.setBrush(color)
            painter.drawEllipse(p, base_r, base_r)

            _draw_path_text(painter, p.x(), p.y(), courier.courier_id,
                            id_font, QColor("#ffffff"))

            # Direction arrow while driving along an edge.
            if courier.is_moving and courier.moving_from and courier.moving_to:
                a = self._vertex_screen(courier.moving_from)
                b = self._vertex_screen(courier.moving_to)
                dx, dy = b.x() - a.x(), b.y() - a.y()
                length = math.hypot(dx, dy)
                if length > 1e-6:
                    ux, uy = dx / length, dy / length
                    nx, ny = -uy, ux
                    size = base_r * 0.78
                    tip = QPointF(p.x() + ux * (base_r + size * 0.95),
                                  p.y() + uy * (base_r + size * 0.95))
                    base_pt = QPointF(p.x() + ux * (base_r + 2.0),
                                      p.y() + uy * (base_r + 2.0))
                    left_pt = QPointF(base_pt.x() + nx * size * 0.62,
                                      base_pt.y() + ny * size * 0.62)
                    right_pt = QPointF(base_pt.x() - nx * size * 0.62,
                                       base_pt.y() - ny * size * 0.62)
                    triangle = [tip, left_pt, right_pt]
                    painter.setPen(QPen(QColor("#0f172a"), 1.0))
                    painter.setBrush(QColor("#ffffff"))
                    painter.drawPolygon(QPolygonF(triangle))

            # Small activity dot: green while driving, grey while standing.
            dot = QPointF(p.x() + base_r * 0.74, p.y() + base_r * 0.74)
            painter.setPen(QPen(QColor("#ffffff"), 1.8))
            painter.setBrush(QColor("#22c55e") if courier.is_moving else QColor("#cbd5e1"))
            painter.drawEllipse(dot, 4.0, 4.0)

            # Load badge above the marker: active orders / capacity.
            badge_text = f"{len(courier.active_orders)}/{courier.capacity}"
            badge_rect = QRectF(p.x() - 17.0, p.y() - base_r - 23.0, 34.0, 16.0)
            _rounded(painter, badge_rect, 8.0, QColor(255, 255, 255, 245), color, 1.4)
            painter.setFont(badge_font)
            painter.setPen(QColor("#0f172a"))
            painter.drawText(badge_rect, Qt.AlignCenter, badge_text)

    # -- live overlay cards ---------------------------------------------
    def _card_mode(self) -> str:
        """full: big map, compact: medium map, minimal: small map (no legend card)."""
        w, h = float(self.width()), float(self.height())
        if w >= 900.0 and h >= 560.0:
            return "full"
        if w >= 700.0 and h >= 330.0:
            return "compact"
        return "minimal"

    def _card_sizes(self, mode: str) -> dict[str, tuple[float, float]]:
        s = self._fit_scale()
        if mode == "full":
            minimums = {"info": _CARD_MIN_INFO, "traffic": _CARD_MIN_TRAFFIC,
                        "legend": _CARD_MIN_LEGEND, "scale": _CARD_MIN_SCALE}
            baked = {"info": _BAKED_STATS, "traffic": _BAKED_TRAFFIC,
                     "legend": _BAKED_LEGEND, "scale": _BAKED_SCALE}
        elif mode == "compact":
            minimums = {"info": (216.0, 96.0), "traffic": (222.0, 98.0),
                        "legend": (222.0, 160.0), "scale": (170.0, 42.0)}
            baked = {"info": _BAKED_STATS, "traffic": _BAKED_TRAFFIC,
                     "legend": _BAKED_LEGEND, "scale": _BAKED_SCALE}
        else:  # minimal
            minimums = {"info": (210.0, 90.0), "traffic": (216.0, 92.0),
                        "legend": (0.0, 0.0), "scale": (158.0, 40.0)}
            baked = {"info": _BAKED_STATS, "traffic": _BAKED_TRAFFIC,
                     "legend": (0.0, 0.0), "scale": _BAKED_SCALE}
        sizes: dict[str, tuple[float, float]] = {}
        for key, (min_w, min_h) in minimums.items():
            if key == "legend" and mode == "minimal":
                sizes[key] = (0.0, 0.0)
                continue
            baked_w, baked_h = baked[key]
            sizes[key] = (max(min_w, baked_w * s + 12.0),
                          max(min_h, baked_h * s + 12.0))
        return sizes

    def _paint_cards(self, painter: QPainter) -> None:
        w, h = float(self.width()), float(self.height())
        mode = self._card_mode()
        sizes = self._card_sizes(mode)
        top_left = self._to_screen(0.0, 0.0)
        bottom_right = self._to_screen(self._img_w, self._img_h)
        margin = 8.0

        def position(prefer_x: float, prefer_y: float, size: tuple[float, float]) -> QRectF:
            cw, ch = size
            x = _clamp(prefer_x, margin, w - cw - margin)
            y = _clamp(prefer_y, margin, h - ch - margin)
            return QRectF(x, y, cw, ch)

        info_rect = position(top_left.x() + 6.0, top_left.y() + 6.0, sizes["info"])
        traffic_rect = position(bottom_right.x() - 6.0 - sizes["traffic"][0],
                                top_left.y() + 6.0, sizes["traffic"])
        scale_rect = position(bottom_right.x() - 6.0 - sizes["scale"][0],
                              bottom_right.y() - 6.0 - sizes["scale"][1], sizes["scale"])

        self._paint_info_card(painter, info_rect)
        self._paint_traffic_card(painter, traffic_rect)
        if mode != "minimal":
            legend_rect = position(top_left.x() + 6.0,
                                   bottom_right.y() - 6.0 - sizes["legend"][1],
                                   sizes["legend"])
            self._paint_legend_card(painter, legend_rect)
        self._paint_scale_card(painter, scale_rect)

    def _paint_info_card(self, painter: QPainter, rect: QRectF) -> None:
        _rounded(painter, rect, 12.0, QColor(255, 255, 255, 255),
                 QColor(203, 213, 225, 235), 1.0)
        summary = graph_summary(self.graph)
        compact = rect.width() < 272.0 or rect.height() < 122.0
        x = rect.left() + (11.0 if compact else 14.0)
        y = rect.top() + (7.0 if compact else 10.0)

        title_font = _font(8 if compact else 9, bold=True, spacing=1.0)
        painter.setFont(title_font)
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x, y, rect.width() - (52.0 if compact else 70.0), 13.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "CITY GRAPH · LIVE")
        badge_w = 34.0 if compact else 42.0
        badge_h = 12.0 if compact else 14.0
        badge = QRectF(rect.right() - badge_w - (10.0 if compact else 12.0),
                       y + 1.0, badge_w, badge_h)
        _rounded(painter, badge, 6.0, QColor("#dcfce7"))
        painter.setFont(_font(7 if compact else 8, bold=True))
        painter.setPen(QColor("#166534"))
        painter.drawText(badge, Qt.AlignCenter, "LIVE")

        if compact:
            lines = (
                f"{summary['vertices']:.0f} intersections · {summary['streets']:.0f} streets",
                f"{summary['directed_edges']:.0f} edges ({summary['two_way']:.0f} two-way · "
                f"{summary['one_way']:.0f} one-way)",
                f"{summary['bridges']:.0f} bridges · {summary['total_length_km']:.2f} km length",
            )
            for index, text in enumerate(lines):
                painter.setFont(_font(9, bold=(index == 0)))
                painter.setPen(QColor("#1e293b" if index == 0 else "#334155"))
                painter.drawText(QRectF(x, y + 17.0 + index * 14.0,
                                        rect.width() - 22.0, 13.0),
                                 Qt.AlignLeft | Qt.AlignVCenter, text)
            return

        lines = (
            f"{summary['vertices']:.0f} intersections · {summary['streets']:.0f} streets",
            f"{summary['directed_edges']:.0f} directed edges "
            f"({summary['two_way']:.0f} two-way · {summary['one_way']:.0f} one-way)",
            f"{summary['bridges']:.0f} bridges · total length {summary['total_length_km']:.2f} km",
        )
        painter.setFont(_font(11, bold=False))
        for index, text in enumerate(lines):
            painter.setPen(QColor("#1e293b" if index == 0 else "#334155"))
            painter.drawText(QRectF(x, y + 20.0 + index * 17.0, rect.width() - 26.0, 16.0),
                             Qt.AlignLeft | Qt.AlignVCenter, text)

    def _paint_traffic_card(self, painter: QPainter, rect: QRectF) -> None:
        _rounded(painter, rect, 12.0, QColor(255, 255, 255, 255),
                 QColor(203, 213, 225, 235), 1.0)
        compact = rect.width() < 272.0 or rect.height() < 112.0
        x = rect.left() + (11.0 if compact else 14.0)
        y = rect.top() + (6.0 if compact else 10.0)
        painter.setFont(_font(8 if compact else 9, bold=True, spacing=1.0))
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x, y, rect.width() - 22.0, 12.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "TRAFFIC CONDITIONS")
        active = self.engine.period
        row_step = 18.0 if compact else 23.0
        row_h = 17.0 if compact else 21.0
        top = y + (16.0 if compact else 20.0)
        row_font = _font(9 if compact else 10, bold=False)
        row_bold = _font(9 if compact else 10, bold=True)
        time_font = _font(8 if compact else 9, bold=False)
        label_off = 15.0 if compact else 18.0

        for index, (period, label, clock_range, accent) in enumerate(PERIOD_DISPLAY):
            row_y = top + index * row_step
            row = QRectF(rect.left() + 6.0, row_y, rect.width() - 12.0, row_h)
            is_active = period is active
            accent_color = QColor(accent)
            if is_active:
                _rounded(painter, row, 6.0,
                         QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 34),
                         QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 120),
                         1.0)
                painter.setPen(Qt.NoPen)
                painter.setBrush(accent_color)
                painter.drawRoundedRect(QRectF(row.left() + 2.0, row.top() + 3.0,
                                               3.0, row.height() - 6.0), 1.5, 1.5)
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent_color if is_active else QColor(accent_color.red(),
                                                                   accent_color.green(),
                                                                   accent_color.blue(), 110))
            painter.drawEllipse(QPointF(x + 6.0, row.center().y()), 4.0 if compact else 4.4,
                                4.0 if compact else 4.4)

            painter.setFont(row_bold if is_active else row_font)
            painter.setPen(QColor("#0f172a") if is_active else QColor("#475569"))
            painter.drawText(QRectF(x + label_off, row.top(), 56.0, row.height()),
                             Qt.AlignLeft | Qt.AlignVCenter, label)
            painter.setFont(time_font)
            painter.setPen(QColor("#475569") if is_active else QColor("#94a3b8"))
            if compact:
                painter.drawText(QRectF(x + label_off + 48.0, row.top(), 68.0, row.height()),
                                 Qt.AlignLeft | Qt.AlignVCenter, clock_range)
            else:
                painter.drawText(QRectF(x + 78.0, row.top(), 84.0, row.height()),
                                 Qt.AlignLeft | Qt.AlignVCenter, clock_range)
            average = average_coefficient(self.graph, period)
            painter.setFont(row_bold if is_active else row_font)
            painter.setPen(QColor("#0f172a") if is_active else QColor("#64748b"))
            avg_w = 62.0 if compact else 72.0
            painter.drawText(QRectF(rect.right() - avg_w - 8.0, row.top(), avg_w, row.height()),
                             Qt.AlignRight | Qt.AlignVCenter, f"avg ×{average:.2f}")

    def _paint_legend_card(self, painter: QPainter, rect: QRectF) -> None:
        _rounded(painter, rect, 12.0, QColor(255, 255, 255, 255),
                 QColor(203, 213, 225, 235), 1.0)
        compact = rect.width() < 272.0 or rect.height() < 195.0
        x = rect.left() + (11.0 if compact else 14.0)
        y = rect.top() + (7.0 if compact else 10.0)
        painter.setFont(_font(8 if compact else 9, bold=True, spacing=1.0))
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x, y, rect.width() - 22.0, 13.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "LEGEND")

        small = _font(8 if compact else 9, bold=False)
        bold = _font(8 if compact else 9, bold=True)
        col1 = x
        col2 = rect.left() + rect.width() * (0.50 if compact else 0.52)
        row_y = y + (16.0 if compact else 26.0)

        painter.setFont(_font(7 if compact else 8, bold=True, spacing=0.9))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(col1, row_y, 110.0, 12.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "STREETS")
        painter.drawText(QRectF(col2, row_y, 110.0, 12.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "ORDERS")

        top = row_y + (14.0 if compact else 17.0)
        step = 15.0 if compact else 16.5
        sample_w = 13.0 if compact else 17.0
        text_off = 18.0 if compact else 23.0

        road_samples = (
            ("#16a34a", "Low ≤1.25" if compact else "Low traffic ≤1.25"),
            ("#f59e0b", "Medium ≤1.60" if compact else "Medium ≤1.60"),
            ("#dc2626", "High >1.60" if compact else "High >1.60"),
        )
        for index, (hex_color, text) in enumerate(road_samples):
            cy = top + index * step
            color = QColor(hex_color)
            painter.setPen(QPen(QColor("#ffffff"), 4.0 if compact else 4.6,
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(col1 + 1.0, cy), QPointF(col1 + 1.0 + sample_w, cy))
            painter.setPen(QPen(color, 2.7 if compact else 3.0, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(col1 + 1.0, cy), QPointF(col1 + 1.0 + sample_w, cy))
            painter.setFont(small)
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(col1 + text_off, cy - 8.0, rect.width() * 0.46, 16.0),
                             Qt.AlignLeft | Qt.AlignVCenter, text)

        # one-way chevron sample (matches the red chevrons on the map)
        cy = top + 3 * step
        cs = 0.85 if compact else 1.0
        painter.setPen(QPen(QColor("#ffffff"), 4.2 * cs, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawLine(QPointF(col1 + 2.0, cy - 4.2 * cs), QPointF(col1 + 2.0 + 11.0 * cs, cy))
        painter.drawLine(QPointF(col1 + 2.0, cy + 4.2 * cs), QPointF(col1 + 2.0 + 11.0 * cs, cy))
        painter.setPen(QPen(QColor("#b91c1c"), 2.3 * cs, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawLine(QPointF(col1 + 2.0, cy - 4.2 * cs), QPointF(col1 + 2.0 + 11.0 * cs, cy))
        painter.drawLine(QPointF(col1 + 2.0, cy + 4.2 * cs), QPointF(col1 + 2.0 + 11.0 * cs, cy))
        painter.setFont(small)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(col1 + text_off, cy - 8.0, rect.width() * 0.46, 16.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "One-way street")

        # two-way symbol
        cy = top + 4 * step
        painter.setFont(bold)
        painter.setPen(QColor("#334155"))
        painter.drawText(QRectF(col1 + 1.0, cy - 8.0, 20.0, 16.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "↔")
        painter.setFont(small)
        painter.drawText(QRectF(col1 + text_off, cy - 8.0, rect.width() * 0.46 + 10.0, 16.0),
                         Qt.AlignLeft | Qt.AlignVCenter,
                         "Two-way (no arrow)" if compact else "Two-way (no chevron)")

        # --- right column: order task states ---
        sample_r = 5.2 if compact else 6.4

        def sample_circle(cy: float, color: QColor, letter: str, *,
                          dashed: bool = False, tint: bool = False,
                          halo: bool = False, check: bool = False) -> None:
            cx = col2 + 6.0 + sample_r * 0.2
            if halo:
                painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 90), 4.4))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QPointF(cx, cy), sample_r + 2.0, sample_r + 2.0)
            if check:
                painter.setPen(QPen(QColor("#ffffff"), 1.4))
                painter.setBrush(QColor(COMPLETED_COLOR))
                painter.drawEllipse(QPointF(cx, cy), sample_r, sample_r)
                painter.setPen(QPen(QColor("#ffffff"), 1.6, Qt.SolidLine,
                                    Qt.RoundCap, Qt.RoundJoin))
                painter.drawLine(QPointF(cx - 2.4, cy + 0.1), QPointF(cx - 0.6, cy + 2.0))
                painter.drawLine(QPointF(cx - 0.6, cy + 2.0), QPointF(cx + 2.6, cy - 1.9))
                return
            if dashed:
                painter.setPen(QPen(color, 1.6, Qt.DashLine))
                painter.setBrush(QColor("#ffffff"))
            elif tint:
                painter.setPen(QPen(color, 1.7))
                painter.setBrush(QColor(color.red(), color.green(), color.blue(), 46))
            else:
                painter.setPen(QPen(QColor("#ffffff"), 1.4))
                painter.setBrush(color)
            painter.drawEllipse(QPointF(cx, cy), sample_r, sample_r)
            painter.setFont(_font(6 if compact else 7, bold=True))
            painter.setPen(color.darker(120) if (dashed or tint) else QColor("#ffffff"))
            painter.drawText(QRectF(cx - sample_r - 1.0, cy - sample_r - 1.0,
                                    2 * sample_r + 2.0, 2 * sample_r + 2.0),
                             Qt.AlignCenter, letter)

        pickup_c = QColor(PICKUP_COLOR)
        delivery_c = QColor(DELIVERY_COLOR)
        if compact:
            legend_rows = (
                (lambda cy: sample_circle(cy, pickup_c, "P"), "Pickup"),
                (lambda cy: sample_circle(cy, delivery_c, "D"), "Delivery"),
                (lambda cy: sample_circle(cy, pickup_c, "P", dashed=True), "Waiting"),
                (lambda cy: sample_circle(cy, delivery_c, "D", tint=True), "Assigned"),
                (lambda cy: sample_circle(cy, delivery_c, "D", halo=True), "In transit"),
                (lambda cy: sample_circle(cy, delivery_c, "", check=True), "Delivered"),
            )
        else:
            legend_rows = (
                (lambda cy: sample_circle(cy, pickup_c, "P"), "Pickup point"),
                (lambda cy: sample_circle(cy, delivery_c, "D"), "Delivery point"),
                (lambda cy: sample_circle(cy, pickup_c, "P", dashed=True), "Waiting (unassigned)"),
                (lambda cy: sample_circle(cy, delivery_c, "D", tint=True), "Assigned (to pickup)"),
                (lambda cy: sample_circle(cy, delivery_c, "D", halo=True), "In transit (carrying)"),
                (lambda cy: sample_circle(cy, delivery_c, "", check=True), "Delivered"),
            )
        for index, (draw, text) in enumerate(legend_rows):
            cy = top + index * step
            draw(cy)
            painter.setFont(small)
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(col2 + text_off + 2.0, cy - 8.0,
                                    rect.width() - (col2 - rect.left()) - text_off - 8.0, 16.0),
                             Qt.AlignLeft | Qt.AlignVCenter, text)

        # --- courier row ---
        courier_y = top + 6 * step + (7.0 if compact else 9.0)
        if compact:
            painter.setFont(_font(7, bold=True, spacing=0.9))
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(QRectF(col1, courier_y, 160.0, 11.0),
                             Qt.AlignLeft | Qt.AlignVCenter, "COURIERS · LOAD BADGE")
            courier_y += 13.0
            cx = col1 + 2.0
            for courier in self.engine.couriers:
                color = QColor(courier.color)
                painter.setPen(QPen(QColor("#ffffff"), 1.2))
                painter.setBrush(color)
                painter.drawEllipse(QPointF(cx + 5.0, courier_y), 5.5, 5.5)
                painter.setFont(_font(6, bold=True))
                painter.setPen(QColor("#ffffff"))
                painter.drawText(QRectF(cx - 1.0, courier_y - 6.0, 12.0, 12.0),
                                 Qt.AlignCenter, courier.courier_id)
                cx += 34.0
            return

        if courier_y + 16.0 > rect.bottom() - 8.0:
            courier_y = rect.bottom() - 24.0
        painter.setFont(_font(8, bold=True, spacing=1.0))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(col1, courier_y, 160.0, 12.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "COURIERS · LOAD BADGE")
        courier_y += 16.0
        cx = col1
        for courier in self.engine.couriers:
            color = QColor(courier.color)
            painter.setPen(QPen(QColor("#ffffff"), 1.4))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(cx + 6.0, courier_y), 6.0, 6.0)
            painter.setFont(_font(6, bold=True))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(cx - 1.0, courier_y - 7.0, 14.0, 14.0),
                             Qt.AlignCenter, courier.courier_id)
            painter.setFont(small)
            painter.setPen(QColor("#334155"))
            painter.drawText(QRectF(cx + 16.0, courier_y - 8.0, 76.0, 16.0),
                             Qt.AlignLeft | Qt.AlignVCenter, courier.name)
            cx += 92.0

    def _paint_scale_card(self, painter: QPainter, rect: QRectF) -> None:
        _rounded(painter, rect, 12.0, QColor(255, 255, 255, 255),
                 QColor(203, 213, 225, 235), 1.0)
        s = self._fit_scale() * self._zoom
        km_px = PIXELS_PER_KM * self.projection.scale * s
        bar_km = 1.0
        if km_px > 140.0:
            bar_km = 0.5
        elif km_px < 42.0:
            bar_km = 2.0
        bar_px = km_px * bar_km
        compact = rect.width() < 210.0 or rect.height() < 56.0
        x = rect.left() + (10.0 if compact else 14.0)
        if compact:
            line_y = rect.bottom() - 11.0
            painter.setPen(QPen(QColor("#0f172a"), 1.7, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(x + 2.0, line_y), QPointF(x + 2.0 + bar_px, line_y))
            painter.setPen(QPen(QColor("#0f172a"), 1.3))
            for tx in (x + 2.0, x + 2.0 + bar_px):
                painter.drawLine(QPointF(tx, line_y - 3.0), QPointF(tx, line_y + 3.0))
            painter.setFont(_font(8, bold=True))
            painter.setPen(QColor("#0f172a"))
            painter.drawText(QRectF(x + 7.0 + bar_px, line_y - 8.0,
                                    rect.width() - bar_px - 19.0, 16.0),
                             Qt.AlignLeft | Qt.AlignVCenter, f"{bar_km:g} km")
            painter.setFont(_font(7, bold=True, spacing=0.8))
            painter.setPen(QColor("#64748b"))
            painter.drawText(QRectF(x, rect.top() + 5.0, rect.width() - 16.0, 11.0),
                             Qt.AlignLeft | Qt.AlignVCenter, "GRAPH SCALE")
            return
        y = rect.top() + 9.0
        painter.setFont(_font(8, bold=True, spacing=0.8))
        painter.setPen(QColor("#64748b"))
        painter.drawText(QRectF(x, y, rect.width() - 28.0, 12.0),
                         Qt.AlignLeft | Qt.AlignVCenter, "GRAPH SCALE")
        line_y = rect.bottom() - 14.0
        painter.setPen(QPen(QColor("#0f172a"), 1.8, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(x + 2.0, line_y), QPointF(x + 2.0 + bar_px, line_y))
        painter.setPen(QPen(QColor("#0f172a"), 1.4))
        for tx in (x + 2.0, x + 2.0 + bar_px):
            painter.drawLine(QPointF(tx, line_y - 4.0), QPointF(tx, line_y + 4.0))
        painter.setFont(_font(9, bold=True))
        painter.setPen(QColor("#0f172a"))
        painter.drawText(QRectF(x + 8.0 + bar_px, line_y - 8.0,
                                rect.width() - bar_px - 24.0, 16.0),
                         Qt.AlignLeft | Qt.AlignVCenter, f"{bar_km:g} km")

    def _paint_error_banner(self, painter: QPainter) -> None:
        text = self.reference_map.error or "Reference city map image is not available."
        w = float(self.width())
        width = min(640.0, w - 32.0)
        rect = QRectF((w - width) / 2.0, 12.0, width, 64.0)
        _rounded(painter, rect, 12.0, QColor(255, 247, 237, 248),
                 QColor(251, 146, 60), 1.4)
        painter.setFont(_font(10, bold=True))
        painter.setPen(QColor("#9a3412"))
        painter.drawText(QRectF(rect.left() + 14.0, rect.top() + 8.0,
                                rect.width() - 28.0, 18.0),
                         Qt.AlignLeft | Qt.AlignVCenter,
                         "Reference city map image not available")
        painter.setFont(_font(10, bold=False))
        painter.drawText(QRectF(rect.left() + 14.0, rect.top() + 26.0,
                                rect.width() - 28.0, 32.0),
                         Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, text)
