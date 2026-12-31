"""Visual theme (colours and stylesheet) of the desktop application."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QWidget

# Map palette
LAND_COLOR = "#edf2ec"
RIVER_COLOR = "#b7d8f0"
RIVER_EDGE_COLOR = "#93c2e3"
PARK_COLOR = "#d5ead6"
ROAD_CASING = "#475569"
NEUTRAL_ROAD = "#94a3b8"

# Traffic colour scale (by traffic coefficient)
TRAFFIC_LOW = "#22c55e"       # <= 1.25  (free flow)
TRAFFIC_MEDIUM = "#f59e0b"    # <= 1.60  (busy)
TRAFFIC_HIGH = "#ef4444"      # >  1.60  (congested)
TRAFFIC_LOW_LIMIT = 1.25
TRAFFIC_MEDIUM_LIMIT = 1.60

PICKUP_COLOR = "#0d9488"
DELIVERY_COLOR = "#7c3aed"

LOG_KIND_COLORS = {
    "info": "#94a3b8",
    "order": "#7dd3fc",
    "assign": "#c4b5fd",
    "pickup": "#5eead4",
    "deliver": "#86efac",
    "traffic": "#fcd34d",
}


APP_STYLESHEET = """
* {
    font-family: "Segoe UI", "Arial", "Helvetica", sans-serif;
}
QMainWindow, QWidget#root, QWidget#body {
    background: #f1f5f9;
}

/* ---------- Header ---------- */
QFrame#appHeader {
    background: #0f172a;
    border: none;
}
QLabel#appTitle {
    color: #ffffff;
    font-size: 19px;
    font-weight: 700;
}
QLabel#appSubtitle {
    color: #94a3b8;
    font-size: 11px;
}
QLabel#clockLabel {
    color: #ffffff;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#periodBadge {
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#periodBadge[period="morning"] {
    background: #fde68a;
    color: #78350f;
}
QLabel#periodBadge[period="afternoon"] {
    background: #fed7aa;
    color: #7c2d12;
}
QLabel#periodBadge[period="night"] {
    background: #334155;
    color: #e2e8f0;
    border: 1px solid #475569;
}

/* ---------- Panels and cards ---------- */
QWidget#sidePanel {
    background: #f1f5f9;
}
QFrame#card, QFrame#statCard, QFrame#courierCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QFrame#courierCard[selected="true"] {
    border: 2px solid #1d4ed8;
}
QLabel {
    color: #0f172a;
}
QLabel[role="sectionTitle"] {
    color: #64748b;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel[role="cardTitle"] {
    font-size: 13px;
    font-weight: 700;
    color: #0f172a;
}
QLabel[role="cardText"] {
    color: #334155;
    font-size: 11px;
}
QLabel[role="muted"] {
    color: #64748b;
    font-size: 11px;
}
QLabel[role="statValue"] {
    font-size: 17px;
    font-weight: 700;
    color: #0f172a;
}
QLabel[role="statCaption"] {
    font-size: 10px;
    color: #64748b;
}
QLabel[role="badge"] {
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="badge"][state="idle"] {
    background: #e2e8f0;
    color: #475569;
}
QLabel[role="badge"][state="moving"] {
    background: #dcfce7;
    color: #166534;
}

/* ---------- Buttons ---------- */
QPushButton {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 10px;
    color: #0f172a;
    font-weight: 600;
    font-size: 12px;
}
QPushButton:hover {
    background: #f8fafc;
    border-color: #94a3b8;
}
QPushButton:pressed {
    background: #e2e8f0;
}
QPushButton:disabled {
    color: #94a3b8;
    background: #f8fafc;
    border-color: #e2e8f0;
}
QPushButton#startButton {
    background: #0f766e;
    border-color: #0f766e;
    color: #ffffff;
}
QPushButton#startButton:hover {
    background: #115e59;
}
QPushButton#startButton:disabled {
    background: #99f6e4;
    border-color: #99f6e4;
    color: #f0fdfa;
}
QPushButton#resumeButton {
    background: #1d4ed8;
    border-color: #1d4ed8;
    color: #ffffff;
}
QPushButton#resumeButton:hover {
    background: #1e40af;
}
QPushButton#resumeButton:disabled {
    background: #bfdbfe;
    border-color: #bfdbfe;
    color: #eff6ff;
}
QPushButton#resetButton {
    color: #b91c1c;
    border-color: #fecaca;
}
QPushButton#resetButton:hover {
    background: #fef2f2;
}
QPushButton#createButton {
    background: #1d4ed8;
    border-color: #1d4ed8;
    color: #ffffff;
}
QPushButton#createButton:hover {
    background: #1e40af;
}
QPushButton#linkButton {
    background: transparent;
    border: 1px solid #e2e8f0;
    color: #1d4ed8;
    padding: 3px 8px;
    font-size: 11px;
}
QPushButton#linkButton:hover {
    background: #eff6ff;
}

/* ---------- Inputs ---------- */
QComboBox, QSpinBox, QTimeEdit {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 4px 6px;
    min-height: 22px;
    color: #0f172a;
    font-size: 12px;
}
QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {
    border-color: #1d4ed8;
}
QComboBox::drop-down, QSpinBox::up-button, QSpinBox::down-button {
    border: none;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
    outline: 0;
}
QToolTip {
    background: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    padding: 4px 6px;
}
QCheckBox {
    color: #334155;
    font-size: 11px;
    spacing: 5px;
}

/* ---------- Tabs ---------- */
QTabWidget::pane {
    border: none;
    background: transparent;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    padding: 7px 8px;
    color: #64748b;
    font-weight: 600;
    font-size: 11px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:hover {
    color: #0f172a;
}
QTabBar::tab:selected {
    color: #1d4ed8;
    border-bottom: 2px solid #1d4ed8;
}

/* ---------- Tables ---------- */
QTableWidget {
    background: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    gridline-color: #eef2f7;
    font-size: 10px;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
    alternate-background-color: #f8fafc;
}
QTableWidget::item {
    color: #0f172a;
}
QHeaderView::section {
    background: #f8fafc;
    color: #475569;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 5px 2px;
    font-size: 9px;
    font-weight: 700;
}
QTableCornerButton::section {
    background: #f8fafc;
    border: none;
}

/* ---------- Map footer ---------- */
QFrame#mapFooter {
    background: #ffffff;
    border-top: 1px solid #e2e8f0;
}
QLabel#infoLabel {
    color: #334155;
    font-size: 11px;
}

/* ---------- Log ---------- */
QFrame#logHeader {
    background: #111c2e;
}
QLabel#logTitle {
    color: #cbd5e1;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}
QPlainTextEdit#logView {
    background: #0b1220;
    color: #cbd5e1;
    border: none;
    font-family: "Consolas", "Cascadia Mono", "Courier New", monospace;
    font-size: 11px;
    padding: 4px 12px;
    selection-background-color: #334155;
}

/* ---------- Status bar ---------- */
QStatusBar {
    background: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #475569;
    font-size: 11px;
}
QStatusBar::item {
    border: none;
}
QLabel[role="badge"][state="running"] {
    background: #dcfce7;
    color: #166534;
}
QLabel[role="badge"][state="paused"] {
    background: #fef3c7;
    color: #92400e;
}
QLabel[role="badge"][state="ready"] {
    background: #e2e8f0;
    color: #475569;
}

/* ---------- Scroll areas ---------- */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QSplitter::handle {
    background: #e2e8f0;
}
"""


def build_light_palette() -> QPalette:
    """Explicit light palette so the UI looks the same under a dark OS theme."""
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#f1f5f9"))
    palette.setColor(QPalette.WindowText, QColor("#0f172a"))
    palette.setColor(QPalette.Base, QColor("#ffffff"))
    palette.setColor(QPalette.AlternateBase, QColor("#f8fafc"))
    palette.setColor(QPalette.ToolTipBase, QColor("#ffffff"))
    palette.setColor(QPalette.ToolTipText, QColor("#0f172a"))
    palette.setColor(QPalette.Text, QColor("#0f172a"))
    palette.setColor(QPalette.Button, QColor("#ffffff"))
    palette.setColor(QPalette.ButtonText, QColor("#0f172a"))
    palette.setColor(QPalette.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.Highlight, QColor("#dbeafe"))
    palette.setColor(QPalette.HighlightedText, QColor("#0f172a"))
    palette.setColor(QPalette.Link, QColor("#1d4ed8"))
    palette.setColor(QPalette.PlaceholderText, QColor("#94a3b8"))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#94a3b8"))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#94a3b8"))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#94a3b8"))
    palette.setColor(QPalette.Mid, QColor("#cbd5e1"))
    palette.setColor(QPalette.Midlight, QColor("#e2e8f0"))
    palette.setColor(QPalette.Light, QColor("#ffffff"))
    palette.setColor(QPalette.Dark, QColor("#94a3b8"))
    return palette


def repolish(widget: QWidget) -> None:
    """Re-apply the stylesheet after a dynamic property changed."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
