"""Visual design system of the desktop application (colours and stylesheet).

One small palette and one stylesheet are shared by every widget, the map
overlay cards and the chart.  The palette is light on purpose so the reference
city map stays the brightest element of the window.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QWidget

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
APP_BACKGROUND = "#eef2f7"
SURFACE = "#ffffff"
SURFACE_MUTED = "#f8fafc"
BORDER = "#e2e8f0"
BORDER_STRONG = "#cbd5e1"
INK = "#0f172a"
INK_SOFT = "#334155"
INK_MUTED = "#64748b"
NAVY = "#0b1f3a"
NAVY_SOFT = "#12305a"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
SUCCESS = "#059669"
WARNING = "#d97706"
DANGER = "#dc2626"
TEAL = "#0f766e"

# Map palette (fallback background and legend colours)
LAND_COLOR = "#e9eef5"
NEUTRAL_ROAD = "#94a3b8"
ROAD_CASING = "#475569"

# Traffic colour scale (by traffic coefficient)
TRAFFIC_LOW = "#16a34a"       # <= 1.25  (free flow)
TRAFFIC_MEDIUM = "#f59e0b"    # <= 1.60  (busy)
TRAFFIC_HIGH = "#dc2626"      # >  1.60  (congested)
TRAFFIC_LOW_LIMIT = 1.25
TRAFFIC_MEDIUM_LIMIT = 1.60

PICKUP_COLOR = "#0d9488"
DELIVERY_COLOR = "#7c3aed"
COMPLETED_COLOR = "#059669"
SELECTION_COLOR = "#facc15"

# Traffic period accents (shared by the header pill and the map card)
PERIOD_ACCENTS = {
    "morning": "#f59e0b",
    "afternoon": "#ea580c",
    "night": "#4f46e5",
}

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
QMainWindow, QWidget#root, QWidget#content, QWidget#body {
    background: #eef2f7;
}
QToolTip {
    background: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    padding: 4px 6px;
}

/* ---------- Header ---------- */
QFrame#appHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #0b1f3a, stop:0.55 #102a4e, stop:1 #143663);
    border: none;
}
QLabel#appLogo {
    background: #2563eb;
    color: #ffffff;
    border-radius: 19px;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0;
}
QLabel#appTitle {
    color: #ffffff;
    font-size: 18px;
    font-weight: 700;
}
QLabel#appSubtitle {
    color: #a9bcd6;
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
    padding: 3px 12px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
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
    background: #312e81;
    color: #e0e7ff;
    border: 1px solid #6366f1;
}

/* ---------- Panels and cards ---------- */
QWidget#sidePanel {
    background: transparent;
}
QFrame#mapCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
}
QFrame#card, QFrame#statCard, QFrame#courierCard {
    background: #ffffff;
    border: 1px solid #e3e8ef;
    border-radius: 12px;
}
QFrame#courierCard[selected="true"] {
    border: 2px solid #2563eb;
    background: #fbfdff;
}
QFrame#logCard {
    background: #0b1526;
    border: 1px solid #1e2a44;
    border-radius: 12px;
}
QLabel {
    color: #0f172a;
}
QLabel[role="sectionTitle"] {
    color: #64748b;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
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
QLabel[role="routeText"] {
    color: #334155;
    font-size: 11px;
    background: #f8fafc;
    border: 1px solid #eef2f7;
    border-radius: 7px;
    padding: 4px 7px;
}
QLabel[role="statValue"] {
    font-size: 18px;
    font-weight: 700;
    color: #0f172a;
}
QLabel[role="statCaption"] {
    font-size: 10px;
    color: #64748b;
}
QLabel[role="badge"] {
    border-radius: 8px;
    padding: 2px 9px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="badge"][state="idle"] {
    background: #e2e8f0;
    color: #475569;
}
QLabel[role="badge"][state="moving"] {
    background: #dbeafe;
    color: #1d4ed8;
}
QLabel[role="badge"][state="delivering"] {
    background: #dcfce7;
    color: #166534;
}
QLabel[role="badge"][state="serving"] {
    background: #fef3c7;
    color: #92400e;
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

/* ---------- Buttons ---------- */
QPushButton {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 12px;
    color: #0f172a;
    font-weight: 600;
    font-size: 12px;
    min-height: 18px;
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
    border-color: #e5eaf1;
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
    background: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
QPushButton#resumeButton:hover {
    background: #1d4ed8;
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
    border: 1px solid #dbe3ee;
    color: #1d4ed8;
    padding: 3px 9px;
    font-size: 11px;
}
QPushButton#linkButton:hover {
    background: #eff6ff;
    border-color: #bfdbfe;
}
QPushButton#periodButton {
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
    border-radius: 8px;
    color: #475569;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
}
QPushButton#periodButton[active="true"] {
    color: #ffffff;
    background: #2563eb;
    border-color: #2563eb;
}

/* ---------- Inputs ---------- */
QComboBox, QSpinBox, QTimeEdit {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 4px 7px;
    min-height: 22px;
    color: #0f172a;
    font-size: 12px;
}
QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {
    border-color: #2563eb;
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
QCheckBox {
    color: #334155;
    font-size: 11px;
    spacing: 5px;
}
QCheckBox::indicator {
    width: 14px;
    height: 14px;
}

/* ---------- Tabs ---------- */
QTabWidget::pane {
    border: none;
    background: transparent;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    padding: 8px 9px;
    color: #64748b;
    font-weight: 600;
    font-size: 11.5px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:hover {
    color: #0f172a;
}
QTabBar::tab:selected {
    color: #1d4ed8;
    border-bottom: 2px solid #2563eb;
}

/* ---------- Tables ---------- */
QTableWidget {
    background: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 9px;
    gridline-color: #eef2f7;
    font-size: 10.5px;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
    alternate-background-color: #f8fafc;
    outline: 0;
}
QTableWidget::item {
    color: #0f172a;
    padding: 0px 3px;
}
QHeaderView::section {
    background: #f8fafc;
    color: #475569;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 5px 3px;
    font-size: 9px;
    font-weight: 700;
}
QTableCornerButton::section {
    background: #f8fafc;
    border: none;
}

/* ---------- Map footer and tool buttons ---------- */
QFrame#mapFooter {
    background: #ffffff;
    border-top: 1px solid #e2e8f0;
    border-bottom-left-radius: 14px;
    border-bottom-right-radius: 14px;
}
QLabel#infoLabel {
    color: #334155;
    font-size: 11px;
}
QToolButton#mapToolButton {
    background: rgba(255, 255, 255, 0.94);
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    color: #0f172a;
    font-size: 12px;
    font-weight: 700;
}
QToolButton#mapToolButton:hover {
    background: #ffffff;
    border-color: #2563eb;
    color: #1d4ed8;
}

/* ---------- Log ---------- */
QLabel#logTitle {
    color: #cbd5e1;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
}
QLabel#logHint {
    color: #64748b;
    font-size: 10px;
}
QPlainTextEdit#logView {
    background: transparent;
    color: #cbd5e1;
    border: none;
    font-family: "Consolas", "Cascadia Mono", "Courier New", monospace;
    font-size: 11px;
    padding: 2px 12px 6px 12px;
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
    background: transparent;
}
QFrame#courierAvatar {
    border-radius: 17px;
}
"""


def build_light_palette() -> QPalette:
    """Explicit light palette so the UI looks the same under a dark OS theme."""
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(APP_BACKGROUND))
    palette.setColor(QPalette.WindowText, QColor(INK))
    palette.setColor(QPalette.Base, QColor(SURFACE))
    palette.setColor(QPalette.AlternateBase, QColor(SURFACE_MUTED))
    palette.setColor(QPalette.ToolTipBase, QColor(SURFACE))
    palette.setColor(QPalette.ToolTipText, QColor(INK))
    palette.setColor(QPalette.Text, QColor(INK))
    palette.setColor(QPalette.Button, QColor(SURFACE))
    palette.setColor(QPalette.ButtonText, QColor(INK))
    palette.setColor(QPalette.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.Highlight, QColor("#dbeafe"))
    palette.setColor(QPalette.HighlightedText, QColor(INK))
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
