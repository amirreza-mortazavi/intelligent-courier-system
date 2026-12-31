"""Algorithm Lab tab: compare pathfinding algorithms and route optimizers.

Pathfinding: BFS, UCS and A* on the real city graph under the current traffic
period, with a Matplotlib bar chart of explored states.

Optimizer: the exact dynamic-programming solver against Simulated Annealing on
a fixed, reproducible 3-order pickup-and-delivery instance.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_API", "pyside6")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QComboBox,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..statistics import benchmark_optimizer, benchmark_pathfinding  # noqa: E402
from ..simulation_engine import SimulationEngine  # noqa: E402

_PATH_COLUMNS = ["Algorithm", "Hops", "Min", "km", "Seen", "Frontier", "ms"]
_OPT_COLUMNS = ["Method", "Optimal", "Min", "km", "Stops", "ms", "States"]


def _style_table(table: QTableWidget, content_columns: int = 0) -> None:
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(24)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setSelectionMode(QTableWidget.NoSelection)
    table.setFocusPolicy(Qt.NoFocus)
    table.setShowGrid(False)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.Stretch)
    for col in range(content_columns):
        header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
    header.setMinimumSectionSize(24)
    header.setDefaultAlignment(Qt.AlignCenter)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    table.setFixedHeight(table.rowCount() * 24 + 30)


def _set_cell(table: QTableWidget, row: int, col: int, text: str,
              tooltip: str | None = None) -> None:
    item = table.item(row, col)
    if item is None:
        item = QTableWidgetItem()
        item.setTextAlignment(Qt.AlignCenter)
        table.setItem(row, col, item)
    if item.text() != text:
        item.setText(text)
    if tooltip is not None and item.toolTip() != tooltip:
        item.setToolTip(tooltip)


class AlgorithmLabWidget(QWidget):
    """Interactive benchmark panel used by the 'Algorithm Lab' tab."""

    def __init__(self, engine: SimulationEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._path_results = []
        self._optimizer_bench: dict | None = None
        self._build_ui()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _section_title(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "sectionTitle")
        return label

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(10)

        # ---------- Pathfinding card ----------
        path_card = QFrame()
        path_card.setObjectName("card")
        pc = QVBoxLayout(path_card)
        pc.setContentsMargins(12, 10, 12, 10)
        pc.setSpacing(7)
        pc.addWidget(self._section_title("PATHFINDING COMPARISON"))
        desc = QLabel("Run BFS, Uniform Cost Search and A* between two intersections "
                      "with the current traffic weights. Costs are travel times in minutes.")
        desc.setProperty("role", "muted")
        desc.setWordWrap(True)
        pc.addWidget(desc)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(QLabel("From"))
        self.from_combo = QComboBox()
        self.to_combo = QComboBox()
        for vertex in self.engine.graph.vertices:
            text = f"{vertex.id} · {vertex.name}"
            self.from_combo.addItem(text, vertex.id)
            self.to_combo.addItem(text, vertex.id)
        self.from_combo.setCurrentIndex(self.from_combo.findData("W11"))
        self.to_combo.setCurrentIndex(self.to_combo.findData("E10"))
        for combo in (self.from_combo, self.to_combo):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(7)
            combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row.addWidget(self.from_combo, 1)
        row.addWidget(QLabel("To"))
        row.addWidget(self.to_combo, 1)
        pc.addLayout(row)

        row_btn = QHBoxLayout()
        row_btn.addStretch(1)
        self.compare_btn = QPushButton("Compare BFS · UCS · A*")
        self.compare_btn.setObjectName("createButton")
        self.compare_btn.setCursor(Qt.PointingHandCursor)
        self.compare_btn.clicked.connect(self.run_pathfinding)
        row_btn.addWidget(self.compare_btn)
        pc.addLayout(row_btn)

        self.path_table = QTableWidget(3, len(_PATH_COLUMNS))
        self.path_table.setHorizontalHeaderLabels(_PATH_COLUMNS)
        _style_table(self.path_table, 1)
        for r in range(3):
            for c in range(len(_PATH_COLUMNS)):
                _set_cell(self.path_table, r, c, "—")
        pc.addWidget(self.path_table)

        self.path_note = QLabel("Press Compare to run the three search algorithms.")
        self.path_note.setProperty("role", "cardText")
        self.path_note.setWordWrap(True)
        pc.addWidget(self.path_note)

        self.figure = Figure(figsize=(4.2, 1.85), dpi=100)
        self.figure.patch.set_facecolor("white")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(188)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.canvas.setStyleSheet("background: transparent;")
        pc.addWidget(self.canvas)
        self._draw_placeholder_chart()
        layout.addWidget(path_card)

        # ---------- Optimizer card ----------
        opt_card = QFrame()
        opt_card.setObjectName("card")
        oc = QVBoxLayout(opt_card)
        oc.setContentsMargins(12, 10, 12, 10)
        oc.setSpacing(7)
        oc.addWidget(self._section_title("MULTI-ORDER OPTIMIZER COMPARISON"))
        odesc = QLabel("Fixed benchmark: 3 random orders, start at Hospital (W5), seed 7. "
                       "Exact dynamic programming is compared with Simulated Annealing "
                       "(500 iterations, geometric cooling). Current traffic weights are used.")
        odesc.setProperty("role", "muted")
        odesc.setWordWrap(True)
        oc.addWidget(odesc)
        self.opt_btn = QPushButton("Run optimizer benchmark")
        self.opt_btn.setObjectName("createButton")
        self.opt_btn.setCursor(Qt.PointingHandCursor)
        self.opt_btn.clicked.connect(self.run_optimizer)
        btn_row = QHBoxLayout()
        btn_row.addWidget(self.opt_btn)
        btn_row.addStretch(1)
        oc.addLayout(btn_row)

        self.opt_instance_label = QLabel("Instance: not generated yet.")
        self.opt_instance_label.setProperty("role", "muted")
        self.opt_instance_label.setWordWrap(True)
        oc.addWidget(self.opt_instance_label)

        self.opt_table = QTableWidget(2, len(_OPT_COLUMNS))
        self.opt_table.setHorizontalHeaderLabels(_OPT_COLUMNS)
        _style_table(self.opt_table, 1)
        for r in range(2):
            for c in range(len(_OPT_COLUMNS)):
                _set_cell(self.opt_table, r, c, "—")
        oc.addWidget(self.opt_table)

        self.opt_note = QLabel("Press the button to compare the exact solver with simulated annealing.")
        self.opt_note.setProperty("role", "cardText")
        self.opt_note.setWordWrap(True)
        oc.addWidget(self.opt_note)
        layout.addWidget(opt_card)
        layout.addStretch(1)

    def _draw_placeholder_chart(self) -> None:
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.text(0.5, 0.5, "Run a pathfinding comparison to see explored states",
                ha="center", va="center", fontsize=8.5, color="#64748b", transform=ax.transAxes)
        ax.set_axis_off()
        self.figure.tight_layout(pad=0.3)
        self.canvas.draw_idle()

    # ------------------------------------------------------------------
    # Pathfinding benchmark
    # ------------------------------------------------------------------
    def run_pathfinding(self) -> None:
        start = self.from_combo.currentData()
        goal = self.to_combo.currentData()
        results = benchmark_pathfinding(self.engine.graph, start, goal)
        self._path_results = results

        for row, result in enumerate(results):
            values = [
                result.algorithm,
                str(result.hops) if result.found else "—",
                f"{result.cost_minutes:.2f}" if result.found else "—",
                f"{result.distance_km:.2f}" if result.found else "—",
                str(result.expanded),
                str(result.max_frontier),
                f"{result.elapsed_ms:.3f}",
            ]
            for col, text in enumerate(values):
                _set_cell(self.path_table, row, col, text,
                          tooltip=(" -> ".join(result.path) if col == 0 and result.found else None))
        _style_table(self.path_table, 1)

        if not all(r.found for r in results):
            self.path_note.setText("No path found between the selected intersections.")
            self._draw_placeholder_chart()
            return

        bfs_r, ucs_r, astar_r = results
        reduction = ucs_r.expanded - astar_r.expanded
        if reduction > 0:
            compare = f"{reduction} fewer explored states than UCS"
        elif reduction == 0:
            compare = "the same number of explored states as UCS"
        else:
            compare = f"{-reduction} more explored states than UCS"
        self.path_note.setText(
            f"A* path ({astar_r.hops} hops): {' → '.join(astar_r.path)}\n"
            f"UCS and A* both return the minimum travel time ({ucs_r.cost_minutes:.2f} min; "
            f"distance {ucs_r.distance_km:.2f} km). BFS minimises the number of streets "
            f"({bfs_r.hops} hops, {bfs_r.cost_minutes:.2f} min). "
            f"A* explored {astar_r.expanded} states, {compare}."
        )
        self._draw_chart(results)

    def _draw_chart(self, results) -> None:
        names = [r.algorithm for r in results]
        values = [r.expanded for r in results]
        colors = ["#64748b", "#0ea5e9", "#16a34a"]
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        bars = ax.bar(names, values, color=colors, width=0.55)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2.0, value + max(values) * 0.02 + 0.1,
                    str(value), ha="center", va="bottom", fontsize=8, color="#0f172a",
                    fontweight="bold")
        ax.set_title("Explored states (lower is better)", fontsize=9, color="#0f172a")
        ax.set_ylim(0, max(values) * 1.25 + 1)
        ax.tick_params(axis="both", labelsize=8, colors="#475569")
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#cbd5e1")
        self.figure.tight_layout(pad=0.5)
        self.canvas.draw_idle()

    # ------------------------------------------------------------------
    # Optimizer benchmark
    # ------------------------------------------------------------------
    def run_optimizer(self) -> None:
        bench = benchmark_optimizer(self.engine.graph, seed=7, iterations=500)
        self._optimizer_bench = bench
        tasks = bench["tasks"]
        tasks_text = " · ".join(
            f"{t.order_id}: {t.pickup} → {t.delivery}" for t in tasks)
        self.opt_instance_label.setText(
            f"Instance: start {bench['start_vertex']} · capacity {bench['capacity']} · {tasks_text}")

        plans = bench["plans"]
        for row, plan in enumerate(plans):
            values = [
                "Exact DP" if plan.optimal else "Simulated Annealing",
                "Yes" if plan.optimal else "No",
                f"{plan.total_time_min:.2f}",
                f"{plan.total_distance_km:.2f}",
                str(len(plan.stops)),
                f"{plan.elapsed_ms:.3f}",
                str(plan.states_evaluated),
            ]
            tips = [
                plan.method_label,
                "Optimal solution (guaranteed for the current traffic weights)" if plan.optimal
                else "Heuristic result - not guaranteed optimal",
                None, None, None, None, None,
            ]
            for col, text in enumerate(values):
                _set_cell(self.opt_table, row, col, text, tooltip=tips[col])
        _style_table(self.opt_table, 1)

        exact, sa = plans[0], plans[1]
        gap = 0.0
        if exact.total_time_min > 0:
            gap = (sa.total_time_min - exact.total_time_min) / exact.total_time_min * 100.0
        sequence = " → ".join(
            f"{'Pickup' if s.kind == 'pickup' else 'Delivery'} {s.order_id}@{s.vertex}"
            for s in exact.stops)
        self.opt_note.setText(
            f"Exact stop order: {sequence}\n"
            f"Exact DP is optimal: {exact.total_time_min:.2f} min in {exact.elapsed_ms:.3f} ms. "
            f"Simulated Annealing: {sa.total_time_min:.2f} min "
            f"(gap {gap:+.2f}%) — heuristic, not guaranteed optimal."
        )
