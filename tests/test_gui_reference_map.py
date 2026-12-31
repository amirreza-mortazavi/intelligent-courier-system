"""Tests for the reference-map registration and its display helpers.

These tests cover the pure presentation logic behind the new map view:
image loading (including a missing or damaged file), the logical-graph to
reference-image projection, traffic colours per period, one-way arrows,
order task states, courier activity and the geometry of planned routes.
No QApplication is needed: only QImage / QColor are used by the helpers.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from courier_system.city_graph import PIXELS_PER_KM, Period, build_city_graph
from courier_system.courier import Courier, CourierStatus, Stop
from courier_system.order import Order, OrderStatus
from courier_system.simulation_engine import SimulationEngine
from courier_system.gui.reference_map import (
    REFERENCE_MAP_FILENAME,
    REFERENCE_MAP_SIZE,
    TOP_CARD_RESERVE_RATIO,
    MapProjection,
    TaskMarker,
    average_coefficient,
    chevron_points,
    courier_activity,
    courier_display_position,
    courier_route_geometry,
    graph_summary,
    load_reference_map,
    one_way_arrows,
    order_task_markers,
    projection_for,
    reference_map_path,
    route_stop_summary,
    street_label,
    traffic_color,
    traffic_level,
)
from courier_system.gui.theme import TRAFFIC_HIGH, TRAFFIC_LOW, TRAFFIC_MEDIUM


# ---------------------------------------------------------------------------
# Reference image loading
# ---------------------------------------------------------------------------

def test_reference_map_file_exists_and_loads() -> None:
    path = reference_map_path()
    assert path.name == REFERENCE_MAP_FILENAME
    assert path.parent.name == "assets"
    assert path.is_file()
    loaded = load_reference_map()
    assert loaded.available
    assert not loaded.error
    assert (loaded.width, loaded.height) == REFERENCE_MAP_SIZE == (1536, 1024)
    assert loaded.path == path


def test_missing_reference_map_reports_clear_error(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.png"
    loaded = load_reference_map(missing)
    assert not loaded.available
    assert loaded.image is None
    assert "not found" in loaded.error
    assert "does_not_exist.png" in loaded.error
    # The fallback size keeps the projection usable.
    assert (loaded.width, loaded.height) == REFERENCE_MAP_SIZE


def test_unreadable_reference_map_reports_error(tmp_path: Path) -> None:
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"this is not a PNG image")
    loaded = load_reference_map(broken)
    assert not loaded.available
    assert loaded.image is None
    assert "could not be read" in loaded.error


def test_directory_instead_of_image_reports_error(tmp_path: Path) -> None:
    loaded = load_reference_map(tmp_path)
    assert not loaded.available
    assert "not a file" in loaded.error


# ---------------------------------------------------------------------------
# Projection
# ---------------------------------------------------------------------------

def test_projection_is_uniform_and_invertible() -> None:
    projection = MapProjection(1536, 1024)
    origin = projection.to_map(0, 0)
    east = projection.to_map(100, 0)
    south = projection.to_map(0, 100)
    # The same logical distance maps to the same length in x and y (uniform scale).
    assert math.isclose((east[0] - origin[0]) / 100.0,
                        (south[1] - origin[1]) / 100.0, rel_tol=1e-9)
    for x, y in ((0, 0), (100, 70), (930, 90), (500, 350)):
        mx, my = projection.to_map(x, y)
        back = projection.to_logical(mx, my)
        assert back == pytest.approx((x, y), abs=1e-9)
    assert math.isclose(projection.km_px(), PIXELS_PER_KM * projection.scale)


def test_all_graph_vertices_project_inside_image_and_below_top_cards() -> None:
    graph = build_city_graph()
    loaded = load_reference_map()
    projection = projection_for(loaded)
    top_band = TOP_CARD_RESERVE_RATIO * loaded.height
    for vertex in graph.vertices:
        mx, my = projection.to_map(vertex.x, vertex.y)
        assert 0.0 < mx < loaded.width
        assert top_band <= my < loaded.height
    # No intersection is covered by the two live top cards at the default view.
    assert projection.offset_y >= top_band


def test_projection_keeps_graph_aspect_ratio() -> None:
    projection = MapProjection(1536, 1024)
    p0 = projection.to_map(0, 0)
    p1 = projection.to_map(1000, 700)
    assert math.isclose((p1[0] - p0[0]) / (p1[1] - p0[1]), 1000 / 700, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# Traffic colours
# ---------------------------------------------------------------------------

def test_traffic_levels_and_colours_follow_thresholds() -> None:
    assert traffic_level(1.0) == "low" == traffic_level(1.25)
    assert traffic_color(1.25).name().lower() == TRAFFIC_LOW
    assert traffic_level(1.26) == "medium" == traffic_level(1.60)
    assert traffic_color(1.60).name().lower() == TRAFFIC_MEDIUM
    assert traffic_level(1.61) == "high"
    assert traffic_color(1.61).name().lower() == TRAFFIC_HIGH


def test_colours_change_when_the_traffic_period_changes() -> None:
    graph = build_city_graph()
    high_by_period: dict[Period, int] = {}
    for period in Period:
        graph.set_active_period(period)
        levels = [traffic_level(street.coefficient(period)) for street in graph.streets]
        high_by_period[period] = levels.count("high")
        # The simulated edge weights use the same coefficient that colours the road.
        for street in graph.streets:
            if street.one_way:
                edge_weight = graph.travel_time(street.start, street.end, period)
            else:
                edge_weight = graph.travel_time(street.end, street.start, period)
            expected = street.travel_time(period)
            assert edge_weight == pytest.approx(expected)
    assert high_by_period[Period.MORNING] > high_by_period[Period.AFTERNOON] > 0
    assert high_by_period[Period.NIGHT] == 0  # all night coefficients are <= 1.15
    # A concrete street changes colour between morning and afternoon.
    graph.set_active_period(Period.MORNING)
    assert traffic_level(graph.street("S04").coefficient(Period.MORNING)) == "high"
    graph.set_active_period(Period.AFTERNOON)
    assert traffic_level(graph.street("S04").coefficient(Period.AFTERNOON)) == "medium"
    assert traffic_color(graph.street("S04").coefficient(Period.MORNING)) != \
        traffic_color(graph.street("S04").coefficient(Period.AFTERNOON))


def test_average_coefficients_match_the_graph() -> None:
    graph = build_city_graph()
    for period in Period:
        expected = sum(s.coefficient(period) for s in graph.streets) / len(graph.streets)
        assert average_coefficient(graph, period) == pytest.approx(expected)
        assert graph.min_traffic_coefficient <= average_coefficient(graph, period)


# ---------------------------------------------------------------------------
# Streets, one-way arrows, summary
# ---------------------------------------------------------------------------

def test_chevron_points_in_the_driving_direction() -> None:
    tip, left, right = chevron_points(0.0, 0.0, 100.0, 0.0, 0.5, 10.0)
    assert tip[0] > 50.0  # tip points towards the end vertex
    assert left[0] < tip[0] and right[0] < tip[0]
    assert left[1] > 0.0 > right[1]


def test_one_way_arrows_exist_only_for_one_way_streets() -> None:
    graph = build_city_graph()
    projection = MapProjection(1536, 1024)
    one_way_ids = []
    for street in graph.streets:
        arrows = one_way_arrows(projection, graph, street)
        if street.one_way:
            one_way_ids.append(street.street_id)
            assert len(arrows) == 2
            start = graph.vertex(street.start)
            end = graph.vertex(street.end)
            ax, ay = projection.to_map(start.x, start.y)
            bx, by = projection.to_map(end.x, end.y)
            dx, dy = bx - ax, by - ay
            for tip, left, right in arrows:
                # Projecting tip and wings on the driving axis: wings behind tip.
                tip_along = (tip[0] - ax) * dx + (tip[1] - ay) * dy
                wing_along = (left[0] - ax) * dx + (left[1] - ay) * dy
                assert tip_along > wing_along
        else:
            assert arrows == []
    assert len(one_way_ids) == 9 == graph.one_way_street_count


def test_street_label_shows_id_direction_and_length() -> None:
    graph = build_city_graph()
    one_way = graph.street("S06")
    two_way = graph.street("S01")
    assert street_label(one_way) == f"S06 → {one_way.length_km:.2f} km"
    assert street_label(two_way) == f"S01 ↔ {two_way.length_km:.2f} km"


def test_graph_summary_uses_real_graph_counts() -> None:
    graph = build_city_graph()
    summary = graph_summary(graph)
    assert summary["vertices"] == graph.vertex_count == 24
    assert summary["streets"] == graph.street_count == 36
    assert summary["directed_edges"] == graph.directed_edge_count == 63
    assert summary["two_way"] == graph.bidirectional_street_count == 27
    assert summary["one_way"] == graph.one_way_street_count == 9
    assert summary["bridges"] == 3
    assert summary["total_length_km"] == pytest.approx(
        round(sum(s.length_km for s in graph.streets), 2))


# ---------------------------------------------------------------------------
# Order task markers
# ---------------------------------------------------------------------------

def test_task_markers_classify_waiting_pending_active_and_completed() -> None:
    orders = [
        Order("O001", "W1", "E11", 0.0, status=OrderStatus.WAITING),
        Order("O002", "W2", "E9", 0.0, status=OrderStatus.ASSIGNED, assigned_courier="C1"),
        Order("O003", "W11", "E2", 0.0, status=OrderStatus.PICKED_UP, assigned_courier="C2"),
        Order("O004", "W6", "E3", 0.0, status=OrderStatus.DELIVERED, assigned_courier="C3"),
    ]
    markers = order_task_markers(orders)
    by_order: dict[str, list[TaskMarker]] = {}
    for marker in markers:
        by_order.setdefault(marker.order_id, []).append(marker)

    assert [(m.kind, m.state, m.vertex) for m in by_order["O001"]] == [
        ("pickup", "waiting", "W1"), ("delivery", "waiting", "E11")]
    assert [(m.kind, m.state, m.vertex) for m in by_order["O002"]] == [
        ("pickup", "pending", "W2"), ("delivery", "pending", "E9")]
    # A picked-up parcel has no pickup marker left, only the active delivery.
    assert [(m.kind, m.state, m.vertex) for m in by_order["O003"]] == [
        ("delivery", "active", "E2")]
    assert [(m.kind, m.state, m.vertex) for m in by_order["O004"]] == [
        ("delivery", "completed", "E3")]


def test_task_markers_follow_a_real_order_lifecycle() -> None:
    engine = SimulationEngine(seed=2026)
    order = engine.create_order("W1", "E11")
    assert order.status is OrderStatus.ASSIGNED

    def states() -> dict[str, str]:
        return {m.kind: m.state for m in order_task_markers(engine.orders.orders.values())
                if m.order_id == order.order_id}

    assert states() == {"pickup": "pending", "delivery": "pending"}

    engine.start()
    for _ in range(400):
        engine.advance(0.25)
        if order.status is OrderStatus.PICKED_UP:
            break
    assert order.status is OrderStatus.PICKED_UP
    assert states() == {"delivery": "active"}

    for _ in range(800):
        engine.advance(0.25)
        if order.status is OrderStatus.DELIVERED:
            break
    assert order.status is OrderStatus.DELIVERED
    assert states() == {"delivery": "completed"}


def test_waiting_order_markers_when_all_couriers_are_full() -> None:
    engine = SimulationEngine(seed=2026)
    graph = engine.graph
    vertices = [v.id for v in graph.vertices]
    orders = []
    for index in range(10):
        pickup = vertices[index % len(vertices)]
        delivery = vertices[(index + 7) % len(vertices)]
        orders.append(engine.create_order(pickup, delivery))
    waiting = [o for o in orders if o.status is OrderStatus.WAITING]
    assert waiting, "with 10 orders and 9 slots at least one order must wait"
    order = waiting[0]
    markers = [m for m in order_task_markers(engine.orders.orders.values())
               if m.order_id == order.order_id]
    assert [(m.kind, m.state) for m in markers] == [
        ("pickup", "waiting"), ("delivery", "waiting")]


# ---------------------------------------------------------------------------
# Couriers: activity, position and route geometry
# ---------------------------------------------------------------------------

def test_courier_activity_labels_from_real_state() -> None:
    idle = Courier("C1", "Courier 1", "#e11d48", "W5")
    assert courier_activity(idle, {}) == ("Idle", "idle")

    assigned = Order("O001", "W1", "E11", 0.0, status=OrderStatus.ASSIGNED,
                     assigned_courier="C1")
    picked = Order("O002", "W2", "E9", 0.0, status=OrderStatus.PICKED_UP,
                   assigned_courier="C1")
    orders = {"O001": assigned, "O002": picked}

    serving = Courier("C1", "Courier 1", "#e11d48", "W5", status=CourierStatus.IDLE,
                      active_orders=["O001"])
    assert courier_activity(serving, orders) == ("At stop", "serving")

    moving_empty = Courier("C1", "Courier 1", "#e11d48", "W5", status=CourierStatus.MOVING,
                           active_orders=["O001"], moving_from="W5", moving_to="W9")
    assert courier_activity(moving_empty, orders) == ("To pickup", "moving")

    moving_loaded = Courier("C1", "Courier 1", "#e11d48", "W5", status=CourierStatus.MOVING,
                            active_orders=["O001", "O002"], moving_from="W5", moving_to="W9")
    assert courier_activity(moving_loaded, orders) == ("Delivering", "delivering")


def test_courier_display_position_follows_movement_and_projection() -> None:
    engine = SimulationEngine(seed=2026)
    engine.create_order("W1", "E11")
    engine.create_order("W11", "E2")
    engine.start()
    projection = projection_for(load_reference_map())

    # Advance until at least one courier is driving along an edge.
    for _ in range(200):
        engine.advance(0.25)
        if any(c.is_moving for c in engine.couriers):
            break
    moving = [c for c in engine.couriers if c.is_moving]
    assert moving
    courier = moving[0]
    x0, y0 = courier_display_position(projection, engine.graph, courier)
    px, py = courier.position_px(engine.graph)
    assert (x0, y0) == pytest.approx(projection.to_map(px, py))

    # Progress on the edge moves the displayed courier.
    before_progress = courier.edge_progress
    engine.advance(0.5)
    after_progress = courier.edge_progress
    if courier.is_moving and after_progress > before_progress:
        x1, y1 = courier_display_position(projection, engine.graph, courier)
        assert (x1, y1) != pytest.approx((x0, y0))
    # In any case the position stays inside the reference image frame.
    for c in engine.couriers:
        mx, my = courier_display_position(projection, engine.graph, c)
        assert 0.0 < mx < projection.image_width
        assert 0.0 < my < projection.image_height


def test_route_geometry_matches_planned_paths_and_stops() -> None:
    engine = SimulationEngine(seed=2026)
    engine.create_order("W1", "E11")
    engine.create_order("W2", "E9")
    engine.create_order("W6", "E3")
    engine.start()
    engine.advance(4.0)
    projection = projection_for(load_reference_map())
    graph = engine.graph

    def projected(vertex_id: str) -> tuple[float, float]:
        vertex = graph.vertex(vertex_id)
        return projection.to_map(vertex.x, vertex.y)

    checked = 0
    for courier in engine.couriers:
        if not courier.route:
            continue
        checked += 1
        geometry = courier_route_geometry(projection, graph, courier)
        assert len(geometry.stops) == len(courier.route)
        for (sx, sy, stop), plan_stop in zip(geometry.stops, courier.route):
            assert stop == plan_stop
            assert (sx, sy) == pytest.approx(projected(stop.vertex))

        # Every planned path is a chain of real drivable graph edges.
        for index, leg in enumerate(courier.plan_paths):
            for u, v in zip(leg, leg[1:]):
                assert graph.has_edge(u, v)
            if index > 0:
                # Each later leg starts where the previous leg ends.
                assert leg[0] == courier.plan_paths[index - 1][-1]
            assert leg[-1] == courier.route[index].vertex

        # Later legs are the dashed future polylines, vertex for vertex.
        assert len(geometry.future) == max(0, len(courier.plan_paths) - 1)
        for future_leg, planned_path in zip(geometry.future, courier.plan_paths[1:]):
            assert list(future_leg) == [projected(v) for v in planned_path]

        if courier.is_moving and courier.moving_from and courier.moving_to:
            assert geometry.active[0] == pytest.approx(
                courier_display_position(projection, graph, courier))
            assert geometry.active[-1] == pytest.approx(projected(courier.route[0].vertex))
        elif courier.plan_paths:
            assert list(geometry.active) == [projected(v) for v in courier.plan_paths[0]]
            assert geometry.active[-1] == pytest.approx(projected(courier.route[0].vertex))
    assert checked >= 1


def test_route_stop_summary_text() -> None:
    empty = Courier("C1", "Courier 1", "#e11d48", "W5")
    assert route_stop_summary(empty) == "No remaining stops"
    loaded = Courier("C1", "Courier 1", "#e11d48", "W5",
                     route=[Stop("O001", "pickup", "W1"), Stop("O001", "delivery", "E11")])
    assert route_stop_summary(loaded) == "Pickup O001 @ W1 → Delivery O001 @ E11"
