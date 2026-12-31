"""Main desktop window of the Intelligent Urban Courier Delivery System.

The window is a thin presentation layer over :class:`SimulationEngine`:

* the city map (``CityMapView``) fills the centre and is drawn over the
  reference city map image,
* a control card drives the simulation (start, pause, resume, reset, speed,
  optimizer, clock jump and quick traffic-period jumps),
* tabs show courier status, orders (creation + management), the Algorithm Lab
  and statistics,
* an event log and a status bar complete the window.

No routing, assignment or movement logic lives here: every value is read from
the engine or from the pure display helpers in
:mod:`courier_system.gui.reference_map`.
"""

from __future__ import annotations

import html
import sys
import time

from PySide6.QtCore import Qt, QSignalBlocker, QTime, QTimer
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from ..city_graph import Period
from ..order import OrderStatus
from ..order_manager import OrderError
from ..simulation_engine import SimulationEngine
from ..traffic_manager import format_clock, format_duration, format_timestamp
from .algorithm_lab import AlgorithmLabWidget
from .map_view import CityMapView
from .reference_map import courier_activity, route_stop_summary
from .theme import APP_STYLESHEET, LOG_KIND_COLORS, build_light_palette, repolish

HINT_TEXT = ("Click a courier, road, vertex or order for details · "
             "Wheel: zoom · Drag: pan · Double-click: reset view")

SPEED_OPTIONS: tuple[tuple[str, float], ...] = (
    ("1 min/s", 1.0),
    ("5 min/s", 5.0),
    ("10 min/s", 10.0),
    ("30 min/s", 30.0),
    ("60 min/s", 60.0),
    ("120 min/s", 120.0),
)

PERIOD_BADGE_TEXT = {
    Period.MORNING: "MORNING · 07:00–11:00",
    Period.AFTERNOON: "AFTERNOON · 11:00–18:00",
    Period.NIGHT: "NIGHT · 18:00–07:00",
}

QUICK_PERIODS: tuple[tuple[Period, str, int], ...] = (
    (Period.MORNING, "Morning 07:00", 7),
    (Period.AFTERNOON, "Afternoon 11:00", 11),
    (Period.NIGHT, "Night 18:00", 18),
)

_ORDER_ROW_COLORS = {
    OrderStatus.WAITING: QColor("#fff7ed"),
    OrderStatus.ASSIGNED: QColor("#eff6ff"),
    OrderStatus.PICKED_UP: QColor("#f0fdfa"),
    OrderStatus.DELIVERED: QColor("#f0fdf4"),
}

_ORDER_COLUMNS = ["Order", "Route", "Status", "Courier", "Created", "Done"]


def _set_label(label: QLabel, text: str) -> None:
    if label.text() != text:
        label.setText(text)


def _set_badge(label: QLabel, text: str, state: str) -> None:
    if label.text() != text:
        label.setText(text)
    if label.property("state") != state:
        label.setProperty("state", state)
        repolish(label)


class MainWindow(QMainWindow):
    """Desktop application window connected to :class:`SimulationEngine`."""

    def __init__(self, engine: SimulationEngine | None = None) -> None:
        super().__init__()
        self.engine = engine if engine is not None else SimulationEngine()
        self.graph = self.engine.graph

        self._speed = 5.0
        self._selected_order_id: str | None = None
        self._selected_courier_id: str | None = None
        self._selected_street_id: str | None = None
        self._selected_vertex_id: str | None = None

        self._last_tick = time.perf_counter()
        self._last_dashboard = 0.0

        self.setWindowTitle("Intelligent Urban Courier Delivery System")
        self.resize(1280, 720)
        self.setMinimumSize(1024, 640)

        self._build_ui()
        self._connect_signals()
        self._refresh_dashboard()
        self.log_view.appendHtml(
            '<span style="color:#94a3b8;">Simulation ready at Day 1 07:00 (Morning). '
            'Press <b>Start</b> to run, or create an order first.</span>')

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._on_timer)
        self._timer.start()

    # ==================================================================
    # UI construction
    # ==================================================================
    @staticmethod
    def _section_title(text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "sectionTitle")
        return label

    def _wrap_scroll(self, content: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(content)
        return area

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_header())

        content = QWidget()
        content.setObjectName("content")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 10, 12, 10)
        content_layout.setSpacing(0)

        self.work_splitter = QSplitter(Qt.Vertical)
        self.work_splitter.setHandleWidth(8)
        self.work_splitter.setChildrenCollapsible(False)

        self.body_splitter = QSplitter(Qt.Horizontal)
        self.body_splitter.setObjectName("body")
        self.body_splitter.setHandleWidth(8)
        self.body_splitter.setChildrenCollapsible(False)
        self.body_splitter.addWidget(self._build_map_panel())
        self.body_splitter.addWidget(self._build_side_panel())
        self.body_splitter.setStretchFactor(0, 1)
        self.body_splitter.setStretchFactor(1, 0)
        self.body_splitter.setSizes([820, 440])
        self.body_splitter.setMinimumHeight(360)

        self.work_splitter.addWidget(self.body_splitter)
        self.work_splitter.addWidget(self._build_log_panel())
        self.work_splitter.setStretchFactor(0, 1)
        self.work_splitter.setStretchFactor(1, 0)
        self.work_splitter.setSizes([820, 112])

        content_layout.addWidget(self.work_splitter, 1)
        root_layout.addWidget(content, 1)

        status = self.statusBar()
        status.setSizeGripEnabled(False)
        self.state_badge = QLabel("● Ready")
        self.state_badge.setProperty("role", "badge")
        self.state_badge.setProperty("state", "ready")
        status.addPermanentWidget(self.state_badge)
        status.showMessage("Ready. Press Start to begin the simulation.")

    # -- header ---------------------------------------------------------
    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("appHeader")
        header.setFixedHeight(66)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 8, 20, 8)
        layout.setSpacing(12)

        logo = QLabel("IU")
        logo.setObjectName("appLogo")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        layout.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        title = QLabel("Intelligent Urban Courier Delivery System")
        title.setObjectName("appTitle")
        subtitle = QLabel(
            "AI dispatch · A* routing · exact pickup-and-delivery planning · live traffic")
        subtitle.setObjectName("appSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        layout.addLayout(titles)
        layout.addStretch(1)

        clock_box = QVBoxLayout()
        clock_box.setSpacing(2)
        self.clock_label = QLabel("Day 1 · 07:00")
        self.clock_label.setObjectName("clockLabel")
        self.clock_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.period_badge = QLabel(PERIOD_BADGE_TEXT[Period.MORNING])
        self.period_badge.setObjectName("periodBadge")
        self.period_badge.setProperty("period", "morning")
        self.period_badge.setAlignment(Qt.AlignCenter)
        clock_box.addWidget(self.clock_label)
        clock_box.addWidget(self.period_badge, 0, Qt.AlignRight)
        layout.addLayout(clock_box)
        return header

    # -- map panel ------------------------------------------------------
    def _build_map_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("mapCard")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        self.map_view = CityMapView(self.engine)
        layout.addWidget(self.map_view, 1)

        footer = QFrame()
        footer.setObjectName("mapFooter")
        footer.setFixedHeight(38)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(12, 3, 12, 3)
        fl.setSpacing(10)
        self.info_label = QLabel(HINT_TEXT)
        self.info_label.setObjectName("infoLabel")
        self.info_label.setToolTip(HINT_TEXT)
        self.info_label.setMinimumWidth(80)
        self.info_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        fl.addWidget(self.info_label, 1)

        self.traffic_chk = QCheckBox("Traffic")
        self.traffic_chk.setChecked(True)
        self.traffic_chk.setToolTip("Colour roads by the traffic coefficient of the active period")
        self.labels_chk = QCheckBox("Street labels")
        self.labels_chk.setChecked(True)
        self.labels_chk.setToolTip("Show street ID, direction symbol, length and traffic dot on roads")
        self.markers_chk = QCheckBox("Orders")
        self.markers_chk.setChecked(True)
        self.markers_chk.setToolTip("Show pickup and delivery markers of orders")
        self.routes_chk = QCheckBox("Routes")
        self.routes_chk.setChecked(True)
        self.routes_chk.setToolTip("Show planned and active courier routes")
        fl.addWidget(self.traffic_chk)
        fl.addWidget(self.labels_chk)
        fl.addWidget(self.markers_chk)
        fl.addWidget(self.routes_chk)
        layout.addWidget(footer)
        return panel

    # -- side panel -----------------------------------------------------
    def _build_side_panel(self) -> QWidget:
        side = QWidget()
        side.setObjectName("sidePanel")
        side.setMinimumWidth(430)
        side.setMaximumWidth(520)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        layout.addWidget(self._build_controls_card())

        self.tabs = QTabWidget()
        self.tabs.setObjectName("sideTabs")
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._wrap_scroll(self._build_couriers_tab()), "Couriers")
        self.tabs.addTab(self._build_orders_tab(), "Orders")
        self.algorithm_lab = AlgorithmLabWidget(self.engine)
        self.tabs.addTab(self._wrap_scroll(self.algorithm_lab), "Algorithms")
        self.tabs.addTab(self._wrap_scroll(self._build_stats_tab()), "Statistics")
        layout.addWidget(self.tabs, 1)
        return side

    def _build_controls_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 11)
        v.setSpacing(8)
        v.addWidget(self._section_title("SIMULATION CONTROL"))

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("startButton")
        self.start_btn.setToolTip("Start the simulation clock")
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setToolTip("Freeze the simulation (the clock and couriers stop)")
        self.resume_btn = QPushButton("Resume")
        self.resume_btn.setObjectName("resumeButton")
        self.resume_btn.setToolTip("Continue a paused simulation")
        self.reset_btn = QPushButton("Reset")
        self.reset_btn.setObjectName("resetButton")
        self.reset_btn.setToolTip("Restore the initial state (orders, couriers, clock, statistics)")
        for btn in (self.start_btn, self.pause_btn, self.resume_btn, self.reset_btn):
            btn.setCursor(Qt.PointingHandCursor)
            row1.addWidget(btn, 1)
        v.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        speed_label = QLabel("Speed")
        speed_label.setToolTip("Simulation speed in simulated minutes per real second")
        row2.addWidget(speed_label)
        self.speed_combo = QComboBox()
        for text, value in SPEED_OPTIONS:
            self.speed_combo.addItem(text, value)
        self.speed_combo.setCurrentIndex(1)  # 5 min/s
        self.speed_combo.setToolTip("Simulation speed in simulated minutes per real second")
        row2.addWidget(self.speed_combo, 1)
        row2.addSpacing(4)
        row2.addWidget(QLabel("Optimizer"))
        self.optimizer_combo = QComboBox()
        self.optimizer_combo.addItem("Exact DP (optimal)", "exact")
        self.optimizer_combo.addItem("Simulated Annealing", "sa")
        self.optimizer_combo.setToolTip(
            "Method used to sequence pickups and deliveries for multi-order routes")
        row2.addWidget(self.optimizer_combo, 1)
        v.addLayout(row2)

        row3 = QHBoxLayout()
        row3.setSpacing(6)
        jump_label = QLabel("Jump to")
        jump_label.setToolTip("Advance the simulation to this clock time (next occurrence); "
                              "works while paused too")
        row3.addWidget(jump_label)
        self.jump_time = QTimeEdit(QTime(12, 0))
        self.jump_time.setDisplayFormat("HH:mm")
        self.jump_time.setFixedWidth(68)
        row3.addWidget(self.jump_time)
        self.jump_btn = QPushButton("Advance")
        self.jump_btn.setToolTip("Advance the simulation clock to the selected time")
        self.jump_btn.setCursor(Qt.PointingHandCursor)
        row3.addWidget(self.jump_btn)
        row3.addStretch(1)
        self.reset_view_btn = QPushButton("Reset view")
        self.reset_view_btn.setToolTip("Reset map zoom and pan")
        self.reset_view_btn.setCursor(Qt.PointingHandCursor)
        row3.addWidget(self.reset_view_btn)
        v.addLayout(row3)

        row4 = QHBoxLayout()
        row4.setSpacing(6)
        traffic_label = QLabel("Traffic")
        traffic_label.setToolTip("Advance the clock to the start of a traffic period")
        row4.addWidget(traffic_label)
        self._period_buttons: dict[Period, QPushButton] = {}
        for period, text, _hour in QUICK_PERIODS:
            btn = QPushButton(text)
            btn.setObjectName("periodButton")
            btn.setProperty("active", "false")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(f"Advance the clock to the start of the {period.value} period")
            btn.clicked.connect(
                lambda checked=False, p=period: self._on_quick_period(p))
            self._period_buttons[period] = btn
            row4.addWidget(btn, 1)
        v.addLayout(row4)
        return card

    def _fill_vertex_combo(self, combo: QComboBox) -> None:
        for vertex in self.graph.vertices:
            combo.addItem(f"{vertex.id} · {vertex.name}", vertex.id)
            idx = combo.count() - 1
            combo.setItemData(idx, f"{vertex.name} ({vertex.district})", Qt.ToolTipRole)

    # -- orders tab -----------------------------------------------------
    def _build_orders_tab(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 6, 2, 6)
        layout.setSpacing(8)

        card = QFrame()
        card.setObjectName("card")
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 11)
        v.setSpacing(7)
        v.addWidget(self._section_title("NEW ORDER"))

        self.pickup_combo = QComboBox()
        self.delivery_combo = QComboBox()
        self._fill_vertex_combo(self.pickup_combo)
        self._fill_vertex_combo(self.delivery_combo)
        self.pickup_combo.setCurrentIndex(self.pickup_combo.findData("W1"))
        self.delivery_combo.setCurrentIndex(self.delivery_combo.findData("E11"))

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        row1.addWidget(QLabel("Pickup"))
        row1.addWidget(self.pickup_combo, 1)
        v.addLayout(row1)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        row2.addWidget(QLabel("Delivery"))
        row2.addWidget(self.delivery_combo, 1)
        v.addLayout(row2)

        row_buttons = QHBoxLayout()
        row_buttons.setSpacing(6)
        self.create_btn = QPushButton("Create order")
        self.create_btn.setObjectName("createButton")
        self.create_btn.setCursor(Qt.PointingHandCursor)
        self.create_btn.setToolTip("Create a new order and assign it to the best courier")
        self.random_btn = QPushButton("Random order")
        self.random_btn.setCursor(Qt.PointingHandCursor)
        self.random_btn.setToolTip("Create one random order (seeded, reproducible)")
        row_buttons.addWidget(self.create_btn)
        row_buttons.addWidget(self.random_btn)
        v.addLayout(row_buttons)

        row_auto = QHBoxLayout()
        row_auto.setSpacing(6)
        self.auto_chk = QCheckBox("Auto-generate")
        self.auto_chk.setToolTip("Continuously create random orders (seeded)")
        row_auto.addWidget(self.auto_chk)
        row_auto.addWidget(QLabel("every"))
        self.auto_spin = QSpinBox()
        self.auto_spin.setRange(5, 120)
        self.auto_spin.setSingleStep(5)
        self.auto_spin.setValue(15)
        self.auto_spin.setSuffix(" sim-min")
        self.auto_spin.setFixedWidth(98)
        row_auto.addWidget(self.auto_spin)
        row_auto.addStretch(1)
        v.addLayout(row_auto)
        layout.addWidget(card)

        self.orders_count_label = QLabel("Waiting 0 · Active 0 · Delivered 0")
        self.orders_count_label.setProperty("role", "cardText")
        self.orders_count_label.setTextFormat(Qt.RichText)
        layout.addWidget(self.orders_count_label)

        self.orders_table = QTableWidget(0, len(_ORDER_COLUMNS))
        self.orders_table.setHorizontalHeaderLabels(_ORDER_COLUMNS)
        self.orders_table.verticalHeader().setVisible(False)
        self.orders_table.verticalHeader().setDefaultSectionSize(24)
        self.orders_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.orders_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.orders_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.orders_table.setShowGrid(False)
        self.orders_table.setWordWrap(False)
        self.orders_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        header = self.orders_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setMinimumSectionSize(36)
        header.setDefaultAlignment(Qt.AlignCenter)
        self.orders_table.setToolTip(
            "Select an order to highlight its pickup/delivery markers on the map")
        layout.addWidget(self.orders_table, 1)
        return content

    # -- couriers tab ---------------------------------------------------
    def _build_couriers_tab(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 6, 2, 8)
        layout.setSpacing(9)
        hint = QLabel("Click a courier on the map or press a card button to highlight its route. "
                      "The badge shows active orders / capacity; pips show free slots.")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self._courier_widgets: dict[str, dict] = {}
        for courier in self.engine.couriers:
            card = QFrame()
            card.setObjectName("courierCard")
            card.setProperty("selected", "false")
            v = QVBoxLayout(card)
            v.setContentsMargins(12, 10, 12, 10)
            v.setSpacing(7)

            top = QHBoxLayout()
            top.setSpacing(9)
            avatar = QLabel(courier.courier_id)
            avatar.setObjectName("courierAvatar")
            avatar.setFixedSize(34, 34)
            avatar.setAlignment(Qt.AlignCenter)
            avatar.setStyleSheet(
                f"background: {courier.color}; color: #ffffff; "
                "border-radius: 17px; font-size: 12px; font-weight: 800;")
            top.addWidget(avatar)

            titles = QVBoxLayout()
            titles.setSpacing(1)
            name = QLabel(courier.name)
            name.setProperty("role", "cardTitle")
            loc = QLabel("Location: —")
            loc.setProperty("role", "cardText")
            loc.setWordWrap(True)
            titles.addWidget(name)
            titles.addWidget(loc)
            top.addLayout(titles, 1)

            badge = QLabel("Idle")
            badge.setProperty("role", "badge")
            badge.setProperty("state", "idle")
            top.addWidget(badge, 0, Qt.AlignTop)
            v.addLayout(top)

            cap_row = QHBoxLayout()
            cap_row.setSpacing(8)
            pips = QLabel("")
            pips.setTextFormat(Qt.RichText)
            cap_row.addWidget(pips)
            cap = QLabel("Orders: 0/3")
            cap.setProperty("role", "cardText")
            cap_row.addWidget(cap)
            cap_row.addStretch(1)
            v.addLayout(cap_row)

            stats = QLabel("Completed: 0")
            stats.setProperty("role", "muted")
            stats.setWordWrap(True)
            v.addWidget(stats)

            route = QLabel("Route: no remaining stops")
            route.setProperty("role", "routeText")
            route.setWordWrap(True)
            v.addWidget(route)

            btn_row = QHBoxLayout()
            btn_row.addStretch(1)
            btn = QPushButton("Highlight route")
            btn.setObjectName("linkButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, cid=courier.courier_id: self._on_card_highlight(cid))
            btn_row.addWidget(btn)
            v.addLayout(btn_row)

            layout.addWidget(card)
            self._courier_widgets[courier.courier_id] = {
                "card": card, "avatar": avatar, "badge": badge, "location": loc,
                "pips": pips, "capacity": cap, "stats": stats, "route": route, "button": btn,
            }
        layout.addStretch(1)
        return content

    # -- statistics tab -------------------------------------------------
    def _build_stats_tab(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 6, 2, 8)
        layout.setSpacing(8)

        captions = (
            ("total", "Total orders"),
            ("completed", "Completed"),
            ("active", "Active"),
            ("pending", "Pending"),
            ("avg_time", "Avg delivery time"),
            ("distance", "Distance travelled"),
            ("utilization", "Courier utilisation"),
            ("elapsed", "Simulated time"),
        )
        grid = QGridLayout()
        grid.setSpacing(8)
        self._stat_values: dict[str, QLabel] = {}
        for index, (key, caption) in enumerate(captions):
            frame = QFrame()
            frame.setObjectName("statCard")
            frame.setMinimumHeight(56)
            v = QVBoxLayout(frame)
            v.setContentsMargins(10, 5, 10, 6)
            v.setSpacing(0)
            value = QLabel("—")
            value.setProperty("role", "statValue")
            cap = QLabel(caption)
            cap.setProperty("role", "statCaption")
            cap.setWordWrap(True)
            v.addWidget(value)
            v.addWidget(cap)
            grid.addWidget(frame, index // 2, index % 2)
            self._stat_values[key] = value
        layout.addLayout(grid)

        layout.addWidget(self._section_title("COURIER PERFORMANCE"))
        stats_columns = ["Courier", "Status", "Active", "Load", "Done", "km", "Util"]
        self.stats_courier_table = QTableWidget(len(self.engine.couriers), len(stats_columns))
        self.stats_courier_table.setHorizontalHeaderLabels(stats_columns)
        self.stats_courier_table.verticalHeader().setVisible(False)
        self.stats_courier_table.verticalHeader().setDefaultSectionSize(24)
        self.stats_courier_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.stats_courier_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.stats_courier_table.setFocusPolicy(Qt.NoFocus)
        self.stats_courier_table.setShowGrid(False)
        self.stats_courier_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.stats_courier_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.stats_courier_table.horizontalHeader().setMinimumSectionSize(32)
        self.stats_courier_table.setFixedHeight(len(self.engine.couriers) * 24 + 30)
        layout.addWidget(self.stats_courier_table)

        algo_card = QFrame()
        algo_card.setObjectName("card")
        av = QVBoxLayout(algo_card)
        av.setContentsMargins(12, 10, 12, 11)
        av.setSpacing(4)
        av.addWidget(self._section_title("ALGORITHM PERFORMANCE"))
        self.algo_label = QLabel("—")
        self.algo_label.setProperty("role", "cardText")
        self.algo_label.setWordWrap(True)
        self.algo_label.setTextFormat(Qt.RichText)
        av.addWidget(self.algo_label)
        layout.addWidget(algo_card)
        layout.addStretch(1)
        return content

    # -- event log ------------------------------------------------------
    def _build_log_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("logCard")
        panel.setMinimumHeight(92)
        panel.setMaximumHeight(240)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setStyleSheet("background: transparent;")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(14, 7, 14, 2)
        hl.setSpacing(8)
        title = QLabel("EVENT LOG")
        title.setObjectName("logTitle")
        hl.addWidget(title)
        hl.addStretch(1)
        hint = QLabel("simulation time · newest at bottom")
        hint.setObjectName("logHint")
        hl.addWidget(hint)
        layout.addWidget(header)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(400)
        layout.addWidget(self.log_view, 1)
        return panel

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        QTimer.singleShot(0, self._apply_info_elide)

    # ==================================================================
    # Signals
    # ==================================================================
    def _connect_signals(self) -> None:
        self.start_btn.clicked.connect(self._on_start)
        self.pause_btn.clicked.connect(self._on_pause)
        self.resume_btn.clicked.connect(self._on_resume)
        self.reset_btn.clicked.connect(self._on_reset)

        self.speed_combo.currentIndexChanged.connect(self._on_speed_changed)
        self.optimizer_combo.currentIndexChanged.connect(self._on_optimizer_changed)
        self.jump_btn.clicked.connect(self._on_jump)
        self.reset_view_btn.clicked.connect(self.map_view.reset_view)

        self.create_btn.clicked.connect(self._on_create_order)
        self.random_btn.clicked.connect(self._on_random_order)
        self.auto_chk.toggled.connect(self._on_auto_toggled)
        self.auto_spin.valueChanged.connect(self._on_auto_interval_changed)

        self.traffic_chk.toggled.connect(self._on_traffic_toggled)
        self.labels_chk.toggled.connect(self._on_labels_toggled)
        self.markers_chk.toggled.connect(self._on_markers_toggled)
        self.routes_chk.toggled.connect(self._on_routes_toggled)
        self.orders_table.itemSelectionChanged.connect(self._on_order_selection_changed)

        self.map_view.streetSelected.connect(self._on_street_selected)
        self.map_view.courierSelected.connect(self._on_courier_selected)
        self.map_view.vertexSelected.connect(self._on_vertex_selected)
        self.map_view.orderSelected.connect(self._on_map_order_selected)
        self.map_view.hoverInfo.connect(self._on_hover_info)

    # ==================================================================
    # Simulation control handlers
    # ==================================================================
    def _on_start(self) -> None:
        if self.engine.start():
            self._drain_events()
            self._refresh_dashboard()
        self.map_view.setFocus()

    def _on_pause(self) -> None:
        self.engine.pause()
        self._drain_events()
        self._refresh_dashboard()

    def _on_resume(self) -> None:
        self.engine.resume()
        self._drain_events()
        self._refresh_dashboard()

    def _on_reset(self) -> None:
        self.engine.reset()
        self.log_view.clear()
        self._selected_order_id = None
        self._selected_courier_id = None
        self._selected_street_id = None
        self._selected_vertex_id = None
        with QSignalBlocker(self.auto_chk):
            self.auto_chk.setChecked(False)
        self.orders_table.blockSignals(True)
        self.orders_table.clearSelection()
        self.orders_table.blockSignals(False)
        self._apply_map_selection()
        self._drain_events()
        self._refresh_dashboard()
        self.map_view.update()
        self.statusBar().showMessage("Simulation reset. Ready at Day 1 07:00.", 4000)

    def _on_speed_changed(self) -> None:
        value = self.speed_combo.currentData()
        if value is not None:
            self._speed = float(value)

    def _on_optimizer_changed(self) -> None:
        method = self.optimizer_combo.currentData()
        if method and method != self.engine.optimizer_method:
            self.engine.set_optimizer_method(method)
            self._drain_events()
            self._refresh_dashboard()

    def _advance_clock_to(self, hour: int, minute: int) -> float:
        try:
            delta = self.engine.advance_to_clock(hour, minute)
        except (ValueError, OrderError) as exc:  # pragma: no cover - defensive
            QMessageBox.warning(self, "Cannot jump", str(exc))
            return 0.0
        self._drain_events()
        if delta <= 0:
            self.statusBar().showMessage(
                f"The clock already shows {hour:02d}:{minute:02d}.", 3000)
        else:
            self.statusBar().showMessage(
                f"Advanced {delta:.0f} simulation minutes to {self.clock_label_text()}.", 4000)
        self._refresh_dashboard()
        self.map_view.update()
        return delta

    def _on_jump(self) -> None:
        qt = self.jump_time.time()
        self._advance_clock_to(qt.hour(), qt.minute())

    def _on_quick_period(self, period: Period) -> None:
        hour = {Period.MORNING: 7, Period.AFTERNOON: 11, Period.NIGHT: 18}[period]
        self._advance_clock_to(hour, 0)

    # ==================================================================
    # Order handlers
    # ==================================================================
    def _on_create_order(self) -> None:
        pickup = self.pickup_combo.currentData()
        delivery = self.delivery_combo.currentData()
        try:
            self.engine.create_order(pickup, delivery)
        except OrderError as exc:
            QMessageBox.warning(self, "Invalid order", str(exc))
            return
        self._drain_events()
        self._refresh_dashboard()
        self.map_view.update()

    def _on_random_order(self) -> None:
        self.engine.generate_random_orders(1)
        self._drain_events()
        self._refresh_dashboard()
        self.map_view.update()

    def _on_auto_toggled(self, checked: bool) -> None:
        try:
            self.engine.set_auto_orders(checked, float(self.auto_spin.value()))
        except ValueError as exc:  # pragma: no cover - spin range prevents this
            QMessageBox.warning(self, "Auto orders", str(exc))
            return
        self.auto_spin.setEnabled(not checked)
        self._drain_events()
        self._refresh_dashboard()

    def _on_auto_interval_changed(self, value: int) -> None:
        if self.auto_chk.isChecked():
            self.engine.set_auto_orders(True, float(value))
            self._drain_events()
            self._refresh_dashboard()

    # ==================================================================
    # Map / selection handlers
    # ==================================================================
    def _on_traffic_toggled(self, checked: bool) -> None:
        self.map_view.show_traffic_colors = checked
        self.map_view.update()

    def _on_labels_toggled(self, checked: bool) -> None:
        self.map_view.show_street_labels = checked
        self.map_view.update()

    def _on_markers_toggled(self, checked: bool) -> None:
        self.map_view.show_order_markers = checked
        self.map_view.update()

    def _on_routes_toggled(self, checked: bool) -> None:
        self.map_view.show_routes = checked
        self.map_view.update()

    def _apply_map_selection(self) -> None:
        self.map_view.selected_street_id = self._selected_street_id
        self.map_view.selected_courier_id = self._selected_courier_id
        self.map_view.selected_order_id = self._selected_order_id

    def _selection_changed(self) -> None:
        self._apply_map_selection()
        self._refresh_dashboard()
        self.map_view.update()

    def _on_street_selected(self, street_id: str) -> None:
        self._selected_street_id = street_id or None
        if street_id:
            self._selected_courier_id = None
            self._selected_vertex_id = None
        self._selection_changed()

    def _on_courier_selected(self, courier_id: str) -> None:
        if courier_id and courier_id == self._selected_courier_id:
            courier_id = ""  # clicking the selected courier again hides its route
        self._selected_courier_id = courier_id or None
        if courier_id:
            self._selected_street_id = None
            self._selected_vertex_id = None
        self._selection_changed()

    def _on_vertex_selected(self, vertex_id: str) -> None:
        self._selected_vertex_id = vertex_id or None
        if vertex_id:
            self._selected_street_id = None
            self._selected_courier_id = None
        self._selection_changed()

    def _on_map_order_selected(self, order_id: str) -> None:
        self._selected_order_id = order_id or None
        if self._selected_order_id is not None:
            self._selected_courier_id = None
            self._selected_street_id = None
            self._selected_vertex_id = None
        table = self.orders_table
        table.blockSignals(True)
        table.clearSelection()
        if self._selected_order_id is not None:
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                if item is not None and item.text() == self._selected_order_id:
                    table.selectRow(row)
                    break
        table.blockSignals(False)
        self._selection_changed()

    def _on_card_highlight(self, courier_id: str) -> None:
        if self._selected_courier_id == courier_id:
            self._selected_courier_id = None
        else:
            self._selected_courier_id = courier_id
            self._selected_street_id = None
            self._selected_vertex_id = None
            self._selected_order_id = None
            self.orders_table.blockSignals(True)
            self.orders_table.clearSelection()
            self.orders_table.blockSignals(False)
        self._selection_changed()

    def _on_order_selection_changed(self) -> None:
        items = self.orders_table.selectedItems()
        if items:
            item = self.orders_table.item(items[0].row(), 0)
            self._selected_order_id = item.text() if item is not None else None
        else:
            self._selected_order_id = None
        if self._selected_order_id is not None:
            self._selected_courier_id = None
            self._selected_street_id = None
            self._selected_vertex_id = None
            self._apply_map_selection()
            self._refresh_dashboard()
        else:
            self.map_view.selected_order_id = None
        self.map_view.update()

    def _on_hover_info(self, text: str) -> None:
        if text:
            self.statusBar().showMessage(text)
        else:
            self.statusBar().clearMessage()

    # ==================================================================
    # Timer-driven updates
    # ==================================================================
    def clock_label_text(self) -> str:
        day_part, clock_part = format_timestamp(self.engine.now).rsplit(" ", 1)
        return f"{day_part} · {clock_part}"

    def _on_timer(self) -> None:
        now = time.perf_counter()
        dt = now - self._last_tick
        self._last_tick = now
        if dt > 0.25:
            dt = 0.25
        if self.engine.running and self._speed > 0.0:
            self.engine.tick(dt, self._speed)
        self._drain_events()
        self.map_view.update()
        if now - self._last_dashboard >= 0.2:
            self._last_dashboard = now
            self._refresh_dashboard()

    def _drain_events(self) -> None:
        events = self.engine.drain_events()
        if not events:
            return
        for event in events:
            color = LOG_KIND_COLORS.get(event.kind, "#cbd5e1")
            safe = html.escape(event.message)
            self.log_view.appendHtml(
                f'<span style="color:{color};">[{format_clock(event.time)}] '
                f'<b>{event.kind.upper()}</b> {safe}</span>')
        scroll = self.log_view.verticalScrollBar()
        scroll.setValue(scroll.maximum())

    # ==================================================================
    # Dashboard refresh
    # ==================================================================
    def _refresh_dashboard(self) -> None:
        engine = self.engine

        # Header
        _set_label(self.clock_label, self.clock_label_text())
        _set_label(self.period_badge, PERIOD_BADGE_TEXT[engine.period])
        period_key = engine.period.value
        if self.period_badge.property("period") != period_key:
            self.period_badge.setProperty("period", period_key)
            repolish(self.period_badge)

        # Quick traffic-period buttons
        for period, button in self._period_buttons.items():
            flag = "true" if engine.period is period else "false"
            if button.property("active") != flag:
                button.setProperty("active", flag)
                repolish(button)

        # Control states
        self.start_btn.setEnabled(not engine.running and not engine.paused)
        self.pause_btn.setEnabled(engine.running)
        self.resume_btn.setEnabled(engine.paused and not engine.running)
        if engine.running:
            _set_badge(self.state_badge, "● Running", "running")
        elif engine.paused:
            _set_badge(self.state_badge, "● Paused", "paused")
        else:
            _set_badge(self.state_badge, "● Ready", "ready")

        if self.auto_chk.isChecked() != engine.auto_orders_enabled:
            with QSignalBlocker(self.auto_chk):
                self.auto_chk.setChecked(engine.auto_orders_enabled)
        self.auto_spin.setEnabled(not self.auto_chk.isChecked())

        self._refresh_orders_table()
        self._refresh_courier_cards()
        self._refresh_stats_tab()
        self._update_info_label()

    def _street_info_text(self, street_id: str) -> str:
        street = self.graph.street(street_id)
        period = self.engine.period
        c = street.coefficients
        movement = f"One-way {street.start} → {street.end}" if street.one_way else "Two-way"
        kind = " · Bridge" if street.is_bridge else ""
        return (f"{street.street_id} · {street.name}{kind} — {movement} — Length {street.length_km:.2f} km — "
                f"Coefficients: morning {c[Period.MORNING]:.2f} / afternoon {c[Period.AFTERNOON]:.2f} / "
                f"night {c[Period.NIGHT]:.2f} — Travel time now ({period.value}): "
                f"{street.travel_time(period):.2f} min")

    def _apply_info_elide(self) -> None:
        """Show the footer text elided to the available width; tooltip holds it all."""
        full = getattr(self, "_info_text_full", HINT_TEXT)
        available = max(30, self.info_label.width() - 4)
        elided = self.info_label.fontMetrics().elidedText(full, Qt.ElideRight, available)
        _set_label(self.info_label, elided)

    def _update_info_label(self) -> None:
        engine = self.engine
        if self._selected_street_id:
            text = self._street_info_text(self._selected_street_id)
        elif self._selected_courier_id:
            courier = engine.courier_manager.get(self._selected_courier_id)
            label, _ = courier_activity(courier, engine.orders.orders)
            text = (f"{courier.name} — {label} — orders {len(courier.active_orders)}"
                    f"/{courier.capacity} — route: {route_stop_summary(courier)}")
        elif self._selected_vertex_id:
            vertex = self.graph.vertex(self._selected_vertex_id)
            out_count = len(self.graph.out_edges(vertex.id))
            text = f"{vertex.label} — {vertex.district} — {out_count} outgoing streets"
        else:
            text = HINT_TEXT
        self._info_text_full = text
        self._apply_info_elide()
        self.info_label.setToolTip(text)

    def _refresh_orders_table(self) -> None:
        table = self.orders_table
        orders = list(self.engine.orders.orders.values())
        graph = self.graph
        table.blockSignals(True)
        if table.rowCount() != len(orders):
            table.setRowCount(len(orders))
        for row, order in enumerate(orders):
            courier = order.assigned_courier or "—"
            values = (
                order.order_id,
                f"{order.pickup} → {order.delivery}",
                order.status.value,
                courier,
                format_clock(order.creation_time),
                format_clock(order.delivery_time) if order.delivery_time is not None else "—",
            )
            tips = (
                f"Order {order.order_id} · created {format_timestamp(order.creation_time)}",
                f"Pickup: {graph.vertex(order.pickup).label} → Delivery: {graph.vertex(order.delivery).label}",
                order.progress_label,
                (self.engine.courier_manager.get(order.assigned_courier).name
                 if order.assigned_courier else "Not assigned yet"),
                f"Created at {format_timestamp(order.creation_time)}",
                (f"Delivered at {format_timestamp(order.delivery_time)}"
                 if order.delivery_time is not None else "Not delivered yet"),
            )
            background = QBrush(_ORDER_ROW_COLORS[order.status])
            for col, text in enumerate(values):
                item = table.item(row, col)
                if item is None:
                    item = QTableWidgetItem()
                    item.setTextAlignment(Qt.AlignCenter)
                    table.setItem(row, col, item)
                if item.text() != text:
                    item.setText(text)
                if item.toolTip() != tips[col]:
                    item.setToolTip(tips[col])
                item.setBackground(background)

        # Restore the selected row, if the selected order still exists.
        selected_row = None
        if self._selected_order_id is not None:
            for row, order in enumerate(orders):
                if order.order_id == self._selected_order_id:
                    selected_row = row
                    break
            if selected_row is None:
                self._selected_order_id = None
                self.map_view.selected_order_id = None
        if selected_row is not None:
            selected_items = table.selectedItems()
            if not selected_items or selected_items[0].row() != selected_row:
                table.selectRow(selected_row)
        table.blockSignals(False)

        om = self.engine.orders
        _set_label(self.orders_count_label,
                   f'<span style="color:#b45309;">Waiting {om.waiting_count}</span>'
                   f' &nbsp;·&nbsp; <span style="color:#1d4ed8;">Active {om.active_count}</span>'
                   f' &nbsp;·&nbsp; <span style="color:#047857;">Delivered {om.completed_count}</span>')

    def _refresh_courier_cards(self) -> None:
        engine = self.engine
        elapsed = engine.elapsed_min
        for courier in engine.couriers:
            widgets = self._courier_widgets[courier.courier_id]
            label, state = courier_activity(courier, engine.orders.orders)
            _set_badge(widgets["badge"], label, state)

            if courier.is_moving and courier.moving_from and courier.moving_to:
                if courier.edge_street_id:
                    street = self.graph.street(courier.edge_street_id)
                    edge_name = street.name
                else:
                    edge_name = "edge"
                pct = int(round(courier.edge_progress * 100.0))
                loc_text = (f"On {edge_name} ({courier.moving_from} → "
                            f"{courier.moving_to}), {pct}%")
            else:
                vertex = self.graph.vertex(courier.current_vertex)
                loc_text = f"{vertex.id} · {vertex.name}"

            active = len(courier.active_orders)
            capacity = courier.capacity
            filled = "●" * active
            empty = "○" * max(0, capacity - active)
            pips_html = (f'<span style="color:{courier.color}; font-size:15px;">{filled}</span>'
                         f'<span style="color:#cbd5e1; font-size:15px;">{empty}</span>')
            cap_text = f"{active}/{capacity} active · {courier.remaining_capacity} free"

            util = min(1.0, courier.busy_time_min / elapsed) if elapsed > 0.0 else 0.0
            stats_text = (f"Completed: {courier.completed_deliveries} · "
                          f"Distance: {courier.total_distance_km:.2f} km · "
                          f"Utilisation: {util * 100:.0f}%")
            route_text = ("Route: " + route_stop_summary(courier) if courier.route
                          else "Route: no remaining stops")

            _set_label(widgets["location"], f"Location: {loc_text}")
            _set_label(widgets["pips"], pips_html)
            _set_label(widgets["capacity"], cap_text)
            _set_label(widgets["stats"], stats_text)
            _set_label(widgets["route"], route_text)

            selected = courier.courier_id == self._selected_courier_id
            card = widgets["card"]
            flag = "true" if selected else "false"
            if card.property("selected") != flag:
                card.setProperty("selected", flag)
                repolish(card)
            _set_label(widgets["button"], "Hide route" if selected else "Highlight route")

    def _refresh_stats_tab(self) -> None:
        snap = self.engine.statistics()
        values = {
            "total": str(snap.total_orders),
            "completed": str(snap.completed_orders),
            "active": str(snap.active_orders),
            "pending": str(snap.pending_orders),
            "avg_time": (format_duration(snap.average_delivery_time_min)
                         if snap.average_delivery_time_min is not None else "—"),
            "distance": f"{snap.total_distance_km:.2f} km",
            "utilization": f"{snap.utilization_overall * 100:.0f}%",
            "elapsed": format_duration(snap.elapsed_min),
        }
        for key, text in values.items():
            _set_label(self._stat_values[key], text)

        table = self.stats_courier_table
        for row, cstats in enumerate(snap.couriers):
            row_values = (
                cstats.name.replace("Courier ", "C"),
                cstats.status,
                f"{cstats.active_orders}/{cstats.capacity}",
                str(cstats.load),
                str(cstats.completed),
                f"{cstats.distance_km:.2f}",
                f"{cstats.utilization * 100:.0f}%",
            )
            for col, text in enumerate(row_values):
                item = table.item(row, col)
                if item is None:
                    item = QTableWidgetItem()
                    item.setTextAlignment(Qt.AlignCenter)
                    table.setItem(row, col, item)
                if item.text() != text:
                    item.setText(text)
                if col == 0:
                    tip = " → ".join(cstats.route) if cstats.route else "No remaining stops"
                    if item.toolTip() != tip:
                        item.setToolTip(tip)

        a = snap.algorithm
        method_label = ("Exact DP (optimal)" if self.engine.optimizer_method == "exact"
                        else "Simulated Annealing (heuristic)")
        last_method = {
            "exact-dp": "Exact DP",
            "simulated-annealing": "Simulated Annealing",
        }.get(a.last_plan_method, "—")
        algo_html = (
            f"<b>Dispatch decisions:</b> {a.assignment_decisions} · "
            f"avg {a.avg_assignment_ms:.2f} ms<br>"
            f"<b>Route plans:</b> {a.plans} (exact {a.exact_plans} · SA {a.sa_plans}) · "
            f"avg {a.avg_plan_ms:.2f} ms<br>"
            f"<b>Traffic replans:</b> {a.traffic_replans} · "
            f"<b>Selected optimizer:</b> {method_label}<br>"
            f"<b>Last computed plan:</b> {last_method}"
        )
        if self.algo_label.text() != algo_html:
            self.algo_label.setText(algo_html)


def run() -> int:
    """Create the QApplication, show the main window and start the event loop."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Intelligent Urban Courier Delivery System")
    app.setStyle("Fusion")
    app.setPalette(build_light_palette())
    app.setStyleSheet(APP_STYLESHEET)
    app.setFont(QFont("Segoe UI", 9))
    window = MainWindow()
    window.show()
    # Some high-DPI displays apply the first size through the display scale.
    # Re-applying the intended logical size after show keeps the default window
    # at its designed 1280 x 720 layout.
    window.resize(1280, 720)
    return app.exec()
