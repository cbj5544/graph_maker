from __future__ import annotations

"""
Graph Maker v2 - Standalone Integrated Build
============================================

This single file combines the original Graph Maker base application with the
Line / Bar / Area extension. No other Graph_maker_*.py file is required.

Bar placement rule in v2:
- Plain Bar series share one horizontal layout across Y1 and Y2.
- The first plain Bar (B1) is placed on the left.
- The second plain Bar (B2) is placed on the right.
- Each bar still uses its own Y1 or Y2 vertical scale.
"""

import sys
import io
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

# Use PySide6 consistently for the application and Matplotlib's Qt backend.
os.environ.setdefault("QT_API", "pyside6")
from PySide6 import QtCore, QtGui, QtWidgets

import pandas as pd
import numpy as np
import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.path import Path as MplPath
from matplotlib.transforms import Affine2D
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from matplotlib.image import AxesImage
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MultipleLocator, AutoMinorLocator, FormatStrFormatter, LogLocator, FixedLocator, FuncFormatter
from matplotlib import font_manager as mpl_font_manager
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

# Matplotlib이 선택한 Qt 바인딩과 동일한 Qt 객체를 사용한다.
Qt = QtCore.Qt
QApplication = QtWidgets.QApplication
QComboBox = QtWidgets.QComboBox
QFileDialog = QtWidgets.QFileDialog
QFormLayout = QtWidgets.QFormLayout
QHBoxLayout = QtWidgets.QHBoxLayout
QHeaderView = QtWidgets.QHeaderView
QLabel = QtWidgets.QLabel
QLineEdit = QtWidgets.QLineEdit
QMainWindow = QtWidgets.QMainWindow
QDialog = QtWidgets.QDialog
QSettings = QtCore.QSettings
QMessageBox = QtWidgets.QMessageBox
QPushButton = QtWidgets.QPushButton
QSpinBox = QtWidgets.QSpinBox
QSplitter = QtWidgets.QSplitter
QTableWidget = QtWidgets.QTableWidget
QTableWidgetItem = QtWidgets.QTableWidgetItem
QVBoxLayout = QtWidgets.QVBoxLayout
QWidget = QtWidgets.QWidget
QStackedWidget = QtWidgets.QStackedWidget
QTabBar = QtWidgets.QTabBar
QFrame = QtWidgets.QFrame
QListWidget = QtWidgets.QListWidget
QListWidgetItem = QtWidgets.QListWidgetItem
QRadioButton = QtWidgets.QRadioButton
QButtonGroup = QtWidgets.QButtonGroup
QGroupBox = QtWidgets.QGroupBox
QGridLayout = QtWidgets.QGridLayout
QTabWidget = QtWidgets.QTabWidget
QColorDialog = QtWidgets.QColorDialog
QDoubleSpinBox = QtWidgets.QDoubleSpinBox
QCompleter = QtWidgets.QCompleter
# QAction moved from QtWidgets (Qt5) to QtGui (Qt6).
# Resolve it dynamically so the same source works with PyQt5/PyQt6/PySide6.
QAction = getattr(QtGui, "QAction", None) or getattr(QtWidgets, "QAction")
QKeySequence = QtGui.QKeySequence

mpl.rcParams["svg.fonttype"] = "none"

# Graph Maker defaults used consistently by the UI, preview, and export.
APP_NAME = "Graph Maker"
APP_VERSION = "Beta 0.1.0"
APP_DISPLAY_NAME = f"{APP_NAME} {APP_VERSION}"
POINTS_PER_CM = 72.0 / 2.54
CM_PER_POINT = 2.54 / 72.0
DEFAULT_AXIS_LINE_WIDTH = 1.5
DEFAULT_TICK_WIDTH = 1.5
DEFAULT_TICK_LENGTH = 0.2 * POINTS_PER_CM
DEFAULT_TEXT_SPACING = 10.0
DEFAULT_AXIS_ELEMENT_SPACING = 0.5 * POINTS_PER_CM
EXPORT_POINT_SCALE = 96.0 / 72.0
SVG_PPT_GEOMETRY_SCALE = 72.0 / 96.0
DEFAULT_TICK_LENGTH_CM = DEFAULT_TICK_LENGTH * CM_PER_POINT
# Manual preview mode: settings changes do not redraw the graph automatically.
LIVE_PLOT_ENABLED = False

# Matplotlib's default categorical color cycle.  QColorDialog lays its
# 48 standard colors out as 8 columns x 6 rows, but its numeric indices run
# down each column.  These indices therefore represent the first ten cells in
# normal reading order (left-to-right, then the next row).
MATPLOTLIB_TAB10_COLORS = [
    "#1F77B4",  # tab:blue
    "#FF7F0E",  # tab:orange
    "#2CA02C",  # tab:green
    "#D62728",  # tab:red
    "#9467BD",  # tab:purple
    "#8C564B",  # tab:brown
    "#E377C2",  # tab:pink
    "#7F7F7F",  # tab:gray
    "#BCBD22",  # tab:olive
    "#17BECF",  # tab:cyan
]

# Matplotlib sequential palettes exposed in the color editor.  The first
# entries cover the familiar "Blues / Reds" workflow, while the remaining
# palettes provide useful publication-friendly alternatives.
SEQUENTIAL_COLOR_PALETTES = [
    "Blues", "Reds", "Greens", "Oranges", "Purples", "Greys",
    "YlGn", "YlOrBr", "BuPu", "PuRd", "GnBu", "YlGnBu",
    "viridis", "plasma", "cividis",
]
SEQUENTIAL_PALETTE_LABELS = {
    "Blues": "파랑 (Blues)",
    "Reds": "빨강 (Reds)",
    "Greens": "초록 (Greens)",
    "Oranges": "주황 (Oranges)",
    "Purples": "보라 (Purples)",
    "Greys": "회색 (Greys)",
    "YlGn": "노랑 → 초록 (YlGn)",
    "YlOrBr": "노랑 → 주황 → 갈색 (YlOrBr)",
    "BuPu": "파랑 → 보라 (BuPu)",
    "PuRd": "보라 → 빨강 (PuRd)",
    "GnBu": "초록 → 파랑 (GnBu)",
    "YlGnBu": "노랑 → 초록 → 파랑 (YlGnBu)",
    "viridis": "보라 → 초록 → 노랑 (Viridis)",
    "plasma": "보라 → 빨강 → 노랑 (Plasma)",
    "cividis": "남색 → 회색 → 노랑 (Cividis)",
}
QCOLOR_DIALOG_READING_ORDER = [
    column * 6 + row
    for row in range(6)
    for column in range(8)
]


def configure_standard_color_palette():
    """Put Matplotlib tab10 first in every native Qt color dialog."""
    for palette_index, color_hex in zip(
        QCOLOR_DIALOG_READING_ORDER, MATPLOTLIB_TAB10_COLORS
    ):
        QColorDialog.setStandardColor(palette_index, QtGui.QColor(color_hex))


def sequential_palette_color(palette_name, position_percent):
    """Return a #RRGGBB color at an exact position in a Matplotlib palette."""
    name = palette_name if palette_name in SEQUENTIAL_COLOR_PALETTES else "Blues"
    position = min(100.0, max(0.0, float(position_percent))) / 100.0
    return mpl.colors.to_hex(mpl.colormaps[name](position), keep_alpha=False)


def populate_sequential_palette_combo(combo):
    """Fill a combo box with readable palette names and visual color strips."""
    combo.setIconSize(QtCore.QSize(112, 16))
    for palette_name in SEQUENTIAL_COLOR_PALETTES:
        pixmap = QtGui.QPixmap(112, 16)
        painter = QtGui.QPainter(pixmap)
        cmap = mpl.colormaps[palette_name]
        for x in range(pixmap.width()):
            color = mpl.colors.to_hex(
                cmap(x / max(1, pixmap.width() - 1)), keep_alpha=False
            )
            painter.setPen(QtGui.QColor(color))
            painter.drawLine(x, 0, x, pixmap.height() - 1)
        painter.end()
        combo.addItem(
            QtGui.QIcon(pixmap),
            SEQUENTIAL_PALETTE_LABELS.get(palette_name, palette_name),
            palette_name,
        )


def selected_sequential_palette(combo):
    """Return the Matplotlib palette key stored behind a readable combo label."""
    value = combo.currentData()
    return str(value) if value in SEQUENTIAL_COLOR_PALETTES else "Blues"


class AutoDecimalSpinBox(QSpinBox):
    """Allow typing Auto as well as a fixed tick-label precision."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(-1, 10)
        self.setSpecialValueText("Auto")
        self.setValue(-1)

    def validate(self, text, pos):
        normalized = text.strip().casefold()
        if normalized == "auto":
            return QtGui.QValidator.State.Acceptable, text, pos
        if normalized and "auto".startswith(normalized):
            return QtGui.QValidator.State.Intermediate, text, pos
        return super().validate(text, pos)

    def valueFromText(self, text):
        if text.strip().casefold() == "auto":
            return self.minimum()
        return super().valueFromText(text)


class ModernProxyStyle(QtWidgets.QProxyStyle):
    """Fusion-based style with a small, clean combo-box chevron."""

    def drawPrimitive(self, element, option, painter, widget=None):
        primitive = getattr(QtWidgets.QStyle, "PrimitiveElement", QtWidgets.QStyle)
        if element == primitive.PE_IndicatorArrowDown:
            # Combo-box chevrons are painted once in drawComplexControl so
            # platform/QSS differences cannot hide or duplicate them.
            return
        super().drawPrimitive(element, option, painter, widget)

    def drawComplexControl(self, control, option, painter, widget=None):
        """Draw combo boxes normally, then add an unmistakable chevron."""
        super().drawComplexControl(control, option, painter, widget)
        complex_control = getattr(QtWidgets.QStyle, "ComplexControl", QtWidgets.QStyle)
        if control != complex_control.CC_ComboBox:
            return

        painter.save()
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        enabled = bool(option.state & QtWidgets.QStyle.StateFlag.State_Enabled)
        color = QtGui.QColor("#4F5660" if enabled else "#A5AAB1")
        pen = QtGui.QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        center_x = option.rect.right() - 14.0
        center_y = option.rect.center().y()
        path = QtGui.QPainterPath()
        path.moveTo(center_x - 4.0, center_y - 2.0)
        path.lineTo(center_x, center_y + 2.0)
        path.lineTo(center_x + 4.0, center_y - 2.0)
        painter.drawPath(path)
        painter.restore()


class ModernComboBox(QtWidgets.QComboBox):
    """Combo box whose chevron remains visible under every Qt stylesheet."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        color = QtGui.QColor("#4F5660" if self.isEnabled() else "#A5AAB1")
        pen = QtGui.QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        center_x = self.width() - 14.0
        center_y = self.height() / 2.0
        path = QtGui.QPainterPath()
        path.moveTo(center_x - 4.0, center_y - 2.0)
        path.lineTo(center_x, center_y + 2.0)
        path.lineTo(center_x + 4.0, center_y - 2.0)
        painter.drawPath(path)


# Use the same modern combo implementation throughout the original UI code.
QComboBox = ModernComboBox


def cm_to_points(value_cm):
    """Convert a physical length in centimetres to Matplotlib points."""
    return float(value_cm) * POINTS_PER_CM


def points_to_cm(value_pt):
    """Convert Matplotlib points to centimetres."""
    return float(value_pt) * CM_PER_POINT


def marker_geometry_path(
    marker_name, aspect_ratio=1.0, rotation=0.0, arm_ratio=0.35,
    polygon_sides=6,
):
    """Return a unit-width Marker Path with independent height and rotation."""
    marker_map = {
        "Circle": "o", "Square": "s", "Triangle": "^",
        "Diamond": "D", "X": "x", "Plus": "+",
    }
    if marker_name == "Regular Polygon":
        sides = min(12, max(3, int(polygon_sides)))
        angles = np.linspace(np.pi / 2.0, np.pi / 2.0 + 2.0 * np.pi, sides, endpoint=False)
        vertices = [(0.5 * np.cos(angle), 0.5 * np.sin(angle)) for angle in angles]
        vertices.append(vertices[0])
        path = MplPath(
            vertices,
            [MplPath.MOVETO] + [MplPath.LINETO] * (sides - 1) + [MplPath.CLOSEPOLY],
        )
        return path.transformed(Affine2D().rotate_deg(float(rotation)))
    elif marker_name in {"Filled Cross", "Filled X"}:
        half_arm = min(0.45, max(0.05, float(arm_ratio) / 2.0))
        vertices = [
            (-half_arm, -0.5), (half_arm, -0.5),
            (half_arm, -half_arm), (0.5, -half_arm),
            (0.5, half_arm), (half_arm, half_arm),
            (half_arm, 0.5), (-half_arm, 0.5),
            (-half_arm, half_arm), (-0.5, half_arm),
            (-0.5, -half_arm), (-half_arm, -half_arm),
            (-half_arm, -0.5),
        ]
        path = MplPath(vertices, [MplPath.MOVETO] + [MplPath.LINETO] * 11 + [MplPath.CLOSEPOLY])
        if marker_name == "Filled X":
            # Pre-rotate the filled cross, then normalize below. This makes the
            # user-facing Width/Height describe the final on-screen X bounds,
            # so a vertically squashed Filled X is direct and predictable.
            path = path.transformed(Affine2D().rotate_deg(45.0))
    else:
        symbol = marker_map.get(marker_name)
        if symbol is None:
            return None
        marker = MarkerStyle(symbol)
        path = marker.get_path().transformed(marker.get_transform())

    ext = path.get_extents()
    if ext.width <= 0.0 or ext.height <= 0.0:
        return path
    transform = (
        Affine2D()
        .translate(-ext.x0 - ext.width / 2.0, -ext.y0 - ext.height / 2.0)
        .scale(1.0 / ext.width, max(1e-6, float(aspect_ratio)) / ext.height)
        .rotate_deg(float(rotation))
    )
    return path.transformed(transform)


@contextmanager
def scaled_svg_for_powerpoint(
    figure,
    text_scale=EXPORT_POINT_SCALE,
    geometry_scale=SVG_PPT_GEOMETRY_SCALE,
):
    """Compensate editable SVG text and point-based lengths for PowerPoint.

    PowerPoint's Convert-to-Shape/Ungroup path applies a 96/72 enlargement to
    SVG point-like geometry.  Font sizes need the opposite 96/72 pre-scale,
    while marker/tick *lengths* need a 72/96 pre-scale.  Stroke widths are not
    changed here; they are corrected directly in the serialized SVG by
    ``correct_svg_stroke_widths_for_powerpoint`` so every stroke (data line,
    axis spine, tick width, error bar, bar border, Area border, legend frame)
    receives exactly the same correction.
    """
    restorers = []

    def remember(getter, setter, multiplier):
        try:
            original = getter()
            setter(original * multiplier)
            restorers.append(lambda o=original, s=setter: s(o))
        except Exception:
            pass

    # Editable SVG text: PowerPoint shrinks CSS-pixel font sizes by 72/96.
    for text_artist in figure.findobj(match=mpl.text.Text):
        remember(text_artist.get_fontsize, text_artist.set_fontsize, text_scale)

    # Tick marks and ordinary markers are Line2D marker objects.  Their marker
    # size controls physical length, so pre-scale the marker dimension only.
    # Line width / marker-edge width are handled after SVG serialization.
    for line in figure.findobj(match=Line2D):
        remember(line.get_markersize, line.set_markersize, geometry_scale)

    # Scatter marker areas are stored in pt^2.
    for collection in figure.findobj(match=mpl.collections.Collection):
        try:
            sizes = np.asarray(collection.get_sizes(), dtype=float).copy()
            if sizes.size:
                collection.set_sizes(sizes * geometry_scale * geometry_scale)
                restorers.append(lambda c=collection, s=sizes: c.set_sizes(s))
        except Exception:
            pass

    spacing_callback = getattr(figure, "_apply_axis_spacing", None)
    try:
        if callable(spacing_callback):
            spacing_callback()
        yield
    finally:
        for restore in reversed(restorers):
            try:
                restore()
            except Exception:
                pass
        if callable(spacing_callback):
            spacing_callback()


def correct_svg_stroke_widths_for_powerpoint(path, scale=SVG_PPT_GEOMETRY_SCALE):
    """Scale every serialized SVG stroke width by 72/96 for PowerPoint.

    On the user's PowerPoint build, a requested 1.5 pt SVG stroke becomes
    2.0 pt after Convert to Shape / Ungroup.  Writing 1.125 (= 1.5 * 72/96)
    into the SVG makes PowerPoint report the requested 1.5 pt.  Applying the
    correction to the serialized SVG is more reliable than walking Matplotlib
    artists because it also catches spines, error-bar collections, patch
    borders, legend frames and extension-generated artists.
    """
    svg_path = Path(path)
    content = svg_path.read_text(encoding="utf-8")

    number = r"-?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][+-]?\\d+)?"

    def scaled_value(raw):
        value = float(raw) * float(scale)
        return f"{value:.8f}".rstrip("0").rstrip(".") or "0"

    # CSS / inline style: stroke-width: 1.5  or  stroke-width: 1.5px
    def repl_style(match):
        prefix, raw, unit = match.group(1), match.group(2), match.group(3) or ""
        return f"{prefix}{scaled_value(raw)}{unit}"

    content = re.sub(
        rf"(stroke-width\\s*:\\s*)({number})(\\s*(?:px|pt)?)",
        repl_style,
        content,
        flags=re.IGNORECASE,
    )

    # XML presentation attribute: stroke-width="1.5" or '1.5pt'.
    def repl_attr(match):
        prefix, quote, raw, unit = match.group(1), match.group(2), match.group(3), match.group(4) or ""
        return f"{prefix}{quote}{scaled_value(raw)}{unit}{quote}"

    content = re.sub(
        rf"(stroke-width\\s*=\\s*)(['\"])(%s)(\\s*(?:px|pt)?)(?:\\2)" % number,
        repl_attr,
        content,
        flags=re.IGNORECASE,
    )

    svg_path.write_text(content, encoding="utf-8")
    return svg_path


def correct_svg_units_for_powerpoint(path):
    """Compatibility wrapper retained for older call sites."""
    return correct_svg_stroke_widths_for_powerpoint(path)


MARKER_GRADIENT_DIRECTIONS = [
    "Left → Right", "Right → Left",
    "Bottom → Top", "Top → Bottom",
    "Top Left → Bottom Right", "Bottom Right → Top Left",
    "Bottom Left → Top Right", "Top Right → Bottom Left",
    "Center → Outside", "Outside → Center",
]

AREA_GRADIENT_DIRECTIONS = list(MARKER_GRADIENT_DIRECTIONS)
LINE_GRADIENT_DIRECTIONS = ["Start → End", "End → Start"]

PROJECT_SETTINGS_ORG = "CBJ"
PROJECT_SETTINGS_APP = "GraphMaker"
PROJECT_RECENT_KEY = "recent_projects"
PROJECT_FAVORITES_KEY = "favorite_projects"


def get_recent_projects():
    settings = QSettings(PROJECT_SETTINGS_ORG, PROJECT_SETTINGS_APP)
    value = settings.value(PROJECT_RECENT_KEY, [])
    if value is None:
        items = []
    elif isinstance(value, str):
        items = [value]
    else:
        try:
            items = list(value)
        except Exception:
            items = []
    result = []
    for item in items:
        try:
            path = str(Path(str(item)).expanduser().resolve())
        except Exception:
            continue
        if Path(path).exists() and path not in result:
            result.append(path)
    if result != items:
        settings.setValue(PROJECT_RECENT_KEY, result[:10])
    return result[:10]


def add_recent_project(file_name):
    if not file_name:
        return
    try:
        path = str(Path(file_name).expanduser().resolve())
    except Exception:
        path = str(file_name)
    items = [p for p in get_recent_projects() if p != path]
    items.insert(0, path)
    QSettings(PROJECT_SETTINGS_ORG, PROJECT_SETTINGS_APP).setValue(PROJECT_RECENT_KEY, items[:10])


def get_favorite_projects():
    settings = QSettings(PROJECT_SETTINGS_ORG, PROJECT_SETTINGS_APP)
    value = settings.value(PROJECT_FAVORITES_KEY, [])
    if value is None:
        items = []
    elif isinstance(value, str):
        items = [value]
    else:
        try:
            items = list(value)
        except Exception:
            items = []
    recent = set(get_recent_projects())
    result = []
    for item in items:
        try:
            path = str(Path(str(item)).expanduser().resolve())
        except Exception:
            continue
        if path in recent and path not in result:
            result.append(path)
    if result != items:
        settings.setValue(PROJECT_FAVORITES_KEY, result)
    return result


def set_project_favorite(file_name, favorite):
    path = str(Path(str(file_name)).expanduser().resolve())
    items = [item for item in get_favorite_projects() if item != path]
    if favorite:
        items.append(path)
    QSettings(PROJECT_SETTINGS_ORG, PROJECT_SETTINGS_APP).setValue(
        PROJECT_FAVORITES_KEY, items
    )


def remove_recent_project(file_name):
    path = str(Path(str(file_name)).expanduser().resolve())
    recent = [item for item in get_recent_projects() if item != path]
    favorites = [item for item in get_favorite_projects() if item != path]
    settings = QSettings(PROJECT_SETTINGS_ORG, PROJECT_SETTINGS_APP)
    settings.setValue(PROJECT_RECENT_KEY, recent)
    settings.setValue(PROJECT_FAVORITES_KEY, favorites)


def normalize_gradient_stops(stops=None, start_color="#000000", end_color="#FFFFFF"):
    """Return sorted unique gradient stops as [(0..1, '#RRGGBB'), ...]."""
    raw = []
    for stop in stops or []:
        try:
            if isinstance(stop, dict):
                # Persisted/UI dict values are always percentages (0..100).
                pos = float(stop.get("position", 0.0)) / 100.0
                color = str(stop.get("color", start_color))
            else:
                pos, color = stop
                pos = float(pos)
                color = str(color)
                # Tuple/list values may already be normalized fractions.
                if pos > 1.0:
                    pos /= 100.0
            raw.append((min(1.0, max(0.0, pos)), color))
        except Exception:
            continue
    if not raw:
        raw = [(0.0, start_color), (1.0, end_color)]
    raw.sort(key=lambda item: item[0])
    merged = []
    for pos, color in raw:
        if merged and abs(merged[-1][0] - pos) < 1e-12:
            merged[-1] = (pos, color)
        else:
            merged.append((pos, color))
    if len(merged) == 1:
        merged.append((1.0 if merged[0][0] < 1.0 else 0.0, merged[0][1]))
        merged.sort(key=lambda item: item[0])
    if merged[0][0] > 0.0:
        merged.insert(0, (0.0, merged[0][1]))
    if merged[-1][0] < 1.0:
        merged.append((1.0, merged[-1][1]))
    return merged


def gradient_stops_to_percent(stops):
    return [
        {"position": round(float(pos) * 100.0, 6), "color": color}
        for pos, color in normalize_gradient_stops(stops)
    ]


def gradient_field(direction, width=256, height=256):
    """Create a normalized scalar field for linear/diagonal/radial gradients."""
    x = np.linspace(0.0, 1.0, max(2, int(width)))
    y = np.linspace(0.0, 1.0, max(2, int(height)))
    xx, yy = np.meshgrid(x, y)
    if direction == "Right → Left":
        t = 1.0 - xx
    elif direction == "Bottom → Top":
        t = yy
    elif direction == "Top → Bottom":
        t = 1.0 - yy
    elif direction == "Top Left → Bottom Right":
        t = (xx + (1.0 - yy)) / 2.0
    elif direction == "Bottom Right → Top Left":
        t = 1.0 - (xx + (1.0 - yy)) / 2.0
    elif direction == "Bottom Left → Top Right":
        t = (xx + yy) / 2.0
    elif direction == "Top Right → Bottom Left":
        t = 1.0 - (xx + yy) / 2.0
    elif direction in {"Center → Outside", "Outside → Center"}:
        dx = (xx - 0.5) / 0.5
        dy = (yy - 0.5) / 0.5
        t = np.sqrt(dx * dx + dy * dy) / np.sqrt(2.0)
        t = np.clip(t, 0.0, 1.0)
        if direction == "Outside → Center":
            t = 1.0 - t
    else:  # Left → Right and fallback
        t = xx
    return np.clip(t, 0.0, 1.0)


class GradientColorDialog(QtWidgets.QDialog):
    """Solid or multi-stop gradient editor shared by lines, areas, and markers."""

    def __init__(self, parent=None, title="Color", spec=None, directions=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(540, 620)

        spec = dict(spec or {})
        self.directions = list(directions or LINE_GRADIENT_DIRECTIONS)
        self.solid_color = spec.get("color") or spec.get("start_color") or "#000000"
        self.stops = gradient_stops_to_percent(
            spec.get("stops") or [
                {"position": 0.0, "color": spec.get("start_color") or self.solid_color},
                {"position": 100.0, "color": spec.get("end_color") or "#FFFFFF"},
            ]
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        mode_box = QGroupBox("Color type")
        mode_l = QHBoxLayout(mode_box)
        self.solid_radio = QRadioButton("Solid")
        self.gradient_radio = QRadioButton("Gradient")
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.solid_radio)
        self.mode_group.addButton(self.gradient_radio)
        mode_l.addWidget(self.solid_radio)
        mode_l.addWidget(self.gradient_radio)
        mode_l.addStretch(1)
        root.addWidget(mode_box)

        form = QFormLayout()
        self.solid_btn = QPushButton()
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(self.directions)
        direction = spec.get("direction") or self.directions[0]
        if direction in self.directions:
            self.direction_combo.setCurrentText(direction)
        form.addRow("Solid color", self.solid_btn)
        form.addRow("Direction", self.direction_combo)
        root.addLayout(form)

        palette_group = QGroupBox("Color palette")
        palette_form = QFormLayout(palette_group)
        self.palette_combo = QComboBox()
        populate_sequential_palette_combo(self.palette_combo)
        palette_index = self.palette_combo.findData(spec.get("palette_name"))
        if palette_index >= 0:
            self.palette_combo.setCurrentIndex(palette_index)
        self.palette_position_spin = QDoubleSpinBox()
        self.palette_position_spin.setRange(0.0, 100.0)
        self.palette_position_spin.setDecimals(1)
        self.palette_position_spin.setSingleStep(5.0)
        self.palette_position_spin.setSuffix(" %")
        self.palette_position_spin.setValue(float(spec.get("palette_position", 80.0)))
        palette_position_widget = QWidget()
        palette_position_layout = QHBoxLayout(palette_position_widget)
        palette_position_layout.setContentsMargins(0, 0, 0, 0)
        palette_position_layout.setSpacing(6)
        palette_position_layout.addWidget(self.palette_position_spin, 1)
        self.palette_swatch = QLabel()
        self.palette_swatch.setFixedSize(56, 28)
        self.palette_swatch.setFrameShape(QFrame.Box)
        palette_position_layout.addWidget(self.palette_swatch)
        self.use_palette_color_btn = QPushButton("Use as solid color")
        self.use_palette_gradient_btn = QPushButton("Use full palette as gradient")
        palette_buttons = QWidget()
        palette_buttons_layout = QHBoxLayout(palette_buttons)
        palette_buttons_layout.setContentsMargins(0, 0, 0, 0)
        palette_buttons_layout.setSpacing(6)
        palette_buttons_layout.addWidget(self.use_palette_color_btn)
        palette_buttons_layout.addWidget(self.use_palette_gradient_btn)
        palette_form.addRow("Palette", self.palette_combo)
        palette_form.addRow("Position", palette_position_widget)
        palette_form.addRow("", palette_buttons)
        root.addWidget(palette_group)

        stops_group = QGroupBox("Gradient stops")
        stops_layout = QVBoxLayout(stops_group)
        self.stop_table = QTableWidget()
        self.stop_table.setColumnCount(2)
        self.stop_table.setHorizontalHeaderLabels(["Position (%)", "Color"])
        self.stop_table.verticalHeader().setVisible(False)
        self.stop_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.stop_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.stop_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.stop_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.stop_table.setMinimumHeight(180)
        stops_layout.addWidget(self.stop_table)
        stop_buttons = QHBoxLayout()
        add_btn = QPushButton("+ Add stop")
        remove_btn = QPushButton("Remove")
        add_btn.clicked.connect(self._add_stop)
        remove_btn.clicked.connect(self._remove_stop)
        stop_buttons.addWidget(add_btn)
        stop_buttons.addWidget(remove_btn)
        stops_layout.addLayout(stop_buttons)
        root.addWidget(stops_group, 1)

        self.preview = QLabel("Gradient preview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(54)
        self.preview.setFrameShape(QFrame.Box)
        root.addWidget(self.preview)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.solid_btn.clicked.connect(self._choose_solid)
        self.solid_radio.toggled.connect(self._update_states)
        self.gradient_radio.toggled.connect(self._update_states)
        self.direction_combo.currentTextChanged.connect(self._update_preview)
        self.palette_combo.currentTextChanged.connect(self._update_palette_swatch)
        self.palette_position_spin.valueChanged.connect(self._update_palette_swatch)
        self.use_palette_color_btn.clicked.connect(self._use_palette_color)
        self.use_palette_gradient_btn.clicked.connect(self._use_palette_gradient)

        self._rebuild_stop_table()
        if spec.get("mode") == "gradient":
            self.gradient_radio.setChecked(True)
        else:
            self.solid_radio.setChecked(True)
        self._update_solid_button()
        self._update_palette_swatch()
        self._update_states()

    @staticmethod
    def _text_color(hex_color):
        c = QtGui.QColor(hex_color)
        luminance = 0.299*c.red() + 0.587*c.green() + 0.114*c.blue()
        return "#000000" if luminance >= 150 else "#FFFFFF"

    def _style_color_button(self, btn, color):
        btn.setText(color.upper())
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {color}; color: {self._text_color(color)}; }}"
        )

    def _update_solid_button(self):
        self._style_color_button(self.solid_btn, self.solid_color)
        self._update_preview()

    def _choose_solid(self):
        color = QColorDialog.getColor(QtGui.QColor(self.solid_color), self, "Choose color")
        if color.isValid():
            self.solid_color = color.name()
            self._update_solid_button()

    def _choose_stop_color(self, index):
        if not (0 <= index < len(self.stops)):
            return
        current = self.stops[index]["color"]
        color = QColorDialog.getColor(QtGui.QColor(current), self, "Choose gradient stop color")
        if not color.isValid():
            return
        self.stops[index]["color"] = color.name()
        self._rebuild_stop_table(select_row=index)

    def _palette_color(self):
        return sequential_palette_color(
            selected_sequential_palette(self.palette_combo),
            self.palette_position_spin.value(),
        )

    def _update_palette_swatch(self, *_args):
        color = self._palette_color()
        palette_name = selected_sequential_palette(self.palette_combo)
        self.palette_swatch.setToolTip(
            f"{SEQUENTIAL_PALETTE_LABELS.get(palette_name, palette_name)} "
            f"{self.palette_position_spin.value():g}%: {color.upper()}"
        )
        self.palette_swatch.setStyleSheet(
            f"QLabel {{ background-color: {color}; border: 1px solid #777; }}"
        )

    def _use_palette_color(self):
        self.solid_color = self._palette_color()
        self.solid_radio.setChecked(True)
        self._update_solid_button()

    def _use_palette_gradient(self):
        palette = selected_sequential_palette(self.palette_combo)
        self.stops = [
            {"position": position, "color": sequential_palette_color(palette, position)}
            for position in (0.0, 25.0, 50.0, 75.0, 100.0)
        ]
        self.gradient_radio.setChecked(True)
        self._rebuild_stop_table()

    def _set_stop_position(self, index, value):
        if 0 <= index < len(self.stops):
            self.stops[index]["position"] = float(value)
            self._update_preview()

    def _rebuild_stop_table(self, select_row=None):
        self.stop_table.blockSignals(True)
        self.stop_table.setRowCount(len(self.stops))
        for row, stop in enumerate(self.stops):
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 100.0)
            spin.setDecimals(1)
            spin.setSingleStep(1.0)
            spin.setValue(float(stop["position"]))
            spin.valueChanged.connect(lambda value, r=row: self._set_stop_position(r, value))
            self.stop_table.setCellWidget(row, 0, spin)
            btn = QPushButton()
            self._style_color_button(btn, stop["color"])
            btn.clicked.connect(lambda _checked=False, r=row: self._choose_stop_color(r))
            self.stop_table.setCellWidget(row, 1, btn)
        self.stop_table.blockSignals(False)
        if self.stops:
            row = len(self.stops) - 1 if select_row is None else max(0, min(select_row, len(self.stops)-1))
            self.stop_table.setCurrentCell(row, 0)
            self.stop_table.selectRow(row)
        self._update_preview()

    def _add_stop(self):
        stops = normalize_gradient_stops(self.stops)
        # Put a new stop into the largest gap and interpolate a visually neutral color from the colormap.
        gaps = [(stops[i+1][0]-stops[i][0], i) for i in range(len(stops)-1)]
        _gap, idx = max(gaps, key=lambda item: item[0])
        pos = (stops[idx][0] + stops[idx+1][0]) / 2.0
        cmap = LinearSegmentedColormap.from_list("stop_picker", stops)
        color = mpl.colors.to_hex(cmap(pos), keep_alpha=False)
        self.stops.append({"position": pos*100.0, "color": color})
        self._rebuild_stop_table(select_row=len(self.stops)-1)

    def _remove_stop(self):
        if len(self.stops) <= 2:
            QMessageBox.information(self, "Gradient stops", "Gradient에는 최소 2개의 색상 stop이 필요합니다.")
            return
        row = self.stop_table.currentRow()
        if 0 <= row < len(self.stops):
            del self.stops[row]
            self._rebuild_stop_table(select_row=min(row, len(self.stops)-1))

    def _update_states(self, *_args):
        gradient = self.gradient_radio.isChecked()
        self.solid_btn.setEnabled(not gradient)
        self.direction_combo.setEnabled(gradient)
        self.stop_table.setEnabled(gradient)
        self._update_preview()

    def _preview_css(self):
        stops = normalize_gradient_stops(self.stops)
        direction = self.direction_combo.currentText()
        css_stops = stops
        if direction == "Outside → Center":
            css_stops = sorted([(1.0-p, c) for p, c in stops], key=lambda item: item[0])
        stop_text = ", ".join(f"stop:{p:.6f} {c}" for p, c in css_stops)
        if direction in {"Center → Outside", "Outside → Center"}:
            return f"qradialgradient(cx:0.5,cy:0.5,radius:0.72,fx:0.5,fy:0.5,{stop_text})"
        coords = {
            "Left → Right": (0, 0.5, 1, 0.5),
            "Right → Left": (1, 0.5, 0, 0.5),
            "Bottom → Top": (0.5, 1, 0.5, 0),
            "Top → Bottom": (0.5, 0, 0.5, 1),
            "Top Left → Bottom Right": (0, 0, 1, 1),
            "Bottom Right → Top Left": (1, 1, 0, 0),
            "Bottom Left → Top Right": (0, 1, 1, 0),
            "Top Right → Bottom Left": (1, 0, 0, 1),
            "Start → End": (0, 0.5, 1, 0.5),
            "End → Start": (1, 0.5, 0, 0.5),
        }
        x1, y1, x2, y2 = coords.get(direction, (0, 0.5, 1, 0.5))
        return f"qlineargradient(x1:{x1},y1:{y1},x2:{x2},y2:{y2},{stop_text})"

    def _update_preview(self, *_args):
        if self.gradient_radio.isChecked():
            self.preview.setText("")
            self.preview.setStyleSheet(
                f"QLabel {{ background: {self._preview_css()}; border: 1px solid #777; }}"
            )
        else:
            self.preview.setText(self.solid_color.upper())
            self.preview.setStyleSheet(
                f"QLabel {{ background-color: {self.solid_color}; color: {self._text_color(self.solid_color)}; border: 1px solid #777; }}"
            )

    def result_spec(self):
        palette_state = {
            "palette_name": selected_sequential_palette(self.palette_combo),
            "palette_position": float(self.palette_position_spin.value()),
        }
        stops = normalize_gradient_stops(self.stops)
        percent_stops = gradient_stops_to_percent(stops)
        start_color = stops[0][1]
        end_color = stops[-1][1]
        if self.gradient_radio.isChecked():
            return {
                **palette_state,
                "mode": "gradient",
                "color": start_color,
                "start_color": start_color,
                "end_color": end_color,
                "stops": percent_stops,
                "direction": self.direction_combo.currentText(),
            }
        return {
            **palette_state,
            "mode": "solid",
            "color": self.solid_color,
            "start_color": self.solid_color,
            "end_color": self.solid_color,
            "stops": [
                {"position": 0.0, "color": self.solid_color},
                {"position": 100.0, "color": self.solid_color},
            ],
            "direction": self.direction_combo.currentText(),
        }


class SeriesPaletteDialog(QtWidgets.QDialog):
    """Assign ordered shades from one sequential palette to multiple series."""

    def __init__(self, series_labels, parent=None):
        super().__init__(parent)
        self.series_labels = list(series_labels)
        self.setWindowTitle("Apply palette to series")
        self.setModal(True)
        self.resize(500, 430)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        explanation = QLabel(
            "선택된 데이터 순서대로 같은 색상 계열의 밝은색에서 어두운색을 배정합니다."
        )
        explanation.setWordWrap(True)
        root.addWidget(explanation)

        form = QFormLayout()
        self.palette_combo = QComboBox()
        populate_sequential_palette_combo(self.palette_combo)
        self.start_spin = QDoubleSpinBox()
        self.start_spin.setRange(0.0, 100.0)
        self.start_spin.setDecimals(1)
        self.start_spin.setSingleStep(5.0)
        self.start_spin.setSuffix(" %")
        self.start_spin.setValue(30.0)
        self.end_spin = QDoubleSpinBox()
        self.end_spin.setRange(0.0, 100.0)
        self.end_spin.setDecimals(1)
        self.end_spin.setSingleStep(5.0)
        self.end_spin.setSuffix(" %")
        self.end_spin.setValue(90.0)
        self.reverse_check = QtWidgets.QCheckBox("Reverse series order")
        form.addRow("Palette", self.palette_combo)
        form.addRow("First series", self.start_spin)
        form.addRow("Last series", self.end_spin)
        form.addRow("", self.reverse_check)
        root.addLayout(form)

        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(3)
        self.preview_table.setHorizontalHeaderLabels(["Series", "Position", "Color"])
        self.preview_table.verticalHeader().setVisible(False)
        self.preview_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.preview_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.preview_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.preview_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.preview_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        root.addWidget(self.preview_table, 1)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.palette_combo.currentTextChanged.connect(self._update_preview)
        self.start_spin.valueChanged.connect(self._update_preview)
        self.end_spin.valueChanged.connect(self._update_preview)
        self.reverse_check.toggled.connect(self._update_preview)
        self._update_preview()

    def positions(self):
        count = len(self.series_labels)
        if count <= 1:
            values = [float(self.end_spin.value())]
        else:
            values = np.linspace(float(self.start_spin.value()), float(self.end_spin.value()), count).tolist()
        if self.reverse_check.isChecked():
            values.reverse()
        return values

    def colors(self):
        palette = selected_sequential_palette(self.palette_combo)
        return [sequential_palette_color(palette, value) for value in self.positions()]

    def _update_preview(self, *_args):
        positions = self.positions()
        colors = self.colors()
        self.preview_table.setRowCount(len(self.series_labels))
        for row, (label, position, color) in enumerate(zip(self.series_labels, positions, colors)):
            self.preview_table.setItem(row, 0, QTableWidgetItem(str(label)))
            position_item = QTableWidgetItem(f"{position:.1f}%")
            position_item.setTextAlignment(Qt.AlignCenter)
            self.preview_table.setItem(row, 1, position_item)
            color_item = QTableWidgetItem(color.upper())
            color_item.setBackground(QtGui.QColor(color))
            luminance = sum(component * weight for component, weight in zip(
                QtGui.QColor(color).getRgb()[:3], (0.299, 0.587, 0.114)
            ))
            color_item.setForeground(QtGui.QColor("#000000" if luminance >= 150 else "#FFFFFF"))
            self.preview_table.setItem(row, 2, color_item)


# =============================================================================
# Excel / CSV 읽기 함수
# =============================================================================

def get_sheet_names(file_name):
    """Return worksheet names, or one virtual sheet for CSV."""
    if Path(file_name).suffix.lower() == ".csv":
        return ["CSV"]
    with pd.ExcelFile(file_name) as excel_file:
        return excel_file.sheet_names


def read_table(file_name, sheet_name, header, **options):
    """Read a worksheet or a comma-delimited CSV with the same header options."""
    if Path(file_name).suffix.lower() == ".csv":
        try:
            return pd.read_csv(file_name, header=header, encoding="utf-8-sig",
                               skip_blank_lines=False, **options)
        except UnicodeDecodeError:
            return pd.read_csv(file_name, header=header, encoding="cp949",
                               skip_blank_lines=False, **options)
    return pd.read_excel(file_name, sheet_name=sheet_name, header=header, **options)


def get_headers(file_name, sheet_name, header_row):
    """지정한 행을 헤더로 사용하여 열 이름 목록을 반환한다."""

    df = read_table(
        file_name,
        sheet_name=sheet_name,
        header=header_row - 1,
        nrows=0,
    )

    return [
        str(col).strip() if pd.notna(col) else ""
        for col in df.columns
    ]


def load_datasets(
    file_name,
    sheet_name,
    header_row,
    x_data,
    y_data,
    legend_labels=None,
    series_x_data=None,
):
    """
    Excel에서 X/Y 데이터를 읽어 그래프용 데이터셋을 만든다.

    legend_labels의 각 값이 빈 문자열이면
    해당 Y 데이터의 원래 Excel 레이블을 그대로 사용한다.
    """

    df = read_table(
        file_name,
        sheet_name=sheet_name,
        header=header_row - 1,
    )

    df.columns = [
        str(col).strip() if pd.notna(col) else col
        for col in df.columns
    ]

    if x_data not in df.columns:
        raise ValueError(
            f"X 데이터 '{x_data}'를 찾을 수 없습니다.\n"
            f"사용 가능한 레이블: {list(df.columns)}"
        )

    if legend_labels is None:
        legend_labels = [""] * len(y_data)

    if len(y_data) != len(legend_labels):
        raise ValueError(
            "Y 데이터와 범례 레이블의 개수가 같아야 합니다."
        )

    data_dict = {}

    for y_name, legend_name in zip(y_data, legend_labels):

        if y_name not in df.columns:
            raise ValueError(
                f"Y 데이터 '{y_name}'를 찾을 수 없습니다."
            )

        y = pd.to_numeric(df[y_name], errors="coerce")
        x_name = (series_x_data or {}).get(y_name) or x_data
        if x_name not in df.columns:
            raise ValueError(f"'{y_name}'의 X 데이터 '{x_name}'를 찾을 수 없습니다.")
        x = pd.to_numeric(df[x_name], errors="coerce")

        display_label = legend_name.strip()

        if display_label == "":
            display_label = y_name

        # 원래 Excel 열 이름을 key로 사용한다.
        # 범례명이 서로 같아도 데이터가 덮어써지지 않는다.
        # Each series may populate different spreadsheet rows. Empty cells in
        # other rows must not break the line between this series' valid points.
        valid = np.isfinite(x) & np.isfinite(y)
        data_dict[y_name] = {
            "x": x.loc[valid].reset_index(drop=True),
            "y": y.loc[valid].reset_index(drop=True),
            "label": display_label,
        }

    return data_dict


def find_nearest_valid_point(dataset, target_x):
    """target_x와 가장 가까운 유효한 (x, y) 데이터 포인트를 반환한다."""

    x = pd.to_numeric(dataset["x"], errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(dataset["y"], errors="coerce").to_numpy(dtype=float)

    valid = np.isfinite(x) & np.isfinite(y)

    if not np.any(valid):
        raise ValueError("오차막대를 표시할 유효한 데이터 포인트가 없습니다.")

    valid_indices = np.flatnonzero(valid)
    local_index = int(np.argmin(np.abs(x[valid] - target_x)))
    index = int(valid_indices[local_index])

    return float(x[index]), float(y[index])


# =============================================================================
# 그래프 함수
# =============================================================================

def draw_graph(
    ax,
    data_dict,
    graph_title="",
    x_axis_label="",
    y_axis_label="",
    y2_on=False,
    y2_axis_label="",
    grid_on=False,
    x_min=None,
    x_max=None,
    y_min=None,
    y_max=None,
    y2_min=None,
    y2_max=None,
    origin_x=None,
    origin_y=None,
    top_spine_on=True,
    right_spine_on=True,
    legend_on=True,
    legend_frame_on=True,
    legend_location="Top Right",
    error_label_settings=None,
    error_line_width=1.5,
    error_cap_width=1.5,
    error_cap_on=True,
    error_cap_size=4.0,
    line_settings=None,
    line_order=None,
    point_settings=None,
    area_lines=None,
    area_regions=None,
    axis_line_width=None,
    axis_font_family=None,
    text_styles=None,
    text_spacing=None,
    major_x_step=None,
    major_y_step=None,
    major_y2_step=None,
    x_decimals=None,
    y_decimals=None,
    y2_decimals=None,
    tick_mode="Default",
    tick_width=None,
    tick_length=None,
    minor_ticks_on=False,
    minor_x_step=None,
    minor_y_step=None,
    minor_y2_step=None,
    x_log_on=False,
    y_log_on=False,
    y2_log_on=False,
    x_log_tick_values=None,
    y_log_tick_values=None,
    y2_log_tick_values=None,
    element_bounds=None,
):
    """그래프, 보조 Y2축, 포인트, 오차막대, Area 객체를 그린다."""

    # Validate explicit limits before changing the current preview.
    for enabled, name, limits in (
        (x_log_on, "X", (x_min, x_max, origin_x)),
        (y_log_on, "Y1", (y_min, y_max, origin_y)),
        (y2_on and y2_log_on, "Y2", (y2_min, y2_max)),
    ):
        if enabled and any(value is not None and (not np.isfinite(value) or value <= 0) for value in limits):
            raise ValueError(f"{name} 로그 축의 범위와 원점은 0보다 큰 유한한 값이어야 합니다.")

    positive_data = {"X": False, "Y1": False, "Y2": False}
    used_axes = set()
    for source, dataset in data_dict.items():
        side = "Y2" if y2_on and (line_settings or {}).get(source, {}).get("axis") == "Y2" else "Y1"
        used_axes.update(("X", side))
        x = np.asarray(pd.to_numeric(dataset["x"], errors="coerce"), dtype=float)
        y = np.asarray(pd.to_numeric(dataset["y"], errors="coerce"), dtype=float)
        valid = np.isfinite(x) & np.isfinite(y)
        if x_log_on:
            valid &= x > 0
        logarithmic_y = y2_log_on if side == "Y2" else y_log_on
        if logarithmic_y:
            valid &= y > 0
        if np.any(valid):
            positive_data["X"] = positive_data[side] = True
    for name, enabled in (("X", x_log_on), ("Y1", y_log_on), ("Y2", y2_on and y2_log_on)):
        if enabled and name in used_axes and not positive_data[name]:
            raise ValueError(f"{name} 로그 축에 표시할 양수 데이터가 없습니다.")

    ax.clear()

    if line_settings is None:
        line_settings = {}
    if error_label_settings is None:
        error_label_settings = {}
    if point_settings is None:
        point_settings = []
    if area_lines is None:
        area_lines = []
    if area_regions is None:
        area_regions = []
    if text_styles is None:
        text_styles = {}
    if text_spacing is None:
        text_spacing = {}

    # 이전 twinx 축은 plot_graph에서 제거한 뒤 여기서 필요할 때 다시 만든다.
    ax2 = ax.twinx() if y2_on else None
    if ax2 is not None:
        ax2.patch.set_visible(False)

    for target, dimension, logarithmic in (
        (ax, "x", x_log_on), (ax, "y", y_log_on), (ax2, "y", y2_log_on),
    ):
        if target is not None:
            setter = getattr(target, f"set_{dimension}scale")
            if logarithmic:
                setter("log", base=10, nonpositive="mask")
            else:
                setter("linear")

    def get_line_style(style_name, gap=3.0):
        gap = max(0.0, float(gap))
        if style_name == "Solid":
            return "-"
        if style_name == "Dashed":
            return (0, (6.0, gap))
        if style_name == "Dotted":
            return (0, (1.0, gap))
        if style_name == "Dash-dot":
            return (0, (6.0, gap, 1.0, gap))
        if style_name == "None":
            return ""
        return "-"

    marker_map = {
        "None": None,
        "Circle": "o",
        "Square": "s",
        "Triangle": "^",
        "Diamond": "D",
        "X": "x",
        "Plus": "+",
    }

    def _stops_from_setting(setting, prefix="gradient", fallback_start="#000000", fallback_end="#FFFFFF"):
        if prefix:
            stops = setting.get(f"{prefix}_stops")
            start = setting.get(f"{prefix}_start", fallback_start)
            end = setting.get(f"{prefix}_end", fallback_end)
        else:
            stops = setting.get("stops")
            start = fallback_start
            end = fallback_end
        return normalize_gradient_stops(stops, start, end)

    def gradient_rgba(stops, count, reverse=False):
        count = max(1, int(count))
        normalized = normalize_gradient_stops(stops)
        cmap = LinearSegmentedColormap.from_list("multi_gradient", normalized)
        t = np.linspace(0.0, 1.0, count)
        if reverse:
            t = 1.0 - t
        return np.asarray(cmap(t), dtype=float)

    def add_gradient_polyline(target, x, y, stops, linewidth, linestyle, zorder, reverse=False):
        x = np.asarray(pd.to_numeric(x, errors="coerce"), dtype=float)
        y = np.asarray(pd.to_numeric(y, errors="coerce"), dtype=float)
        if len(x) < 2 or len(y) < 2:
            return
        points = np.column_stack([x, y])
        valid_pair = np.isfinite(points[:-1]).all(axis=1) & np.isfinite(points[1:]).all(axis=1)
        if not np.any(valid_pair):
            return
        segments_all = np.stack([points[:-1], points[1:]], axis=1)
        segments = segments_all[valid_pair]
        colors_all = gradient_rgba(stops, len(segments_all), reverse=reverse)
        colors = colors_all[valid_pair]
        collection = LineCollection(
            segments, colors=colors, linewidths=float(linewidth),
            linestyles=linestyle, zorder=zorder, capstyle="round", joinstyle="round"
        )
        target.add_collection(collection)
        finite_points = points[np.isfinite(points).all(axis=1)]
        if len(finite_points):
            target.update_datalim(finite_points)
            target.autoscale_view()

    def marker_gradient_image(marker_symbol, stops, direction, resolution=72):
        """Render one filled marker as an RGBA gradient image."""
        marker_style = MarkerStyle(marker_symbol)
        path = marker_style.get_path().transformed(marker_style.get_transform())
        ext = path.get_extents()
        pad_x = max(ext.width * 0.08, 0.03)
        pad_y = max(ext.height * 0.08, 0.03)
        aspect = max(0.1, min(10.0, (ext.height + 2 * pad_y) / (ext.width + 2 * pad_x)))
        resolution_x = int(resolution)
        resolution_y = max(12, int(round(resolution_x * aspect)))
        xs = np.linspace(ext.x0 - pad_x, ext.x1 + pad_x, resolution_x)
        ys = np.linspace(ext.y0 - pad_y, ext.y1 + pad_y, resolution_y)
        xxp, yyp = np.meshgrid(xs, ys)
        pts = np.column_stack([xxp.ravel(), yyp.ravel()])
        mask = path.contains_points(pts).reshape(resolution, resolution)
        if not np.any(mask):
            return None
        # OffsetImage uses image-row coordinates (top first); flip the Y-oriented field
        # so the direction labels match the graph's visual coordinates.
        field = np.flipud(gradient_field(direction, resolution, resolution))
        cmap = LinearSegmentedColormap.from_list("marker_gradient", normalize_gradient_stops(stops))
        rgba = np.asarray(cmap(field), dtype=float)
        rgba[..., 3] *= mask.astype(float)
        return rgba

    def draw_marker(target, x, y, marker_symbol, marker_size, edge_color, face_spec, zorder, alpha=1.0, edge_width=1.5):
        """Draw a marker with solid/auto face or an internal multi-stop gradient."""
        alpha = min(1.0, max(0.0, float(alpha)))
        mode = face_spec.get("mode", "solid")
        if mode != "gradient" or marker_symbol in {"x", "+", None}:
            face_color = face_spec.get("color") or edge_color
            target.scatter(
                [x], [y], marker=marker_symbol or "o", s=float(marker_size) ** 2,
                facecolors=face_color, edgecolors=edge_color, linewidths=float(edge_width),
                alpha=alpha, zorder=zorder, label="_nolegend_"
            )
            return
        rgba = marker_gradient_image(
            marker_symbol, face_spec.get("stops"),
            face_spec.get("direction", "Center → Outside")
        )
        if rgba is None:
            target.scatter(
                [x], [y], marker=marker_symbol, s=float(marker_size) ** 2,
                c=[face_spec.get("color") or edge_color], alpha=alpha,
                zorder=zorder, label="_nolegend_"
            )
            return
        rgba = np.asarray(rgba, dtype=float).copy()
        rgba[..., 3] *= alpha
        desired_px = max(1.0, float(marker_size) * float(target.figure.dpi) / 72.0)
        zoom = desired_px / rgba.shape[1]
        image = OffsetImage(rgba, zoom=zoom, interpolation="bilinear")
        artist = AnnotationBbox(
            image, (x, y), xycoords="data", frameon=False, pad=0.0,
            box_alignment=(0.5, 0.5), zorder=zorder
        )
        artist.set_clip_on(True)
        target.add_artist(artist)
        # Keep the marker edge crisp and independent from the face gradient.
        target.scatter(
            [x], [y], marker=marker_symbol, s=float(marker_size) ** 2,
            facecolors="none", edgecolors=edge_color, linewidths=float(edge_width),
            alpha=alpha, zorder=zorder + 0.01, label="_nolegend_"
        )

    def target_axis(axis_name):
        if axis_name == "Y2" and ax2 is not None:
            return ax2
        return ax

    # Area: filled regions first, then guide lines. Both stay behind data series.
    for region in area_regions:
        if not region.get("show", True):
            continue
        target = target_axis(region.get("axis", "Y"))
        xmin = float(region["x_min"])
        xmax = float(region["x_max"])
        ymin = float(region["y_min"])
        ymax = float(region["y_max"])
        style_name = region.get("border_style", "None")
        edgecolor = "none" if style_name == "None" else region.get("border_color", "#000000")
        linestyle = "-" if style_name == "None" else get_line_style(style_name, region.get("border_gap", 3.0))
        fill_mode = region.get("fill_mode", "solid")
        alpha = float(region.get("alpha", 0.3))
        if fill_mode == "gradient":
            start = region.get("fill_start_color", region.get("fill_color", "#D9D9D9"))
            end = region.get("fill_end_color", "#FFFFFF")
            direction = region.get("fill_direction", "Left → Right")
            stops = normalize_gradient_stops(region.get("fill_stops"), start, end)
            cmap = LinearSegmentedColormap.from_list("region_gradient", stops)
            grad = gradient_field(direction, 256, 256)
            target.imshow(
                grad, extent=[xmin, xmax, ymin, ymax], origin="lower",
                aspect="auto", cmap=cmap, alpha=alpha, interpolation="bicubic", zorder=0.45
            )
            facecolor = "none"
        else:
            facecolor = region.get("fill_color", "#D9D9D9")
        rect = Rectangle(
            (xmin, ymin),
            xmax - xmin,
            ymax - ymin,
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=float(region.get("border_width", 1.5)) if style_name != "None" else 0.0,
            linestyle=linestyle,
            alpha=alpha if fill_mode != "gradient" else 1.0,
            zorder=0.5,
        )
        target.add_patch(rect)

    for guide in area_lines:
        if not guide.get("show", True):
            continue
        target = target_axis(guide.get("axis", "Y"))
        x1, y1 = float(guide["x1"]), float(guide["y1"])
        x2, y2 = float(guide["x2"]), float(guide["y2"])
        style = get_line_style(guide.get("style", "Solid"), guide.get("gap", 3.0))
        width = float(guide.get("width", 1.5))
        color_mode = guide.get("color_mode", "solid")
        start_color = guide.get("gradient_start", guide.get("color", "#000000"))
        end_color = guide.get("gradient_end", "#FFFFFF")
        stops = normalize_gradient_stops(guide.get("gradient_stops"), start_color, end_color)
        reverse = guide.get("gradient_direction", "Start → End") == "End → Start"
        if color_mode == "gradient":
            # Fine sampling keeps the color transition smooth, including around a break.
            t = np.linspace(0.0, 1.0, 240)
            gx = x1 + (x2 - x1) * t
            gy = y1 + (y2 - y1) * t
            if guide.get("break_on", False):
                b1 = float(guide.get("break_start", 40.0)) / 100.0
                b2 = float(guide.get("break_end", 60.0)) / 100.0
                keep = (t <= b1) | (t >= b2)
                # NaNs deliberately split the collection at the omitted range.
                gx = gx.copy(); gy = gy.copy(); gx[~keep] = np.nan; gy[~keep] = np.nan
            add_gradient_polyline(target, gx, gy, stops, width, style, 1.7, reverse=reverse)
        else:
            kwargs = dict(
                color=guide.get("color", "#000000"), linewidth=width,
                linestyle=style, zorder=1.7, label="_nolegend_",
            )
            if guide.get("break_on", False):
                b1 = float(guide.get("break_start", 40.0)) / 100.0
                b2 = float(guide.get("break_end", 60.0)) / 100.0
                bx1 = x1 + (x2 - x1) * b1
                by1 = y1 + (y2 - y1) * b1
                bx2 = x1 + (x2 - x1) * b2
                by2 = y1 + (y2 - y1) * b2
                target.plot([x1, bx1], [y1, by1], **kwargs)
                target.plot([bx2, x2], [by2, y2], **kwargs)
            else:
                target.plot([x1, x2], [y1, y2], **kwargs)

    line_by_source = {}
    axis_by_source = {}

    if line_order is None:
        ordered_sources = list(data_dict.keys())
    else:
        ordered_sources = [name for name in line_order if name in data_dict]
        ordered_sources += [name for name in data_dict if name not in ordered_sources]

    series_count = len(ordered_sources)
    priority_index = {source: index for index, source in enumerate(ordered_sources)}
    default_colors = mpl.rcParams["axes.prop_cycle"].by_key().get("color", ["C0"])

    for auto_index, (source_name, dataset) in enumerate(data_dict.items()):
        index = priority_index.get(source_name, series_count - 1)
        style = line_settings.get(source_name, {})
        axis_name = style.get("axis", "Y") if y2_on else "Y"
        target = target_axis(axis_name)
        axis_by_source[source_name] = target

        auto_color = default_colors[auto_index % len(default_colors)]
        color_mode = style.get("color_mode", "auto" if not style.get("color") else "solid")
        base_color = style.get("color") or auto_color
        line_style = get_line_style(style.get("style", "Solid"), style.get("gap", 3.0))
        z = 2.0 + 0.35 * ((series_count - index) / (series_count + 1))
        marker_name = style.get("marker", "None")
        legacy_marker_size = float(style.get("marker_size", 6.0))
        marker_width_cm = float(style.get("marker_width_cm", points_to_cm(legacy_marker_size)))
        marker_height_cm = float(style.get("marker_height_cm", marker_width_cm))
        if marker_name == "Regular Polygon":
            marker_width_cm = float(
                style.get("marker_polygon_diameter_cm", marker_width_cm)
            )
            marker_height_cm = marker_width_cm
        marker_symbol = marker_geometry_path(
            marker_name,
            aspect_ratio=marker_height_cm / max(1e-9, marker_width_cm),
            rotation=float(style.get("marker_rotation", 0.0)),
            arm_ratio=float(style.get("marker_arm_ratio", 0.35)),
            polygon_sides=int(style.get("marker_polygon_sides", 6)),
        )
        marker_face_mode = style.get("marker_face_mode", "auto" if not style.get("marker_face_color") else "solid")
        marker_size = cm_to_points(marker_width_cm)
        marker_edge_width = float(style.get("marker_edge_width", 1.5))
        if color_mode == "gradient" and style.get("style", "Solid") != "None":
            start_color = style.get("gradient_start") or base_color
            end_color = style.get("gradient_end") or "#FFFFFF"
            stops = normalize_gradient_stops(style.get("gradient_stops"), start_color, end_color)
            reverse = style.get("gradient_direction", "Start → End") == "End → Start"
            add_gradient_polyline(
                target, dataset["x"], dataset["y"], stops,
                style.get("width", 1.5), line_style, z, reverse=reverse
            )
            proxy_color = end_color if reverse else start_color
            if marker_symbol is not None:
                xx = pd.to_numeric(dataset["x"], errors="coerce").to_numpy(dtype=float)
                yy = pd.to_numeric(dataset["y"], errors="coerce").to_numpy(dtype=float)
                valid = np.isfinite(xx) & np.isfinite(yy)
                marker_edge = style.get("marker_edge_color") or proxy_color
                if marker_face_mode == "gradient":
                    face_spec = {
                        "mode": "gradient",
                        "color": style.get("marker_face_color") or proxy_color,
                        "stops": normalize_gradient_stops(
                            style.get("marker_face_gradient_stops"),
                            style.get("marker_face_gradient_start", proxy_color),
                            style.get("marker_face_gradient_end", "#FFFFFF"),
                        ),
                        "direction": style.get("marker_face_gradient_direction", "Center → Outside"),
                    }
                    for px, py in zip(xx[valid], yy[valid]):
                        draw_marker(target, px, py, marker_symbol, marker_size, marker_edge, face_spec, z + 0.02, edge_width=marker_edge_width)
                elif marker_face_mode == "solid":
                    target.scatter(
                        xx[valid], yy[valid], marker=marker_symbol, s=marker_size**2,
                        facecolors=style.get("marker_face_color") or proxy_color,
                        edgecolors=marker_edge, linewidths=marker_edge_width, zorder=z + 0.02, label="_nolegend_"
                    )
                else:
                    colors = gradient_rgba(stops, int(np.count_nonzero(valid)), reverse=reverse)
                    target.scatter(
                        xx[valid], yy[valid], marker=marker_symbol,
                        s=marker_size**2, c=colors,
                        edgecolors=style.get("marker_edge_color") or None,
                        linewidths=marker_edge_width,
                        zorder=z + 0.02, label="_nolegend_"
                    )
            line = Line2D(
                [], [], color=proxy_color, linewidth=style.get("width", 1.5),
                linestyle=line_style, marker=marker_symbol, markersize=marker_size,
                markeredgecolor=style.get("marker_edge_color") or proxy_color,
                markeredgewidth=marker_edge_width,
                markerfacecolor=(style.get("marker_face_color") or proxy_color),
                label=dataset["label"]
            )
        else:
            marker_edge = style.get("marker_edge_color") or base_color
            marker_face = style.get("marker_face_color") or base_color
            use_embedded_marker = marker_symbol is not None and marker_face_mode != "gradient"
            line, = target.plot(
                dataset["x"], dataset["y"], label=dataset["label"],
                linewidth=style.get("width", 1.5), linestyle=line_style,
                marker=marker_symbol if use_embedded_marker else None,
                markersize=marker_size,
                markeredgecolor=marker_edge if use_embedded_marker else None,
                markerfacecolor=marker_face if use_embedded_marker else None,
                markeredgewidth=marker_edge_width,
                color=base_color, zorder=z,
            )
            if marker_symbol is not None and marker_face_mode == "gradient":
                xx = pd.to_numeric(dataset["x"], errors="coerce").to_numpy(dtype=float)
                yy = pd.to_numeric(dataset["y"], errors="coerce").to_numpy(dtype=float)
                valid = np.isfinite(xx) & np.isfinite(yy)
                face_spec = {
                    "mode": "gradient",
                    "color": marker_face,
                    "stops": normalize_gradient_stops(
                        style.get("marker_face_gradient_stops"),
                        style.get("marker_face_gradient_start", marker_face),
                        style.get("marker_face_gradient_end", "#FFFFFF"),
                    ),
                    "direction": style.get("marker_face_gradient_direction", "Center → Outside"),
                }
                for px, py in zip(xx[valid], yy[valid]):
                    draw_marker(target, px, py, marker_symbol, marker_size, marker_edge, face_spec, z + 0.02, edge_width=marker_edge_width)
        line_by_source[source_name] = line

    # Point markers: data lines보다 위, error bar보다 아래.
    for setting in point_settings:
        if not setting.get("show", True):
            continue
        placement = setting.get("placement", "coordinate" if setting.get("y") is not None else "data")
        source = setting.get("source")
        if placement == "data":
            if source not in data_dict:
                continue
            point_x, point_y = find_nearest_valid_point(data_dict[source], float(setting["x"]))
            line_color = line_by_source[source].get_color()
            target = axis_by_source.get(source, ax)
        else:
            point_x = float(setting["x"])
            point_y = float(setting["y"])
            line_color = MATPLOTLIB_TAB10_COLORS[0]
            target = ax2 if setting.get("axis") == "Y2" and ax2 is not None else ax

        marker_name = setting.get("marker_style", "Circle")
        width_cm = float(setting.get("marker_width_cm", points_to_cm(float(setting.get("marker_size", 6.0)))))
        height_cm = float(setting.get("marker_height_cm", width_cm))
        if marker_name == "Regular Polygon":
            width_cm = height_cm = float(setting.get("marker_polygon_diameter_cm", width_cm))
        marker = marker_geometry_path(
            marker_name,
            aspect_ratio=height_cm / max(1e-9, width_cm),
            rotation=float(setting.get("marker_rotation", 0.0)),
            arm_ratio=float(setting.get("marker_arm_ratio", 0.35)),
            polygon_sides=int(setting.get("marker_polygon_sides", 6)),
        )
        if marker is None:
            continue
        edge_color = setting.get("edge_color") or line_color
        face_mode = setting.get("face_mode", "auto" if not setting.get("face_color") else "solid")
        face_color = setting.get("face_color") or line_color
        face_spec = {
            "mode": "gradient" if face_mode == "gradient" else "solid",
            "color": face_color,
            "stops": normalize_gradient_stops(
                setting.get("face_stops"),
                setting.get("face_gradient_start", face_color),
                setting.get("face_gradient_end", "#FFFFFF"),
            ),
            "direction": setting.get("face_gradient_direction", "Center → Outside"),
        }
        draw_marker(
            target, point_x, point_y, marker, cm_to_points(width_cm),
            edge_color, face_spec, 3.5,
            edge_width=float(setting.get("marker_edge_width", 1.5)),
        )

    # Error bars are always on top of data, point, and Area objects.
    for source, label_setting in error_label_settings.items():
        if not label_setting.get("show", False) or source not in data_dict:
            continue
        dataset = data_dict[source]
        mode = label_setting.get("mode", "±")
        line_color = line_by_source[source].get_color()
        error_color = label_setting.get("edge_color") or line_color
        marker_face = label_setting.get("face_color") or line_color
        marker_on = bool(label_setting.get("marker_on", True))
        marker = marker_map.get(label_setting.get("marker_style", "Circle"), "o") if marker_on else "none"
        transparency = min(100.0, max(0.0, float(label_setting.get("transparency", 0.0))))
        error_alpha = 1.0 - transparency / 100.0
        target = axis_by_source.get(source, ax)

        for point_setting in label_setting.get("points", []):
            if not point_setting.get("enabled", True):
                continue
            if point_setting.get("y") is not None:
                point_x = float(point_setting["x"])
                point_y = float(point_setting["y"])
            else:
                point_x, point_y = find_nearest_valid_point(dataset, point_setting["x"])
            if mode == "±":
                error_value = point_setting["error"]
                if error_value < 0:
                    raise ValueError("± 오차값은 0 이상이어야 합니다.")
                yerr = error_value
            else:
                min_value, max_value = point_setting["min"], point_setting["max"]
                if min_value > max_value:
                    raise ValueError("오차막대 Min은 Max보다 작거나 같아야 합니다.")
                if min_value > point_y or max_value < point_y:
                    raise ValueError(
                        f"'{source}'의 X≈{point_x:g}에서 Y={point_y:g}입니다. Min ≤ Y ≤ Max가 되도록 입력하세요."
                    )
                yerr = np.array([[point_y - min_value], [max_value - point_y]])

            target.errorbar(
                point_x, point_y, yerr=yerr,
                fmt="none", linestyle="none",
                color=error_color, ecolor=error_color,
                elinewidth=error_line_width,
                capsize=error_cap_size if error_cap_on else 0,
                capthick=error_cap_width,
                alpha=error_alpha,
                zorder=4.5,
                label="_nolegend_",
            )
            if marker_on:
                face_mode = label_setting.get("face_mode", "auto" if not label_setting.get("face_color") else "solid")
                face_spec = {
                    "mode": "gradient" if face_mode == "gradient" else "solid",
                    "color": marker_face,
                    "stops": normalize_gradient_stops(
                        label_setting.get("face_stops"),
                        label_setting.get("face_gradient_start", marker_face),
                        label_setting.get("face_gradient_end", "#FFFFFF"),
                    ),
                    "direction": label_setting.get("face_gradient_direction", "Center → Outside"),
                }
                draw_marker(
                    target, point_x, point_y, marker, float(label_setting.get("marker_size", 6.0)),
                    error_color, face_spec, 4.6, alpha=error_alpha
                )

    # Elements can be the only source of data. Seed limits without creating
    # a dummy series (which would leak into legends and exports).
    for axis_name, points in (element_bounds or {}).items():
        target = target_axis(axis_name)
        target.update_datalim(points)
        target.set_autoscalex_on(True)
        target.set_autoscaley_on(True)
        target.autoscale_view()

    # Labels / limits
    ax.set_title(graph_title, pad=float(text_spacing.get("title", DEFAULT_TEXT_SPACING)))
    fallback_label_pad = float(text_spacing.get("axis_label", DEFAULT_TEXT_SPACING))
    x_label_pad = float(text_spacing.get("x_axis_label", fallback_label_pad))
    y_label_pad = float(text_spacing.get("y_axis_label", fallback_label_pad))
    y2_label_pad = float(text_spacing.get("y2_axis_label", fallback_label_pad))
    ax.set_xlabel(x_axis_label, labelpad=x_label_pad)
    ax.set_ylabel(y_axis_label, labelpad=y_label_pad)
    if ax2 is not None:
        ax2.set_ylabel(y2_axis_label, labelpad=y2_label_pad)

    cx0, cx1 = ax.get_xlim()
    cy0, cy1 = ax.get_ylim()
    ax.set_xlim(cx0 if x_min is None else x_min, cx1 if x_max is None else x_max)
    ax.set_ylim(cy0 if y_min is None else y_min, cy1 if y_max is None else y_max)
    if ax2 is not None:
        c20, c21 = ax2.get_ylim()
        ax2.set_ylim(c20 if y2_min is None else y2_min, c21 if y2_max is None else y2_max)

    if major_x_step is not None and not x_log_on:
        ax.xaxis.set_major_locator(MultipleLocator(major_x_step))
    if major_y_step is not None and not y_log_on:
        ax.yaxis.set_major_locator(MultipleLocator(major_y_step))
    if ax2 is not None and major_y2_step is not None and not y2_log_on:
        ax2.yaxis.set_major_locator(MultipleLocator(major_y2_step))

    for axis, logarithmic, values in (
        (ax.xaxis, x_log_on, x_log_tick_values),
        (ax.yaxis, y_log_on, y_log_tick_values),
        (ax2.yaxis if ax2 is not None else None, y2_log_on, y2_log_tick_values),
    ):
        if axis is not None and logarithmic and values:
            axis.set_major_locator(FixedLocator(values))
            axis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))

    # Major tick label decimal places. None keeps Matplotlib automatic formatting.
    if x_decimals is not None:
        ax.xaxis.set_major_formatter(FormatStrFormatter(f"%.{int(x_decimals)}f"))
    if y_decimals is not None:
        ax.yaxis.set_major_formatter(FormatStrFormatter(f"%.{int(y_decimals)}f"))
    if ax2 is not None and y2_decimals is not None:
        ax2.yaxis.set_major_formatter(FormatStrFormatter(f"%.{int(y2_decimals)}f"))

    if minor_ticks_on:
        ax.xaxis.set_minor_locator(LogLocator(base=10, subs=range(2, 10)) if x_log_on else (MultipleLocator(minor_x_step) if minor_x_step else AutoMinorLocator(2)))
        ax.yaxis.set_minor_locator(LogLocator(base=10, subs=range(2, 10)) if y_log_on else (MultipleLocator(minor_y_step) if minor_y_step else AutoMinorLocator(2)))
        if ax2 is not None:
            ax2.yaxis.set_minor_locator(LogLocator(base=10, subs=range(2, 10)) if y2_log_on else (MultipleLocator(minor_y2_step) if minor_y2_step else AutoMinorLocator(2)))
    else:
        ax.minorticks_off()
        if ax2 is not None:
            ax2.minorticks_off()

    ax.grid(grid_on)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(top_spine_on)
    ax.spines["right"].set_visible(right_spine_on if ax2 is None else False)
    if ax2 is not None:
        # Top frame is owned by the primary axis so it is not drawn twice.
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(right_spine_on)
        ax2.spines["left"].set_visible(False)
        ax2.spines["bottom"].set_visible(False)

    if axis_line_width is not None:
        for spine in ax.spines.values():
            spine.set_linewidth(axis_line_width)
        if ax2 is not None:
            ax2.spines["right"].set_linewidth(axis_line_width)
            ax2.spines["top"].set_linewidth(axis_line_width)

    if origin_x is not None:
        ax.spines["left"].set_position(("data", origin_x))
        ax.yaxis.set_ticks_position("left")
        ax.yaxis.set_label_position("left")
    if origin_y is not None:
        ax.spines["bottom"].set_position(("data", origin_y))
        ax.xaxis.set_ticks_position("bottom")
        ax.xaxis.set_label_position("bottom")

    fallback_tick_pad = float(text_spacing.get("tick", DEFAULT_TEXT_SPACING))
    x_tick_pad = float(text_spacing.get("x_tick", fallback_tick_pad))
    y_tick_pad = float(text_spacing.get("y_tick", fallback_tick_pad))
    y2_tick_pad = float(text_spacing.get("y2_tick", fallback_tick_pad))
    axes_for_ticks = [ax] + ([ax2] if ax2 is not None else [])
    # Tick strokes always follow the axis frame, including legacy projects
    # that stored a separate custom tick width.
    tick_width = float(axis_line_width if axis_line_width is not None else ax.spines["bottom"].get_linewidth())
    if tick_mode == "Custom" and tick_width is not None and tick_length is not None:
        ax.tick_params(axis="x", which="major", width=tick_width, length=tick_length, pad=x_tick_pad)
        ax.tick_params(axis="y", which="major", width=tick_width, length=tick_length, pad=y_tick_pad)
        if ax2 is not None:
            ax2.tick_params(axis="y", which="major", width=tick_width, length=tick_length, pad=y2_tick_pad)
        if minor_ticks_on:
            ax.tick_params(axis="both", which="minor", width=tick_width, length=max(0.0, tick_length * 0.5))
            if ax2 is not None:
                ax2.tick_params(axis="y", which="minor", width=tick_width, length=max(0.0, tick_length * 0.5))
    else:
        # Explicitly restore Matplotlib's default tick dimensions.  The Tick
        # master switch hides marks by setting their length to zero, and a
        # plain tick_params(pad=...) call does not undo that state.
        default_x_major_width = tick_width
        default_x_major_length = DEFAULT_TICK_LENGTH
        default_y_major_width = tick_width
        default_y_major_length = DEFAULT_TICK_LENGTH
        ax.tick_params(
            axis="x", which="major", width=default_x_major_width,
            length=default_x_major_length, pad=x_tick_pad,
        )
        ax.tick_params(
            axis="y", which="major", width=default_y_major_width,
            length=default_y_major_length, pad=y_tick_pad,
        )
        if ax2 is not None:
            ax2.tick_params(
                axis="y", which="major", width=default_y_major_width,
                length=default_y_major_length, pad=y2_tick_pad,
            )
        if minor_ticks_on:
            default_x_minor_width = tick_width
            default_y_minor_width = tick_width
            ax.tick_params(
                axis="x", which="minor", width=default_x_minor_width,
                length=default_x_major_length * 0.5,
            )
            ax.tick_params(
                axis="y", which="minor", width=default_y_minor_width,
                length=default_y_major_length * 0.5,
            )
            if ax2 is not None:
                ax2.tick_params(
                    axis="y", which="minor", width=default_y_minor_width,
                    length=default_y_major_length * 0.5,
                )

    # Typography: one font family, independent size/bold by element.
    def apply_text_style(text_objects, key):
        spec = text_styles.get(key, {})
        size = spec.get("size")
        bold = spec.get("bold", False)
        for obj in text_objects:
            if axis_font_family:
                obj.set_fontfamily(axis_font_family)
            if size is not None:
                obj.set_fontsize(size)
            obj.set_fontweight("bold" if bold else "normal")

    apply_text_style([ax.title], "title")
    apply_text_style([ax.xaxis.label], "x_label")
    apply_text_style([ax.yaxis.label], "y_label")
    if ax2 is not None:
        apply_text_style([ax2.yaxis.label], "y2_label")
    tick_objs = list(ax.get_xticklabels()) + list(ax.get_yticklabels()) + [ax.xaxis.get_offset_text(), ax.yaxis.get_offset_text()]
    if ax2 is not None:
        tick_objs += list(ax2.get_yticklabels()) + [ax2.yaxis.get_offset_text()]
    apply_text_style(tick_objs, "ticks")

    legend_location_map = {
        "Top Left": "upper left", "Top Center": "upper center", "Top Right": "upper right",
        "Center Left": "center left", "Center": "center", "Center Right": "center right",
        "Bottom Left": "lower left", "Bottom Center": "lower center", "Bottom Right": "lower right",
    }
    if data_dict and legend_on:
        legend_sources = [source for source in ordered_sources if source in line_by_source]
        handles = [line_by_source[source] for source in legend_sources]
        labels = [data_dict[source]["label"] for source in legend_sources]
        legend = ax.legend(handles, labels, loc=legend_location_map.get(legend_location, "upper right"), frameon=legend_frame_on)
        apply_text_style(legend.get_texts(), "legend")

    return ax2


# =============================================================================
# GUI
# =============================================================================

class GraphMaker(QMainWindow):

    def __init__(self):
        super().__init__()

        app = QApplication.instance()
        if app is not None and not isinstance(app.style(), ModernProxyStyle):
            app.setStyle(ModernProxyStyle("Fusion"))
        configure_standard_color_palette()

        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(1380, 820)

        self.current_headers = []
        self.error_label_settings = {}
        self.line_settings = {}
        self.point_settings = []
        self.area_lines = []
        self.area_regions = []
        self.ax2 = None

        # Project/session state (.cbj)
        self.project_path = None
        self._project_dirty = False
        self._loading_project = False
        self._replacement_window = None
        # Line 탭의 위→아래 순서. 위에 있을수록 그래프에서 더 앞(z-order가 큼).
        self.line_order = []
        self._updating_error_label_details = False
        self._updating_error_points = False
        self._updating_line_details = False
        self._updating_point_details = False
        self._updating_area_line_details = False
        self._updating_area_region_details = False

        self._build_ui()
        self.setAcceptDrops(True)
        if app is not None:
            app.installEventFilter(self)

    def eventFilter(self, watched, event):
        # Handle file URLs before child editors or sortable lists consume them.
        # Internal list drags have no URLs and retain their existing behavior.
        if (
            event.type() in (
                QtCore.QEvent.DragEnter, QtCore.QEvent.DragMove, QtCore.QEvent.Drop
            )
            and isinstance(watched, QWidget)
            and watched.window() is self
            and event.mimeData().hasUrls()
        ):
            urls = event.mimeData().urls()
            path = Path(urls[0].toLocalFile()) if len(urls) == 1 and urls[0].isLocalFile() else None
            if path is None or not path.is_file() or path.suffix.lower() not in {".xlsx", ".xls", ".csv", ".cbj"}:
                event.ignore()
                self.status_label.setText("Excel(.xlsx, .xls), CSV 또는 .cbj 파일을 한 개씩 놓으세요.")
                return True
            if event.type() != QtCore.QEvent.Drop:
                event.setDropAction(Qt.CopyAction)
                event.accept()
                return True
            if path.suffix.lower() == ".cbj":
                ok = self._maybe_save_changes() and self.load_project(str(path))
            else:
                ok = self.load_excel_file(str(path))
            if ok:
                event.setDropAction(Qt.CopyAction)
                event.accept()
            else:
                event.ignore()
            return True
        return super().eventFilter(watched, event)

    # =========================================================================
    # UI 구성
    # =========================================================================

    def _build_ui(self):
        """상단 메뉴 + 좌측 설정 패널 + 우측 그래프 구조를 만든다."""

        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # =====================================================================
        # 왼쪽: 선택한 메뉴의 설정이 표시되는 영역
        # =====================================================================
        control_widget = QWidget()
        control_widget.setMinimumWidth(390)
        control_widget.setMaximumWidth(620)
        control_layout = QVBoxLayout(control_widget)
        control_layout.setContentsMargins(8, 8, 8, 8)
        control_layout.setSpacing(6)

        self.settings_stack = QStackedWidget()
        control_layout.addWidget(self.settings_stack, 1)

        # Plot 버튼과 상태창은 어떤 메뉴에서도 항상 보이게 둔다.
        plot_button = QPushButton("Plot")
        plot_button.clicked.connect(self.plot_graph)
        plot_button.setMinimumHeight(30)
        control_layout.addWidget(plot_button)

        self.status_label = QLabel("Ready — Elements로 직접 그리거나 Excel / CSV / .cbj 파일 불러오기")
        control_layout.addWidget(self.status_label)

        splitter.addWidget(control_widget)

        # ---------------------------------------------------------------------
        # 공통 위젯 생성
        # ---------------------------------------------------------------------
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("Excel / CSV 파일 선택 (Elements만 사용하면 생략 가능)")

        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self.select_file)

        self.sheet_combo = QComboBox()

        self.header_spin = QSpinBox()
        self.header_spin.setRange(1, 9999)
        self.header_spin.setValue(1)

        self.x_combo = QComboBox()

        self.graph_title_edit = QLineEdit()
        self.graph_title_edit.setPlaceholderText("예: Force–Time Curve")

        self.x_axis_edit = QLineEdit()
        self.x_axis_edit.setPlaceholderText("예: Time (s)")

        self.y_axis_edit = QLineEdit()
        self.y_axis_edit.setPlaceholderText("예: Force (N)")

        # Optional right-side Y2 axis
        self.y2_on_radio = QRadioButton("On")
        self.y2_off_radio = QRadioButton("Off")
        self.y2_group = QButtonGroup(self)
        self.y2_group.setExclusive(True)
        self.y2_group.addButton(self.y2_on_radio)
        self.y2_group.addButton(self.y2_off_radio)
        self.y2_off_radio.setChecked(True)
        self.y2_radio_widget = QWidget()
        y2_radio_layout = QHBoxLayout(self.y2_radio_widget)
        y2_radio_layout.setContentsMargins(0, 0, 0, 0)
        y2_radio_layout.setSpacing(8)
        y2_radio_layout.addWidget(self.y2_on_radio)
        y2_radio_layout.addWidget(self.y2_off_radio)
        y2_radio_layout.addStretch(1)

        self.y2_axis_edit = QLineEdit()
        self.y2_axis_edit.setPlaceholderText("예: Secondary force (N)")
        self.y2_min_edit = QLineEdit(); self.y2_min_edit.setPlaceholderText("Auto")
        self.y2_max_edit = QLineEdit(); self.y2_max_edit.setPlaceholderText("Auto")
        self.axis_y2_major_step_edit = QLineEdit(); self.axis_y2_major_step_edit.setPlaceholderText("Auto")
        self.axis_y2_minor_step_edit = QLineEdit(); self.axis_y2_minor_step_edit.setPlaceholderText("Auto (major interval / 2)")

        # Grid On/Off radio buttons (default: Off)
        self.grid_on_radio = QRadioButton()
        self.grid_off_radio = QRadioButton()
        self.grid_button_group = QButtonGroup(self)
        self.grid_button_group.setExclusive(True)
        self.grid_button_group.addButton(self.grid_on_radio)
        self.grid_button_group.addButton(self.grid_off_radio)
        self.grid_off_radio.setChecked(True)

        self.grid_radio_widget = QWidget()
        grid_radio_layout = QHBoxLayout(self.grid_radio_widget)
        grid_radio_layout.setContentsMargins(0, 0, 0, 0)
        grid_radio_layout.setSpacing(8)
        grid_radio_layout.addWidget(QLabel("On"))
        grid_radio_layout.addWidget(self.grid_on_radio)
        grid_radio_layout.addSpacing(16)
        grid_radio_layout.addWidget(QLabel("Off"))
        grid_radio_layout.addWidget(self.grid_off_radio)
        grid_radio_layout.addStretch(1)

        # Axis frame: Top / Right are independent toggleable circle buttons.
        # Checked = On, unchecked = Off. Each button can be unchecked by clicking again.
        self.top_spine_radio = QRadioButton()
        self.top_spine_radio.setAutoExclusive(False)
        self.top_spine_radio.setChecked(True)

        self.right_spine_radio = QRadioButton()
        self.right_spine_radio.setAutoExclusive(False)
        self.right_spine_radio.setChecked(True)

        # Legend Show On/Off radio buttons (default: On)
        self.legend_show_on_radio = QRadioButton()
        self.legend_show_off_radio = QRadioButton()
        self.legend_show_button_group = QButtonGroup(self)
        self.legend_show_button_group.setExclusive(True)
        self.legend_show_button_group.addButton(self.legend_show_on_radio)
        self.legend_show_button_group.addButton(self.legend_show_off_radio)
        self.legend_show_on_radio.setChecked(True)

        self.legend_show_radio_widget = QWidget()
        legend_show_layout = QHBoxLayout(self.legend_show_radio_widget)
        legend_show_layout.setContentsMargins(0, 0, 0, 0)
        legend_show_layout.setSpacing(8)
        legend_show_layout.addWidget(QLabel("On"))
        legend_show_layout.addWidget(self.legend_show_on_radio)
        legend_show_layout.addSpacing(16)
        legend_show_layout.addWidget(QLabel("Off"))
        legend_show_layout.addWidget(self.legend_show_off_radio)
        legend_show_layout.addStretch(1)

        # Legend Frame On/Off radio buttons (default: On)
        self.legend_frame_on_radio = QRadioButton()
        self.legend_frame_off_radio = QRadioButton()
        self.legend_frame_button_group = QButtonGroup(self)
        self.legend_frame_button_group.setExclusive(True)
        self.legend_frame_button_group.addButton(self.legend_frame_on_radio)
        self.legend_frame_button_group.addButton(self.legend_frame_off_radio)
        self.legend_frame_on_radio.setChecked(True)

        self.legend_frame_radio_widget = QWidget()
        legend_frame_layout = QHBoxLayout(self.legend_frame_radio_widget)
        legend_frame_layout.setContentsMargins(0, 0, 0, 0)
        legend_frame_layout.setSpacing(8)
        legend_frame_layout.addWidget(QLabel("On"))
        legend_frame_layout.addWidget(self.legend_frame_on_radio)
        legend_frame_layout.addSpacing(16)
        legend_frame_layout.addWidget(QLabel("Off"))
        legend_frame_layout.addWidget(self.legend_frame_off_radio)
        legend_frame_layout.addStretch(1)

        self.legend_position_combo = QComboBox()
        self.legend_position_combo.addItems([
            "Top Left",
            "Top Center",
            "Top Right",
            "Center Left",
            "Center",
            "Center Right",
            "Bottom Left",
            "Bottom Center",
            "Bottom Right",
            "Above Graph",
            "Right of Graph",
        ])
        self.legend_position_combo.setCurrentText("Top Right")

        # Error Bar 공통 스타일
        self.error_line_width_spin = QDoubleSpinBox()
        self.error_line_width_spin.setRange(0.1, 20.0)
        self.error_line_width_spin.setDecimals(2)
        self.error_line_width_spin.setSingleStep(0.1)
        self.error_line_width_spin.setValue(1.5)
        self.error_line_width_spin.setToolTip("오차막대의 세로선 두께입니다.")

        self.error_cap_width_spin = QDoubleSpinBox()
        self.error_cap_width_spin.setRange(0.1, 20.0)
        self.error_cap_width_spin.setDecimals(2)
        self.error_cap_width_spin.setSingleStep(0.1)
        self.error_cap_width_spin.setValue(1.5)
        self.error_cap_width_spin.setToolTip("오차막대 양 끝 cap 선의 두께입니다.")

        # Error-bar Cap On/Off radio buttons (default: On)
        self.error_cap_on_radio = QRadioButton()
        self.error_cap_off_radio = QRadioButton()
        self.error_cap_button_group = QButtonGroup(self)
        self.error_cap_button_group.setExclusive(True)
        self.error_cap_button_group.addButton(self.error_cap_on_radio)
        self.error_cap_button_group.addButton(self.error_cap_off_radio)
        self.error_cap_on_radio.setChecked(True)

        self.error_cap_radio_widget = QWidget()
        error_cap_layout = QHBoxLayout(self.error_cap_radio_widget)
        error_cap_layout.setContentsMargins(0, 0, 0, 0)
        error_cap_layout.setSpacing(8)
        error_cap_layout.addWidget(QLabel("On"))
        error_cap_layout.addWidget(self.error_cap_on_radio)
        error_cap_layout.addSpacing(16)
        error_cap_layout.addWidget(QLabel("Off"))
        error_cap_layout.addWidget(self.error_cap_off_radio)
        error_cap_layout.addStretch(1)

        self.error_cap_size_spin = QDoubleSpinBox()
        self.error_cap_size_spin.setRange(0.0, 50.0)
        self.error_cap_size_spin.setDecimals(1)
        self.error_cap_size_spin.setSingleStep(0.5)
        self.error_cap_size_spin.setValue(4.0)
        self.error_cap_size_spin.setToolTip(
            "오차막대 양 끝 cap의 길이입니다. Matplotlib capsize 값으로 사용됩니다."
        )

        self.x_min_edit = QLineEdit()
        self.x_min_edit.setPlaceholderText("Auto")
        self.x_max_edit = QLineEdit()
        self.x_max_edit.setPlaceholderText("Auto")
        self.y_min_edit = QLineEdit()
        self.y_min_edit.setPlaceholderText("Auto")
        self.y_max_edit = QLineEdit()
        self.y_max_edit.setPlaceholderText("Auto")

        # Tick-label decimal places for X / Y1 / Y2. -1 means automatic.
        def make_decimal_spin():
            spin = AutoDecimalSpinBox()
            spin.setToolTip("Number of decimal places shown on major tick labels. Auto uses Matplotlib formatting.")
            return spin

        self.x_decimals_spin = make_decimal_spin()
        self.y_decimals_spin = make_decimal_spin()
        self.y2_decimals_spin = make_decimal_spin()

        self.origin_x_edit = QLineEdit()
        self.origin_x_edit.setPlaceholderText("Default")
        self.origin_y_edit = QLineEdit()
        self.origin_y_edit.setPlaceholderText("Default")

        # Axis appearance / tick settings
        self.axis_line_width_spin = QDoubleSpinBox()
        self.axis_line_width_spin.setRange(0.1, 20.0)
        self.axis_line_width_spin.setDecimals(2)
        self.axis_line_width_spin.setSingleStep(0.1)
        self.axis_line_width_spin.setValue(DEFAULT_AXIS_LINE_WIDTH)

        self.axis_font_combo = QComboBox()
        self.axis_font_combo.setEditable(True)
        self.axis_font_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.axis_font_combo.addItem("Default")
        font_names = sorted({font.name for font in mpl_font_manager.fontManager.ttflist})
        self.axis_font_combo.addItems(font_names)
        self.axis_font_combo.setCurrentText("Default")
        self.axis_font_combo.lineEdit().setPlaceholderText("Search font...")

        # 입력한 일부 문자열을 포함하는 폰트가 팝업 후보로 보이도록 한다.
        font_completer = self.axis_font_combo.completer()
        if font_completer is not None:
            font_completer.setCaseSensitivity(Qt.CaseInsensitive)
            try:
                font_completer.setFilterMode(Qt.MatchFlag.MatchContains)
            except AttributeError:
                font_completer.setFilterMode(Qt.MatchContains)
            font_completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)

        # Typography table: per-element font size + independently toggleable Bold.
        self.text_style_table = QTableWidget(6, 3)
        self.text_style_table.setHorizontalHeaderLabels(["Type", "Size", "Bold"])
        self.text_style_table.verticalHeader().setVisible(False)
        self.text_style_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.text_style_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.text_style_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.text_style_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.text_style_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        # Keep all six typography rows visible. The Axis page itself becomes
        # scrollable in the integrated application, so this table no longer has
        # to collapse when the control panel is short.
        self.text_style_table.verticalHeader().setDefaultSectionSize(32)
        self.text_style_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.text_style_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # Six rows + header must always remain visible.  A fixed vertical size
        # prevents QScrollArea/QStackedWidget from compressing the table.
        self.text_style_table.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        self.text_style_table.setFixedHeight(236)

        style_rows = [
            ("Title", "title", 30.0),
            ("X axis label", "x_label", 30.0),
            ("Y axis label", "y_label", 30.0),
            ("Y2 axis label", "y2_label", 30.0),
            ("Axis values", "ticks", 30.0),
            ("Legend", "legend", 30.0),
        ]
        self.text_style_controls = {}
        for row, (label, key, default_size) in enumerate(style_rows):
            self.text_style_table.setItem(row, 0, QTableWidgetItem(label))
            size_spin = QDoubleSpinBox()
            size_spin.setRange(1.0, 100.0)
            size_spin.setDecimals(1)
            size_spin.setSingleStep(0.5)
            size_spin.setValue(default_size)
            bold_radio = QRadioButton()
            bold_radio.setAutoExclusive(False)
            bold_radio.setChecked(False)
            self.text_style_table.setCellWidget(row, 1, size_spin)
            bold_holder = QWidget()
            bold_layout = QHBoxLayout(bold_holder)
            bold_layout.setContentsMargins(0, 0, 0, 0)
            bold_layout.setAlignment(Qt.AlignCenter)
            bold_layout.addWidget(bold_radio)
            self.text_style_table.setCellWidget(row, 2, bold_holder)
            self.text_style_controls[key] = (size_spin, bold_radio)

        # Axis Bold On/Off radio buttons (legacy widgets retained internally; per-row Bold is used now)
        self.axis_bold_on_radio = QRadioButton()
        self.axis_bold_off_radio = QRadioButton()
        self.axis_bold_button_group = QButtonGroup(self)
        self.axis_bold_button_group.setExclusive(True)
        self.axis_bold_button_group.addButton(self.axis_bold_on_radio)
        self.axis_bold_button_group.addButton(self.axis_bold_off_radio)
        self.axis_bold_off_radio.setChecked(True)

        self.axis_bold_radio_widget = QWidget()
        axis_bold_radio_layout = QHBoxLayout(self.axis_bold_radio_widget)
        axis_bold_radio_layout.setContentsMargins(0, 0, 0, 0)
        axis_bold_radio_layout.setSpacing(8)
        axis_bold_radio_layout.addWidget(QLabel("On"))
        axis_bold_radio_layout.addWidget(self.axis_bold_on_radio)
        axis_bold_radio_layout.addSpacing(16)
        axis_bold_radio_layout.addWidget(QLabel("Off"))
        axis_bold_radio_layout.addWidget(self.axis_bold_off_radio)
        axis_bold_radio_layout.addStretch(1)

        # Major tick/data-label interval. Blank means Matplotlib Auto.
        self.axis_x_major_step_edit = QLineEdit()
        self.axis_x_major_step_edit.setPlaceholderText("Auto")
        self.axis_y_major_step_edit = QLineEdit()
        self.axis_y_major_step_edit.setPlaceholderText("Auto")

        self.tick_mode_combo = QComboBox()
        self.tick_mode_combo.addItems(["Default", "Custom"])

        self.tick_width_spin = QDoubleSpinBox()
        self.tick_width_spin.setRange(0.1, 20.0)
        self.tick_width_spin.setDecimals(2)
        self.tick_width_spin.setSingleStep(0.1)
        self.tick_width_spin.setValue(DEFAULT_TICK_WIDTH)

        self.tick_length_spin = QDoubleSpinBox()
        self.tick_length_spin.setRange(0.0, 10.0)
        self.tick_length_spin.setDecimals(3)
        self.tick_length_spin.setSingleStep(0.01)
        self.tick_length_spin.setSuffix(" cm")
        self.tick_length_spin.setValue(DEFAULT_TICK_LENGTH_CM)
        self.tick_length_spin.setToolTip(
            "Major tick의 물리적 길이입니다. cm로 입력하며, SVG를 PowerPoint에서 "
            "Convert to Shape/Ungroup한 뒤에도 같은 cm 길이가 되도록 보정됩니다. "
            "Minor tick은 이 값의 절반입니다."
        )

        self.minor_tick_combo = QComboBox()
        self.minor_tick_combo.addItems(["Off", "On"])
        self.minor_tick_combo.setCurrentText("Off")

        self.axis_x_minor_step_edit = QLineEdit()
        self.axis_x_minor_step_edit.setPlaceholderText("Auto (major interval / 2)")
        self.axis_y_minor_step_edit = QLineEdit()
        self.axis_y_minor_step_edit.setPlaceholderText("Auto (major interval / 2)")

        # =====================================================================
        # Data 페이지
        # =====================================================================
        data_page = QWidget()
        data_layout = QVBoxLayout(data_page)
        data_layout.setContentsMargins(4, 4, 4, 4)
        data_layout.setSpacing(6)

        title = QLabel("Data")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        data_layout.addWidget(title)

        data_layout.addWidget(QLabel("Data file"))

        file_layout = QHBoxLayout()
        file_layout.addWidget(self.file_edit, 1)
        file_layout.addWidget(browse_button)
        data_layout.addLayout(file_layout)

        data_form = QFormLayout()
        data_form.addRow("Sheet", self.sheet_combo)
        data_form.addRow("Header row", self.header_spin)
        data_form.addRow("X data", self.x_combo)
        self.x_data_form = data_form
        self._additional_x_combos = []
        data_layout.addLayout(data_form)

        self.add_x_data_button = QPushButton("Add X data")
        self.add_x_data_button.clicked.connect(self.add_x_data)
        data_layout.addWidget(self.add_x_data_button)

        refresh_button = QPushButton("Refresh columns")
        refresh_button.clicked.connect(self.refresh_columns)
        data_layout.addWidget(refresh_button)

        data_layout.addWidget(QLabel("Y data / legend"))

        self.y_table = QTableWidget()
        self.y_table.setColumnCount(4)
        self.y_table.setHorizontalHeaderLabels(["Use", "Data", "Legend", "Y type"])

        header = self.y_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)

        data_layout.addWidget(self.y_table, 1)

        y_axis_hint = QLabel(
            "Type selects the vertical axis: Y1 = left, Y2 = right. "
            "After Add X data, the suffix selects the X data number: Y1.2 uses X data (2) on the left axis."
        )
        y_axis_hint.setWordWrap(True)
        y_axis_hint.setStyleSheet("color: #666666;")
        data_layout.addWidget(y_axis_hint)

        self.settings_stack.addWidget(data_page)

        # =====================================================================
        # Axis 페이지
        # =====================================================================
        axis_page = QWidget()
        axis_layout = QVBoxLayout(axis_page)
        axis_layout.setContentsMargins(4, 4, 4, 4)
        axis_layout.setSpacing(8)

        title = QLabel("Axis")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        axis_layout.addWidget(title)

        border_widget = QWidget()
        border_layout = QHBoxLayout(border_widget)
        border_layout.setContentsMargins(0, 0, 0, 0)
        border_layout.setSpacing(6)
        border_layout.addWidget(QLabel("Top")); border_layout.addWidget(self.top_spine_radio)
        border_layout.addSpacing(16)
        border_layout.addWidget(QLabel("Right")); border_layout.addWidget(self.right_spine_radio)
        border_layout.addStretch(1)

        def range_widget(min_edit, max_edit, decimals_spin):
            w = QWidget(); lay = QHBoxLayout(w); lay.setContentsMargins(0,0,0,0); lay.setSpacing(6)
            lay.addWidget(QLabel("Min")); lay.addWidget(min_edit)
            lay.addWidget(QLabel("Max")); lay.addWidget(max_edit)
            lay.addWidget(QLabel("Decimals")); lay.addWidget(decimals_spin)
            return w

        x_range_widget = range_widget(self.x_min_edit, self.x_max_edit, self.x_decimals_spin)
        y_range_widget = range_widget(self.y_min_edit, self.y_max_edit, self.y_decimals_spin)
        self.y2_range_widget = range_widget(self.y2_min_edit, self.y2_max_edit, self.y2_decimals_spin)

        origin_widget = QWidget()
        origin_layout = QHBoxLayout(origin_widget)
        origin_layout.setContentsMargins(0, 0, 0, 0); origin_layout.setSpacing(6)
        origin_layout.addWidget(QLabel("X")); origin_layout.addWidget(self.origin_x_edit)
        origin_layout.addWidget(QLabel("Y")); origin_layout.addWidget(self.origin_y_edit)

        axis_form = QFormLayout()
        axis_form.addRow("Title", self.graph_title_edit)
        axis_form.addRow("X axis label", self.x_axis_edit)
        axis_form.addRow("Y axis label", self.y_axis_edit)
        axis_form.addRow("Y2 axis label", self.y2_axis_edit)
        axis_form.addRow("Line width", self.axis_line_width_spin)
        axis_form.addRow("Font", self.axis_font_combo)
        axis_layout.addLayout(axis_form)

        typography_group = QGroupBox("Typography")
        self.typography_group = typography_group
        typography_group.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        typography_group.setFixedHeight(266)
        typography_layout = QVBoxLayout(typography_group)
        typography_layout.setContentsMargins(6, 8, 6, 6)
        typography_layout.addWidget(self.text_style_table)
        axis_layout.addWidget(typography_group)

        axis_form2 = QFormLayout()
        axis_form2.addRow("Grid", self.grid_radio_widget)
        axis_form2.addRow("Frame", border_widget)
        for axis_key, axis_label in (("x", "X"), ("y", "Y1"), ("y2", "Y2")):
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            group = QButtonGroup(row)
            on_button = QRadioButton("On")
            off_button = QRadioButton("Off")
            group.addButton(on_button)
            group.addButton(off_button)
            off_button.setChecked(True)
            layout.addWidget(on_button)
            layout.addWidget(off_button)
            layout.addStretch(1)
            row.setToolTip("Base-10 logarithmic scale. Only positive values are shown; tick spacing is automatic.")
            setattr(self, f"{axis_key}_log_widget", row)
            setattr(self, f"{axis_key}_log_on_radio", on_button)
            setattr(self, f"{axis_key}_log_off_radio", off_button)
            on_button.toggled.connect(self.update_axis_tick_option_states)
            axis_form2.addRow(f"{axis_label} log scale", row)
        axis_form2.addRow("X range", x_range_widget)
        axis_form2.addRow("Y range", y_range_widget)
        axis_form2.addRow("Y2 range", self.y2_range_widget)
        range_hint = QLabel("Log limits: 1e3 or 10^3 = 1000; 10e3 = 10000.")
        range_hint.setWordWrap(True)
        range_hint.setStyleSheet("color: #666666;")
        axis_form2.addRow(range_hint)
        axis_form2.addRow("Origin", origin_widget)
        for key, name in (("x", "X"), ("y", "Y1"), ("y2", "Y2")):
            label = QLabel(f"{name} step")
            values_edit = QLineEdit()
            values_edit.setPlaceholderText("Auto (powers of 10)")
            values_edit.setToolTip("Comma-separated positive tick values, e.g. 10, 20, 30, 40. Blank uses automatic logarithmic ticks.")
            stack = QStackedWidget()
            stack.addWidget(getattr(self, f"axis_{key}_major_step_edit"))
            stack.addWidget(values_edit)
            setattr(self, f"axis_{key}_tick_input_label", label)
            setattr(self, f"axis_{key}_log_values_edit", values_edit)
            setattr(self, f"axis_{key}_tick_input_stack", stack)
            axis_form2.addRow(label, stack)
        axis_layout.addLayout(axis_form2)

        tick_group = QGroupBox("Tick settings")
        tick_layout = QFormLayout(tick_group)
        tick_layout.addRow("Mode", self.tick_mode_combo)
        tick_layout.addRow("Width", QLabel("Follows Axis line width"))
        tick_layout.addRow("Length", self.tick_length_spin)
        tick_layout.addRow("Minor ticks", self.minor_tick_combo)
        tick_layout.addRow("Minor X step", self.axis_x_minor_step_edit)
        tick_layout.addRow("Minor Y step", self.axis_y_minor_step_edit)
        tick_layout.addRow("Minor Y2 step", self.axis_y2_minor_step_edit)
        axis_layout.addWidget(tick_group)

        tick_hint = QLabel(
            "Minor tick length is automatically half of the major tick length. "
            "Custom minor steps must be smaller than their major step."
        )
        tick_hint.setWordWrap(True); tick_hint.setStyleSheet("color: #666666;")
        axis_layout.addWidget(tick_hint)

        self.tick_mode_combo.currentTextChanged.connect(self.update_axis_tick_option_states)
        self.minor_tick_combo.currentTextChanged.connect(self.update_axis_tick_option_states)
        self.update_axis_tick_option_states()
        self.update_y2_option_states()

        axis_layout.addStretch(1)
        self.settings_stack.addWidget(axis_page)

        # =====================================================================
        # Legend 페이지
        # =====================================================================
        legend_page = QWidget()
        legend_layout = QVBoxLayout(legend_page)
        legend_layout.setContentsMargins(4, 4, 4, 4)
        legend_layout.setSpacing(8)

        title = QLabel("Legend")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        legend_layout.addWidget(title)

        legend_basic_group = QGroupBox("Visibility & Position")
        legend_form = QFormLayout(legend_basic_group)
        legend_form.addRow("Show", self.legend_show_radio_widget)
        legend_form.addRow("Frame", self.legend_frame_radio_widget)
        legend_form.addRow("Position", self.legend_position_combo)
        legend_layout.addWidget(legend_basic_group)
        legend_layout.addStretch(1)
        self.settings_stack.addWidget(legend_page)

        # =====================================================================
        # Error Bar 페이지
        # =====================================================================
        error_page = QWidget()
        error_layout = QVBoxLayout(error_page)
        error_layout.setContentsMargins(4, 4, 4, 4)
        error_layout.setSpacing(8)

        title = QLabel("Error Bar")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        error_layout.addWidget(title)

        # ---------------------------------------------------------------------
        # Common settings
        # ---------------------------------------------------------------------
        common_group = QGroupBox("Common settings")
        common_form = QFormLayout(common_group)
        common_form.addRow("Error line width", self.error_line_width_spin)
        common_form.addRow("Cap", self.error_cap_radio_widget)
        common_form.addRow("Cap thickness", self.error_cap_width_spin)
        common_form.addRow("Cap length", self.error_cap_size_spin)
        error_layout.addWidget(common_group)

        self.error_cap_on_radio.toggled.connect(self.update_error_cap_state)
        self.error_cap_off_radio.toggled.connect(self.update_error_cap_state)
        self.update_error_cap_state()

        # ---------------------------------------------------------------------
        # Label selector
        # ---------------------------------------------------------------------
        self.error_label_combo = QComboBox()
        label_form = QFormLayout()
        label_form.addRow("Label", self.error_label_combo)
        error_layout.addLayout(label_form)

        # ---------------------------------------------------------------------
        # Label settings
        # ---------------------------------------------------------------------
        self.error_label_group = QGroupBox("Label settings")
        label_group_layout = QVBoxLayout(self.error_label_group)
        label_group_layout.setContentsMargins(8, 10, 8, 8)
        label_group_layout.setSpacing(8)

        # Show On / Off
        show_widget = QWidget()
        show_layout = QHBoxLayout(show_widget)
        show_layout.setContentsMargins(0, 0, 0, 0)
        show_layout.setSpacing(14)
        self.error_show_on_radio = QRadioButton("On")
        self.error_show_off_radio = QRadioButton("Off")
        self.error_show_group = QButtonGroup(self)
        self.error_show_group.addButton(self.error_show_on_radio)
        self.error_show_group.addButton(self.error_show_off_radio)
        self.error_show_off_radio.setChecked(True)
        show_layout.addWidget(self.error_show_on_radio)
        show_layout.addWidget(self.error_show_off_radio)
        show_layout.addStretch(1)

        show_form = QFormLayout()
        show_form.addRow("Show", show_widget)
        label_group_layout.addLayout(show_form)

        # Show=Off이면 이 영역 전체를 비활성화한다.
        self.error_label_options_widget = QWidget()
        options_layout = QVBoxLayout(self.error_label_options_widget)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.setSpacing(8)

        # Type
        type_widget = QWidget()
        type_layout = QHBoxLayout(type_widget)
        type_layout.setContentsMargins(0, 0, 0, 0)
        type_layout.setSpacing(14)
        self.error_pm_radio = QRadioButton("±")
        self.error_minmax_radio = QRadioButton("Min-Max")
        self.error_mode_group = QButtonGroup(self)
        self.error_mode_group.addButton(self.error_pm_radio)
        self.error_mode_group.addButton(self.error_minmax_radio)
        self.error_pm_radio.setChecked(True)
        type_layout.addWidget(self.error_pm_radio)
        type_layout.addWidget(self.error_minmax_radio)
        type_layout.addStretch(1)

        # Marker On / Off
        marker_onoff_widget = QWidget()
        marker_onoff_layout = QHBoxLayout(marker_onoff_widget)
        marker_onoff_layout.setContentsMargins(0, 0, 0, 0)
        marker_onoff_layout.setSpacing(14)
        self.error_marker_on_radio = QRadioButton("On")
        self.error_marker_off_radio = QRadioButton("Off")
        self.error_marker_group = QButtonGroup(self)
        self.error_marker_group.addButton(self.error_marker_on_radio)
        self.error_marker_group.addButton(self.error_marker_off_radio)
        self.error_marker_on_radio.setChecked(True)
        marker_onoff_layout.addWidget(self.error_marker_on_radio)
        marker_onoff_layout.addWidget(self.error_marker_off_radio)
        marker_onoff_layout.addStretch(1)

        self.error_marker_style_combo = QComboBox()
        self.error_marker_style_combo.addItems([
            "Circle", "Square", "Triangle", "Diamond", "X", "Plus"
        ])

        self.error_marker_size_spin = QDoubleSpinBox()
        self.error_marker_size_spin.setRange(0.5, 50.0)
        self.error_marker_size_spin.setDecimals(1)
        self.error_marker_size_spin.setSingleStep(0.5)
        self.error_marker_size_spin.setValue(6.0)

        self.error_transparency_spin = QSpinBox()
        self.error_transparency_spin.setRange(0, 100)
        self.error_transparency_spin.setSingleStep(5)
        self.error_transparency_spin.setValue(0)
        self.error_transparency_spin.setSuffix(" %")
        self.error_transparency_spin.setToolTip(
            "0%는 완전 불투명, 100%는 완전 투명입니다. "
            "오차선, cap, 오차막대 marker에 함께 적용됩니다."
        )

        self.error_edge_button = QPushButton("Auto")
        self.error_edge_button.clicked.connect(self.choose_error_edge_color)
        self.error_edge_auto_button = QPushButton("Auto color")
        self.error_edge_auto_button.clicked.connect(self.reset_error_edge_color)
        edge_widget = QWidget()
        edge_layout = QHBoxLayout(edge_widget)
        edge_layout.setContentsMargins(0, 0, 0, 0)
        edge_layout.setSpacing(6)
        edge_layout.addWidget(self.error_edge_button, 1)
        edge_layout.addWidget(self.error_edge_auto_button)

        self.error_face_button = QPushButton("Auto")
        self.error_face_button.clicked.connect(self.choose_error_face_color)
        self.error_face_auto_button = QPushButton("Auto color")
        self.error_face_auto_button.clicked.connect(self.reset_error_face_color)
        face_widget = QWidget()
        face_layout = QHBoxLayout(face_widget)
        face_layout.setContentsMargins(0, 0, 0, 0)
        face_layout.setSpacing(6)
        face_layout.addWidget(self.error_face_button, 1)
        face_layout.addWidget(self.error_face_auto_button)

        options_form = QFormLayout()
        options_form.addRow("Type", type_widget)
        options_form.addRow("Marker", marker_onoff_widget)
        options_form.addRow("Marker shape", self.error_marker_style_combo)
        options_form.addRow("Marker size", self.error_marker_size_spin)
        options_form.addRow("Error / edge color", edge_widget)
        options_form.addRow("Marker face", face_widget)
        options_form.addRow("Transparency", self.error_transparency_spin)
        options_layout.addLayout(options_form)

        # Min-Max 데이터는 Excel 시트의 열을 직접 선택할 수 있다.
        self.error_minmax_data_widget = QWidget()
        minmax_data_form = QFormLayout(self.error_minmax_data_widget)
        minmax_data_form.setContentsMargins(0, 0, 0, 0)
        self.error_min_data_combo = QComboBox()
        self.error_max_data_combo = QComboBox()
        self.error_min_data_combo.setToolTip(
            "Min 값이 저장된 Excel 열을 선택합니다. Manual input이면 표에서 직접 입력합니다."
        )
        self.error_max_data_combo.setToolTip(
            "Max 값이 저장된 Excel 열을 선택합니다. Manual input이면 표에서 직접 입력합니다."
        )
        minmax_data_form.addRow("Min data", self.error_min_data_combo)
        minmax_data_form.addRow("Max data", self.error_max_data_combo)
        options_layout.addWidget(self.error_minmax_data_widget)

        # X positions는 현재 그래프에 사용하는 X/Y 데이터에서 자동으로 생성된다.
        x_positions_header = QWidget()
        x_positions_header_layout = QHBoxLayout(x_positions_header)
        x_positions_header_layout.setContentsMargins(0, 0, 0, 0)
        x_positions_header_layout.addWidget(QLabel("Error-bar data points"))
        x_positions_header_layout.addStretch(1)

        # X 데이터가 많을 때 On 체크박스를 한 번에 제어할 수 있다.
        self.error_select_all_button = QPushButton("All On")
        self.error_select_all_button.setToolTip(
            "현재 Label의 모든 X 데이터에 대해 Error Bar를 On으로 설정합니다."
        )
        self.error_clear_all_button = QPushButton("All Off")
        self.error_clear_all_button.setToolTip(
            "현재 Label의 모든 X 데이터에 대해 Error Bar를 Off로 설정합니다."
        )
        self.error_reload_data_button = QPushButton("Reload")
        self.error_reload_data_button.setToolTip(
            "Excel 파일이 외부에서 변경된 경우 X/Min/Max 데이터를 다시 읽습니다."
        )
        x_positions_header_layout.addWidget(self.error_select_all_button)
        x_positions_header_layout.addWidget(self.error_clear_all_button)
        x_positions_header_layout.addWidget(self.error_reload_data_button)
        options_layout.addWidget(x_positions_header)
        self.error_point_table = QTableWidget()
        self.error_point_table.verticalHeader().setVisible(False)
        self.error_point_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.error_point_table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        self.error_point_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.error_point_table.setMinimumHeight(140)
        options_layout.addWidget(self.error_point_table, 1)

        error_table_hint = QLabel(
            "X values are loaded automatically. Check On for the rows where an error bar should be drawn."
        )
        error_table_hint.setWordWrap(True)
        error_table_hint.setStyleSheet("color: #666666;")
        options_layout.addWidget(error_table_hint)

        label_group_layout.addWidget(self.error_label_options_widget)
        error_layout.addWidget(self.error_label_group, 1)

        self.error_label_group.setEnabled(False)

        # Label/Show/Type/Marker 설정 동기화
        self.error_label_combo.currentIndexChanged.connect(self.load_error_label_setting)
        self.error_show_on_radio.toggled.connect(self.on_error_label_show_changed)
        self.error_show_off_radio.toggled.connect(self.on_error_label_show_changed)
        self.error_pm_radio.toggled.connect(self.on_error_label_mode_changed)
        self.error_minmax_radio.toggled.connect(self.on_error_label_mode_changed)
        self.error_marker_on_radio.toggled.connect(self.on_error_label_marker_changed)
        self.error_marker_off_radio.toggled.connect(self.on_error_label_marker_changed)
        self.error_marker_style_combo.currentTextChanged.connect(self.save_current_error_label_setting)
        self.error_marker_size_spin.valueChanged.connect(self.save_current_error_label_setting)
        self.error_transparency_spin.valueChanged.connect(self.save_current_error_label_setting)
        self.error_min_data_combo.currentIndexChanged.connect(self.on_error_data_source_changed)
        self.error_max_data_combo.currentIndexChanged.connect(self.on_error_data_source_changed)
        self.error_select_all_button.clicked.connect(self.select_all_error_points)
        self.error_clear_all_button.clicked.connect(self.clear_all_error_points)
        self.error_reload_data_button.clicked.connect(self.refresh_current_error_points)
        self.error_point_table.itemChanged.connect(self.on_error_point_item_changed)

        self.settings_stack.addWidget(error_page)

        # =====================================================================
        # Point 페이지
        # =====================================================================
        point_page = QWidget()
        point_layout = QVBoxLayout(point_page)
        point_layout.setContentsMargins(4, 4, 4, 4)
        point_layout.setSpacing(8)

        title = QLabel("Point")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        point_layout.addWidget(title)

        point_layout.addWidget(QLabel("Points"))

        self.point_table = QTableWidget()
        self.point_table.setColumnCount(4)
        self.point_table.setHorizontalHeaderLabels(["Show", "Type", "Definition", "Details"])
        self.point_table.verticalHeader().setVisible(False)
        self.point_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.point_table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        self.point_table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.point_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        point_header = self.point_table.horizontalHeader()
        point_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        point_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        point_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        point_header.setSectionResizeMode(3, QHeaderView.Stretch)
        point_header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.point_table.currentCellChanged.connect(self.on_point_row_changed)
        point_layout.addWidget(self.point_table, 1)

        point_button_layout = QHBoxLayout()
        add_point_button = QPushButton("+ Add")
        add_point_button.clicked.connect(self.add_point_setting)
        remove_point_button = QPushButton("Remove")
        remove_point_button.clicked.connect(self.remove_point_setting)
        point_button_layout.addWidget(add_point_button)
        point_button_layout.addWidget(remove_point_button)
        point_layout.addLayout(point_button_layout)

        self.point_detail_group = QGroupBox("Selected Point")
        point_detail_layout = QVBoxLayout(self.point_detail_group)
        point_detail_layout.setContentsMargins(8, 10, 8, 8)
        point_detail_layout.setSpacing(8)

        self.point_show_on_radio = QRadioButton("On")
        self.point_show_off_radio = QRadioButton("Off")
        self.point_show_group = QButtonGroup(self)
        self.point_show_group.addButton(self.point_show_on_radio)
        self.point_show_group.addButton(self.point_show_off_radio)
        point_show_widget = QWidget()
        point_show_layout = QHBoxLayout(point_show_widget)
        point_show_layout.setContentsMargins(0, 0, 0, 0)
        point_show_layout.addWidget(self.point_show_on_radio)
        point_show_layout.addWidget(self.point_show_off_radio)
        point_show_layout.addStretch(1)

        self.point_method_combo = QComboBox()
        self.point_method_combo.addItem("Point from data", "data")
        self.point_method_combo.addItem("Point coordinate", "coordinate")

        # Data mode finds the closest actual sample. Coordinate mode places a
        # marker at an explicit X/Y location on Y1 or Y2.
        self.point_label_combo = QComboBox()
        self.point_x_edit = QLineEdit()
        self.point_x_edit.setPlaceholderText("X position")
        self.point_y_edit = QLineEdit()
        self.point_y_edit.setPlaceholderText("Y position")
        self.point_axis_y1_radio = QRadioButton("Y1")
        self.point_axis_y2_radio = QRadioButton("Y2")
        self.point_axis_y1_radio.setChecked(True)
        self.point_axis_group = QButtonGroup(self)
        self.point_axis_group.addButton(self.point_axis_y1_radio)
        self.point_axis_group.addButton(self.point_axis_y2_radio)
        point_axis_widget = QWidget()
        point_axis_layout = QHBoxLayout(point_axis_widget)
        point_axis_layout.setContentsMargins(0, 0, 0, 0)
        point_axis_layout.addWidget(self.point_axis_y1_radio)
        point_axis_layout.addWidget(self.point_axis_y2_radio)
        point_axis_layout.addStretch(1)

        def make_point_cm_spin(value):
            spin = QDoubleSpinBox()
            spin.setKeyboardTracking(False)
            spin.setRange(0.01, 20.0)
            spin.setDecimals(3)
            spin.setSingleStep(0.01)
            spin.setValue(value)
            spin.setSuffix(" cm")
            return spin

        self.point_marker_style_combo = QComboBox()
        self.point_marker_style_combo.addItems([
            "Circle",
            "Square",
            "Triangle",
            "Diamond",
            "X",
            "Plus",
            "Filled Cross",
            "Filled X",
            "Regular Polygon",
        ])

        self.point_marker_size_spin = QDoubleSpinBox()
        self.point_marker_size_spin.setRange(0.5, 50.0)
        self.point_marker_size_spin.setDecimals(1)
        self.point_marker_size_spin.setSingleStep(0.5)
        self.point_marker_size_spin.setValue(6.0)
        self.point_marker_size_spin.hide()  # legacy project compatibility

        self.point_marker_width_spin = make_point_cm_spin(0.353)
        self.point_marker_height_spin = make_point_cm_spin(0.353)
        self.point_marker_ratio_lock = QtWidgets.QCheckBox("Lock width / height")
        self.point_marker_ratio_lock.setChecked(True)
        self._point_marker_locked_aspect = 1.0
        self.point_marker_rotation_spin = QDoubleSpinBox()
        self.point_marker_rotation_spin.setRange(-360.0, 360.0)
        self.point_marker_rotation_spin.setDecimals(1)
        self.point_marker_rotation_spin.setSuffix("°")
        self.point_marker_edge_width_spin = QDoubleSpinBox()
        self.point_marker_edge_width_spin.setRange(0.0, 20.0)
        self.point_marker_edge_width_spin.setDecimals(2)
        self.point_marker_edge_width_spin.setValue(1.50)
        self.point_marker_edge_width_spin.setSuffix(" pt")
        self.point_marker_arm_ratio_spin = QDoubleSpinBox()
        self.point_marker_arm_ratio_spin.setRange(10.0, 90.0)
        self.point_marker_arm_ratio_spin.setValue(35.0)
        self.point_marker_arm_ratio_spin.setSuffix(" %")
        self.point_marker_polygon_sides_spin = QSpinBox()
        self.point_marker_polygon_sides_spin.setRange(3, 12)
        self.point_marker_polygon_sides_spin.setValue(6)
        self.point_marker_polygon_diameter_spin = make_point_cm_spin(0.353)

        self.point_edge_button = QPushButton("Auto")
        self.point_edge_button.clicked.connect(self.choose_point_edge_color)
        self.point_edge_auto_button = QPushButton("Auto color")
        self.point_edge_auto_button.clicked.connect(self.reset_point_edge_color)
        point_edge_widget = QWidget()
        point_edge_layout = QHBoxLayout(point_edge_widget)
        point_edge_layout.setContentsMargins(0, 0, 0, 0)
        point_edge_layout.setSpacing(6)
        point_edge_layout.addWidget(self.point_edge_button, 1)
        point_edge_layout.addWidget(self.point_edge_auto_button)

        self.point_face_button = QPushButton("Auto")
        self.point_face_button.clicked.connect(self.choose_point_face_color)
        self.point_face_auto_button = QPushButton("Auto color")
        self.point_face_auto_button.clicked.connect(self.reset_point_face_color)
        point_face_widget = QWidget()
        point_face_layout = QHBoxLayout(point_face_widget)
        point_face_layout.setContentsMargins(0, 0, 0, 0)
        point_face_layout.setSpacing(6)
        point_face_layout.addWidget(self.point_face_button, 1)
        point_face_layout.addWidget(self.point_face_auto_button)

        self.point_options_widget = QWidget()
        point_options_layout = QVBoxLayout(self.point_options_widget)
        point_options_layout.setContentsMargins(0, 0, 0, 0)
        point_options_layout.setSpacing(6)

        placement_group = QGroupBox("Placement")
        placement_form = QFormLayout(placement_group)
        placement_form.addRow("Show", point_show_widget)
        placement_form.addRow("Placement", self.point_method_combo)
        self.point_method_label = placement_form.labelForField(self.point_method_combo)
        placement_form.addRow("Data series", self.point_label_combo)
        placement_form.addRow("Y basis", point_axis_widget)
        placement_form.addRow("X", self.point_x_edit)
        placement_form.addRow("Y", self.point_y_edit)

        geometry_group = QGroupBox("Size & Shape")
        geometry_form = QFormLayout(geometry_group)
        geometry_form.addRow("Shape", self.point_marker_style_combo)
        geometry_form.addRow("Width", self.point_marker_width_spin)
        geometry_form.addRow("Height", self.point_marker_height_spin)
        geometry_form.addRow("Aspect ratio", self.point_marker_ratio_lock)
        geometry_form.addRow("Rotation", self.point_marker_rotation_spin)
        geometry_form.addRow("Cross arm thickness", self.point_marker_arm_ratio_spin)
        geometry_form.addRow("Polygon sides", self.point_marker_polygon_sides_spin)
        geometry_form.addRow("Polygon diameter", self.point_marker_polygon_diameter_spin)

        appearance_group = QGroupBox("Color & Stroke")
        appearance_form = QFormLayout(appearance_group)
        appearance_form.addRow("Stroke width", self.point_marker_edge_width_spin)
        appearance_form.addRow("Stroke color", point_edge_widget)
        appearance_form.addRow("Face / gradient", point_face_widget)

        self.point_placement_group = placement_group
        self.point_geometry_group = geometry_group
        self.point_appearance_group = appearance_group
        point_options_layout.addWidget(placement_group)
        point_options_layout.addWidget(geometry_group)
        point_options_layout.addWidget(appearance_group)
        point_detail_layout.addWidget(self.point_options_widget)

        point_layout.addWidget(self.point_detail_group)
        self.point_detail_group.setEnabled(False)

        self.point_show_on_radio.toggled.connect(self.on_point_show_changed)
        self.point_show_off_radio.toggled.connect(self.on_point_show_changed)
        self.point_method_combo.currentIndexChanged.connect(self.save_current_point_setting)
        self.point_method_combo.currentIndexChanged.connect(self.update_point_option_states)
        self.point_label_combo.currentIndexChanged.connect(self.save_current_point_setting)
        self.point_x_edit.editingFinished.connect(self.save_current_point_setting)
        self.point_y_edit.editingFinished.connect(self.save_current_point_setting)
        self.point_axis_y1_radio.toggled.connect(self.save_current_point_setting)
        self.point_axis_y2_radio.toggled.connect(self.save_current_point_setting)
        self.point_marker_style_combo.currentTextChanged.connect(self.save_current_point_setting)
        self.point_marker_style_combo.currentTextChanged.connect(self.update_point_option_states)
        self.point_marker_size_spin.valueChanged.connect(self.save_current_point_setting)
        for widget in (
            self.point_marker_height_spin,
            self.point_marker_rotation_spin, self.point_marker_edge_width_spin,
            self.point_marker_arm_ratio_spin, self.point_marker_polygon_sides_spin,
            self.point_marker_polygon_diameter_spin,
        ):
            widget.valueChanged.connect(self.save_current_point_setting)
        self.point_marker_ratio_lock.toggled.connect(self._on_point_marker_ratio_toggled)
        self.point_marker_width_spin.valueChanged.connect(self._on_point_marker_width_changed)

        self.settings_stack.addWidget(point_page)

        # =====================================================================
        # Line 페이지
        # =====================================================================
        line_page = QWidget()
        line_layout = QVBoxLayout(line_page)
        line_layout.setContentsMargins(4, 4, 4, 4)
        line_layout.setSpacing(8)

        title = QLabel("Line")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        line_layout.addWidget(title)

        line_layout.addWidget(QLabel("Data series"))

        self.line_list = QListWidget()
        self.line_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.line_list.setMinimumHeight(150)
        self.line_list.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.line_list.setDefaultDropAction(Qt.MoveAction)
        self.line_list.setDragEnabled(True)
        self.line_list.setAcceptDrops(True)
        self.line_list.setDropIndicatorShown(True)
        self.line_list.currentRowChanged.connect(self.load_line_setting)
        self.line_list.model().rowsMoved.connect(self.on_line_series_reordered)
        line_layout.addWidget(self.line_list, 1)

        priority_hint = QLabel("Drag to reorder. Top item = drawn in front. Error bars are always on top.")
        priority_hint.setWordWrap(True)
        priority_hint.setStyleSheet("color: #666666;")
        line_layout.addWidget(priority_hint)

        self.line_detail_group = QGroupBox("Selected Line")
        line_detail_layout = QVBoxLayout(self.line_detail_group)
        line_detail_layout.setContentsMargins(8, 10, 8, 8)
        line_detail_layout.setSpacing(8)

        self.line_data_label = QLabel("-")
        self.line_data_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.line_axis_combo = QComboBox()
        self.line_axis_combo.addItems(["Y", "Y2"])
        self.line_axis_combo.setCurrentText("Y")

        # Color: Auto이면 Matplotlib 기본 색상 순서를 사용한다.
        self.line_color_button = QPushButton("Auto")
        self.line_color_button.clicked.connect(self.choose_line_color)
        self.line_color_auto_button = QPushButton("Auto color")
        self.line_color_auto_button.clicked.connect(self.reset_line_color)

        color_widget = QWidget()
        color_layout = QHBoxLayout(color_widget)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.setSpacing(6)
        color_layout.addWidget(self.line_color_button, 1)
        color_layout.addWidget(self.line_color_auto_button)

        self.line_series_palette_button = QPushButton("Apply palette to all series...")
        self.line_series_palette_button.setToolTip(
            "Apply progressively darker or lighter shades from one palette to all selected data series."
        )
        self.line_series_palette_button.clicked.connect(self.apply_palette_to_line_series)

        self.line_width_spin = QDoubleSpinBox()
        self.line_width_spin.setRange(0.1, 20.0)
        self.line_width_spin.setDecimals(2)
        self.line_width_spin.setSingleStep(0.1)
        self.line_width_spin.setValue(1.5)

        self.line_style_combo = QComboBox()
        self.line_style_combo.addItems([
            "Solid",
            "Dashed",
            "Dotted",
            "Dash-dot",
            "None",
        ])

        self.line_gap_spin = QDoubleSpinBox()
        self.line_gap_spin.setRange(0.0, 50.0)
        self.line_gap_spin.setDecimals(1)
        self.line_gap_spin.setSingleStep(0.5)
        self.line_gap_spin.setValue(3.0)
        self.line_gap_spin.setToolTip(
            "Dashed / Dotted / Dash-dot 패턴 사이의 간격입니다. "
            "0이면 패턴 사이 공백이 없습니다."
        )

        self.line_marker_combo = QComboBox()
        self.line_marker_combo.addItems([
            "None",
            "Circle",
            "Square",
            "Triangle",
            "Diamond",
            "X",
            "Plus",
            "Filled Cross",
            "Filled X",
            "Regular Polygon",
        ])

        self.line_marker_size_spin = QDoubleSpinBox()
        self.line_marker_size_spin.setRange(0.5, 50.0)
        self.line_marker_size_spin.setDecimals(1)
        self.line_marker_size_spin.setSingleStep(0.5)
        self.line_marker_size_spin.setValue(6.0)

        default_marker_cm = points_to_cm(6.0)
        self.line_marker_width_spin = QDoubleSpinBox()
        self.line_marker_width_spin.setRange(0.01, 10.0)
        self.line_marker_width_spin.setDecimals(3)
        self.line_marker_width_spin.setSingleStep(0.01)
        self.line_marker_width_spin.setSuffix(" cm")
        self.line_marker_width_spin.setValue(default_marker_cm)
        self.line_marker_height_spin = QDoubleSpinBox()
        self.line_marker_height_spin.setRange(0.01, 10.0)
        self.line_marker_height_spin.setDecimals(3)
        self.line_marker_height_spin.setSingleStep(0.01)
        self.line_marker_height_spin.setSuffix(" cm")
        self.line_marker_height_spin.setValue(default_marker_cm)
        self.line_marker_ratio_lock = QtWidgets.QCheckBox("Lock width / height ratio")
        self.line_marker_ratio_lock.setChecked(True)
        self._line_marker_locked_aspect = 1.0
        self.line_marker_edge_width_spin = QDoubleSpinBox()
        self.line_marker_edge_width_spin.setRange(0.0, 20.0)
        self.line_marker_edge_width_spin.setDecimals(2)
        self.line_marker_edge_width_spin.setSingleStep(0.1)
        self.line_marker_edge_width_spin.setSuffix(" pt")
        self.line_marker_edge_width_spin.setValue(1.5)
        self.line_marker_rotation_spin = QDoubleSpinBox()
        self.line_marker_rotation_spin.setRange(-360.0, 360.0)
        self.line_marker_rotation_spin.setDecimals(1)
        self.line_marker_rotation_spin.setSingleStep(5.0)
        self.line_marker_rotation_spin.setSuffix("°")
        self.line_marker_arm_ratio_spin = QDoubleSpinBox()
        self.line_marker_arm_ratio_spin.setRange(10.0, 90.0)
        self.line_marker_arm_ratio_spin.setDecimals(1)
        self.line_marker_arm_ratio_spin.setSingleStep(5.0)
        self.line_marker_arm_ratio_spin.setSuffix(" %")
        self.line_marker_arm_ratio_spin.setValue(35.0)
        self.line_marker_polygon_sides_spin = QSpinBox()
        self.line_marker_polygon_sides_spin.setRange(3, 12)
        self.line_marker_polygon_sides_spin.setValue(6)
        self.line_marker_polygon_sides_spin.setToolTip(
            "Regular polygon vertex count. Values are limited to 3–12."
        )
        self.line_marker_polygon_diameter_spin = QDoubleSpinBox()
        self.line_marker_polygon_diameter_spin.setRange(0.01, 10.0)
        self.line_marker_polygon_diameter_spin.setDecimals(3)
        self.line_marker_polygon_diameter_spin.setSingleStep(0.01)
        self.line_marker_polygon_diameter_spin.setSuffix(" cm")
        self.line_marker_polygon_diameter_spin.setValue(default_marker_cm)

        self.line_marker_edge_button = QPushButton("Auto")
        self.line_marker_edge_button.clicked.connect(self.choose_line_marker_edge_color)
        self.line_marker_edge_auto_button = QPushButton("Auto color")
        self.line_marker_edge_auto_button.clicked.connect(self.reset_line_marker_edge_color)
        line_marker_edge_widget = QWidget()
        line_marker_edge_layout = QHBoxLayout(line_marker_edge_widget)
        line_marker_edge_layout.setContentsMargins(0, 0, 0, 0)
        line_marker_edge_layout.setSpacing(6)
        line_marker_edge_layout.addWidget(self.line_marker_edge_button, 1)
        line_marker_edge_layout.addWidget(self.line_marker_edge_auto_button)

        self.line_marker_face_button = QPushButton("Auto")
        self.line_marker_face_button.clicked.connect(self.choose_line_marker_face_color)
        self.line_marker_face_auto_button = QPushButton("Auto color")
        self.line_marker_face_auto_button.clicked.connect(self.reset_line_marker_face_color)
        line_marker_face_widget = QWidget()
        line_marker_face_layout = QHBoxLayout(line_marker_face_widget)
        line_marker_face_layout.setContentsMargins(0, 0, 0, 0)
        line_marker_face_layout.setSpacing(6)
        line_marker_face_layout.addWidget(self.line_marker_face_button, 1)
        line_marker_face_layout.addWidget(self.line_marker_face_auto_button)

        series_group = QGroupBox("Series")
        series_form = QFormLayout(series_group)
        series_form.addRow("Data", self.line_data_label)

        line_style_group = QGroupBox("Line")
        line_style_form = QFormLayout(line_style_group)
        line_style_form.addRow("Style", self.line_style_combo)
        line_style_form.addRow("Width", self.line_width_spin)
        line_style_form.addRow("Dash gap", self.line_gap_spin)

        marker_geometry_group = QGroupBox("Marker Size & Shape")
        marker_geometry_form = QFormLayout(marker_geometry_group)
        marker_geometry_form.addRow("Shape", self.line_marker_combo)
        marker_geometry_form.addRow("Width", self.line_marker_width_spin)
        marker_geometry_form.addRow("Height", self.line_marker_height_spin)
        marker_geometry_form.addRow("Aspect ratio", self.line_marker_ratio_lock)
        marker_geometry_form.addRow("Rotation", self.line_marker_rotation_spin)
        marker_geometry_form.addRow("Cross arm thickness", self.line_marker_arm_ratio_spin)
        marker_geometry_form.addRow("Polygon vertices", self.line_marker_polygon_sides_spin)
        marker_geometry_form.addRow("Circumcircle diameter", self.line_marker_polygon_diameter_spin)

        color_stroke_group = QGroupBox("Color & Stroke")
        color_stroke_form = QFormLayout(color_stroke_group)
        color_stroke_form.addRow("Line color", color_widget)
        color_stroke_form.addRow("Series colors", self.line_series_palette_button)
        color_stroke_form.addRow("Marker stroke width", self.line_marker_edge_width_spin)
        color_stroke_form.addRow("Marker stroke color", line_marker_edge_widget)
        color_stroke_form.addRow("Marker face / gradient", line_marker_face_widget)

        self.line_series_group = series_group
        self.line_style_group = line_style_group
        self.line_marker_geometry_group = marker_geometry_group
        self.line_color_stroke_group = color_stroke_group
        line_detail_layout.addWidget(series_group)
        line_detail_layout.addWidget(line_style_group)
        line_detail_layout.addWidget(marker_geometry_group)
        line_detail_layout.addWidget(color_stroke_group)

        line_layout.addWidget(self.line_detail_group)
        self.line_detail_group.setEnabled(False)

        self.line_axis_combo.currentTextChanged.connect(self.save_current_line_setting)
        self.line_width_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_style_combo.currentTextChanged.connect(self.on_line_style_changed)
        self.line_gap_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_combo.currentTextChanged.connect(self.on_line_marker_changed)
        self.line_marker_width_spin.valueChanged.connect(self._on_line_marker_width_changed)
        self.line_marker_height_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_ratio_lock.toggled.connect(self._on_line_marker_ratio_lock_changed)
        self.line_marker_edge_width_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_rotation_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_arm_ratio_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_polygon_sides_spin.valueChanged.connect(self.save_current_line_setting)
        self.line_marker_polygon_diameter_spin.valueChanged.connect(self.save_current_line_setting)

        self.update_line_option_states()

        self.settings_stack.addWidget(line_page)

        # =====================================================================
        # Area 페이지: coordinate guide lines + rectangular filled regions
        # =====================================================================
        area_page = QWidget()
        area_layout = QVBoxLayout(area_page)
        area_layout.setContentsMargins(4, 4, 4, 4)
        area_layout.setSpacing(8)

        title = QLabel("Area")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        area_layout.addWidget(title)

        self.area_tabs = QTabWidget()
        area_layout.addWidget(self.area_tabs, 1)

        # ---- Guide Line subtab ----
        area_line_page = QWidget(); area_line_layout = QVBoxLayout(area_line_page)
        area_line_layout.setContentsMargins(4,4,4,4); area_line_layout.setSpacing(6)
        self.area_line_table = QTableWidget(0, 6)
        self.area_line_table.setHorizontalHeaderLabels(["Axis", "X1", "Y1", "X2", "Y2", "Style"])
        self.area_line_table.verticalHeader().setVisible(False)
        self.area_line_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.area_line_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.area_line_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.area_line_table.currentCellChanged.connect(self.on_area_line_row_changed)
        area_line_layout.addWidget(self.area_line_table, 1)
        area_line_btns = QHBoxLayout()
        add_area_line_btn = QPushButton("+ Add"); remove_area_line_btn = QPushButton("Remove")
        add_area_line_btn.clicked.connect(self.add_area_line); remove_area_line_btn.clicked.connect(self.remove_area_line)
        area_line_btns.addWidget(add_area_line_btn); area_line_btns.addWidget(remove_area_line_btn)
        area_line_layout.addLayout(area_line_btns)

        self.area_line_detail_group = QGroupBox("Selected Line")
        alf = QFormLayout(self.area_line_detail_group)
        self.area_line_y1_radio = QRadioButton("Y1 basis")
        self.area_line_y2_radio = QRadioButton("Y2 basis")
        self.area_line_axis_group = QButtonGroup(self)
        self.area_line_axis_group.setExclusive(True)
        self.area_line_axis_group.addButton(self.area_line_y1_radio)
        self.area_line_axis_group.addButton(self.area_line_y2_radio)
        self.area_line_y1_radio.setChecked(True)
        line_basis_w = QWidget(); line_basis_l = QHBoxLayout(line_basis_w); line_basis_l.setContentsMargins(0,0,0,0)
        line_basis_l.addWidget(self.area_line_y1_radio); line_basis_l.addWidget(self.area_line_y2_radio); line_basis_l.addStretch(1)
        self.area_line_show_on = QRadioButton("On"); self.area_line_show_off = QRadioButton("Off")
        self.area_line_show_group = QButtonGroup(self); self.area_line_show_group.addButton(self.area_line_show_on); self.area_line_show_group.addButton(self.area_line_show_off)
        self.area_line_show_on.setChecked(True)
        showw=QWidget(); showl=QHBoxLayout(showw); showl.setContentsMargins(0,0,0,0); showl.addWidget(self.area_line_show_on); showl.addWidget(self.area_line_show_off); showl.addStretch(1)
        self.area_x1_edit=QLineEdit(); self.area_y1_edit=QLineEdit(); self.area_x2_edit=QLineEdit(); self.area_y2_edit=QLineEdit()
        self.area_line_style_combo=QComboBox(); self.area_line_style_combo.addItems(["Solid","Dashed","Dotted","Dash-dot"])
        self.area_line_width_spin=QDoubleSpinBox(); self.area_line_width_spin.setRange(0.1,20); self.area_line_width_spin.setValue(1.5); self.area_line_width_spin.setDecimals(2)
        self.area_line_gap_spin=QDoubleSpinBox(); self.area_line_gap_spin.setRange(0,50); self.area_line_gap_spin.setValue(3.0); self.area_line_gap_spin.setDecimals(1)
        self.area_line_color="#000000"
        self.area_line_color_btn=QPushButton(); self._set_color_button(self.area_line_color_btn, self.area_line_color); self.area_line_color_btn.clicked.connect(self.choose_area_line_color)
        self.area_break_on=QRadioButton("On"); self.area_break_off=QRadioButton("Off"); self.area_break_group=QButtonGroup(self); self.area_break_group.addButton(self.area_break_on); self.area_break_group.addButton(self.area_break_off); self.area_break_off.setChecked(True)
        brw=QWidget(); brl=QHBoxLayout(brw); brl.setContentsMargins(0,0,0,0); brl.addWidget(self.area_break_on); brl.addWidget(self.area_break_off); brl.addStretch(1)
        self.area_break_start_spin=QDoubleSpinBox(); self.area_break_end_spin=QDoubleSpinBox()
        for sp,val in [(self.area_break_start_spin,40.0),(self.area_break_end_spin,60.0)]: sp.setRange(0,100); sp.setValue(val); sp.setSuffix(" %")
        alf.addRow("Y basis", line_basis_w)
        alf.addRow("Show",showw); alf.addRow("X1",self.area_x1_edit); alf.addRow("Y1",self.area_y1_edit); alf.addRow("X2",self.area_x2_edit); alf.addRow("Y2",self.area_y2_edit)
        alf.addRow("Color / gradient",self.area_line_color_btn); alf.addRow("Style",self.area_line_style_combo); alf.addRow("Width",self.area_line_width_spin); alf.addRow("Line gap",self.area_line_gap_spin)
        alf.addRow("Break",brw); alf.addRow("Break start",self.area_break_start_spin); alf.addRow("Break end",self.area_break_end_spin)
        area_line_layout.addWidget(self.area_line_detail_group); self.area_line_detail_group.setEnabled(False)
        self.area_tabs.addTab(area_line_page,"Line")

        # ---- Region subtab ----
        area_region_page=QWidget(); area_region_layout=QVBoxLayout(area_region_page); area_region_layout.setContentsMargins(4,4,4,4); area_region_layout.setSpacing(6)
        self.area_region_table=QTableWidget(0,5); self.area_region_table.setHorizontalHeaderLabels(["Axis","X min","X max","Y min","Y max"]); self.area_region_table.verticalHeader().setVisible(False); self.area_region_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.area_region_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows); self.area_region_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection); self.area_region_table.currentCellChanged.connect(self.on_area_region_row_changed)
        area_region_layout.addWidget(self.area_region_table,1)
        arbtn=QHBoxLayout(); add_region_btn=QPushButton("+ Add"); remove_region_btn=QPushButton("Remove"); add_region_btn.clicked.connect(self.add_area_region); remove_region_btn.clicked.connect(self.remove_area_region); arbtn.addWidget(add_region_btn); arbtn.addWidget(remove_region_btn); area_region_layout.addLayout(arbtn)
        self.area_region_detail_group=QGroupBox("Selected Region"); arf=QFormLayout(self.area_region_detail_group)
        self.area_region_y1_radio = QRadioButton("Y1 basis")
        self.area_region_y2_radio = QRadioButton("Y2 basis")
        self.area_region_axis_group = QButtonGroup(self)
        self.area_region_axis_group.setExclusive(True)
        self.area_region_axis_group.addButton(self.area_region_y1_radio)
        self.area_region_axis_group.addButton(self.area_region_y2_radio)
        self.area_region_y1_radio.setChecked(True)
        region_basis_w = QWidget(); region_basis_l = QHBoxLayout(region_basis_w); region_basis_l.setContentsMargins(0,0,0,0)
        region_basis_l.addWidget(self.area_region_y1_radio); region_basis_l.addWidget(self.area_region_y2_radio); region_basis_l.addStretch(1)
        self.area_region_show_on=QRadioButton("On"); self.area_region_show_off=QRadioButton("Off"); self.area_region_show_group=QButtonGroup(self); self.area_region_show_group.addButton(self.area_region_show_on); self.area_region_show_group.addButton(self.area_region_show_off); self.area_region_show_on.setChecked(True)
        rsw=QWidget(); rsl=QHBoxLayout(rsw); rsl.setContentsMargins(0,0,0,0); rsl.addWidget(self.area_region_show_on); rsl.addWidget(self.area_region_show_off); rsl.addStretch(1)
        self.area_rxmin_edit=QLineEdit(); self.area_rxmax_edit=QLineEdit(); self.area_rymin_edit=QLineEdit(); self.area_rymax_edit=QLineEdit()
        self.area_fill_color="#D9D9D9"; self.area_fill_btn=QPushButton(); self._set_color_button(self.area_fill_btn,self.area_fill_color); self.area_fill_btn.clicked.connect(self.choose_area_fill_color)
        self.area_alpha_spin=QDoubleSpinBox(); self.area_alpha_spin.setRange(0,1); self.area_alpha_spin.setDecimals(2); self.area_alpha_spin.setSingleStep(0.05); self.area_alpha_spin.setValue(0.3)
        self.area_border_style_combo=QComboBox(); self.area_border_style_combo.addItems(["None","Solid","Dashed","Dotted","Dash-dot"])
        self.area_border_color="#000000"; self.area_border_btn=QPushButton(); self._set_color_button(self.area_border_btn,self.area_border_color); self.area_border_btn.clicked.connect(self.choose_area_border_color)
        self.area_border_width_spin=QDoubleSpinBox(); self.area_border_width_spin.setRange(0.1,20); self.area_border_width_spin.setDecimals(2); self.area_border_width_spin.setValue(1.5)
        self.area_border_gap_spin=QDoubleSpinBox(); self.area_border_gap_spin.setRange(0,50); self.area_border_gap_spin.setDecimals(1); self.area_border_gap_spin.setValue(3.0)
        arf.addRow("Y basis", region_basis_w)
        arf.addRow("Show",rsw); arf.addRow("X min",self.area_rxmin_edit); arf.addRow("X max",self.area_rxmax_edit); arf.addRow("Y min",self.area_rymin_edit); arf.addRow("Y max",self.area_rymax_edit); arf.addRow("Fill / gradient",self.area_fill_btn); arf.addRow("Opacity",self.area_alpha_spin); arf.addRow("Border style",self.area_border_style_combo); arf.addRow("Border color",self.area_border_btn); arf.addRow("Border width",self.area_border_width_spin); arf.addRow("Border gap",self.area_border_gap_spin)
        area_region_layout.addWidget(self.area_region_detail_group); self.area_region_detail_group.setEnabled(False)
        self.area_tabs.addTab(area_region_page,"Region")

        # Each Line / Region stores its own Y1/Y2 basis.
        self.area_line_y1_radio.toggled.connect(self.on_area_line_axis_changed)
        self.area_line_y2_radio.toggled.connect(self.on_area_line_axis_changed)
        self.area_region_y1_radio.toggled.connect(self.on_area_region_axis_changed)
        self.area_region_y2_radio.toggled.connect(self.on_area_region_axis_changed)
        self.area_tabs.currentChanged.connect(self.on_area_tab_changed)
        for w in [self.area_line_show_on,self.area_line_show_off,self.area_line_style_combo,self.area_line_width_spin,self.area_line_gap_spin,self.area_break_on,self.area_break_off,self.area_break_start_spin,self.area_break_end_spin]:
            if hasattr(w,'toggled'): w.toggled.connect(self.save_current_area_line)
            elif hasattr(w,'currentTextChanged'): w.currentTextChanged.connect(self.save_current_area_line)
            else: w.valueChanged.connect(self.save_current_area_line)
        for e in [self.area_x1_edit,self.area_y1_edit,self.area_x2_edit,self.area_y2_edit]: e.editingFinished.connect(self.save_current_area_line)
        for w in [self.area_region_show_on,self.area_region_show_off,self.area_border_style_combo,self.area_border_width_spin,self.area_border_gap_spin,self.area_alpha_spin]:
            if hasattr(w,'toggled'): w.toggled.connect(self.save_current_area_region)
            elif hasattr(w,'currentTextChanged'): w.currentTextChanged.connect(self.save_current_area_region)
            else: w.valueChanged.connect(self.save_current_area_region)
        for e in [self.area_rxmin_edit,self.area_rxmax_edit,self.area_rymin_edit,self.area_rymax_edit]: e.editingFinished.connect(self.save_current_area_region)
        self.area_line_style_combo.currentTextChanged.connect(self.update_area_line_option_states)
        self.area_break_on.toggled.connect(self.update_area_line_option_states); self.area_break_off.toggled.connect(self.update_area_line_option_states)
        self.area_border_style_combo.currentTextChanged.connect(self.update_area_region_option_states)
        self.update_area_line_option_states(); self.update_area_region_option_states()
        self.update_y2_option_states()

        self.settings_stack.addWidget(area_page)

        # =====================================================================
        # Design 페이지
        # =====================================================================
        design_page = QWidget()
        design_layout = QVBoxLayout(design_page)
        design_layout.setContentsMargins(4, 4, 4, 4)
        design_layout.setSpacing(8)

        title = QLabel("Design")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        design_layout.addWidget(title)

        # ---------------------------------------------------------------------
        # Exact physical geometry (cm)
        # ---------------------------------------------------------------------
        def make_cm_spin(value, minimum=0.0, maximum=500.0, step=0.05):
            spin = QDoubleSpinBox()
            spin.setRange(minimum, maximum)
            spin.setDecimals(3)
            spin.setSingleStep(step)
            spin.setValue(value)
            spin.setSuffix(" cm")
            return spin

        size_group = QGroupBox("Graph size")
        size_form = QFormLayout(size_group)
        self.graph_size_mode_combo = QComboBox()
        self.graph_size_mode_combo.addItems(["Fixed total size", "Fixed plot size"])
        self.total_width_spin = make_cm_spin(15.0, 2.54, 142.24, 0.1)
        self.total_height_spin = make_cm_spin(10.0, 2.54, 142.24, 0.1)
        size_form.addRow("Size mode", self.graph_size_mode_combo)
        size_form.addRow("Total width", self.total_width_spin)
        size_form.addRow("Total height", self.total_height_spin)
        design_layout.addWidget(size_group)
        self.advanced_size_check = QtWidgets.QCheckBox("Advanced size settings")
        design_layout.addWidget(self.advanced_size_check)

        plot_group = QGroupBox("Plot area size")
        self.plot_size_group = plot_group
        plot_form = QFormLayout(plot_group)
        self.plot_area_width_spin = make_cm_spin(20.0, 0.1, 500.0, 0.1)
        self.plot_area_height_spin = make_cm_spin(15.0, 0.1, 500.0, 0.1)
        plot_form.addRow("Width", self.plot_area_width_spin)
        plot_form.addRow("Height", self.plot_area_height_spin)
        design_layout.addWidget(plot_group)

        self.x_region_group = QGroupBox("Horizontal axis (X)")
        x_region_form = QFormLayout(self.x_region_group)
        self.x_tick_region_spin = make_cm_spin(DEFAULT_TICK_LENGTH_CM, 0.0, 20.0, 0.01)
        self.x_values_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        self.x_label_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        x_region_form.addRow("Axis-data space", self.x_values_region_spin)
        x_region_form.addRow("Data-label space", self.x_label_region_spin)
        design_layout.addWidget(self.x_region_group)

        self.y_region_group = QGroupBox("Primary vertical axis (Y1)")
        y_region_form = QFormLayout(self.y_region_group)
        self.y_tick_region_spin = make_cm_spin(DEFAULT_TICK_LENGTH_CM, 0.0, 20.0, 0.01)
        self.y_values_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        self.y_label_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        y_region_form.addRow("Axis-data space", self.y_values_region_spin)
        y_region_form.addRow("Data-label space", self.y_label_region_spin)
        design_layout.addWidget(self.y_region_group)

        self.y2_region_group = QGroupBox("Secondary vertical axis (Y2)")
        y2_region_form = QFormLayout(self.y2_region_group)
        self.y2_tick_region_spin = make_cm_spin(DEFAULT_TICK_LENGTH_CM, 0.0, 20.0, 0.01)
        self.y2_values_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        self.y2_label_region_spin = make_cm_spin(0.20, 0.0, 20.0, 0.05)
        y2_region_form.addRow("Axis-data space", self.y2_values_region_spin)
        y2_region_form.addRow("Data-label space", self.y2_label_region_spin)
        for key in ("x", "y", "y2"):
            getattr(self, f"{key}_values_region_spin").setToolTip(
                "Gap from the outer edge of the axis (including outward ticks) to the nearest tick-value text, in cm."
            )
            getattr(self, f"{key}_label_region_spin").setToolTip(
                "Gap from the outer edge of the tick-value text to the axis title, in cm."
            )
        design_layout.addWidget(self.y2_region_group)

        top_group = QGroupBox("Title area")
        self.title_size_group = top_group
        top_form = QFormLayout(top_group)
        self.title_region_height_spin = make_cm_spin(1.00, 0.0, 20.0, 0.05)
        top_form.addRow("Reserved height", self.title_region_height_spin)
        design_layout.addWidget(top_group)

        # ---------------------------------------------------------------------
        # Outer canvas margins (cm)
        # ---------------------------------------------------------------------
        # Optional outer padding; all four sides default to zero.
        outer_margin_group = QGroupBox("Canvas outer margins")
        outer_margin_form = QFormLayout(outer_margin_group)
        self.outer_left_margin_spin = make_cm_spin(0.00, 0.0, 20.0, 0.05)
        self.outer_right_margin_spin = make_cm_spin(0.00, 0.0, 20.0, 0.05)
        self.outer_top_margin_spin = make_cm_spin(0.00, 0.0, 20.0, 0.05)
        self.outer_bottom_margin_spin = make_cm_spin(0.00, 0.0, 20.0, 0.05)
        outer_margin_form.addRow("Left", self.outer_left_margin_spin)
        outer_margin_form.addRow("Right", self.outer_right_margin_spin)
        outer_margin_form.addRow("Top", self.outer_top_margin_spin)
        outer_margin_form.addRow("Bottom", self.outer_bottom_margin_spin)
        design_layout.addWidget(outer_margin_group)

        canvas_group = QGroupBox("Canvas size")
        canvas_form = QFormLayout(canvas_group)
        self.calculated_canvas_width_label = QLabel("-")
        self.calculated_canvas_height_label = QLabel("-")
        self.calculated_canvas_width_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.calculated_canvas_height_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        canvas_form.addRow("Width", self.calculated_canvas_width_label)
        canvas_form.addRow("Height", self.calculated_canvas_height_label)
        design_layout.addWidget(canvas_group)

        geometry_note = QLabel(
            "Base size = outer margins + axis regions + Plot area. Total Canvas Size also "
            "includes visible overflow from legends, labels, and PowerPoint text compensation. "
            "The Plot area keeps its exact physical Width/Height and never shrinks."
        )
        self.geometry_note = geometry_note
        geometry_note.setWordWrap(True)
        geometry_note.setStyleSheet("color: #666666;")
        design_layout.addWidget(geometry_note)

        # ---------------------------------------------------------------------
        # Background
        # ---------------------------------------------------------------------
        background_group = QGroupBox("Background colors")
        background_form = QFormLayout(background_group)

        self.canvas_background_color = "#FFFFFF"
        self.plot_background_color = "#FFFFFF"

        self.canvas_background_button = QPushButton()
        self.canvas_background_button.clicked.connect(self.choose_canvas_background_color)
        self.canvas_background_reset_button = QPushButton("Default")
        self.canvas_background_reset_button.clicked.connect(self.reset_canvas_background_color)
        canvas_bg_widget = QWidget()
        canvas_bg_layout = QHBoxLayout(canvas_bg_widget)
        canvas_bg_layout.setContentsMargins(0, 0, 0, 0)
        canvas_bg_layout.setSpacing(6)
        canvas_bg_layout.addWidget(self.canvas_background_button, 1)
        canvas_bg_layout.addWidget(self.canvas_background_reset_button)

        self.plot_background_button = QPushButton()
        self.plot_background_button.clicked.connect(self.choose_plot_background_color)
        self.plot_background_reset_button = QPushButton("Default")
        self.plot_background_reset_button.clicked.connect(self.reset_plot_background_color)
        plot_bg_widget = QWidget()
        plot_bg_layout = QHBoxLayout(plot_bg_widget)
        plot_bg_layout.setContentsMargins(0, 0, 0, 0)
        plot_bg_layout.setSpacing(6)
        plot_bg_layout.addWidget(self.plot_background_button, 1)
        plot_bg_layout.addWidget(self.plot_background_reset_button)

        self._set_design_color_button(
            self.canvas_background_button, self.canvas_background_color
        )
        self._set_design_color_button(
            self.plot_background_button, self.plot_background_color
        )

        background_form.addRow("Canvas", canvas_bg_widget)
        background_form.addRow("Plot area", plot_bg_widget)
        design_layout.addWidget(background_group)

        # ---------------------------------------------------------------------
        # Text spacing (points)
        # ---------------------------------------------------------------------
        spacing_group = QGroupBox("Title spacing")
        spacing_form = QFormLayout(spacing_group)
        self.title_spacing_spin = QDoubleSpinBox(); self.title_spacing_spin.setRange(0,100); self.title_spacing_spin.setDecimals(1); self.title_spacing_spin.setValue(DEFAULT_TEXT_SPACING); self.title_spacing_spin.setSuffix(" pt")
        self.axis_label_spacing_spin = QDoubleSpinBox(); self.axis_label_spacing_spin.setRange(0,100); self.axis_label_spacing_spin.setDecimals(1); self.axis_label_spacing_spin.setValue(DEFAULT_AXIS_ELEMENT_SPACING); self.axis_label_spacing_spin.setSuffix(" pt")
        self.tick_label_spacing_spin = QDoubleSpinBox(); self.tick_label_spacing_spin.setRange(0,100); self.tick_label_spacing_spin.setDecimals(1); self.tick_label_spacing_spin.setValue(DEFAULT_AXIS_ELEMENT_SPACING); self.tick_label_spacing_spin.setSuffix(" pt")

        def make_spacing_row(spin, reset_slot):
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(6)
            btn = QPushButton("Default")
            btn.setMaximumWidth(90)
            btn.clicked.connect(reset_slot)
            lay.addWidget(spin, 1)
            lay.addWidget(btn)
            return row

        self.title_spacing_reset_button = QPushButton()  # retained as attribute placeholder
        self.axis_label_spacing_reset_button = QPushButton()
        self.tick_label_spacing_reset_button = QPushButton()
        spacing_form.addRow("Title to plot", make_spacing_row(self.title_spacing_spin, self.reset_title_spacing))
        design_layout.addWidget(spacing_group)

        # Exact region geometry replaces Auto / Tight / Custom margins.
        self._design_region_spins = [
            self.total_width_spin, self.total_height_spin,
            self.plot_area_width_spin, self.plot_area_height_spin,
            self.x_values_region_spin, self.x_label_region_spin,
            self.y_values_region_spin, self.y_label_region_spin,
            self.y2_values_region_spin, self.y2_label_region_spin,
            self.title_region_height_spin,
            self.outer_left_margin_spin, self.outer_right_margin_spin,
            self.outer_top_margin_spin, self.outer_bottom_margin_spin,
        ]
        for spin in self._design_region_spins:
            spin.valueChanged.connect(self._update_calculated_canvas_size)
        self.tick_length_spin.valueChanged.connect(self._update_calculated_canvas_size)
        for legacy_tick_spin in (
            self.x_tick_region_spin,
            self.y_tick_region_spin,
            self.y2_tick_region_spin,
        ):
            self.tick_length_spin.valueChanged.connect(legacy_tick_spin.setValue)
        self.graph_size_mode_combo.currentTextChanged.connect(self._update_size_mode_controls)
        self.advanced_size_check.toggled.connect(self._update_size_mode_controls)
        self.y2_region_group.setEnabled(self.y2_on_radio.isChecked())
        self._update_size_mode_controls()
        self._update_calculated_canvas_size()

        design_layout.addStretch(1)
        self.settings_stack.addWidget(design_page)

        # =====================================================================
        # Save 페이지: 이미지 내보내기 + .cbj 프로젝트 저장/열기
        # =====================================================================
        save_page = QWidget()
        save_layout = QVBoxLayout(save_page)
        save_layout.setContentsMargins(4, 4, 4, 4)
        save_layout.setSpacing(10)

        title = QLabel("Save")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        save_layout.addWidget(title)

        export_group = QGroupBox("Export image")
        export_group_layout = QVBoxLayout(export_group)
        export_form = QFormLayout()

        self.export_format_combo = QComboBox()
        self.export_format_combo.addItems([
            "PPTX", "SVG", "PNG", "JPG", "JPEG", "PDF", "WebP", "AVIF", "GIF"
        ])
        export_form.addRow("Format", self.export_format_combo)

        self.export_dpi_spin = QSpinBox()
        self.export_dpi_spin.setRange(50, 2400)
        self.export_dpi_spin.setValue(600)
        self.export_dpi_spin.setSuffix(" dpi")
        export_form.addRow("DPI", self.export_dpi_spin)

        self.export_quality_spin = QSpinBox()
        self.export_quality_spin.setRange(1, 100)
        self.export_quality_spin.setValue(95)
        export_form.addRow("Quality", self.export_quality_spin)

        self.export_transparent_on = QRadioButton("On")
        self.export_transparent_off = QRadioButton("Off")
        self.export_transparent_group = QButtonGroup(self)
        self.export_transparent_group.setExclusive(True)
        self.export_transparent_group.addButton(self.export_transparent_on)
        self.export_transparent_group.addButton(self.export_transparent_off)
        self.export_transparent_on.setChecked(True)
        transparent_widget = QWidget()
        transparent_layout = QHBoxLayout(transparent_widget)
        transparent_layout.setContentsMargins(0, 0, 0, 0)
        transparent_layout.setSpacing(8)
        transparent_layout.addWidget(self.export_transparent_on)
        transparent_layout.addWidget(self.export_transparent_off)
        transparent_layout.addStretch(1)
        export_form.addRow("Transparent", transparent_widget)

        export_group_layout.addLayout(export_form)
        self.export_image_button = QPushButton("Export Image")
        self.export_image_button.setMinimumHeight(32)
        self.export_image_button.clicked.connect(self.export_image)
        export_group_layout.addWidget(self.export_image_button)
        save_layout.addWidget(export_group)

        project_group = QGroupBox("Project (.cbj)")
        project_layout = QVBoxLayout(project_group)
        project_form = QFormLayout()
        self.project_file_edit = QLineEdit()
        self.project_file_edit.setReadOnly(True)
        self.project_file_edit.setPlaceholderText("Unsaved project")
        project_form.addRow("File", self.project_file_edit)
        project_layout.addLayout(project_form)

        self.save_project_button = QPushButton("Save File")
        self.save_project_as_button = QPushButton("Save As...")
        self.open_project_button = QPushButton("Open File...")
        self.save_project_button.clicked.connect(self.save_project)
        self.save_project_as_button.clicked.connect(self.save_project_as)
        self.open_project_button.clicked.connect(self.open_project_dialog)
        project_layout.addWidget(self.save_project_button)
        project_layout.addWidget(self.save_project_as_button)
        project_layout.addWidget(self.open_project_button)

        project_note = QLabel(
            "A .cbj project stores the data file path and the current graph/settings state. "
            "The Excel or CSV data file is stored separately."
        )
        project_note.setWordWrap(True)
        project_note.setStyleSheet("color: #666666;")
        project_layout.addWidget(project_note)
        save_layout.addWidget(project_group)
        save_layout.addStretch(1)
        self.settings_stack.addWidget(save_page)

        self.export_format_combo.currentTextChanged.connect(self.update_export_option_states)
        self.update_export_option_states()

        # =====================================================================
        # 오른쪽: 상단 메뉴 + 그래프
        # =====================================================================
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 6, 8, 8)
        right_layout.setSpacing(4)

        # 빨간 영역 역할: 메뉴 선택 바
        ribbon_widget = QWidget()
        ribbon_layout = QHBoxLayout(ribbon_widget)
        ribbon_layout.setContentsMargins(0, 0, 0, 0)
        ribbon_layout.setSpacing(0)

        self.ribbon_tabs = QTabBar()
        self.ribbon_tabs.setDrawBase(True)
        self.ribbon_tabs.setExpanding(True)
        self.ribbon_tabs.setMovable(False)
        self.ribbon_tabs.setUsesScrollButtons(False)
        self.ribbon_tabs.setMinimumHeight(42)

        for tab_name in [
            "Data",
            "Axis",
            "Legend",
            "Error Bar",
            "Point",
            "Line",
            "Area",
            "Design",
            "Save",
        ]:
            self.ribbon_tabs.addTab(tab_name)

        ribbon_layout.addWidget(self.ribbon_tabs, 1)
        right_layout.addWidget(ribbon_widget)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        right_layout.addWidget(separator)

        self.figure = Figure(figsize=(8, 5))
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111)
        right_layout.addWidget(self.canvas, 1)

        splitter.addWidget(right_widget)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([470, 910])

        # 메뉴를 누르면 왼쪽 파란 영역의 설정 페이지를 바꾼다.
        self.ribbon_tabs.currentChanged.connect(
            self.settings_stack.setCurrentIndex
        )
        self.ribbon_tabs.setCurrentIndex(0)
        self.settings_stack.setCurrentIndex(0)

        # 시트/헤더 행 변경 시 열 목록 갱신
        self.sheet_combo.currentTextChanged.connect(self.refresh_columns)
        self.header_spin.valueChanged.connect(self.refresh_columns)
        self.y_table.itemChanged.connect(self.on_y_table_changed)
        self.x_combo.currentTextChanged.connect(self.refresh_current_error_points)

        self._setup_project_shortcuts()
        self._setup_dirty_tracking()
        self._update_project_title()

    # =========================================================================
    # Save / Project (.cbj) / Export
    # =========================================================================

    def _setup_project_shortcuts(self):
        """일반 데스크톱 앱과 같은 프로젝트 단축키를 등록한다."""
        shortcuts = [
            ("Ctrl+S", self.save_project),
            ("Ctrl+Shift+S", self.save_project_as),
            ("Ctrl+O", self.open_project_dialog),
            ("Ctrl+N", self.new_project_window),
        ]
        self._project_actions = []
        for key, slot in shortcuts:
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(slot)
            self.addAction(action)
            self._project_actions.append(action)

    def _setup_dirty_tracking(self):
        """주요 설정 위젯 변경 시 프로젝트가 수정되었음을 기록한다."""
        for name, widget in list(vars(self).items()):
            if name in {"project_file_edit", "ribbon_tabs", "settings_stack"}:
                continue
            try:
                if isinstance(widget, QLineEdit) and not widget.isReadOnly():
                    widget.textChanged.connect(self.mark_project_dirty)
                elif isinstance(widget, QComboBox):
                    widget.currentTextChanged.connect(self.mark_project_dirty)
                elif isinstance(widget, QDoubleSpinBox):
                    widget.valueChanged.connect(self.mark_project_dirty)
                elif isinstance(widget, QSpinBox):
                    widget.valueChanged.connect(self.mark_project_dirty)
                elif isinstance(widget, QRadioButton):
                    widget.toggled.connect(self.mark_project_dirty)
                elif isinstance(widget, QTableWidget):
                    widget.itemChanged.connect(self.mark_project_dirty)
            except Exception:
                # 일부 동적/특수 위젯은 별도 저장 모델에서 관리된다.
                pass

    def mark_project_dirty(self, *_args):
        if self._loading_project:
            return
        if not self._project_dirty:
            self._project_dirty = True
            self._update_project_title()

    def _update_project_title(self):
        name = Path(self.project_path).name if self.project_path else "Untitled.cbj"
        star = "*" if self._project_dirty else ""
        self.setWindowTitle(f"{name}{star} - {APP_DISPLAY_NAME}")
        if hasattr(self, "project_file_edit"):
            self.project_file_edit.setText(str(self.project_path) if self.project_path else "")

    def update_export_option_states(self, *_args):
        if not hasattr(self, "export_format_combo"):
            return
        fmt = self.export_format_combo.currentText().upper()
        self.export_quality_spin.setEnabled(fmt in {"JPG", "JPEG", "WEBP", "AVIF"})
        self.export_dpi_spin.setEnabled(fmt != "PPTX")
        jpeg = fmt in {"JPG", "JPEG"}
        self.export_transparent_on.setEnabled(not jpeg)
        self.export_transparent_off.setEnabled(True)
        if jpeg:
            self.export_transparent_off.setChecked(True)

    @staticmethod
    def _json_default(value):
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            return float(value)
        if isinstance(value, np.bool_):
            return bool(value)
        if isinstance(value, Path):
            return str(value)
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    def _capture_simple_widget_state(self):
        """self 속성으로 보관한 단순 설정 위젯을 이름 기반으로 저장한다."""
        excluded = {
            "file_edit", "sheet_combo", "header_spin", "x_combo", "y_table",
            "project_file_edit", "y2_on_radio", "y2_off_radio",
        }
        state = {}
        for name, widget in vars(self).items():
            if name in excluded:
                continue
            try:
                if isinstance(widget, QLineEdit):
                    state[name] = {"type": "lineedit", "value": widget.text()}
                elif isinstance(widget, QComboBox):
                    state[name] = {"type": "combo", "value": widget.currentText()}
                elif isinstance(widget, QDoubleSpinBox):
                    state[name] = {"type": "double", "value": float(widget.value())}
                elif isinstance(widget, QSpinBox):
                    state[name] = {"type": "spin", "value": int(widget.value())}
                elif isinstance(widget, (QRadioButton, QtWidgets.QCheckBox)):
                    state[name] = {"type": "radio", "value": bool(widget.isChecked())}
                elif isinstance(widget, QTabWidget):
                    state[name] = {"type": "tabwidget", "value": int(widget.currentIndex())}
                elif isinstance(widget, QTabBar):
                    index = int(widget.currentIndex())
                    state[name] = {
                        "type": "tabbar",
                        "value": index,
                        "text": widget.tabText(index) if 0 <= index < widget.count() else "",
                    }
            except Exception:
                continue
        return state

    def _restore_simple_widget_state(self, state):
        if hasattr(self, "graph_size_mode_combo") and "graph_size_mode_combo" not in (state or {}):
            previous = self.graph_size_mode_combo.blockSignals(True)
            self.graph_size_mode_combo.setCurrentText("Fixed plot size")
            self.graph_size_mode_combo.blockSignals(previous)
        for name, info in (state or {}).items():
            widget = getattr(self, name, None)
            if widget is None or not isinstance(info, dict):
                continue
            value = info.get("value")
            try:
                old = widget.blockSignals(True)
                if isinstance(widget, QLineEdit):
                    widget.setText("" if value is None else str(value))
                elif isinstance(widget, QComboBox):
                    text = "" if value is None else str(value)
                    if name == "legend_position_combo" and text == "Left of Graph":
                        text = "Right of Graph"
                    index = widget.findText(text)
                    if index >= 0:
                        widget.setCurrentIndex(index)
                    elif widget.isEditable():
                        widget.setEditText(text)
                elif isinstance(widget, QDoubleSpinBox):
                    widget.setValue(float(value))
                elif isinstance(widget, QSpinBox):
                    widget.setValue(int(value))
                elif isinstance(widget, (QRadioButton, QtWidgets.QCheckBox)):
                    widget.setChecked(bool(value))
                elif isinstance(widget, (QTabWidget, QTabBar)):
                    index = int(value)
                    if isinstance(widget, QTabBar):
                        saved_text = str(info.get("text", "")).strip()
                        if saved_text:
                            for candidate in range(widget.count()):
                                if widget.tabText(candidate).strip() == saved_text:
                                    index = candidate
                                    break
                    if 0 <= index < widget.count():
                        widget.setCurrentIndex(index)
                widget.blockSignals(old)
            except Exception:
                try:
                    widget.blockSignals(False)
                except Exception:
                    pass

        if hasattr(self, "graph_size_mode_combo"):
            self._update_size_mode_controls()

        ribbon = getattr(self, "ribbon_tabs", None)
        stack = getattr(self, "settings_stack", None)
        if isinstance(ribbon, QTabBar) and isinstance(stack, QStackedWidget):
            index = int(ribbon.currentIndex())
            if 0 <= index < stack.count():
                stack.setCurrentIndex(index)

    def _capture_y_table_state(self):
        rows = []
        series_x = self.get_series_x_data()
        for row in range(self.y_table.rowCount()):
            use_item = self.y_table.item(row, 0)
            data_item = self.y_table.item(row, 1)
            legend_item = self.y_table.item(row, 2)
            axis_combo = self.y_table.cellWidget(row, 3)
            if data_item is None:
                continue
            rows.append({
                "data": data_item.text().strip(),
                "use": use_item is not None and use_item.checkState() == Qt.Checked,
                "legend": legend_item.text() if legend_item is not None else data_item.text(),
                "y_type": axis_combo.currentText() if isinstance(axis_combo, QComboBox) else "Y1",
                "x_data": series_x.get(data_item.text().strip(), ""),
            })
        return rows

    def get_series_x_data(self):
        result = {}
        columns = [self.x_combo, *getattr(self, "_additional_x_combos", [])]
        for row in range(self.y_table.rowCount()):
            data_item = self.y_table.item(row, 1)
            combo = self.y_table.cellWidget(row, 3)
            if data_item is not None and isinstance(combo, QComboBox):
                parts = combo.currentText().split(".")
                index = int(parts[1]) - 1 if len(parts) == 2 and parts[1].isdigit() else 0
                if 0 <= index < len(columns):
                    result[data_item.text().strip()] = columns[index].currentText()
        return result

    def add_x_data(self, *_args, column=None):
        combo = QComboBox()
        combo.addItems([self.x_combo.itemText(i) for i in range(self.x_combo.count())])
        combo.setCurrentText(column or self.x_combo.currentText())
        self._additional_x_combos.append(combo)
        self.x_data_form.addRow(f"X data ({len(self._additional_x_combos) + 1})", combo)
        combo.currentTextChanged.connect(self._on_series_x_changed)
        self._install_series_x_column()
        self.mark_project_dirty()
        if getattr(self, "_history_installed", False):
            self._connect_live_history_widgets()
            self._schedule_live_change()

    def _restore_additional_x_data(self, names):
        for combo in self._additional_x_combos:
            self.x_data_form.removeRow(combo)
        self._additional_x_combos = []
        for name in names or []:
            self.add_x_data(column=name)
        self._install_series_x_column()

    def _restore_y_table_state(self, rows):
        saved = {str(item.get("data", "")): item for item in (rows or []) if isinstance(item, dict)}
        self.y_table.blockSignals(True)
        try:
            for row in range(self.y_table.rowCount()):
                data_item = self.y_table.item(row, 1)
                if data_item is None:
                    continue
                source = data_item.text().strip()
                item = saved.get(source)
                if item is None:
                    continue
                use_item = self.y_table.item(row, 0)
                legend_item = self.y_table.item(row, 2)
                axis_combo = self.y_table.cellWidget(row, 3)
                if use_item is not None:
                    use_item.setCheckState(Qt.Checked if item.get("use", False) else Qt.Unchecked)
                if legend_item is not None:
                    legend_item.setText(str(item.get("legend", source)))
                if isinstance(axis_combo, QComboBox):
                    old = axis_combo.blockSignals(True)
                    desired = str(item.get("y_type", "Y1"))
                    if self._additional_x_combos and "." not in desired:
                        desired += ".1"
                    axis_combo.setCurrentText(desired)
                    axis_combo.blockSignals(old)
        finally:
            self.y_table.blockSignals(False)

    def _flush_detail_models(self):
        """현재 선택 항목의 편집값을 각 모델 dict/list에 반영한다."""
        for method_name in [
            "save_current_line_setting",
            "save_current_error_label_setting",
            "save_current_point_setting",
            "save_current_area_line",
            "save_current_area_region",
        ]:
            method = getattr(self, method_name, None)
            if callable(method):
                try:
                    method()
                except Exception:
                    pass

    def _build_project_payload(self, target_path):
        self._flush_detail_models()
        excel_path = self.file_edit.text().strip()
        excel_abs = ""
        excel_rel = ""
        if excel_path:
            try:
                excel_abs = str(Path(excel_path).expanduser().resolve())
                excel_rel = os.path.relpath(excel_abs, start=str(Path(target_path).parent))
            except Exception:
                excel_abs = excel_path

        return {
            "format": "CBJ GraphMaker Project",
            "version": 1,
            "data": {
                "excel_path": excel_abs or excel_path,
                "excel_path_relative": excel_rel,
                "sheet": self.sheet_combo.currentText(),
                "header_row": int(self.header_spin.value()),
                "x_data": self.x_combo.currentText(),
                "additional_x_data": [combo.currentText() for combo in self._additional_x_combos],
                "y_rows": self._capture_y_table_state(),
            },
            "models": {
                "line_settings": self.line_settings,
                "line_order": self.line_order,
                "error_label_settings": self.error_label_settings,
                "point_settings": self.point_settings,
                "area_lines": self.area_lines,
                "area_regions": self.area_regions,
            },
            "widgets": self._capture_simple_widget_state(),
            "units": {
                "tick_length": "cm",
                "design_regions": "cm",
            },
        }

    def save_project_to(self, file_name):
        if not file_name:
            return False
        path = Path(file_name)
        if path.suffix.lower() != ".cbj":
            path = path.with_suffix(".cbj")
        try:
            payload = self._build_project_payload(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=self._json_default),
                encoding="utf-8",
            )
            self.project_path = str(path.resolve())
            add_recent_project(self.project_path)
            self._project_dirty = False
            self._update_project_title()
            self.status_label.setText(f"Project saved: {path.name}")
            return True
        except Exception as error:
            self.show_error(error)
            return False

    def save_project(self):
        if self.project_path:
            return self.save_project_to(self.project_path)
        return self.save_project_as()

    def save_project_as(self):
        start = self.project_path or "project.cbj"
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Save Graph Maker project",
            start,
            "CBJ Project (*.cbj)",
        )
        if not file_name:
            return False
        return self.save_project_to(file_name)

    def _resolve_project_excel_path(self, data, project_file):
        raw = str((data or {}).get("excel_path", "")).strip()
        relative = str((data or {}).get("excel_path_relative", "")).strip()
        candidates = []
        if raw:
            candidates.append(Path(raw).expanduser())
        if relative:
            candidates.append(Path(project_file).parent / relative)
        for candidate in candidates:
            try:
                if candidate.exists():
                    return str(candidate.resolve())
            except Exception:
                pass

        if not raw and not relative:
            return ""

        QMessageBox.warning(
            self,
            "Data file not found",
            "The data file saved in this project could not be found.\n"
            "Select its current location to continue.",
        )
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Locate data file",
            str(Path(project_file).parent),
            "Data Files (*.xlsx *.xls *.csv);;Excel Files (*.xlsx *.xls);;CSV Files (*.csv)",
        )
        return file_name

    def load_project(self, file_name):
        if not file_name:
            return False
        path = Path(file_name)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("format") != "CBJ GraphMaker Project":
                raise ValueError("This file is not a Graph Maker .cbj project.")

            data = payload.get("data", {})
            models = payload.get("models", {})
            excel_path = self._resolve_project_excel_path(data, path)
            if (data.get("excel_path") or data.get("excel_path_relative")) and not excel_path:
                return False

            self._loading_project = True
            self.project_path = str(path.resolve())

            self.line_settings = dict(models.get("line_settings", {}))
            self.line_order = list(models.get("line_order", []))
            self.error_label_settings = dict(models.get("error_label_settings", {}))
            self.point_settings = list(models.get("point_settings", []))
            self.area_lines = list(models.get("area_lines", []))
            self.area_regions = list(models.get("area_regions", []))

            # Excel source부터 복구해 열 목록/동적 선택 위젯을 먼저 만든다.
            self.file_edit.setText(excel_path)
            self.header_spin.setValue(int(data.get("header_row", 1)))
            if excel_path:
                sheet_names = get_sheet_names(excel_path)
                self.sheet_combo.blockSignals(True)
                self.sheet_combo.clear()
                self.sheet_combo.addItems(sheet_names)
                saved_sheet = str(data.get("sheet", ""))
                if saved_sheet in sheet_names:
                    self.sheet_combo.setCurrentText(saved_sheet)
                self.sheet_combo.blockSignals(False)
                self.refresh_columns()
                saved_x = str(data.get("x_data", ""))
                if self.x_combo.findText(saved_x) >= 0:
                    self.x_combo.setCurrentText(saved_x)
                self._restore_additional_x_data(data.get("additional_x_data", []))
                self._restore_y_table_state(data.get("y_rows", []))
            else:
                for widget in (self.sheet_combo, self.x_combo, self.y_table):
                    blocked = widget.blockSignals(True)
                    try:
                        if widget is self.y_table:
                            widget.setRowCount(0)
                        else:
                            widget.clear()
                    finally:
                        widget.blockSignals(blocked)
                self._restore_additional_x_data([])

            widget_state = dict(payload.get("widgets", {}) or {})
            # Projects saved before tick-length cm support stored this control
            # directly in Matplotlib points. Convert once when opening them.
            if (payload.get("units", {}) or {}).get("tick_length") != "cm":
                tick_state = widget_state.get("tick_length_spin")
                if isinstance(tick_state, dict) and "value" in tick_state:
                    try:
                        tick_state = dict(tick_state)
                        tick_state["value"] = points_to_cm(float(tick_state["value"]))
                        widget_state["tick_length_spin"] = tick_state
                    except (TypeError, ValueError):
                        pass
            # Older projects have linear axes, even when opened in a window
            # that previously displayed a logarithmic project.
            for axis_key in ("x", "y", "y2"):
                getattr(self, f"{axis_key}_log_off_radio").setChecked(True)
                getattr(self, f"axis_{axis_key}_log_values_edit").clear()
            self._restore_simple_widget_state(widget_state)
            # Region-era projects stored tick length in Design. Migrate the X
            # value to the single Axis length; all axes now share that source.
            legacy_region_tick = widget_state.get("x_tick_region_spin")
            if isinstance(legacy_region_tick, dict) and "value" in legacy_region_tick:
                try:
                    self.tick_length_spin.setValue(float(legacy_region_tick["value"]))
                except (TypeError, ValueError):
                    pass
            tick_cm = float(self.tick_length_spin.value())
            self.x_tick_region_spin.setValue(tick_cm)
            self.y_tick_region_spin.setValue(tick_cm)
            self.y2_tick_region_spin.setValue(tick_cm)
            self.sync_y2_from_data_table()
            self._update_calculated_canvas_size()

            # 저장 모델을 바탕으로 동적 목록/상세 패널을 다시 구성한다.
            self.update_line_series_list()
            self.update_error_label_choices()
            self.update_point_label_choices()
            self.refresh_point_table(0 if self.point_settings else -1)
            self.refresh_area_line_table(0 if self.area_lines else -1)
            self.refresh_area_region_table(0 if self.area_regions else -1)

            for method_name in [
                "update_axis_tick_option_states", "update_y2_option_states",
                "update_design_layout_state", "update_line_option_states",
                "update_error_cap_state", "update_error_label_option_states",
                "update_point_option_states", "update_area_line_option_states",
                "update_area_region_option_states", "update_export_option_states",
            ]:
                method = getattr(self, method_name, None)
                if callable(method):
                    try:
                        method()
                    except Exception:
                        pass

            if self._can_live_plot():
                self.plot_graph()

            add_recent_project(self.project_path)
            self._project_dirty = False
            self.status_label.setText(f"Project opened: {path.name}")
            return True
        except Exception as error:
            self.show_error(error)
            return False
        finally:
            self._loading_project = False
            self._project_dirty = False
            self._update_project_title()

    def _maybe_save_changes(self):
        if not self._project_dirty:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Unsaved changes")
        name = Path(self.project_path).name if self.project_path else "Untitled.cbj"
        box.setText(f"Save changes to {name}?")
        save_button = box.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
        discard_button = box.addButton("Don't Save", QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_button:
            return bool(self.save_project())
        if clicked is discard_button:
            return True
        return False

    def open_project_dialog(self):
        if not self._maybe_save_changes():
            return False
        start_dir = str(Path(self.project_path).parent) if self.project_path else ""
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Open Graph Maker project",
            start_dir,
            "CBJ Project (*.cbj)",
        )
        if not file_name:
            return False
        return self.load_project(file_name)

    def new_project_window(self):
        if not self._maybe_save_changes():
            return
        self._project_dirty = False
        new_window = GraphMaker()
        self._replacement_window = new_window
        app = QApplication.instance()
        if app is not None:
            windows = getattr(app, "_graphmaker_windows", [])
            windows.append(new_window)
            app._graphmaker_windows = windows
        new_window.show()
        self.close()

    def closeEvent(self, event):
        if self._maybe_save_changes():
            event.accept()
        else:
            event.ignore()

    def export_image(self):
        """현재 Figure를 선택 포맷으로 저장한다. WebP/AVIF/GIF/JPEG는 Pillow를 사용한다."""
        fmt_label = self.export_format_combo.currentText()
        fmt = fmt_label.lower()
        ext_map = {
            "png": ".png", "jpg": ".jpg", "jpeg": ".jpeg",
            "pptx": ".pptx", "svg": ".svg", "pdf": ".pdf", "webp": ".webp",
            "avif": ".avif", "gif": ".gif",
        }
        extension = ext_map.get(fmt, f".{fmt}")
        filter_map = {
            "png": "PNG Image (*.png)",
            "jpg": "JPEG Image (*.jpg)",
            "jpeg": "JPEG Image (*.jpeg)",
            "pptx": "Editable PowerPoint (*.pptx)",
            "svg": "SVG Vector (*.svg)",
            "pdf": "PDF Vector (*.pdf)",
            "webp": "WebP Image (*.webp)",
            "avif": "AVIF Image (*.avif)",
            "gif": "GIF Image (*.gif)",
        }
        base_name = Path(self.project_path).stem if self.project_path else "graph"
        start_dir = Path(self.project_path).parent if self.project_path else Path.cwd()
        default_path = str(start_dir / f"{base_name}{extension}")
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Export image",
            default_path,
            filter_map.get(fmt, "All Files (*)"),
        )
        if not file_name:
            return False
        out = Path(file_name)
        if out.suffix.lower() != extension:
            out = out.with_suffix(extension)

        dpi = int(self.export_dpi_spin.value())
        quality = int(self.export_quality_spin.value())
        transparent = bool(self.export_transparent_on.isChecked()) and fmt not in {"jpg", "jpeg"}

        try:
            if fmt == "pptx":
                from pptx_export import export_figure_pptx
                geometry_state = self._capture_figure_geometry()
                try:
                    export_figure_pptx(self.figure, out, transparent=transparent)
                finally:
                    self._restore_figure_geometry(geometry_state)
                    # Export draws at 72 DPI and updates axis-label positions
                    # and renderer caches. Rebuild both preview and guides at
                    # preview DPI immediately, including failed exports.
                    self.canvas.draw()
            elif fmt in {"png", "svg", "pdf"}:
                if fmt == "svg":
                    # PowerPoint applies different SVG conversions to text
                    # and non-text geometry. Correct both during SVG export so
                    # Graph Maker values match the editable PowerPoint shapes.
                    # Plot already reserved the final overflow using the same
                    # PowerPoint text compensation, so export must keep that
                    # exact preview/Total Canvas size without growing again.
                    geometry_state = self._capture_figure_geometry()
                    try:
                        with scaled_svg_for_powerpoint(self.figure):
                            self.figure.savefig(
                                str(out), format=fmt, dpi=dpi, transparent=transparent
                            )
                    finally:
                        self._restore_figure_geometry(geometry_state)
                        self.canvas.draw_idle()
                    correct_svg_stroke_widths_for_powerpoint(out)
                else:
                    # PNG/PDF already interpret Matplotlib point sizes correctly.
                    self.figure.savefig(
                        str(out), format=fmt, dpi=dpi, transparent=transparent
                    )
            else:
                try:
                    from PIL import Image
                except ImportError as exc:
                    raise RuntimeError(
                        "Pillow is required to export JPEG, WebP, AVIF, and GIF files."
                    ) from exc

                buffer = io.BytesIO()
                self.figure.savefig(buffer, format="png", dpi=dpi, transparent=transparent)
                buffer.seek(0)
                image = Image.open(buffer)
                image.load()

                if fmt in {"jpg", "jpeg"}:
                    if image.mode in {"RGBA", "LA"}:
                        rgba = image.convert("RGBA")
                        background = Image.new("RGB", rgba.size, "white")
                        background.paste(rgba, mask=rgba.getchannel("A"))
                        image = background
                    else:
                        image = image.convert("RGB")
                    image.save(str(out), format="JPEG", quality=quality, dpi=(dpi, dpi))
                elif fmt == "webp":
                    image.save(str(out), format="WEBP", quality=quality)
                elif fmt == "avif":
                    image.save(str(out), format="AVIF", quality=quality)
                elif fmt == "gif":
                    image.convert("RGBA").save(str(out), format="GIF", save_all=False)
                else:
                    raise ValueError(f"Unsupported export format: {fmt_label}")

            self.status_label.setText(f"Exported: {out.name}")
            return True
        except Exception as error:
            self.show_error(error)
            return False

    def update_axis_tick_option_states(self, *_args):
        """Tick mode / Minor tick / Y2 상태에 따라 입력창을 활성화한다."""
        if not hasattr(self, "tick_mode_combo"):
            return
        custom = self.tick_mode_combo.currentText() == "Custom"
        minor_on = self.minor_tick_combo.currentText() == "On"
        y2_on = getattr(self, "y2_on_radio", None) is not None and self.y2_on_radio.isChecked()
        self.tick_width_spin.setEnabled(False)
        self.tick_length_spin.setEnabled(True)
        self.axis_x_minor_step_edit.setEnabled(custom and minor_on)
        self.axis_y_minor_step_edit.setEnabled(custom and minor_on)
        if hasattr(self, "axis_y2_minor_step_edit"):
            self.axis_y2_minor_step_edit.setEnabled(custom and minor_on and y2_on)
        self.update_axis_scale_option_states()

    def update_axis_scale_option_states(self):
        categorical = hasattr(self, "x_axis_type_combo") and self._effective_x_axis_type() == "Categorical"
        for key in ("x", "y", "y2"):
            log_button = getattr(self, f"{key}_log_on_radio", None)
            if log_button is None:
                continue
            available = not categorical if key == "x" else (self.y2_on_radio.isChecked() if key == "y2" else True)
            getattr(self, f"{key}_log_widget").setEnabled(available)
            getattr(self, f"axis_{key}_major_step_edit").setEnabled(available and not log_button.isChecked())
            stack = getattr(self, f"axis_{key}_tick_input_stack", None)
            if stack is not None:
                logarithmic = log_button.isChecked()
                stack.setCurrentIndex(1 if logarithmic else 0)
                stack.setEnabled(available)
                name = {"x": "X", "y": "Y1", "y2": "Y2"}[key]
                getattr(self, f"axis_{key}_tick_input_label").setText(
                    f"{name} tick values" if logarithmic else f"{name} step"
                )
            if log_button.isChecked() or not available:
                getattr(self, f"axis_{key}_minor_step_edit").setEnabled(False)

    def update_y2_option_states(self, *_args):
        """Data 표에서 자동 결정된 Y2 사용 여부에 따라 Y2 전용 옵션만 활성화한다."""
        if not hasattr(self, "y2_on_radio"):
            return
        on = self.y2_on_radio.isChecked()

        for name in ["y2_axis_edit", "y2_range_widget", "axis_y2_major_step_edit", "y2_log_widget"]:
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setEnabled(on)

        if hasattr(self, "axis_y2_minor_step_edit"):
            custom_minor = (
                self.tick_mode_combo.currentText() == "Custom"
                and self.minor_tick_combo.currentText() == "On"
            )
            self.axis_y2_minor_step_edit.setEnabled(on and custom_minor)
        self.update_axis_scale_option_states()

        # Typography의 Y2 label 행
        if hasattr(self, "text_style_controls") and "y2_label" in self.text_style_controls:
            size_spin, bold_radio = self.text_style_controls["y2_label"]
            size_spin.setEnabled(on)
            bold_radio.setEnabled(on)
            item = self.text_style_table.item(3, 0)
            if item is not None:
                item.setFlags(
                    (item.flags() | Qt.ItemIsEnabled)
                    if on else
                    (item.flags() & ~Qt.ItemIsEnabled)
                )

        # Line 탭의 Axis 콤보는 내부 호환용으로만 남아 있고 Data 표가 source of truth다.
        if hasattr(self, "line_axis_combo"):
            self.line_axis_combo.setEnabled(False)

        # Area에서는 Y2축이 실제 생성되는 경우에만 Y2 basis를 선택할 수 있다.
        for y2_name in ["area_line_y2_radio", "area_region_y2_radio"]:
            y2_radio = getattr(self, y2_name, None)
            if y2_radio is not None:
                y2_radio.setEnabled(on)

        self.update_axis_tick_option_states()
        if hasattr(self, "line_list") and self.line_list.currentRow() >= 0:
            self.update_line_option_states()

        if hasattr(self, "y2_region_group"):
            self.y2_region_group.setEnabled(on)
        if hasattr(self, "_update_calculated_canvas_size"):
            self._update_calculated_canvas_size()

    def get_text_styles(self):
        """Typography table의 size/bold 설정을 draw_graph용 dict로 반환한다."""
        return {
            key: {"size": float(size.value()), "bold": bool(bold.isChecked())}
            for key, (size, bold) in self.text_style_controls.items()
        }

    # =========================================================================
    # Design 설정
    # =========================================================================

    @staticmethod
    def _set_design_color_button(button, color):
        """Design 색상 버튼에 현재 색상을 표시한다."""
        color_obj = QtGui.QColor(color)
        if not color_obj.isValid():
            color_obj = QtGui.QColor("#FFFFFF")
            color = "#FFFFFF"

        luminance = (
            0.299 * color_obj.red()
            + 0.587 * color_obj.green()
            + 0.114 * color_obj.blue()
        )
        text_color = "#000000" if luminance >= 150 else "#FFFFFF"
        button.setText(color.upper())
        button.setStyleSheet(
            "QPushButton {"
            f" background-color: {color};"
            f" color: {text_color};"
            "}"
        )

    def choose_canvas_background_color(self):
        color = QColorDialog.getColor(
            QtGui.QColor(self.canvas_background_color),
            self,
            "Canvas background color",
        )
        if not color.isValid():
            return
        self.canvas_background_color = color.name()
        self._set_design_color_button(
            self.canvas_background_button, self.canvas_background_color
        )

    def reset_canvas_background_color(self):
        self.canvas_background_color = "#FFFFFF"
        self._set_design_color_button(
            self.canvas_background_button, self.canvas_background_color
        )

    def choose_plot_background_color(self):
        color = QColorDialog.getColor(
            QtGui.QColor(self.plot_background_color),
            self,
            "Plot area background color",
        )
        if not color.isValid():
            return
        self.plot_background_color = color.name()
        self._set_design_color_button(
            self.plot_background_button, self.plot_background_color
        )

    def reset_plot_background_color(self):
        self.plot_background_color = "#FFFFFF"
        self._set_design_color_button(
            self.plot_background_button, self.plot_background_color
        )

    def reset_canvas_size(self):
        """Reset exact physical plot/axis regions to publication-friendly defaults."""
        defaults = {
            "total_width_spin": 15.0,
            "total_height_spin": 10.0,
            "plot_area_width_spin": 20.0,
            "plot_area_height_spin": 15.0,
            "tick_length_spin": DEFAULT_TICK_LENGTH_CM,
            "x_values_region_spin": 0.20,
            "x_label_region_spin": 0.20,
            "y_values_region_spin": 0.20,
            "y_label_region_spin": 0.20,
            "y2_values_region_spin": 0.20,
            "y2_label_region_spin": 0.20,
            "title_region_height_spin": 1.00,
            "outer_left_margin_spin": 0.00,
            "outer_right_margin_spin": 0.00,
            "outer_top_margin_spin": 0.00,
            "outer_bottom_margin_spin": 0.00,
        }
        for name, value in defaults.items():
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setValue(value)
        self._update_calculated_canvas_size()

    def reset_title_spacing(self):
        self.title_spacing_spin.setValue(DEFAULT_TEXT_SPACING)

    def reset_axis_label_spacing(self):
        self.axis_label_spacing_spin.setValue(DEFAULT_AXIS_ELEMENT_SPACING)

    def reset_tick_label_spacing(self):
        self.tick_label_spacing_spin.setValue(DEFAULT_AXIS_ELEMENT_SPACING)

    # Legacy compatibility: exact region geometry replaced the old layout modes.
    def reset_design_layout(self):
        self.reset_canvas_size()

    def update_design_layout_state(self, *_args):
        self._update_calculated_canvas_size()

    @staticmethod
    def _canvas_size_to_inches(width, height, unit="cm"):
        """Compatibility helper; exact Design geometry is stored in cm."""
        if unit == "mm":
            return width / 25.4, height / 25.4
        if unit == "cm":
            return width / 2.54, height / 2.54
        return width, height

    def on_canvas_unit_changed(self, _new_unit):
        """Legacy no-op: the region-based Design page uses centimetres only."""
        return

    def _tick_axis_visible(self, axis_name):
        button_name = {
            "x": "tick_x_on_button",
            "y": "tick_y_on_button",
            "y2": "tick_y2_on_button",
        }.get(axis_name)
        button = getattr(self, button_name, None) if button_name else None
        return True if button is None else bool(button.isChecked())

    def _tick_outside_fraction(self):
        direction = (
            self.tick_direction_combo.currentText()
            if hasattr(self, "tick_direction_combo") else "Outside"
        )
        if direction == "Inside":
            return 0.0
        if direction == "In & Out":
            return 0.5
        return 1.0

    def _fixed_total_size(self):
        combo = getattr(self, "graph_size_mode_combo", None)
        return combo is not None and combo.currentText() == "Fixed total size"

    def _update_size_mode_controls(self, *_args):
        fixed = self._fixed_total_size()
        self.total_width_spin.setEnabled(fixed)
        self.total_height_spin.setEnabled(fixed)
        self.plot_size_group.setVisible(not fixed)
        advanced = self.advanced_size_check.isChecked() or not fixed
        for group in (self.x_region_group, self.y_region_group, self.y2_region_group,
                      self.title_size_group):
            group.setVisible(advanced)
        self.geometry_note.setText(
            "Size excludes the legend. Axis text fits inside; outside legends add export space."
            if fixed else "Plot size is fixed. Text, legends and margins enlarge the total canvas.")
        self._update_calculated_canvas_size()

    def _region_geometry_cm(self):
        """Return exact physical regions and the automatically summed canvas size."""
        y2_on = bool(getattr(self, "y2_on_radio", None) and self.y2_on_radio.isChecked())

        plot_w = float(self.plot_area_width_spin.value())
        plot_h = float(self.plot_area_height_spin.value())

        # Tick regions are physical tick lengths. If an axis' tick marks are
        # disabled, that tick region contributes zero while values/labels retain
        # their explicitly reserved regions.
        outside_fraction = self._tick_outside_fraction()
        tick_length_cm = float(self.tick_length_spin.value())
        x_tick = (tick_length_cm * outside_fraction) if self._tick_axis_visible("x") else 0.0
        y_tick = (tick_length_cm * outside_fraction) if self._tick_axis_visible("y") else 0.0
        y2_tick = (
            tick_length_cm * outside_fraction
            if y2_on and self._tick_axis_visible("y2") else 0.0
        )

        x_values = float(self.x_values_region_spin.value())
        x_label = float(self.x_label_region_spin.value())
        y_values = float(self.y_values_region_spin.value())
        y_label = float(self.y_label_region_spin.value())
        y2_values = float(self.y2_values_region_spin.value()) if y2_on else 0.0
        y2_label = float(self.y2_label_region_spin.value()) if y2_on else 0.0
        title = float(self.title_region_height_spin.value())

        outer_left = float(self.outer_left_margin_spin.value())
        outer_right = float(self.outer_right_margin_spin.value())
        outer_top = float(self.outer_top_margin_spin.value())
        outer_bottom = float(self.outer_bottom_margin_spin.value())

        # Distances from each canvas edge to the Plot-area rectangle.  Outer
        # margins are added outside the existing axis/title regions, so the
        # requested physical Plot width/height remain unchanged.
        extents = getattr(self, "_axis_text_extents_cm", {})
        left = outer_left + y_label + y_values + y_tick + sum(extents.get("y", (0.0, 0.0)))
        right = y2_tick + y2_values + y2_label + outer_right + (sum(extents.get("y2", (0.0, 0.0))) if y2_on else 0.0)
        bottom = outer_bottom + x_tick + x_values + x_label + sum(extents.get("x", (0.0, 0.0)))
        top = title + outer_top
        if self._fixed_total_size():
            top = outer_top
            canvas_w = float(self.total_width_spin.value())
            canvas_h = float(self.total_height_spin.value())
            plot_w = canvas_w - left - right
            plot_h = canvas_h - bottom - top
        else:
            canvas_w = left + plot_w + right
            canvas_h = bottom + plot_h + top

        if canvas_w <= 0.0 or canvas_h <= 0.0 or plot_w <= 0.0 or plot_h <= 0.0:
            raise ValueError("Not enough room for the plot. Increase the total size or reduce text size/spacing.")

        return {
            "plot_width_cm": plot_w,
            "plot_height_cm": plot_h,
            "left_cm": left,
            "right_cm": right,
            "bottom_cm": bottom,
            "top_cm": top,
            "canvas_width_cm": canvas_w,
            "canvas_height_cm": canvas_h,
            "x_tick_cm": x_tick,
            "y_tick_cm": y_tick,
            "y2_tick_cm": y2_tick,
            "outer_left_cm": outer_left,
            "outer_right_cm": outer_right,
            "outer_top_cm": outer_top,
            "outer_bottom_cm": outer_bottom,
        }

    def _update_calculated_canvas_size(self, *_args):
        if not hasattr(self, "calculated_canvas_width_label"):
            return
        try:
            geometry = self._region_geometry_cm()
            self.calculated_canvas_width_label.setText(f"{geometry['canvas_width_cm']:.3f} cm")
            self.calculated_canvas_height_label.setText(f"{geometry['canvas_height_cm']:.3f} cm")
        except Exception:
            self.calculated_canvas_width_label.setText("-")
            self.calculated_canvas_height_label.setText("-")
        canvas = getattr(self, "canvas", None)
        if canvas is not None:
            canvas.update()

    def get_design_settings(self):
        """Return exact region-based physical geometry and visual settings."""
        geometry = self._region_geometry_cm()
        return {
            **geometry,
            "width_in": geometry["canvas_width_cm"] / 2.54,
            "height_in": geometry["canvas_height_cm"] / 2.54,
            "canvas_color": self.canvas_background_color,
            "plot_color": self.plot_background_color,
            "layout_mode": "Regions",
            "text_spacing": {
                "title": float(self.title_spacing_spin.value()),
                "axis_label": float(self.axis_label_spacing_spin.value()),
                "tick": float(self.tick_label_spacing_spin.value()),
                "x_tick": cm_to_points(self.x_values_region_spin.value()),
                "y_tick": cm_to_points(self.y_values_region_spin.value()),
                "y2_tick": cm_to_points(self.y2_values_region_spin.value()),
                "x_axis_label": cm_to_points(self.x_label_region_spin.value()),
                "y_axis_label": cm_to_points(self.y_label_region_spin.value()),
                "y2_axis_label": cm_to_points(self.y2_label_region_spin.value()),
            },
        }

    def apply_design_settings(self, settings):
        """Apply an exact plot rectangle inside the automatically summed canvas."""
        canvas_w = float(settings["canvas_width_cm"])
        canvas_h = float(settings["canvas_height_cm"])
        plot_w = float(settings["plot_width_cm"])
        plot_h = float(settings["plot_height_cm"])
        left = float(settings["left_cm"])
        bottom = float(settings["bottom_cm"])
        self._axis_spacing_cm = {
            key: (float(getattr(self, f"{key}_values_region_spin").value()),
                  float(getattr(self, f"{key}_label_region_spin").value()))
            for key in ("x", "y", "y2")
        }

        self.figure.set_size_inches(canvas_w / 2.54, canvas_h / 2.54, forward=False)
        self.figure.set_facecolor(settings["canvas_color"])
        self.ax.set_facecolor(settings["plot_color"])
        if getattr(self, "ax2", None) is not None:
            self.ax2.patch.set_visible(False)

        # Automatic layout engines are intentionally disabled. They resize the
        # plot area when fonts/labels change, which defeats physical-size control.
        try:
            self.figure.set_layout_engine(None)
        except Exception:
            try:
                self.figure.set_constrained_layout(False)
            except Exception:
                pass

        position = [
            left / canvas_w,
            bottom / canvas_h,
            plot_w / canvas_w,
            plot_h / canvas_h,
        ]
        self.ax.set_position(position)
        self.ax.set_in_layout(False)
        if getattr(self, "ax2", None) is not None:
            self.ax2.set_position(position)
            self.ax2.set_in_layout(False)
        self._update_calculated_canvas_size()

    def _capture_figure_geometry(self):
        """Return Figure/Axes geometry so a temporary export fit can be undone."""
        return {
            "size_inches": tuple(self.figure.get_size_inches()),
            "positions": [
                (axis, axis.get_position().frozen()) for axis in self.figure.axes
            ],
        }

    def _restore_figure_geometry(self, state):
        if not state:
            return
        width, height = state["size_inches"]
        self.figure.set_size_inches(width, height, forward=False)
        for axis, position in state["positions"]:
            if axis in self.figure.axes:
                axis.set_position(position)

    def _fit_plot_to_fixed_canvas(self):
        """Fix graph-body size; add legend overflow without shrinking the body."""
        legends = [axis.get_legend() for axis in self.figure.axes]
        states = [(legend, legend.get_visible()) for legend in legends if legend is not None]
        try:
            for legend, _visible in states:
                legend.set_visible(False)
            self._fit_plot_to_fixed_canvas_once()
        finally:
            for legend, visible in states:
                legend.set_visible(visible)
        body_width, body_height = map(float, self.figure.get_size_inches())
        self._graph_body_size_cm = (body_width*2.54, body_height*2.54)
        additions = self._expand_canvas_to_fit_visible_artists(_legend_phase=True)
        self.figure._graph_maker_body_rect_inches = (additions[0], additions[2], body_width, body_height)
        return additions

    def _fit_plot_to_fixed_canvas_once(self):
        """Measure decorations and fit axes inside the requested final cm size."""
        width = self.total_width_spin.value() / 2.54
        height = self.total_height_spin.value() / 2.54
        self.figure.set_size_inches(width, height, forward=False)
        self.figure.set_layout_engine(None)
        margins = np.array([self.outer_left_margin_spin.value(),
                            self.outer_bottom_margin_spin.value(),
                            self.outer_right_margin_spin.value(),
                            self.outer_top_margin_spin.value()]) / 2.54
        for _ in range(12):
            self._apply_axis_spacing()
            self.canvas.draw()
            renderer = self.canvas.get_renderer()
            dpi = self.figure.dpi
            plot = self.ax.get_window_extent(renderer)
            boxes = []
            for axis in self.figure.axes:
                if not axis.get_visible():
                    continue
                box = axis.get_tightbbox(renderer)
                if box is not None:
                    boxes.append(box)
                legend = axis.get_legend()
                if legend is not None and legend.get_visible():
                    boxes.append(legend.get_window_extent(renderer))
            if not boxes:
                break
            content = mpl.transforms.Bbox.union(boxes)
            required = margins + np.maximum(0, np.array([
                plot.x0-content.x0, plot.y0-content.y0,
                content.x1-plot.x1, content.y1-plot.y1])) / dpi
            left, bottom, right, top = required
            plot_width, plot_height = width-left-right, height-bottom-top
            if plot_width < 0.1 or plot_height < 0.1:
                raise ValueError("Axis text cannot fit this total size. Increase the size or reduce font/spacing.")
            position = np.array([left/width, bottom/height, plot_width/width, plot_height/height])
            current = np.array(self.ax.get_position().bounds)
            for axis in self.figure.axes:
                axis.set_position(position)
                axis.set_in_layout(False)
            if np.max(np.abs(position-current)) < 0.0001:
                break
        self.canvas.draw()
        renderer = self.canvas.get_renderer()
        boxes = []
        for axis in self.figure.axes:
            if not axis.get_visible():
                continue
            box = axis.get_tightbbox(renderer)
            if box is not None:
                boxes.append(box)
            legend = axis.get_legend()
            if legend is not None and legend.get_visible():
                boxes.append(legend.get_window_extent(renderer))
        if boxes:
            content = mpl.transforms.Bbox.union(boxes)
            limit = self.figure.bbox
            if (content.x0 < limit.x0-1 or content.y0 < limit.y0-1 or
                    content.x1 > limit.x1+1 or content.y1 > limit.y1+1):
                raise ValueError("Axis text cannot fit this total size. Increase the size or reduce font/spacing.")
        self._update_calculated_canvas_size()
        return (0.0, 0.0, 0.0, 0.0)

    def _expand_canvas_to_fit_visible_artists(self, pad_inches=0.04, _legend_phase=False):
        """Fit body first, then add legend space while preserving physical sizes."""
        if not _legend_phase:
            states = [(axis.get_legend(), axis.get_legend().get_visible())
                      for axis in self.figure.axes if axis.get_legend() is not None]
            try:
                for legend, _visible in states:
                    legend.set_visible(False)
                self._expand_canvas_to_fit_visible_artists(pad_inches, _legend_phase=True)
            finally:
                for legend, visible in states:
                    legend.set_visible(visible)
            body_width, body_height = map(float, self.figure.get_size_inches())
            self._graph_body_size_cm = (body_width*2.54, body_height*2.54)
            additions = self._expand_canvas_to_fit_visible_artists(pad_inches, _legend_phase=True)
            self.figure._graph_maker_body_rect_inches = (additions[0], additions[2], body_width, body_height)
            return additions
        canvas = getattr(self.figure, "canvas", None)
        if canvas is None:
            return (0.0, 0.0, 0.0, 0.0)
        canvas.draw()
        renderer = canvas.get_renderer()
        figure_box = self.figure.bbox
        boxes = []
        for axis in self.figure.axes:
            if not axis.get_visible():
                continue
            try:
                box = axis.get_tightbbox(renderer, call_axes_locator=True)
                if box is not None:
                    boxes.append(box)
            except Exception:
                pass
            legend = axis.get_legend()
            if legend is not None and legend.get_visible():
                try:
                    boxes.append(legend.get_window_extent(renderer))
                except Exception:
                    pass
        for artist in getattr(self.figure, "texts", []):
            if artist.get_visible():
                try:
                    boxes.append(artist.get_window_extent(renderer))
                except Exception:
                    pass
        if not boxes:
            return (0.0, 0.0, 0.0, 0.0)

        content_box = mpl.transforms.Bbox.union(boxes)
        dpi = float(self.figure.dpi)
        pad_px = max(0.0, float(pad_inches)) * dpi
        tolerance_px = 0.5
        raw = (
            figure_box.x0 - content_box.x0 + pad_px
            if content_box.x0 < figure_box.x0 - tolerance_px else 0.0,
            content_box.x1 - figure_box.x1 + pad_px
            if content_box.x1 > figure_box.x1 + tolerance_px else 0.0,
            figure_box.y0 - content_box.y0 + pad_px
            if content_box.y0 < figure_box.y0 - tolerance_px else 0.0,
            content_box.y1 - figure_box.y1 + pad_px
            if content_box.y1 > figure_box.y1 + tolerance_px else 0.0,
        )
        additions = tuple(max(0.0, value) / dpi for value in raw)
        add_left, add_right, add_bottom, add_top = additions
        if not any(value > 0.0 for value in additions):
            return additions

        old_width, old_height = map(float, self.figure.get_size_inches())
        new_width = old_width + add_left + add_right
        new_height = old_height + add_bottom + add_top
        physical_positions = []
        for axis in self.figure.axes:
            position = axis.get_position()
            physical_positions.append((
                axis,
                position.x0 * old_width,
                position.y0 * old_height,
                position.width * old_width,
                position.height * old_height,
            ))
        self.figure.set_size_inches(new_width, new_height, forward=False)
        for axis, x0, y0, width, height in physical_positions:
            axis.set_position([
                (x0 + add_left) / new_width,
                (y0 + add_bottom) / new_height,
                width / new_width,
                height / new_height,
            ])
        return additions

    # =========================================================================
    # 파일 선택
    # =========================================================================

    def select_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Excel / CSV 파일 선택",
            "",
            "Data Files (*.xlsx *.xls *.csv);;Excel Files (*.xlsx *.xls);;CSV Files (*.csv)",
        )
        if file_name:
            self.load_excel_file(file_name)

    def load_excel_file(self, file_name):
        """Use the same data loading flow for Browse and file drops."""
        try:
            # Validate before changing the current data source.
            sheet_names = get_sheet_names(file_name)
            if not sheet_names:
                raise ValueError("The Excel workbook has no worksheets.")
            get_headers(file_name, sheet_names[0], self.header_spin.value())

            # Signals can read the workbook, so update path and sheets together.
            file_blocker = QtCore.QSignalBlocker(self.file_edit)
            sheet_blocker = QtCore.QSignalBlocker(self.sheet_combo)
            self.file_edit.setText(file_name)
            self.sheet_combo.clear()
            self.sheet_combo.addItems(sheet_names)
            del sheet_blocker, file_blocker
            self.refresh_columns()
            update_x = getattr(self, "_update_x_axis_type_states", None)
            if callable(update_x):
                update_x()
            self._mark_project_changed()
            self.status_label.setText(f"Loaded: {Path(file_name).name}")
            return True
        except Exception as error:
            self.show_error(error)
            return False

    # =========================================================================
    # 열 목록 갱신
    # =========================================================================

    def refresh_columns(self):

        file_name = self.file_edit.text().strip()
        sheet_name = self.sheet_combo.currentText()
        header_row = self.header_spin.value()

        if file_name == "" or sheet_name == "":
            return

        try:
            headers = get_headers(
                file_name=file_name,
                sheet_name=sheet_name,
                header_row=header_row,
            )

            # X 데이터
            old_x = self.x_combo.currentText()

            self.x_combo.blockSignals(True)

            self.x_combo.clear()
            self.x_combo.addItems(
                headers
            )

            if old_x in headers:
                self.x_combo.setCurrentText(
                    old_x
                )

            self.x_combo.blockSignals(False)

            # Y 데이터: Use / Data / Legend / Y type(Y1 or Y2)
            # 열 새로고침 시 기존 사용 여부, 범례명, Y type을 가능한 한 유지한다.
            old_rows = {}
            for old_row in range(self.y_table.rowCount()):
                old_data = self.y_table.item(old_row, 1)
                if old_data is None:
                    continue
                source = old_data.text().strip()
                old_use = self.y_table.item(old_row, 0)
                old_legend = self.y_table.item(old_row, 2)
                old_axis_combo = self.y_table.cellWidget(old_row, 3)
                old_rows[source] = {
                    "use": old_use is not None and old_use.checkState() == Qt.Checked,
                    "legend": old_legend.text() if old_legend is not None else source,
                    "y_type": old_axis_combo.currentText() if isinstance(old_axis_combo, QComboBox) else "Y1",
                }

            self.y_table.blockSignals(True)
            self.y_table.setRowCount(len(headers))

            for row, header_name in enumerate(headers):
                previous = old_rows.get(header_name, {})

                use_item = QTableWidgetItem()
                use_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                use_item.setCheckState(Qt.Checked if previous.get("use", False) else Qt.Unchecked)

                data_item = QTableWidgetItem(header_name)
                data_item.setFlags(data_item.flags() & ~Qt.ItemIsEditable)

                legend_item = QTableWidgetItem(previous.get("legend", header_name))

                y_type_combo = QComboBox()
                y_type_combo.addItems(["Y1", "Y2"])
                y_type_combo.setCurrentText(previous.get("y_type", "Y1"))
                y_type_combo.currentTextChanged.connect(
                    lambda _text, r=row: self.on_y_type_changed(r)
                )

                self.y_table.setItem(row, 0, use_item)
                self.y_table.setItem(row, 1, data_item)
                self.y_table.setItem(row, 2, legend_item)
                self.y_table.setCellWidget(row, 3, y_type_combo)

            self.y_table.blockSignals(False)
            self.sync_y2_from_data_table()

            self.current_headers = headers
            self.update_error_label_choices()
            self.update_point_label_choices()
            self.update_line_series_list()

            self.status_label.setText(
                f"{len(headers)} columns found"
            )

        except Exception as error:
            self.show_error(error)

    # =========================================================================
    # 선택된 Y 데이터 읽기
    # =========================================================================

    def get_selected_y_data(self):

        y_data = []
        legend_labels = []

        for row in range(
            self.y_table.rowCount()
        ):

            use_item = self.y_table.item(
                row,
                0,
            )

            if use_item is None:
                continue

            if (
                use_item.checkState()
                != Qt.Checked
            ):
                continue

            data_item = self.y_table.item(
                row,
                1,
            )

            legend_item = self.y_table.item(
                row,
                2,
            )

            if data_item is None:
                continue

            y_name = data_item.text().strip()

            legend_name = ""

            if legend_item is not None:
                legend_name = (
                    legend_item.text().strip()
                )

            y_data.append(
                y_name
            )

            legend_labels.append(
                legend_name
            )

        return y_data, legend_labels

    # =========================================================================
    # Line 설정
    # =========================================================================

    def on_y_table_changed(self, _item):
        """Y 선택 또는 Legend 이름 변경 시 관련 설정 목록을 동기화한다."""
        self.sync_y2_from_data_table()
        self.update_line_series_list()
        self.update_error_label_choices()
        self.update_point_label_choices()

    def on_y_type_changed(self, row):
        """Data 표의 Y1/Y2 변경을 즉시 Line 설정과 Y2 축 상태에 반영한다."""
        data_item = self.y_table.item(row, 1)
        axis_combo = self.y_table.cellWidget(row, 3)
        if data_item is not None and isinstance(axis_combo, QComboBox):
            source_name = data_item.text().strip()
            setting = self.ensure_line_setting(source_name)
            setting["axis"] = "Y2" if axis_combo.currentText().split(".")[0] == "Y2" else "Y"
        self.sync_y2_from_data_table()
        self.update_line_series_list()
        self.mark_project_dirty()

    def get_y_type_for_source(self, source_name):
        """Data 표에서 source_name에 지정된 Y type을 Y/Y2 내부 이름으로 반환한다."""
        for row in range(self.y_table.rowCount()):
            data_item = self.y_table.item(row, 1)
            if data_item is None or data_item.text().strip() != source_name:
                continue
            axis_combo = self.y_table.cellWidget(row, 3)
            if isinstance(axis_combo, QComboBox) and axis_combo.currentText().split(".")[0] == "Y2":
                return "Y2"
            return "Y"
        return "Y"

    def sync_y2_from_data_table(self):
        """사용 중인 데이터 중 Y2가 하나라도 있으면 오른쪽 Y2축을 자동 활성화한다."""
        if not hasattr(self, "y_table"):
            return

        y2_on = False
        for row in range(self.y_table.rowCount()):
            use_item = self.y_table.item(row, 0)
            data_item = self.y_table.item(row, 1)
            axis_combo = self.y_table.cellWidget(row, 3)
            if data_item is None:
                continue

            axis_name = "Y2" if isinstance(axis_combo, QComboBox) and axis_combo.currentText().split(".")[0] == "Y2" else "Y"
            self.ensure_line_setting(data_item.text().strip())["axis"] = axis_name

            if use_item is not None and use_item.checkState() == Qt.Checked and axis_name == "Y2":
                y2_on = True

        if hasattr(self, "y2_on_radio"):
            self.y2_on_radio.blockSignals(True)
            self.y2_off_radio.blockSignals(True)
            self.y2_on_radio.setChecked(y2_on)
            self.y2_off_radio.setChecked(not y2_on)
            self.y2_on_radio.blockSignals(False)
            self.y2_off_radio.blockSignals(False)

        self.update_y2_option_states()

    def get_selected_series_info(self):
        """현재 선택된 Y 데이터의 (source, display label) 목록을 반환한다."""
        series = []

        for row in range(self.y_table.rowCount()):
            use_item = self.y_table.item(row, 0)
            data_item = self.y_table.item(row, 1)
            legend_item = self.y_table.item(row, 2)

            if use_item is None or data_item is None:
                continue
            if use_item.checkState() != Qt.Checked:
                continue

            source_name = data_item.text().strip()
            legend_name = legend_item.text().strip() if legend_item is not None else ""
            display_label = legend_name if legend_name else source_name

            series.append((source_name, display_label))

        return series

    def ensure_line_setting(self, source_name):
        """source_name의 기본 Line 설정이 없으면 생성한다."""
        if source_name not in self.line_settings:
            self.line_settings[source_name] = {
                "color": None,
                "color_mode": "auto",
                "gradient_start": "#0072BD",
                "gradient_end": "#D95319",
                "gradient_stops": [
                    {"position": 0.0, "color": "#0072BD"},
                    {"position": 100.0, "color": "#D95319"},
                ],
                "gradient_direction": "Start → End",
                "width": 1.5,
                "style": "Solid",
                "gap": 3.0,
                "marker": "None",
                "marker_size": 6.0,
                "marker_width_cm": points_to_cm(6.0),
                "marker_height_cm": points_to_cm(6.0),
                "marker_ratio_locked": True,
                "marker_edge_width": 1.5,
                "marker_rotation": 0.0,
                "marker_arm_ratio": 0.35,
                "marker_polygon_sides": 6,
                "marker_polygon_diameter_cm": points_to_cm(6.0),
                "marker_edge_color": None,
                "marker_face_mode": "auto",
                "marker_face_color": None,
                "marker_face_gradient_start": "#0072BD",
                "marker_face_gradient_end": "#D95319",
                "marker_face_gradient_stops": [
                    {"position": 0.0, "color": "#0072BD"},
                    {"position": 100.0, "color": "#D95319"},
                ],
                "marker_face_gradient_direction": "Center → Outside",
                "axis": "Y",
            }
        return self.line_settings[source_name]

    def update_line_series_list(self):
        """현재 Plot 대상으로 선택된 데이터만 Line 목록에 표시한다.

        기존 drag 순서를 최대한 유지하고, 새로 선택된 데이터는 맨 아래에 추가한다.
        """
        if not hasattr(self, "line_list"):
            return

        current_source = None
        current_item = self.line_list.currentItem()
        if current_item is not None:
            current_source = current_item.data(Qt.UserRole)

        series = self.get_selected_series_info()
        display_map = {source: label for source, label in series}
        selected_sources = [source for source, _label in series]

        # 기존 순서를 유지하고, 새로 선택된 항목만 뒤에 붙인다.
        ordered_sources = [
            source for source in self.line_order
            if source in selected_sources
        ]
        ordered_sources += [
            source for source in selected_sources
            if source not in ordered_sources
        ]
        self.line_order = ordered_sources

        self.line_list.blockSignals(True)
        self.line_list.clear()

        selected_row = -1
        for row, source_name in enumerate(ordered_sources):
            display_label = display_map[source_name]
            self.ensure_line_setting(source_name)
            text = display_label
            if display_label != source_name:
                text = f"{display_label}   [{source_name}]"

            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, source_name)
            self.line_list.addItem(item)

            if source_name == current_source:
                selected_row = row

        self.line_list.blockSignals(False)

        if self.line_list.count() > 0:
            if selected_row < 0:
                selected_row = 0
            self.line_list.setCurrentRow(selected_row)
        else:
            self.line_detail_group.setEnabled(False)

    def on_line_series_reordered(self, *_args):
        """Data series drag 순서를 저장한다. 맨 위가 가장 높은 plot priority다."""
        self.line_order = [
            self.line_list.item(row).data(Qt.UserRole)
            for row in range(self.line_list.count())
        ]

    def get_line_order(self, selected_y):
        """현재 선택된 Y 데이터의 위→아래 plot priority를 반환한다."""
        ordered = [source for source in self.line_order if source in selected_y]
        ordered += [source for source in selected_y if source not in ordered]
        self.line_order = list(ordered)
        return ordered

    def load_line_setting(self, row):
        """선택한 데이터 시리즈의 Line 설정을 상세 영역에 표시한다."""
        valid = 0 <= row < self.line_list.count()
        self.line_detail_group.setEnabled(valid)

        if not valid:
            return

        item = self.line_list.item(row)
        source_name = item.data(Qt.UserRole)
        setting = self.ensure_line_setting(source_name)

        display_label = item.text()
        self._updating_line_details = True
        self.line_data_label.setText(display_label)
        data_axis = self.get_y_type_for_source(source_name)
        setting["axis"] = data_axis
        self.line_axis_combo.setCurrentText(data_axis)
        self.line_width_spin.setValue(float(setting.get("width", 1.5)))
        self.line_style_combo.setCurrentText(setting.get("style", "Solid"))
        self.line_gap_spin.setValue(float(setting.get("gap", 3.0)))
        self.line_marker_combo.setCurrentText(setting.get("marker", "None"))
        legacy_size_pt = float(setting.get("marker_size", 6.0))
        width_cm = float(setting.get("marker_width_cm", points_to_cm(legacy_size_pt)))
        height_cm = float(setting.get("marker_height_cm", width_cm))
        self.line_marker_size_spin.setValue(legacy_size_pt)
        self.line_marker_width_spin.setValue(width_cm)
        self.line_marker_height_spin.setValue(height_cm)
        self._line_marker_locked_aspect = height_cm / max(1e-9, width_cm)
        self.line_marker_ratio_lock.setChecked(bool(setting.get("marker_ratio_locked", True)))
        self.line_marker_edge_width_spin.setValue(float(setting.get("marker_edge_width", 1.5)))
        self.line_marker_rotation_spin.setValue(float(setting.get("marker_rotation", 0.0)))
        self.line_marker_arm_ratio_spin.setValue(float(setting.get("marker_arm_ratio", 0.35)) * 100.0)
        self.line_marker_polygon_sides_spin.setValue(
            min(12, max(3, int(setting.get("marker_polygon_sides", 6))))
        )
        self.line_marker_polygon_diameter_spin.setValue(
            float(setting.get("marker_polygon_diameter_cm", width_cm))
        )
        self._set_color_button(self.line_marker_edge_button, setting.get("marker_edge_color"))
        self.update_line_marker_face_button(setting)
        self.update_line_color_button(setting)
        self.update_line_option_states()
        self._updating_line_details = False

    def update_line_option_states(self):
        """현재 Line style / Marker에 따라 관련 옵션 활성 상태를 갱신한다."""
        style_name = self.line_style_combo.currentText()
        marker_name = self.line_marker_combo.currentText()
        self.line_axis_combo.setEnabled(False)

        # 간격은 패턴형 선에서만 의미가 있다.
        self.line_gap_spin.setEnabled(
            style_name in {"Dashed", "Dotted", "Dash-dot"}
        )

        # Marker가 없으면 marker-related options are disabled.
        marker_enabled = marker_name != "None"
        polygon_marker = marker_name == "Regular Polygon"
        marker_widgets = [
            self.line_marker_edge_width_spin, self.line_marker_rotation_spin, self.line_marker_edge_button,
            self.line_marker_edge_auto_button,
        ]
        for widget in marker_widgets:
            widget.setEnabled(marker_enabled)
        stroke_only = marker_name in {"X", "Plus"}
        self.line_marker_face_button.setEnabled(marker_enabled and not stroke_only)
        self.line_marker_face_auto_button.setEnabled(marker_enabled and not stroke_only)
        self.line_marker_arm_ratio_spin.setEnabled(
            marker_enabled and marker_name in {"Filled Cross", "Filled X"}
        )
        self.line_marker_width_spin.setEnabled(marker_enabled and not polygon_marker)
        self.line_marker_ratio_lock.setEnabled(marker_enabled and not polygon_marker)
        self.line_marker_height_spin.setEnabled(
            marker_enabled and not polygon_marker and not self.line_marker_ratio_lock.isChecked()
        )
        self.line_marker_polygon_sides_spin.setEnabled(marker_enabled and polygon_marker)
        self.line_marker_polygon_diameter_spin.setEnabled(marker_enabled and polygon_marker)

    def _on_line_marker_width_changed(self, value):
        if self.line_marker_ratio_lock.isChecked():
            previous = self.line_marker_height_spin.blockSignals(True)
            self.line_marker_height_spin.setValue(
                float(value) * max(1e-9, float(self._line_marker_locked_aspect))
            )
            self.line_marker_height_spin.blockSignals(previous)
        self.save_current_line_setting()

    def _on_line_marker_ratio_lock_changed(self, checked):
        if checked:
            self._line_marker_locked_aspect = (
                float(self.line_marker_height_spin.value())
                / max(1e-9, float(self.line_marker_width_spin.value()))
            )
        self.update_line_option_states()
        self.save_current_line_setting()

    def on_line_style_changed(self, *_args):
        """Line style 변경 시 옵션 상태와 저장값을 갱신한다."""
        self.update_line_option_states()
        self.save_current_line_setting()

    def on_line_marker_changed(self, *_args):
        """Marker 변경 시 옵션 상태와 저장값을 갱신한다."""
        self.update_line_option_states()
        self.save_current_line_setting()

    def get_current_line_source(self):
        """Line 목록에서 현재 선택된 원본 데이터 열 이름을 반환한다."""
        item = self.line_list.currentItem()
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def _set_gradient_stops_button(self, button, stops, text="Gradient", direction="Left → Right"):
        """Show a multi-stop gradient preview on a button."""
        normalized = normalize_gradient_stops(stops)
        css_stops = normalized
        if direction == "Outside → Center":
            css_stops = sorted([(1.0-p, c) for p, c in normalized], key=lambda item: item[0])
        stop_text = ", ".join(f"stop:{p:.6f} {c}" for p, c in css_stops)
        if direction in {"Center → Outside", "Outside → Center"}:
            grad = f"qradialgradient(cx:0.5,cy:0.5,radius:0.72,fx:0.5,fy:0.5,{stop_text})"
        else:
            coords = {
                "Left → Right": (0,0.5,1,0.5), "Right → Left": (1,0.5,0,0.5),
                "Bottom → Top": (0.5,1,0.5,0), "Top → Bottom": (0.5,0,0.5,1),
                "Top Left → Bottom Right": (0,0,1,1), "Bottom Right → Top Left": (1,1,0,0),
                "Bottom Left → Top Right": (0,1,1,0), "Top Right → Bottom Left": (1,0,0,1),
                "Start → End": (0,0.5,1,0.5), "End → Start": (1,0.5,0,0.5),
            }
            x1,y1,x2,y2 = coords.get(direction,(0,0.5,1,0.5))
            grad = f"qlineargradient(x1:{x1},y1:{y1},x2:{x2},y2:{y2},{stop_text})"
        button.setText(text)
        button.setStyleSheet(f"QPushButton {{ background: {grad}; color: #111111; font-weight: 600; }}")

    def _set_gradient_button(self, button, start_color, end_color, text="Gradient", vertical=False):
        direction = "Bottom → Top" if vertical else "Left → Right"
        self._set_gradient_stops_button(
            button, [(0.0, start_color), (1.0, end_color)], text, direction
        )

    def update_line_color_button(self, setting_or_color):
        """Line color 버튼에 Auto / Solid / Gradient 상태를 표시한다."""
        if isinstance(setting_or_color, dict):
            setting = setting_or_color
        else:
            setting = {"color": setting_or_color, "color_mode": "solid" if setting_or_color else "auto"}
        mode = setting.get("color_mode", "auto" if not setting.get("color") else "solid")
        if mode == "auto":
            self.line_color_button.setText("Auto")
            self.line_color_button.setStyleSheet("")
            return
        if mode == "gradient":
            stops = normalize_gradient_stops(
                setting.get("gradient_stops"),
                setting.get("gradient_start", "#0072BD"),
                setting.get("gradient_end", "#D95319"),
            )
            self._set_gradient_stops_button(
                self.line_color_button, stops, "Gradient",
                setting.get("gradient_direction", "Start → End")
            )
            return
        color = setting.get("color") or "#000000"
        self._set_color_button(self.line_color_button, color)

    def choose_line_color(self):
        """Line 색상을 Solid 또는 Gradient로 편집한다."""
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        mode = setting.get("color_mode", "auto" if not setting.get("color") else "solid")
        spec = {
            "palette_name": setting.get("palette_name"),
            "palette_position": setting.get("palette_position", 80.0),
            "mode": "gradient" if mode == "gradient" else "solid",
            "color": setting.get("color") or "#000000",
            "start_color": setting.get("gradient_start") or setting.get("color") or "#0072BD",
            "end_color": setting.get("gradient_end") or "#D95319",
            "stops": setting.get("gradient_stops"),
            "direction": setting.get("gradient_direction", "Start → End"),
        }
        dialog = GradientColorDialog(self, "Line color", spec, LINE_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        setting["palette_name"] = result["palette_name"]
        setting["palette_position"] = result["palette_position"]
        if result["mode"] == "gradient":
            setting["color_mode"] = "gradient"
            setting["gradient_start"] = result["start_color"]
            setting["gradient_end"] = result["end_color"]
            setting["gradient_stops"] = result["stops"]
            setting["gradient_direction"] = result["direction"]
            setting["color"] = result["start_color"]
        else:
            setting["color_mode"] = "solid"
            setting["color"] = result["color"]
        self.update_line_color_button(setting)
        self.mark_project_dirty()

    def apply_palette_to_line_series(self):
        """Apply ordered shades from one palette to every selected line series."""
        series = self.get_selected_series_info()
        if not series:
            QMessageBox.information(
                self, "Series palette", "먼저 Plot에서 Y 데이터를 하나 이상 선택하세요."
            )
            return

        label_by_source = {source: label for source, label in series}
        selected_sources = [source for source, _label in series]
        ordered_sources = [source for source in self.line_order if source in label_by_source]
        ordered_sources += [source for source in selected_sources if source not in ordered_sources]
        labels = [label_by_source[source] for source in ordered_sources]
        dialog = SeriesPaletteDialog(labels, self)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return

        palette_name = selected_sequential_palette(dialog.palette_combo)
        for source, position, color in zip(ordered_sources, dialog.positions(), dialog.colors()):
            setting = self.ensure_line_setting(source)
            setting["color_mode"] = "solid"
            setting["color"] = color
            setting["palette_name"] = palette_name
            setting["palette_position"] = float(position)

        current_source = self.get_current_line_source()
        if current_source is not None:
            self.update_line_color_button(self.ensure_line_setting(current_source))


    def update_line_marker_face_button(self, setting):
        mode = setting.get("marker_face_mode", "auto" if not setting.get("marker_face_color") else "solid")
        if mode == "auto":
            self.line_marker_face_button.setText("Auto")
            self.line_marker_face_button.setStyleSheet("")
        elif mode == "gradient":
            stops = normalize_gradient_stops(
                setting.get("marker_face_gradient_stops"),
                setting.get("marker_face_gradient_start", "#0072BD"),
                setting.get("marker_face_gradient_end", "#D95319"),
            )
            self._set_gradient_stops_button(
                self.line_marker_face_button, stops, "Gradient",
                setting.get("marker_face_gradient_direction", "Center → Outside")
            )
        else:
            self._set_color_button(self.line_marker_face_button, setting.get("marker_face_color") or "#000000")

    def choose_line_marker_edge_color(self):
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        initial = setting.get("marker_edge_color")
        color = QColorDialog.getColor(QtGui.QColor(initial) if initial else QtGui.QColor(), self, "Line marker edge color")
        if color.isValid():
            setting["marker_edge_color"] = color.name()
            self._set_color_button(self.line_marker_edge_button, color.name())

    def reset_line_marker_edge_color(self):
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        setting["marker_edge_color"] = None
        self._set_color_button(self.line_marker_edge_button, None)

    def choose_line_marker_face_color(self):
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        mode = setting.get("marker_face_mode", "auto" if not setting.get("marker_face_color") else "solid")
        spec = {
            "mode": "gradient" if mode == "gradient" else "solid",
            "color": setting.get("marker_face_color") or "#000000",
            "start_color": setting.get("marker_face_gradient_start", "#0072BD"),
            "end_color": setting.get("marker_face_gradient_end", "#D95319"),
            "stops": setting.get("marker_face_gradient_stops"),
            "direction": setting.get("marker_face_gradient_direction", "Center → Outside"),
        }
        dialog = GradientColorDialog(self, "Line marker face", spec, MARKER_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        if result["mode"] == "gradient":
            setting["marker_face_mode"] = "gradient"
            setting["marker_face_gradient_start"] = result["start_color"]
            setting["marker_face_gradient_end"] = result["end_color"]
            setting["marker_face_gradient_stops"] = result["stops"]
            setting["marker_face_gradient_direction"] = result["direction"]
            setting["marker_face_color"] = result["start_color"]
        else:
            setting["marker_face_mode"] = "solid"
            setting["marker_face_color"] = result["color"]
        self.update_line_marker_face_button(setting)

    def reset_line_marker_face_color(self):
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        setting["marker_face_mode"] = "auto"
        setting["marker_face_color"] = None
        self.update_line_marker_face_button(setting)

    def reset_line_color(self):
        """Line 색상을 Matplotlib 자동 색상으로 되돌린다."""
        source_name = self.get_current_line_source()
        if source_name is None:
            return
        setting = self.ensure_line_setting(source_name)
        setting["color"] = None
        setting["color_mode"] = "auto"
        self.update_line_color_button(setting)

    def save_current_line_setting(self, *_args):
        """상세 Line 설정을 현재 선택된 데이터 시리즈에 저장한다."""
        if self._updating_line_details:
            return

        source_name = self.get_current_line_source()
        if source_name is None:
            return

        setting = self.ensure_line_setting(source_name)
        setting["axis"] = self.get_y_type_for_source(source_name)
        setting["width"] = float(self.line_width_spin.value())
        setting["style"] = self.line_style_combo.currentText()
        setting["gap"] = float(self.line_gap_spin.value())
        setting["marker"] = self.line_marker_combo.currentText()
        width_cm = float(self.line_marker_width_spin.value())
        setting["marker_width_cm"] = width_cm
        setting["marker_height_cm"] = float(self.line_marker_height_spin.value())
        setting["marker_ratio_locked"] = bool(self.line_marker_ratio_lock.isChecked())
        setting["marker_edge_width"] = float(self.line_marker_edge_width_spin.value())
        setting["marker_rotation"] = float(self.line_marker_rotation_spin.value())
        setting["marker_arm_ratio"] = float(self.line_marker_arm_ratio_spin.value()) / 100.0
        setting["marker_polygon_sides"] = int(self.line_marker_polygon_sides_spin.value())
        setting["marker_polygon_diameter_cm"] = float(
            self.line_marker_polygon_diameter_spin.value()
        )
        # Retained for backward compatibility with older Graph Maker builds.
        legacy_width_cm = (
            setting["marker_polygon_diameter_cm"]
            if setting["marker"] == "Regular Polygon" else width_cm
        )
        setting["marker_size"] = cm_to_points(legacy_width_cm)

    def get_line_settings(self, selected_y):
        """현재 선택된 Y 데이터의 Line 설정 사본을 반환한다."""
        self.save_current_line_setting()
        settings = {}
        for source_name in selected_y:
            setting = dict(self.ensure_line_setting(source_name))
            setting["axis"] = self.get_y_type_for_source(source_name)
            settings[source_name] = setting
        return settings

    # =========================================================================
    # Error Bar 설정
    # =========================================================================

    @staticmethod
    def _set_color_button(button, color):
        """색상 버튼에 Auto 또는 실제 색상을 표시한다."""
        if not color:
            button.setText("Auto")
            button.setStyleSheet("")
            return

        color_obj = QtGui.QColor(color)
        luminance = (
            0.299 * color_obj.red()
            + 0.587 * color_obj.green()
            + 0.114 * color_obj.blue()
        )
        text_color = "#000000" if luminance >= 150 else "#FFFFFF"
        button.setText(color.upper())
        button.setStyleSheet(
            "QPushButton {"
            f" background-color: {color};"
            f" color: {text_color};"
            "}"
        )

    def get_series_display_label(self, source_name):
        """Excel 열 이름에 대응하는 현재 표시용 Legend label을 반환한다."""
        if not hasattr(self, "y_table"):
            return source_name

        for row in range(self.y_table.rowCount()):
            data_item = self.y_table.item(row, 1)
            legend_item = self.y_table.item(row, 2)

            if data_item is None:
                continue
            if data_item.text().strip() != source_name:
                continue

            legend_name = legend_item.text().strip() if legend_item is not None else ""
            return legend_name if legend_name else source_name

        return source_name

    def ensure_error_label_setting(self, source_name):
        """레이블별 Error Bar 기본 설정이 없으면 생성한다."""
        if source_name not in self.error_label_settings:
            self.error_label_settings[source_name] = {
                "show": False,
                "mode": "±",
                "marker_on": True,
                "marker_style": "Circle",
                "marker_size": 6.0,
                "transparency": 0.0,
                "min_data": None,
                "max_data": None,
                "edge_color": None,
                "face_color": None,
                "face_mode": "auto",
                "face_gradient_start": "#0072BD",
                "face_gradient_end": "#D95319",
                "face_stops": [
                    {"position": 0.0, "color": "#0072BD"},
                    {"position": 100.0, "color": "#D95319"},
                ],
                "face_gradient_direction": "Center → Outside",
                "points": [],
            }
        return self.error_label_settings[source_name]

    def update_error_cap_state(self, *_args):
        """Cap Off이면 Cap size를 비활성화한다."""
        cap_on = self.error_cap_on_radio.isChecked()
        if hasattr(self, "error_cap_size_spin"):
            self.error_cap_size_spin.setEnabled(cap_on)
        if hasattr(self, "error_cap_width_spin"):
            self.error_cap_width_spin.setEnabled(cap_on)

    def update_error_label_choices(self):
        """현재 Plot 대상으로 선택된 Y 데이터만 Label 선택창에 표시한다."""
        if not hasattr(self, "error_label_combo"):
            return

        current_source = self.error_label_combo.currentData()
        series = self.get_selected_series_info()

        self.error_label_combo.blockSignals(True)
        self.error_label_combo.clear()

        selected_index = -1
        for index, (source_name, display_label) in enumerate(series):
            self.ensure_error_label_setting(source_name)
            text = display_label
            if display_label != source_name:
                text = f"{display_label}   [{source_name}]"
            self.error_label_combo.addItem(text, source_name)
            if source_name == current_source:
                selected_index = index

        self.error_label_combo.blockSignals(False)

        if self.error_label_combo.count() > 0:
            if selected_index < 0:
                selected_index = 0
            self.error_label_combo.setCurrentIndex(selected_index)
            self.load_error_label_setting(selected_index)
        else:
            self.error_label_group.setEnabled(False)
            self.error_point_table.setRowCount(0)

    def get_current_error_source(self):
        if not hasattr(self, "error_label_combo"):
            return None
        return self.error_label_combo.currentData()

    def _populate_error_data_column_combos(self, setting):
        """Min/Max 열 선택 목록을 현재 시트 헤더로 갱신한다."""
        headers = [str(header).strip() for header in getattr(self, "current_headers", []) if str(header).strip()]
        for combo, key in (
            (self.error_min_data_combo, "min_data"),
            (self.error_max_data_combo, "max_data"),
        ):
            saved = setting.get(key)
            blocked = combo.blockSignals(True)
            combo.clear()
            combo.addItem("Manual input", None)
            for header in headers:
                combo.addItem(header, header)
            index = combo.findData(saved)
            if saved and index < 0:
                combo.addItem(f"{saved}  [missing]", saved)
                index = combo.count() - 1
            combo.setCurrentIndex(max(0, index))
            combo.blockSignals(blocked)

    @staticmethod
    def _format_error_value(value):
        """표에 표시할 숫자를 불필요한 0 없이 문자열로 변환한다."""
        if value is None:
            return ""
        try:
            number = float(value)
        except (TypeError, ValueError):
            return str(value)
        if not np.isfinite(number):
            return ""
        return f"{number:.12g}"

    def _load_error_source_rows(self, source_name):
        """현재 Excel 시트에서 그래프에 실제 사용되는 X/Y 및 Min/Max 행을 읽는다."""
        file_name = self.file_edit.text().strip()
        sheet_name = self.sheet_combo.currentText().strip()
        x_name = self.x_combo.currentText().strip()
        if not file_name or not sheet_name or not x_name or not source_name:
            return None

        setting = self.ensure_error_label_setting(source_name)
        min_name = setting.get("min_data")
        max_name = setting.get("max_data")

        df = read_table(
            file_name,
            sheet_name=sheet_name,
            header=int(self.header_spin.value()) - 1,
        )
        df.columns = [
            str(column).strip() if pd.notna(column) else column
            for column in df.columns
        ]

        required = [x_name, source_name]
        if min_name:
            required.append(min_name)
        if max_name:
            required.append(max_name)
        missing = [name for name in required if name not in df.columns]
        if missing:
            raise ValueError(
                "Error Bar 데이터 열을 찾을 수 없습니다: " + ", ".join(map(str, missing))
            )

        y_values = pd.to_numeric(df[source_name], errors="coerce")
        min_values = pd.to_numeric(df[min_name], errors="coerce") if min_name else None
        max_values = pd.to_numeric(df[max_name], errors="coerce") if max_name else None

        categorical = False
        try:
            effective = getattr(self, "_effective_x_axis_type", None)
            categorical = callable(effective) and effective() == "Categorical"
        except Exception:
            categorical = False

        if categorical:
            category_text = getattr(self, "_category_text", None)
            if not callable(category_text):
                category_text = lambda value: "" if pd.isna(value) else str(value).strip()
            labels = df[x_name].map(category_text)
            unique_labels = list(dict.fromkeys(label for label in labels if label != ""))
            order_combo = getattr(self, "x_category_order_combo", None)
            order_mode = order_combo.currentText() if order_combo is not None else "Excel order"
            if order_mode == "Ascending":
                unique_labels = sorted(unique_labels, key=lambda label: label.casefold())
            elif order_mode == "Descending":
                unique_labels = sorted(unique_labels, key=lambda label: label.casefold(), reverse=True)
            mapping = {label: float(index) for index, label in enumerate(unique_labels)}
            x_values = labels.map(mapping)
            x_display = labels
            positions = pd.to_numeric(x_values, errors="coerce").to_numpy(dtype=float)
            row_order = np.argsort(positions, kind="stable")
        else:
            x_values = pd.to_numeric(df[x_name], errors="coerce")
            x_display = x_values
            row_order = np.arange(len(df), dtype=int)

        rows = []
        for row_index in row_order:
            x_value = x_values.iloc[int(row_index)]
            y_value = y_values.iloc[int(row_index)]
            try:
                x_float = float(x_value)
                y_float = float(y_value)
            except (TypeError, ValueError):
                continue
            if not (np.isfinite(x_float) and np.isfinite(y_float)):
                continue

            min_value = min_values.iloc[int(row_index)] if min_values is not None else None
            max_value = max_values.iloc[int(row_index)] if max_values is not None else None
            display_value = x_display.iloc[int(row_index)]
            if categorical:
                display_text = str(display_value)
            else:
                display_text = self._format_error_value(x_float)

            rows.append({
                "row_id": int(row_index),
                "x": x_float,
                "y": y_float,
                "x_display": display_text,
                "min": self._format_error_value(min_value),
                "max": self._format_error_value(max_value),
            })
        return rows

    def sync_error_points_from_data(self, source_name, activate_valid=False, strict=False):
        """X 목록을 그래프 데이터와 동기화하면서 기존 입력/체크 상태를 보존한다."""
        if not source_name:
            return False
        setting = self.ensure_error_label_setting(source_name)
        try:
            rows = self._load_error_source_rows(source_name)
        except Exception:
            # UI 갱신 중에는 기존 입력을 보존하지만 Plot 직전에는 오류를 전달한다.
            if strict:
                raise
            return False
        if rows is None:
            return False

        old_points = list(setting.get("points", []))
        old_by_row = {
            str(point.get("row_id")): point
            for point in old_points
            if point.get("row_id") is not None
        }
        old_by_x = {}
        for point in old_points:
            try:
                key = round(float(point.get("x")), 12)
            except (TypeError, ValueError):
                continue
            old_by_x.setdefault(key, []).append(point)

        mode = setting.get("mode", "±")
        min_from_sheet = bool(setting.get("min_data"))
        max_from_sheet = bool(setting.get("max_data"))
        new_points = []
        for row in rows:
            previous = old_by_row.get(str(row["row_id"]))
            if previous is None:
                candidates = old_by_x.get(round(float(row["x"]), 12), [])
                if candidates:
                    previous = candidates.pop(0)

            valid_sheet_bounds = bool(row["min"] != "" and row["max"] != "")
            default_enabled = (
                mode == "Min-Max"
                and min_from_sheet
                and max_from_sheet
                and valid_sheet_bounds
            )
            if previous is not None:
                # Legacy projects had no explicit On/Off field; those rows were always active.
                enabled = bool(previous["enabled"]) if "enabled" in previous else True
            else:
                enabled = default_enabled
            if activate_valid and valid_sheet_bounds:
                enabled = True

            new_points.append({
                "enabled": enabled,
                "row_id": row["row_id"],
                "x": row["x"],
                "y": row["y"],
                "x_display": row["x_display"],
                "error": previous.get("error", "") if previous else "",
                "min": row["min"] if min_from_sheet else (previous.get("min", "") if previous else ""),
                "max": row["max"] if max_from_sheet else (previous.get("max", "") if previous else ""),
            })

        setting["points"] = new_points
        return True

    def refresh_current_error_points(self, *_args):
        source_name = self.get_current_error_source()
        if not source_name:
            return
        self.sync_error_points_from_data(source_name)
        self.refresh_error_point_table(sync_data=False)

    def set_all_error_points_enabled(self, enabled):
        """현재 Label의 Error Bar On 체크를 전체 선택 또는 전체 해제한다."""
        source_name = self.get_current_error_source()
        if not source_name:
            return

        setting = self.ensure_error_label_setting(source_name)
        points = setting.get("points", [])
        if not points:
            self.sync_error_points_from_data(source_name)
            points = setting.get("points", [])
            self.refresh_error_point_table(sync_data=False)

        enabled = bool(enabled)
        checked_state = Qt.Checked if enabled else Qt.Unchecked

        # 표를 새로 만들지 않고 체크 상태만 변경하여 스크롤 위치를 유지한다.
        self._updating_error_points = True
        self.error_point_table.blockSignals(True)
        try:
            for row, point in enumerate(points):
                point["enabled"] = enabled
                item = self.error_point_table.item(row, 0)
                if item is not None:
                    item.setCheckState(checked_state)
        finally:
            self.error_point_table.blockSignals(False)
            self._updating_error_points = False

        state_text = "enabled" if enabled else "disabled"
        self.status_label.setText(
            f"{len(points)} error-bar points {state_text}: "
            f"{self.get_series_display_label(source_name)}"
        )
        self.mark_project_dirty()

    def select_all_error_points(self, *_args):
        self.set_all_error_points_enabled(True)

    def clear_all_error_points(self, *_args):
        self.set_all_error_points_enabled(False)

    def load_error_label_setting(self, index):
        """선택한 Label의 설정과 자동 X/Min/Max 목록을 표시한다."""
        valid = 0 <= index < self.error_label_combo.count()
        self.error_label_group.setEnabled(valid)
        if not valid:
            return

        source_name = self.error_label_combo.itemData(index)
        setting = self.ensure_error_label_setting(source_name)

        self._updating_error_label_details = True

        self.error_show_on_radio.setChecked(bool(setting.get("show", False)))
        self.error_show_off_radio.setChecked(not bool(setting.get("show", False)))

        if setting.get("mode", "±") == "Min-Max":
            self.error_minmax_radio.setChecked(True)
        else:
            self.error_pm_radio.setChecked(True)

        self.error_marker_on_radio.setChecked(bool(setting.get("marker_on", True)))
        self.error_marker_off_radio.setChecked(not bool(setting.get("marker_on", True)))
        self.error_marker_style_combo.setCurrentText(setting.get("marker_style", "Circle"))
        self.error_marker_size_spin.setValue(float(setting.get("marker_size", 6.0)))
        self.error_transparency_spin.setValue(int(round(float(setting.get("transparency", 0.0)))))
        self._populate_error_data_column_combos(setting)
        self._set_color_button(self.error_edge_button, setting.get("edge_color"))
        self.update_error_face_button(setting)

        self.sync_error_points_from_data(source_name)
        self.refresh_error_point_table(sync_data=False)
        self.update_error_label_option_states()
        self._updating_error_label_details = False

    def update_error_label_option_states(self):
        """Show / Type / Marker 상태에 따라 레이블별 옵션을 활성화한다."""
        show_on = self.error_show_on_radio.isChecked()
        self.error_label_options_widget.setEnabled(show_on)

        minmax_mode = self.error_minmax_radio.isChecked()
        if hasattr(self, "error_minmax_data_widget"):
            self.error_minmax_data_widget.setVisible(minmax_mode)

        if not show_on:
            return

        marker_on = self.error_marker_on_radio.isChecked()
        for widget in [
            self.error_marker_style_combo,
            self.error_marker_size_spin,
            self.error_face_button,
            self.error_face_auto_button,
        ]:
            widget.setEnabled(marker_on)

        # 오차선/cap과 마커 edge가 같은 색을 쓰므로 Marker Off여도 설정 가능
        self.error_edge_button.setEnabled(True)
        self.error_edge_auto_button.setEnabled(True)

    def on_error_label_show_changed(self, checked):
        if not checked:
            return
        self.update_error_label_option_states()
        self.save_current_error_label_setting()

    def on_error_label_mode_changed(self, checked):
        if not checked:
            return
        self.save_current_error_label_setting()
        self.sync_error_points_from_data(self.get_current_error_source())
        self.update_error_label_option_states()
        self.refresh_error_point_table(sync_data=False)

    def on_error_label_marker_changed(self, checked):
        if not checked:
            return
        self.update_error_label_option_states()
        self.save_current_error_label_setting()

    def on_error_data_source_changed(self, *_args):
        """Min/Max 열을 바꾸면 표의 값을 즉시 다시 읽는다."""
        if self._updating_error_label_details:
            return
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        old_complete = bool(setting.get("min_data") and setting.get("max_data"))
        setting["min_data"] = self.error_min_data_combo.currentData()
        setting["max_data"] = self.error_max_data_combo.currentData()
        new_complete = bool(setting.get("min_data") and setting.get("max_data"))
        self.sync_error_points_from_data(
            source_name,
            activate_valid=(setting.get("mode") == "Min-Max" and new_complete and not old_complete),
        )
        self.refresh_error_point_table(sync_data=False)
        self.mark_project_dirty()

    def save_current_error_label_setting(self, *_args):
        """현재 Label의 공통(레이블별) 설정을 저장한다."""
        if self._updating_error_label_details:
            return

        source_name = self.get_current_error_source()
        if not source_name:
            return

        setting = self.ensure_error_label_setting(source_name)
        setting["show"] = self.error_show_on_radio.isChecked()
        setting["mode"] = "±" if self.error_pm_radio.isChecked() else "Min-Max"
        setting["marker_on"] = self.error_marker_on_radio.isChecked()
        setting["marker_style"] = self.error_marker_style_combo.currentText()
        setting["marker_size"] = float(self.error_marker_size_spin.value())
        setting["transparency"] = float(self.error_transparency_spin.value())
        setting["min_data"] = self.error_min_data_combo.currentData()
        setting["max_data"] = self.error_max_data_combo.currentData()

    def refresh_error_point_table(self, sync_data=True):
        """자동 X 목록과 On/Off, ± 또는 Min/Max 값을 표에 표시한다."""
        if not hasattr(self, "error_point_table"):
            return

        source_name = self.get_current_error_source()
        if not source_name:
            self.error_point_table.setRowCount(0)
            return

        setting = self.ensure_error_label_setting(source_name)
        if sync_data:
            self.sync_error_points_from_data(source_name)
        mode = setting.get("mode", "±")
        points = setting.get("points", [])

        self._updating_error_points = True
        self.error_point_table.blockSignals(True)

        if mode == "Min-Max":
            self.error_point_table.setColumnCount(4)
            self.error_point_table.setHorizontalHeaderLabels(["On", "X position", "Min", "Max"])
        else:
            self.error_point_table.setColumnCount(3)
            self.error_point_table.setHorizontalHeaderLabels(["On", "X position", "±"])

        self.error_point_table.setRowCount(len(points))
        min_locked = bool(setting.get("min_data"))
        max_locked = bool(setting.get("max_data"))

        for row, point in enumerate(points):
            on_item = QTableWidgetItem()
            on_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            on_item.setCheckState(Qt.Checked if point.get("enabled", False) else Qt.Unchecked)
            on_item.setTextAlignment(Qt.AlignCenter)
            self.error_point_table.setItem(row, 0, on_item)

            x_item = QTableWidgetItem(str(point.get("x_display", self._format_error_value(point.get("x")))))
            x_item.setFlags(x_item.flags() & ~Qt.ItemIsEditable)
            x_item.setToolTip(f"Plot X value: {self._format_error_value(point.get('x'))}")
            self.error_point_table.setItem(row, 1, x_item)

            if mode == "Min-Max":
                min_item = QTableWidgetItem(str(point.get("min", "")))
                max_item = QTableWidgetItem(str(point.get("max", "")))
                if min_locked:
                    min_item.setFlags(min_item.flags() & ~Qt.ItemIsEditable)
                if max_locked:
                    max_item.setFlags(max_item.flags() & ~Qt.ItemIsEditable)
                self.error_point_table.setItem(row, 2, min_item)
                self.error_point_table.setItem(row, 3, max_item)
            else:
                error_item = QTableWidgetItem(str(point.get("error", "")))
                self.error_point_table.setItem(row, 2, error_item)

        header = self.error_point_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for col in range(1, self.error_point_table.columnCount()):
            header.setSectionResizeMode(col, QHeaderView.Stretch)

        self.error_point_table.blockSignals(False)
        self._updating_error_points = False

    def add_error_point_row(self):
        """호환용: X 행은 수동 추가하지 않고 시트에서 다시 읽는다."""
        self.refresh_current_error_points()

    def remove_error_point_row(self):
        """호환용: 선택 행은 삭제 대신 Off 처리한다."""
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        row = self.error_point_table.currentRow()
        if 0 <= row < len(setting.get("points", [])):
            setting["points"][row]["enabled"] = False
            self.refresh_error_point_table(sync_data=False)

    def on_error_point_item_changed(self, item):
        """On/Off 및 오차값 편집을 현재 Label 모델에 저장한다."""
        if self._updating_error_points:
            return

        source_name = self.get_current_error_source()
        if not source_name:
            return

        setting = self.ensure_error_label_setting(source_name)
        points = setting.get("points", [])
        row = item.row()
        col = item.column()
        if row < 0 or row >= len(points):
            return

        mode = setting.get("mode", "±")
        if col == 0:
            points[row]["enabled"] = item.checkState() == Qt.Checked
        elif mode == "Min-Max":
            if col == 2 and not setting.get("min_data"):
                points[row]["min"] = item.text().strip()
            elif col == 3 and not setting.get("max_data"):
                points[row]["max"] = item.text().strip()
        elif col == 2:
            points[row]["error"] = item.text().strip()
        self.mark_project_dirty()

    def choose_error_edge_color(self):
        """현재 Label의 오차선/cap/마커 edge 색상을 선택한다."""
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        initial = setting.get("edge_color")
        color = QColorDialog.getColor(
            QtGui.QColor(initial) if initial else QtGui.QColor(),
            self,
            "Error / marker edge color",
        )
        if not color.isValid():
            return
        setting["edge_color"] = color.name()
        self._set_color_button(self.error_edge_button, setting["edge_color"])

    def reset_error_edge_color(self):
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        setting["edge_color"] = None
        self._set_color_button(self.error_edge_button, None)

    def update_error_face_button(self, setting):
        mode = setting.get("face_mode", "auto" if not setting.get("face_color") else "solid")
        if mode == "auto":
            self.error_face_button.setText("Auto")
            self.error_face_button.setStyleSheet("")
        elif mode == "gradient":
            stops = normalize_gradient_stops(
                setting.get("face_stops"),
                setting.get("face_gradient_start", "#0072BD"),
                setting.get("face_gradient_end", "#D95319"),
            )
            self._set_gradient_stops_button(
                self.error_face_button, stops, "Gradient",
                setting.get("face_gradient_direction", "Center → Outside")
            )
        else:
            self._set_color_button(self.error_face_button, setting.get("face_color") or "#000000")

    def choose_error_face_color(self):
        """현재 Label marker face를 solid 또는 내부 gradient로 선택한다."""
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        mode = setting.get("face_mode", "auto" if not setting.get("face_color") else "solid")
        spec = {
            "mode": "gradient" if mode == "gradient" else "solid",
            "color": setting.get("face_color") or "#000000",
            "start_color": setting.get("face_gradient_start", "#0072BD"),
            "end_color": setting.get("face_gradient_end", "#D95319"),
            "stops": setting.get("face_stops"),
            "direction": setting.get("face_gradient_direction", "Center → Outside"),
        }
        dialog = GradientColorDialog(self, "Error marker face", spec, MARKER_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        if result["mode"] == "gradient":
            setting["face_mode"] = "gradient"
            setting["face_gradient_start"] = result["start_color"]
            setting["face_gradient_end"] = result["end_color"]
            setting["face_stops"] = result["stops"]
            setting["face_gradient_direction"] = result["direction"]
            setting["face_color"] = result["start_color"]
        else:
            setting["face_mode"] = "solid"
            setting["face_color"] = result["color"]
        self.update_error_face_button(setting)

    def reset_error_face_color(self):
        source_name = self.get_current_error_source()
        if not source_name:
            return
        setting = self.ensure_error_label_setting(source_name)
        setting["face_mode"] = "auto"
        setting["face_color"] = None
        self.update_error_face_button(setting)

    @staticmethod
    def parse_required_float_text(text, field_name):
        """필수 숫자 문자열을 float로 반환한다."""
        text = str(text).strip()
        if text == "":
            raise ValueError(f"{field_name} 값을 입력하세요.")
        try:
            return float(text)
        except ValueError as error:
            raise ValueError(f"{field_name}에는 숫자를 입력하세요.") from error

    def get_error_label_settings(self, selected_y):
        """선택된 Y 레이블의 Error Bar 설정을 검증해 그래프용으로 반환한다."""
        self.save_current_error_label_setting()
        output = {}

        for source_name in selected_y:
            raw = self.ensure_error_label_setting(source_name)
            if not raw.get("show", False):
                continue

            # Plot 직전에 Excel의 최신 X/Min/Max 값을 다시 읽는다.
            self.sync_error_points_from_data(source_name, strict=True)

            mode = raw.get("mode", "±")
            points = []

            for table_row, point in enumerate(raw.get("points", []), start=1):
                if not point.get("enabled", False):
                    continue

                x_value = self.parse_required_float_text(
                    point.get("x", ""),
                    f"{self.get_series_display_label(source_name)} X position {table_row}",
                )

                parsed = {
                    "enabled": True,
                    "x": x_value,
                    "y": self.parse_required_float_text(
                        point.get("y", ""),
                        f"{self.get_series_display_label(source_name)} Y (row {table_row})",
                    ),
                    "error": None,
                    "min": None,
                    "max": None,
                }

                if mode == "±":
                    error_value = self.parse_required_float_text(
                        point.get("error", ""),
                        f"{self.get_series_display_label(source_name)} ± (row {table_row})",
                    )
                    if error_value < 0:
                        raise ValueError(
                            f"{self.get_series_display_label(source_name)}의 ± 값은 0 이상이어야 합니다."
                        )
                    parsed["error"] = error_value
                else:
                    parsed["min"] = self.parse_required_float_text(
                        point.get("min", ""),
                        f"{self.get_series_display_label(source_name)} Min (row {table_row})",
                    )
                    parsed["max"] = self.parse_required_float_text(
                        point.get("max", ""),
                        f"{self.get_series_display_label(source_name)} Max (row {table_row})",
                    )
                    if parsed["min"] > parsed["max"]:
                        raise ValueError(
                            f"{self.get_series_display_label(source_name)}의 row {table_row}: "
                            "Min은 Max보다 작거나 같아야 합니다."
                        )

                points.append(parsed)

            output[source_name] = {
                "show": True,
                "mode": mode,
                "marker_on": bool(raw.get("marker_on", True)),
                "marker_style": raw.get("marker_style", "Circle"),
                "marker_size": float(raw.get("marker_size", 6.0)),
                "transparency": float(raw.get("transparency", 0.0)),
                "min_data": raw.get("min_data"),
                "max_data": raw.get("max_data"),
                "edge_color": raw.get("edge_color"),
                "face_color": raw.get("face_color"),
                "face_mode": raw.get("face_mode", "auto" if not raw.get("face_color") else "solid"),
                "face_gradient_start": raw.get("face_gradient_start", "#0072BD"),
                "face_gradient_end": raw.get("face_gradient_end", "#D95319"),
                "face_stops": raw.get("face_stops"),
                "face_gradient_direction": raw.get("face_gradient_direction", "Center → Outside"),
                "points": points,
            }

        return output

    # =========================================================================
    # Point 설정
    # =========================================================================

    def update_point_label_choices(self):
        """현재 선택된 Y series를 Point의 Label 선택창에 표시한다."""
        if not hasattr(self, "point_label_combo"):
            return

        current_source = self.point_label_combo.currentData()
        series = self.get_selected_series_info()

        self.point_label_combo.blockSignals(True)
        self.point_label_combo.clear()

        selected_index = -1
        for index, (source_name, display_label) in enumerate(series):
            text = display_label
            if display_label != source_name:
                text = f"{display_label}   [{source_name}]"
            self.point_label_combo.addItem(text, source_name)
            if source_name == current_source:
                selected_index = index

        if self.point_label_combo.count() > 0:
            if selected_index < 0:
                selected_index = 0
            self.point_label_combo.setCurrentIndex(selected_index)

        self.point_label_combo.blockSignals(False)

        # 기존 Point가 현재 Plot에서 빠진 Label을 가리키더라도 모델은 보존한다.
        # 해당 Label이 다시 선택되면 그대로 복구된다.
        self.refresh_point_table()

    def refresh_point_table(self, select_row=None):
        """Point 목록을 현재 모델에서 다시 표시한다."""
        if not hasattr(self, "point_table"):
            return

        previous_row = self.point_table.currentRow()
        if select_row is None:
            select_row = previous_row

        self.point_table.blockSignals(True)
        self.point_table.setRowCount(len(self.point_settings))

        for row, setting in enumerate(self.point_settings):
            source_name = setting.get("source", "")
            display_label = self.get_series_display_label(source_name) if source_name else ""
            placement = setting.get("placement", "coordinate" if setting.get("y") not in (None, "") else "data")
            placement_label = "From data" if placement == "data" else "Coordinate"
            if placement == "data":
                position = f"{display_label}: x={setting.get('x', '')}"
            else:
                position = f"({setting.get('x', '')}, {setting.get('y', '')})"
            details = f"{position} · {setting.get('marker_style', 'Circle')}"
            values = [
                "On" if setting.get("show", True) else "Off",
                "Point", placement_label, details,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.point_table.setItem(row, col, item)

        self.point_table.blockSignals(False)

        if self.point_settings:
            row = max(0, min(select_row if select_row is not None and select_row >= 0 else 0,
                             len(self.point_settings) - 1))
            self.point_table.setCurrentCell(row, 0)
            self.point_table.selectRow(row)
            self.load_point_setting(row)
        else:
            self.point_detail_group.setEnabled(False)

    def add_point_setting(self):
        """현재 선택된 Label을 기본값으로 새 Point를 추가한다."""
        placement = self.point_method_combo.currentData() if hasattr(self, "point_method_combo") else "data"
        source_name = self.point_label_combo.currentData() if hasattr(self, "point_label_combo") else None
        if placement == "data" and not self.get_selected_series_info():
            self.point_method_combo.setCurrentIndex(self.point_method_combo.findData("coordinate"))
            placement = "coordinate"
        if placement == "data" and source_name is None:
            series = self.get_selected_series_info()
            if not series:
                self.show_error("Point를 추가하려면 Y 데이터를 하나 이상 선택하세요.")
                return
            source_name = series[0][0]

        self.point_settings.append({
            "show": True,
            "placement": placement,
            "source": source_name,
            "x": "",
            "y": "",
            "axis": "Y",
            "marker_style": "Circle",
            "marker_size": 6.0,
            "marker_width_cm": 0.353,
            "marker_height_cm": 0.353,
            "marker_ratio_locked": True,
            "marker_rotation": 0.0,
            "marker_edge_width": 1.5,
            "marker_arm_ratio": 0.35,
            "marker_polygon_sides": 6,
            "marker_polygon_diameter_cm": 0.353,
            "edge_color": None,
            "face_color": None,
            "face_mode": "auto",
            "face_gradient_start": "#0072BD",
            "face_gradient_end": "#D95319",
            "face_stops": [
                {"position": 0.0, "color": "#0072BD"},
                {"position": 100.0, "color": "#D95319"},
            ],
            "face_gradient_direction": "Center → Outside",
        })
        self.refresh_point_table(len(self.point_settings) - 1)
        self.point_x_edit.setFocus()

    def remove_point_setting(self):
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return
        del self.point_settings[row]
        self.refresh_point_table(min(row, len(self.point_settings) - 1))

    def on_point_row_changed(self, current_row, _current_col, _previous_row, _previous_col):
        self.load_point_setting(current_row)

    def load_point_setting(self, row):
        valid = 0 <= row < len(self.point_settings)
        self.point_detail_group.setEnabled(valid)
        if not valid:
            return

        setting = self.point_settings[row]
        self._updating_point_details = True
        show = bool(setting.get("show", True))
        self.point_show_on_radio.setChecked(show)
        self.point_show_off_radio.setChecked(not show)

        source_name = setting.get("source")
        combo_index = self.point_label_combo.findData(source_name)
        if combo_index >= 0:
            self.point_label_combo.setCurrentIndex(combo_index)
        elif self.point_label_combo.count() > 0:
            # 현재 Plot에서 빠진 Label이면 임의로 다른 Label로 덮어쓰지 않는다.
            self.point_label_combo.setCurrentIndex(-1)

        self.point_x_edit.setText(str(setting.get("x", "")))
        placement = setting.get("placement", "coordinate" if setting.get("y") not in (None, "") else "data")
        method_index = self.point_method_combo.findData(placement)
        self.point_method_combo.setCurrentIndex(max(0, method_index))
        self.point_y_edit.setText(str(setting.get("y", "")))
        axis = setting.get("axis", "Y")
        self.point_axis_y2_radio.setChecked(axis == "Y2")
        self.point_axis_y1_radio.setChecked(axis != "Y2")
        self.point_marker_style_combo.setCurrentText(setting.get("marker_style", "Circle"))
        legacy_size = float(setting.get("marker_size", 6.0))
        width_cm = float(setting.get("marker_width_cm", points_to_cm(legacy_size)))
        height_cm = float(setting.get("marker_height_cm", width_cm))
        self.point_marker_size_spin.setValue(legacy_size)
        self.point_marker_width_spin.setValue(width_cm)
        self.point_marker_height_spin.setValue(height_cm)
        self._point_marker_locked_aspect = height_cm / max(1e-9, width_cm)
        self.point_marker_ratio_lock.setChecked(bool(setting.get("marker_ratio_locked", True)))
        self.point_marker_rotation_spin.setValue(float(setting.get("marker_rotation", 0.0)))
        self.point_marker_edge_width_spin.setValue(float(setting.get("marker_edge_width", 1.5)))
        self.point_marker_arm_ratio_spin.setValue(float(setting.get("marker_arm_ratio", 0.35)) * 100.0)
        self.point_marker_polygon_sides_spin.setValue(min(12, max(3, int(setting.get("marker_polygon_sides", 6)))))
        self.point_marker_polygon_diameter_spin.setValue(float(setting.get("marker_polygon_diameter_cm", width_cm)))
        self._set_color_button(self.point_edge_button, setting.get("edge_color"))
        self.update_point_face_button(setting)
        self.update_point_option_states()
        self._updating_point_details = False
        self._updating_area_line_details = False
        self._updating_area_region_details = False

    def update_point_option_states(self):
        if not hasattr(self, "point_show_on_radio"):
            return
        show_on = self.point_show_on_radio.isChecked()
        placement = self.point_method_combo.currentData() or "data"
        marker_name = self.point_marker_style_combo.currentText()
        polygon = marker_name == "Regular Polygon"
        stroke_only = marker_name in {"X", "Plus"}
        self.point_label_combo.setEnabled(show_on and placement == "data")
        self.point_y_edit.setEnabled(show_on and placement == "coordinate")
        self.point_axis_y1_radio.setEnabled(show_on and placement == "coordinate")
        self.point_axis_y2_radio.setEnabled(show_on and placement == "coordinate" and self.y2_on_radio.isChecked())
        for widget in [
            self.point_method_combo, self.point_x_edit,
            self.point_marker_style_combo,
            self.point_marker_rotation_spin,
            self.point_marker_edge_width_spin,
            self.point_edge_button,
            self.point_edge_auto_button,
        ]:
            widget.setEnabled(show_on)
        self.point_marker_width_spin.setEnabled(show_on and not polygon)
        self.point_marker_ratio_lock.setEnabled(show_on and not polygon)
        self.point_marker_height_spin.setEnabled(show_on and not polygon and not self.point_marker_ratio_lock.isChecked())
        self.point_marker_polygon_sides_spin.setEnabled(show_on and polygon)
        self.point_marker_polygon_diameter_spin.setEnabled(show_on and polygon)
        self.point_marker_arm_ratio_spin.setEnabled(show_on and marker_name in {"Filled Cross", "Filled X"})
        self.point_face_button.setEnabled(show_on and not stroke_only)
        self.point_face_auto_button.setEnabled(show_on and not stroke_only)

    def on_point_show_changed(self, checked):
        if not checked:
            return
        self.update_point_option_states()
        self.save_current_point_setting()

    def save_current_point_setting(self, *_args):
        if self._updating_point_details:
            return
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return

        setting = self.point_settings[row]
        setting["show"] = self.point_show_on_radio.isChecked()
        setting["placement"] = self.point_method_combo.currentData() or "data"
        selected_source = self.point_label_combo.currentData()
        if selected_source is not None:
            setting["source"] = selected_source
        setting["x"] = self.point_x_edit.text().strip()
        setting["y"] = self.point_y_edit.text().strip()
        setting["axis"] = "Y2" if self.point_axis_y2_radio.isChecked() else "Y"
        setting["marker_style"] = self.point_marker_style_combo.currentText()
        setting["marker_size"] = float(self.point_marker_size_spin.value())
        setting["marker_width_cm"] = float(self.point_marker_width_spin.value())
        setting["marker_height_cm"] = float(self.point_marker_height_spin.value())
        setting["marker_ratio_locked"] = bool(self.point_marker_ratio_lock.isChecked())
        setting["marker_rotation"] = float(self.point_marker_rotation_spin.value())
        setting["marker_edge_width"] = float(self.point_marker_edge_width_spin.value())
        setting["marker_arm_ratio"] = float(self.point_marker_arm_ratio_spin.value()) / 100.0
        setting["marker_polygon_sides"] = int(self.point_marker_polygon_sides_spin.value())
        setting["marker_polygon_diameter_cm"] = float(self.point_marker_polygon_diameter_spin.value())

        # 선택 행을 유지하면서 요약 표만 갱신한다.
        self.refresh_point_table(row)

    def _on_point_marker_ratio_toggled(self, checked):
        if self._updating_point_details:
            return
        if checked:
            self._point_marker_locked_aspect = (
                self.point_marker_height_spin.value()
                / max(1e-9, self.point_marker_width_spin.value())
            )
        self.update_point_option_states()
        self.save_current_point_setting()

    def _on_point_marker_width_changed(self, value):
        if self._updating_point_details:
            return
        if self.point_marker_ratio_lock.isChecked():
            blocked = self.point_marker_height_spin.blockSignals(True)
            self.point_marker_height_spin.setValue(float(value) * self._point_marker_locked_aspect)
            self.point_marker_height_spin.blockSignals(blocked)
        # Save only after both dimensions have changed. Saving first refreshes
        # the editor and replaces the locked ratio with old-height/new-width.
        self.save_current_point_setting()

    def choose_point_edge_color(self):
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return
        setting = self.point_settings[row]
        initial = setting.get("edge_color")
        color = QColorDialog.getColor(
            QtGui.QColor(initial) if initial else QtGui.QColor(),
            self,
            "Point marker edge color",
        )
        if not color.isValid():
            return
        setting["edge_color"] = color.name()
        self._set_color_button(self.point_edge_button, setting["edge_color"])

    def reset_point_edge_color(self):
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return
        self.point_settings[row]["edge_color"] = None
        self._set_color_button(self.point_edge_button, None)

    def update_point_face_button(self, setting):
        mode = setting.get("face_mode", "auto" if not setting.get("face_color") else "solid")
        if mode == "auto":
            self.point_face_button.setText("Auto")
            self.point_face_button.setStyleSheet("")
        elif mode == "gradient":
            stops = normalize_gradient_stops(
                setting.get("face_stops"),
                setting.get("face_gradient_start", "#0072BD"),
                setting.get("face_gradient_end", "#D95319"),
            )
            self._set_gradient_stops_button(
                self.point_face_button, stops, "Gradient",
                setting.get("face_gradient_direction", "Center → Outside")
            )
        else:
            self._set_color_button(self.point_face_button, setting.get("face_color") or "#000000")

    def choose_point_face_color(self):
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return
        setting = self.point_settings[row]
        mode = setting.get("face_mode", "auto" if not setting.get("face_color") else "solid")
        spec = {
            "mode": "gradient" if mode == "gradient" else "solid",
            "color": setting.get("face_color") or "#000000",
            "start_color": setting.get("face_gradient_start", "#0072BD"),
            "end_color": setting.get("face_gradient_end", "#D95319"),
            "stops": setting.get("face_stops"),
            "direction": setting.get("face_gradient_direction", "Center → Outside"),
        }
        dialog = GradientColorDialog(self, "Point marker face", spec, MARKER_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        if result["mode"] == "gradient":
            setting["face_mode"] = "gradient"
            setting["face_gradient_start"] = result["start_color"]
            setting["face_gradient_end"] = result["end_color"]
            setting["face_stops"] = result["stops"]
            setting["face_gradient_direction"] = result["direction"]
            setting["face_color"] = result["start_color"]
        else:
            setting["face_mode"] = "solid"
            setting["face_color"] = result["color"]
        self.update_point_face_button(setting)

    def reset_point_face_color(self):
        row = self.point_table.currentRow()
        if row < 0 or row >= len(self.point_settings):
            return
        setting = self.point_settings[row]
        setting["face_mode"] = "auto"
        setting["face_color"] = None
        self.update_point_face_button(setting)

    def get_point_settings(self):
        """Point를 검증해 draw_graph용 설정으로 반환한다."""
        self.save_current_point_setting()
        output = []
        selected_sources = {source for source, _label in self.get_selected_series_info()}

        for index, raw in enumerate(self.point_settings, start=1):
            if not raw.get("show", True):
                continue

            placement = raw.get("placement", "coordinate" if raw.get("y") not in (None, "") else "data")
            source_name = raw.get("source")
            if placement == "data":
                if not source_name:
                    raise ValueError(f"Point {index}의 Data series를 선택하세요.")
                if source_name not in selected_sources:
                    raise ValueError(
                        f"Point {index}의 Data series '{self.get_series_display_label(source_name)}'이 "
                        "현재 선택된 Y 데이터에 없습니다."
                    )
            x = self.parse_required_float_text(raw.get("x", ""), f"Point {index} X position")
            y = None
            if placement == "coordinate":
                y = self.parse_required_float_text(raw.get("y", ""), f"Point {index} Y position")
            output.append({
                "show": True,
                "placement": placement,
                "source": source_name,
                "x": x,
                "y": y,
                "axis": raw.get("axis", "Y"),
                "marker_style": raw.get("marker_style", "Circle"),
                "marker_size": float(raw.get("marker_size", 6.0)),
                "marker_width_cm": float(raw.get("marker_width_cm", points_to_cm(float(raw.get("marker_size", 6.0))))),
                "marker_height_cm": float(raw.get("marker_height_cm", raw.get("marker_width_cm", points_to_cm(float(raw.get("marker_size", 6.0)))))),
                "marker_ratio_locked": bool(raw.get("marker_ratio_locked", True)),
                "marker_rotation": float(raw.get("marker_rotation", 0.0)),
                "marker_edge_width": float(raw.get("marker_edge_width", 1.5)),
                "marker_arm_ratio": float(raw.get("marker_arm_ratio", 0.35)),
                "marker_polygon_sides": min(12, max(3, int(raw.get("marker_polygon_sides", 6)))),
                "marker_polygon_diameter_cm": float(raw.get("marker_polygon_diameter_cm", raw.get("marker_width_cm", points_to_cm(float(raw.get("marker_size", 6.0)))))),
                "edge_color": raw.get("edge_color"),
                "face_color": raw.get("face_color"),
                "face_mode": raw.get("face_mode", "auto" if not raw.get("face_color") else "solid"),
                "face_gradient_start": raw.get("face_gradient_start", "#0072BD"),
                "face_gradient_end": raw.get("face_gradient_end", "#D95319"),
                "face_stops": raw.get("face_stops"),
                "face_gradient_direction": raw.get("face_gradient_direction", "Center → Outside"),
            })
        return output

    # =========================================================================
    # Area 설정
    # =========================================================================

    def current_area_line_axis(self):
        return "Y2" if self.area_line_y2_radio.isChecked() and self.y2_on_radio.isChecked() else "Y"

    def current_area_region_axis(self):
        return "Y2" if self.area_region_y2_radio.isChecked() and self.y2_on_radio.isChecked() else "Y"

    def on_area_line_axis_changed(self, checked):
        if not checked or self._updating_area_line_details:
            return
        row = self.area_line_table.currentRow()
        if 0 <= row < len(self.area_lines):
            self.area_lines[row]["axis"] = self.current_area_line_axis()
            self.refresh_area_line_table(row)

    def on_area_region_axis_changed(self, checked):
        if not checked or self._updating_area_region_details:
            return
        row = self.area_region_table.currentRow()
        if 0 <= row < len(self.area_regions):
            self.area_regions[row]["axis"] = self.current_area_region_axis()
            self.refresh_area_region_table(row)

    def on_area_tab_changed(self, index):
        if index == 0:
            self.load_area_line(self.area_line_table.currentRow())
        else:
            self.load_area_region(self.area_region_table.currentRow())

    def refresh_area_line_table(self, select_row=None):
        if not hasattr(self, "area_line_table"):
            return
        current = self.area_line_table.currentRow() if select_row is None else select_row
        self.area_line_table.blockSignals(True)
        self.area_line_table.setRowCount(len(self.area_lines))
        for r, d in enumerate(self.area_lines):
            vals = [d.get("axis","Y"), d.get("x1",""), d.get("y1",""), d.get("x2",""), d.get("y2",""), d.get("style","Solid")]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v)); item.setFlags(item.flags() & ~Qt.ItemIsEditable); self.area_line_table.setItem(r,c,item)
        self.area_line_table.blockSignals(False)
        if self.area_lines:
            row = max(0, min(current if current is not None and current >= 0 else 0, len(self.area_lines)-1))
            self.area_line_table.setCurrentCell(row,0); self.area_line_table.selectRow(row); self.load_area_line(row)
        else:
            self.area_line_detail_group.setEnabled(False)

    def add_area_line(self):
        self.area_lines.append({
            "show": True, "axis": self.current_area_line_axis(),
            "x1":"", "y1":"", "x2":"", "y2":"",
            "color":"#000000", "color_mode":"solid", "gradient_start":"#000000", "gradient_end":"#FFFFFF",
            "gradient_stops":[{"position":0.0,"color":"#000000"},{"position":100.0,"color":"#FFFFFF"}], "gradient_direction":"Start → End",
            "style":"Solid", "width":1.5, "gap":3.0,
            "break_on":False, "break_start":40.0, "break_end":60.0,
        })
        self.refresh_area_line_table(len(self.area_lines)-1)
        self.area_x1_edit.setFocus()

    def remove_area_line(self):
        row=self.area_line_table.currentRow()
        if 0 <= row < len(self.area_lines):
            del self.area_lines[row]
            self.refresh_area_line_table(min(row, len(self.area_lines)-1))

    def on_area_line_row_changed(self, row, _col, _prev_row, _prev_col):
        self.load_area_line(row)

    def load_area_line(self, row):
        valid=0 <= row < len(self.area_lines); self.area_line_detail_group.setEnabled(valid)
        if not valid: return
        d=self.area_lines[row]; self._updating_area_line_details=True
        (self.area_line_y2_radio if d.get("axis")=="Y2" and self.y2_on_radio.isChecked() else self.area_line_y1_radio).setChecked(True)
        self.area_line_show_on.setChecked(d.get("show",True)); self.area_line_show_off.setChecked(not d.get("show",True))
        self.area_x1_edit.setText(str(d.get("x1",""))); self.area_y1_edit.setText(str(d.get("y1",""))); self.area_x2_edit.setText(str(d.get("x2",""))); self.area_y2_edit.setText(str(d.get("y2","")))
        self.area_line_style_combo.setCurrentText(d.get("style","Solid")); self.area_line_width_spin.setValue(float(d.get("width",1.5))); self.area_line_gap_spin.setValue(float(d.get("gap",3.0)))
        self.area_line_color=d.get("color","#000000"); self._update_area_line_color_button(d)
        self.area_break_on.setChecked(d.get("break_on",False)); self.area_break_off.setChecked(not d.get("break_on",False)); self.area_break_start_spin.setValue(float(d.get("break_start",40))); self.area_break_end_spin.setValue(float(d.get("break_end",60)))
        self.update_area_line_option_states(); self._updating_area_line_details=False

    def update_area_line_option_states(self, *_args):
        if not hasattr(self,"area_line_gap_spin"): return
        self.area_line_gap_spin.setEnabled(self.area_line_style_combo.currentText() in {"Dashed","Dotted","Dash-dot"})
        br=self.area_break_on.isChecked(); self.area_break_start_spin.setEnabled(br); self.area_break_end_spin.setEnabled(br)

    def save_current_area_line(self, *_args):
        if self._updating_area_line_details: return
        row=self.area_line_table.currentRow()
        if not (0 <= row < len(self.area_lines)): return
        d=self.area_lines[row]
        d.update({
            "show":self.area_line_show_on.isChecked(), "axis":self.current_area_line_axis(),
            "x1":self.area_x1_edit.text().strip(), "y1":self.area_y1_edit.text().strip(), "x2":self.area_x2_edit.text().strip(), "y2":self.area_y2_edit.text().strip(),
            "style":self.area_line_style_combo.currentText(), "width":float(self.area_line_width_spin.value()), "gap":float(self.area_line_gap_spin.value()),
            "break_on":self.area_break_on.isChecked(), "break_start":float(self.area_break_start_spin.value()), "break_end":float(self.area_break_end_spin.value()),
        })
        self.update_area_line_option_states()
        # summary only; do not reload controls
        self.area_line_table.blockSignals(True)
        vals=[d["axis"],d["x1"],d["y1"],d["x2"],d["y2"],d["style"]]
        for c,v in enumerate(vals):
            it=self.area_line_table.item(row,c) or QTableWidgetItem(); it.setText(str(v)); it.setFlags(it.flags() & ~Qt.ItemIsEditable); self.area_line_table.setItem(row,c,it)
        self.area_line_table.blockSignals(False)

    def _update_area_line_color_button(self, setting):
        if setting.get("color_mode", "solid") == "gradient":
            stops = normalize_gradient_stops(
                setting.get("gradient_stops"),
                setting.get("gradient_start", "#000000"),
                setting.get("gradient_end", "#FFFFFF"),
            )
            self._set_gradient_stops_button(
                self.area_line_color_btn, stops, "Gradient",
                setting.get("gradient_direction", "Start → End")
            )
        else:
            self._set_color_button(self.area_line_color_btn, setting.get("color", "#000000"))

    def choose_area_line_color(self):
        row = self.area_line_table.currentRow()
        if not (0 <= row < len(self.area_lines)):
            return
        d = self.area_lines[row]
        spec = {
            "mode": d.get("color_mode", "solid"),
            "color": d.get("color", "#000000"),
            "start_color": d.get("gradient_start", d.get("color", "#000000")),
            "end_color": d.get("gradient_end", "#FFFFFF"),
            "stops": d.get("gradient_stops"),
            "direction": d.get("gradient_direction", "Start → End"),
        }
        dialog = GradientColorDialog(self, "Area line color", spec, LINE_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        d["color_mode"] = result["mode"]
        d["color"] = result["color"]
        d["gradient_start"] = result["start_color"]
        d["gradient_end"] = result["end_color"]
        d["gradient_stops"] = result["stops"]
        d["gradient_direction"] = result["direction"]
        self.area_line_color = d["color"]
        self._update_area_line_color_button(d)

    def refresh_area_region_table(self, select_row=None):
        if not hasattr(self,"area_region_table"): return
        current=self.area_region_table.currentRow() if select_row is None else select_row
        self.area_region_table.blockSignals(True); self.area_region_table.setRowCount(len(self.area_regions))
        for r,d in enumerate(self.area_regions):
            vals=[d.get("axis","Y"),d.get("x_min",""),d.get("x_max",""),d.get("y_min",""),d.get("y_max","")]
            for c,v in enumerate(vals):
                item=QTableWidgetItem(str(v)); item.setFlags(item.flags() & ~Qt.ItemIsEditable); self.area_region_table.setItem(r,c,item)
        self.area_region_table.blockSignals(False)
        if self.area_regions:
            row=max(0,min(current if current is not None and current>=0 else 0,len(self.area_regions)-1)); self.area_region_table.setCurrentCell(row,0); self.area_region_table.selectRow(row); self.load_area_region(row)
        else: self.area_region_detail_group.setEnabled(False)

    def add_area_region(self):
        self.area_regions.append({
            "show":True,"axis":self.current_area_region_axis(),"x_min":"","x_max":"","y_min":"","y_max":"",
            "fill_color":"#D9D9D9", "fill_mode":"solid", "fill_start_color":"#D9D9D9", "fill_end_color":"#FFFFFF",
            "fill_stops":[{"position":0.0,"color":"#D9D9D9"},{"position":100.0,"color":"#FFFFFF"}], "fill_direction":"Left → Right",
            "alpha":0.3,"border_style":"None","border_color":"#000000","border_width":1.5,"border_gap":3.0,
        })
        self.refresh_area_region_table(len(self.area_regions)-1); self.area_rxmin_edit.setFocus()

    def remove_area_region(self):
        row=self.area_region_table.currentRow()
        if 0 <= row < len(self.area_regions): del self.area_regions[row]; self.refresh_area_region_table(min(row,len(self.area_regions)-1))

    def on_area_region_row_changed(self,row,_col,_prev_row,_prev_col): self.load_area_region(row)

    def load_area_region(self,row):
        valid=0 <= row < len(self.area_regions); self.area_region_detail_group.setEnabled(valid)
        if not valid: return
        d=self.area_regions[row]; self._updating_area_region_details=True
        (self.area_region_y2_radio if d.get("axis")=="Y2" and self.y2_on_radio.isChecked() else self.area_region_y1_radio).setChecked(True)
        self.area_region_show_on.setChecked(d.get("show",True)); self.area_region_show_off.setChecked(not d.get("show",True))
        self.area_rxmin_edit.setText(str(d.get("x_min",""))); self.area_rxmax_edit.setText(str(d.get("x_max",""))); self.area_rymin_edit.setText(str(d.get("y_min",""))); self.area_rymax_edit.setText(str(d.get("y_max","")))
        self.area_fill_color=d.get("fill_color","#D9D9D9"); self._update_area_fill_button(d); self.area_alpha_spin.setValue(float(d.get("alpha",0.3)))
        self.area_border_style_combo.setCurrentText(d.get("border_style","None")); self.area_border_color=d.get("border_color","#000000"); self._set_color_button(self.area_border_btn,self.area_border_color); self.area_border_width_spin.setValue(float(d.get("border_width",1.5))); self.area_border_gap_spin.setValue(float(d.get("border_gap",3.0)))
        self.update_area_region_option_states(); self._updating_area_region_details=False

    def update_area_region_option_states(self,*_args):
        if not hasattr(self,"area_border_style_combo"): return
        style=self.area_border_style_combo.currentText(); has_border=style!="None"
        self.area_border_btn.setEnabled(has_border); self.area_border_width_spin.setEnabled(has_border); self.area_border_gap_spin.setEnabled(style in {"Dashed","Dotted","Dash-dot"})

    def save_current_area_region(self,*_args):
        if self._updating_area_region_details: return
        row=self.area_region_table.currentRow()
        if not (0 <= row < len(self.area_regions)): return
        d=self.area_regions[row]
        d.update({"show":self.area_region_show_on.isChecked(),"axis":self.current_area_region_axis(),"x_min":self.area_rxmin_edit.text().strip(),"x_max":self.area_rxmax_edit.text().strip(),"y_min":self.area_rymin_edit.text().strip(),"y_max":self.area_rymax_edit.text().strip(),"alpha":float(self.area_alpha_spin.value()),"border_style":self.area_border_style_combo.currentText(),"border_width":float(self.area_border_width_spin.value()),"border_gap":float(self.area_border_gap_spin.value())})
        self.update_area_region_option_states(); self.area_region_table.blockSignals(True)
        vals=[d["axis"],d["x_min"],d["x_max"],d["y_min"],d["y_max"]]
        for c,v in enumerate(vals):
            it=self.area_region_table.item(row,c) or QTableWidgetItem(); it.setText(str(v)); it.setFlags(it.flags() & ~Qt.ItemIsEditable); self.area_region_table.setItem(row,c,it)
        self.area_region_table.blockSignals(False)

    def _update_area_fill_button(self, setting):
        if setting.get("fill_mode", "solid") == "gradient":
            direction = setting.get("fill_direction", "Left → Right")
            stops = normalize_gradient_stops(
                setting.get("fill_stops"),
                setting.get("fill_start_color", "#D9D9D9"),
                setting.get("fill_end_color", "#FFFFFF"),
            )
            self._set_gradient_stops_button(
                self.area_fill_btn, stops, "Gradient", direction
            )
        else:
            self._set_color_button(self.area_fill_btn, setting.get("fill_color", "#D9D9D9"))

    def choose_area_fill_color(self):
        row = self.area_region_table.currentRow()
        if not (0 <= row < len(self.area_regions)):
            return
        d = self.area_regions[row]
        spec = {
            "mode": d.get("fill_mode", "solid"),
            "color": d.get("fill_color", "#D9D9D9"),
            "start_color": d.get("fill_start_color", d.get("fill_color", "#D9D9D9")),
            "end_color": d.get("fill_end_color", "#FFFFFF"),
            "stops": d.get("fill_stops"),
            "direction": d.get("fill_direction", "Left → Right"),
        }
        dialog = GradientColorDialog(self, "Area fill color", spec, AREA_GRADIENT_DIRECTIONS)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        d["fill_mode"] = result["mode"]
        d["fill_color"] = result["color"]
        d["fill_start_color"] = result["start_color"]
        d["fill_end_color"] = result["end_color"]
        d["fill_stops"] = result["stops"]
        d["fill_direction"] = result["direction"]
        self.area_fill_color = d["fill_color"]
        self._update_area_fill_button(d)

    def choose_area_border_color(self):
        row=self.area_region_table.currentRow()
        if not (0 <= row < len(self.area_regions)): return
        color=QColorDialog.getColor(QtGui.QColor(self.area_regions[row].get("border_color","#000000")),self,"Area border color")
        if color.isValid(): self.area_regions[row]["border_color"]=color.name(); self.area_border_color=color.name(); self._set_color_button(self.area_border_btn,color.name())

    def get_area_settings(self):
        self.save_current_area_line(); self.save_current_area_region()
        lines=[]; regions=[]; y2_on=self.y2_on_radio.isChecked()
        for i,d in enumerate(self.area_lines,1):
            if not d.get("show",True): continue
            axis=d.get("axis","Y")
            if axis=="Y2" and not y2_on: raise ValueError(f"Area Line {i}가 Y2를 사용하지만 Y2 axis가 Off입니다.")
            vals={k:self.parse_required_float_text(d.get(k,""),f"Area Line {i} {k}") for k in ["x1","y1","x2","y2"]}
            b1=float(d.get("break_start",40)); b2=float(d.get("break_end",60))
            if d.get("break_on",False) and not (0 <= b1 < b2 <= 100): raise ValueError(f"Area Line {i} break 범위는 0 ≤ start < end ≤ 100 이어야 합니다.")
            lines.append({**d,**vals,"axis":axis,"break_start":b1,"break_end":b2})
        for i,d in enumerate(self.area_regions,1):
            if not d.get("show",True): continue
            axis=d.get("axis","Y")
            if axis=="Y2" and not y2_on: raise ValueError(f"Area Region {i}가 Y2를 사용하지만 Y2 axis가 Off입니다.")
            vals={k:self.parse_required_float_text(d.get(k,""),f"Area Region {i} {k}") for k in ["x_min","x_max","y_min","y_max"]}
            if vals["x_min"] >= vals["x_max"]: raise ValueError(f"Area Region {i}: X min은 X max보다 작아야 합니다.")
            if vals["y_min"] >= vals["y_max"]: raise ValueError(f"Area Region {i}: Y min은 Y max보다 작아야 합니다.")
            regions.append({**d,**vals,"axis":axis})
        return lines,regions

    # =========================================================================
    # 숫자 입력 읽기
    # =========================================================================

    @staticmethod
    def parse_optional_float(line_edit, field_name):
        """빈칸은 None, 입력값은 float로 반환한다."""

        text = line_edit.text().strip()

        if text == "":
            return None

        try:
            power = re.fullmatch(r"10\s*(?:\^|\*\*)\s*([+-]?\d+(?:\.\d+)?)", text)
            value = 10.0 ** float(power.group(1)) if power else float(text)
            if not np.isfinite(value):
                raise ValueError("Value must be finite")
            return value
        except (ValueError, OverflowError) as error:
            raise ValueError(
                f"{field_name}에는 유한한 숫자(예: 1e3 또는 10^3)를 입력하거나 빈칸으로 두세요."
            ) from error

    def parse_optional_positive_float(self, line_edit, field_name):
        """빈칸은 None, 값이 있으면 0보다 큰 float로 반환한다."""
        value = self.parse_optional_float(line_edit, field_name)
        if value is not None and value <= 0:
            raise ValueError(f"{field_name}은 0보다 커야 합니다.")
        return value

    def parse_log_tick_values(self, line_edit, field_name):
        text = line_edit.text().strip()
        if not text:
            return None
        values = []
        for token in re.split(r"[,;\s]+", text):
            value = self.parse_optional_float(QLineEdit(token), field_name)
            if value is None or value <= 0:
                raise ValueError(f"{field_name}: 눈금 값은 0보다 큰 유한한 숫자여야 합니다.")
            values.append(value)
        return sorted(set(values))

    # =========================================================================
    # 그래프 생성
    # =========================================================================

    def get_element_bounds(self, points, lines, regions):
        """Return coordinate bounds for a graph made only from Elements."""
        bounds = {}
        for item in points:
            if item.get("placement") == "coordinate":
                bounds.setdefault(item.get("axis", "Y"), []).append((item["x"], item["y"]))
        for item in lines:
            bounds.setdefault(item.get("axis", "Y"), []).extend(
                [(item["x1"], item["y1"]), (item["x2"], item["y2"])])
        for item in regions:
            bounds.setdefault(item.get("axis", "Y"), []).extend(
                [(item["x_min"], item["y_min"]), (item["x_max"], item["y_max"])])
        return bounds

    def plot_graph(self):
        self._plot_succeeded = False
        file_name=self.file_edit.text().strip(); sheet_name=self.sheet_combo.currentText(); header_row=self.header_spin.value(); x_data=self.x_combo.currentText()
        graph_title=self.graph_title_edit.text().strip(); x_axis_label=self.x_axis_edit.text().strip(); y_axis_label=self.y_axis_edit.text().strip()
        self.sync_y2_from_data_table()
        y2_on=self.y2_on_radio.isChecked(); y2_axis_label=self.y2_axis_edit.text().strip() if y2_on else ""
        grid_on=self.grid_on_radio.isChecked(); top_spine_on=self.top_spine_radio.isChecked(); right_spine_on=self.right_spine_radio.isChecked()
        legend_on=self.legend_show_on_radio.isChecked(); legend_frame_on=self.legend_frame_on_radio.isChecked(); legend_location=self.legend_position_combo.currentText()
        error_line_width=float(self.error_line_width_spin.value()); error_cap_width=float(self.error_cap_width_spin.value()); error_cap_on=self.error_cap_on_radio.isChecked(); error_cap_size=float(self.error_cap_size_spin.value())
        axis_line_width=float(self.axis_line_width_spin.value()); axis_font_family=self.axis_font_combo.currentText().strip(); axis_font_family=None if axis_font_family=="Default" else axis_font_family
        tick_mode=self.tick_mode_combo.currentText(); tick_width=axis_line_width; tick_length=cm_to_points(self.tick_length_spin.value()); minor_ticks_on=self.minor_tick_combo.currentText()=="On"
        x_decimals = None if self.x_decimals_spin.value() < 0 else int(self.x_decimals_spin.value())
        y_decimals = None if self.y_decimals_spin.value() < 0 else int(self.y_decimals_spin.value())
        y2_decimals = (None if self.y2_decimals_spin.value() < 0 else int(self.y2_decimals_spin.value())) if y2_on else None
        x_log_on = self.x_log_on_radio.isChecked() and self.x_log_widget.isEnabled()
        y_log_on = self.y_log_on_radio.isChecked()
        y2_log_on = self.y2_log_on_radio.isChecked() and y2_on

        try:
            x_min=self.parse_optional_float(self.x_min_edit,"X min"); x_max=self.parse_optional_float(self.x_max_edit,"X max")
            y_min=self.parse_optional_float(self.y_min_edit,"Y min"); y_max=self.parse_optional_float(self.y_max_edit,"Y max")
            y2_min=self.parse_optional_float(self.y2_min_edit,"Y2 min") if y2_on else None; y2_max=self.parse_optional_float(self.y2_max_edit,"Y2 max") if y2_on else None
            origin_x=self.parse_optional_float(self.origin_x_edit,"Origin X"); origin_y=self.parse_optional_float(self.origin_y_edit,"Origin Y")
            major_x_step=None if x_log_on else self.parse_optional_positive_float(self.axis_x_major_step_edit,"X step"); major_y_step=None if y_log_on else self.parse_optional_positive_float(self.axis_y_major_step_edit,"Y step")
            major_y2_step=self.parse_optional_positive_float(self.axis_y2_major_step_edit,"Y2 step") if y2_on and not y2_log_on else None
            x_log_tick_values = self.parse_log_tick_values(self.axis_x_log_values_edit, "X tick values") if x_log_on else None
            y_log_tick_values = self.parse_log_tick_values(self.axis_y_log_values_edit, "Y1 tick values") if y_log_on else None
            y2_log_tick_values = self.parse_log_tick_values(self.axis_y2_log_values_edit, "Y2 tick values") if y2_log_on else None
            if tick_mode=="Custom" and minor_ticks_on:
                minor_x_step=None if x_log_on else self.parse_optional_positive_float(self.axis_x_minor_step_edit,"Minor X step"); minor_y_step=None if y_log_on else self.parse_optional_positive_float(self.axis_y_minor_step_edit,"Minor Y step"); minor_y2_step=self.parse_optional_positive_float(self.axis_y2_minor_step_edit,"Minor Y2 step") if y2_on and not y2_log_on else None
            else: minor_x_step=minor_y_step=minor_y2_step=None
        except ValueError as error: self.show_error(error); return

        checks=[(x_min,x_max,"X"),(y_min,y_max,"Y"),(y2_min,y2_max,"Y2")]
        for lo,hi,name in checks:
            if lo is not None and hi is not None and lo>=hi: self.show_error(f"{name} min은 {name} max보다 작아야 합니다."); return
        for minor,major,name in [(minor_x_step,major_x_step,"X"),(minor_y_step,major_y_step,"Y"),(minor_y2_step,major_y2_step,"Y2")]:
            if minor is not None and major is not None and minor>=major: self.show_error(f"Minor {name} step은 {name} step보다 작아야 합니다."); return

        y_data,legend_labels=self.get_selected_y_data()
        if y_data:
            if not file_name: self.show_error("Excel 또는 CSV 파일을 선택하세요."); return
            if not sheet_name: self.show_error("시트를 선택하세요."); return
            if not x_data: self.show_error("X 데이터를 선택하세요."); return

        line_settings=self.get_line_settings(y_data); line_order=self.get_line_order(y_data)

        try:
            design_settings=self.get_design_settings(); text_styles=self.get_text_styles(); error_label_settings=self.get_error_label_settings(y_data); point_settings=self.get_point_settings(); area_lines,area_regions=self.get_area_settings()
            data_dict=load_datasets(file_name=file_name,sheet_name=sheet_name,header_row=header_row,x_data=x_data,y_data=y_data,legend_labels=legend_labels,series_x_data=self.get_series_x_data()) if y_data else {}
            element_bounds = self.get_element_bounds(point_settings, area_lines, area_regions) if not y_data else None

            # Remove prior twinx axes before creating a fresh secondary axis.
            for extra_ax in list(self.figure.axes[1:]): extra_ax.remove()
            self.ax2=None

            self.ax2=draw_graph(
                ax=self.ax,data_dict=data_dict,graph_title=graph_title,x_axis_label=x_axis_label,y_axis_label=y_axis_label,y2_on=y2_on,y2_axis_label=y2_axis_label,
                grid_on=grid_on,x_min=x_min,x_max=x_max,y_min=y_min,y_max=y_max,y2_min=y2_min,y2_max=y2_max,origin_x=origin_x,origin_y=origin_y,
                top_spine_on=top_spine_on,right_spine_on=right_spine_on,legend_on=legend_on,legend_frame_on=legend_frame_on,legend_location=legend_location,
                error_label_settings=error_label_settings,error_line_width=error_line_width,error_cap_width=error_cap_width,error_cap_on=error_cap_on,error_cap_size=error_cap_size,
                line_settings=line_settings,line_order=line_order,point_settings=point_settings,area_lines=area_lines,area_regions=area_regions,
                axis_line_width=axis_line_width,axis_font_family=axis_font_family,text_styles=text_styles,text_spacing=design_settings["text_spacing"],
                major_x_step=major_x_step,major_y_step=major_y_step,major_y2_step=major_y2_step,
                x_decimals=x_decimals,y_decimals=y_decimals,y2_decimals=y2_decimals,
                x_log_on=x_log_on,y_log_on=y_log_on,y2_log_on=y2_log_on,
                x_log_tick_values=x_log_tick_values,y_log_tick_values=y_log_tick_values,y2_log_tick_values=y2_log_tick_values,
                element_bounds=element_bounds,
                tick_mode=tick_mode,tick_width=tick_width,tick_length=tick_length,
                minor_ticks_on=minor_ticks_on,minor_x_step=minor_x_step,minor_y_step=minor_y_step,minor_y2_step=minor_y2_step,
            )
            self.apply_design_settings(design_settings); self.canvas.draw_idle(); self.status_label.setText(f"Plotted {len(data_dict)} dataset(s)"); self.mark_project_dirty()
            self._plot_succeeded = True
        except Exception as error: self.show_error(error)

    # =========================================================================
    # 오류 창
    # =========================================================================

    def show_error(self, error):

        QMessageBox.critical(
            self,
            "Error",
            str(error),
        )

        self.status_label.setText(
            f"Error: {error}"
        )


# =============================================================================
# 시작 Launcher
# =============================================================================

class ProjectLauncher(QDialog):
    """프로그램 시작 시 New/Open/Recent project를 선택하는 간단한 Launcher."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mode = None
        self.project_path = None
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(520, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)

        title = QLabel(APP_DISPLAY_NAME)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        layout.addWidget(title)

        subtitle = QLabel("made by Beomjun Choi.")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #666666;")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(8)

        new_button = QPushButton("New Project")
        open_button = QPushButton("Open Project")
        new_button.setMinimumHeight(42)
        open_button.setMinimumHeight(42)
        new_button.clicked.connect(self.choose_new)
        open_button.clicked.connect(self.choose_open)
        layout.addWidget(new_button)
        layout.addWidget(open_button)

        layout.addSpacing(10)
        recent_label = QLabel("Recent Projects")
        recent_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(recent_label)

        self.recent_list = QListWidget()
        self.recent_list.setAlternatingRowColors(True)
        self.recent_list.itemDoubleClicked.connect(self.open_recent_item)
        self.recent_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.recent_list.customContextMenuRequested.connect(
            self.show_recent_context_menu
        )
        layout.addWidget(self.recent_list, 1)
        self.populate_recent()

        hint = QLabel("Double-click to open. Right-click to favorite or remove.")
        hint.setStyleSheet("color: #777777;")
        layout.addWidget(hint)

    def populate_recent(self):
        self.recent_list.clear()
        recent = get_recent_projects()
        favorites = get_favorite_projects()
        favorite_set = set(favorites)
        ordered = [path for path in favorites if path in recent]
        ordered.extend(path for path in recent if path not in favorite_set)
        for path in ordered:
            prefix = "★ " if path in favorite_set else ""
            item = QListWidgetItem(prefix + Path(path).name)
            item.setToolTip(path)
            item.setData(Qt.UserRole, path)
            self.recent_list.addItem(item)
        if self.recent_list.count() == 0:
            item = QListWidgetItem("No recent projects")
            item.setFlags(Qt.NoItemFlags)
            self.recent_list.addItem(item)

    def show_recent_context_menu(self, position):
        item = self.recent_list.itemAt(position)
        if item is None:
            return
        path = item.data(Qt.UserRole)
        if not path:
            return

        is_favorite = path in set(get_favorite_projects())
        menu = QtWidgets.QMenu(self.recent_list)
        favorite_action = menu.addAction(
            "Remove from Favorites" if is_favorite else "Add to Favorites"
        )
        menu.addSeparator()
        remove_action = menu.addAction("Remove from Recent Projects")
        selected = menu.exec(self.recent_list.viewport().mapToGlobal(position))
        if selected == favorite_action:
            set_project_favorite(path, not is_favorite)
            self.populate_recent()
        elif selected == remove_action:
            # This removes only the launcher history entry, never the .cbj file.
            remove_recent_project(path)
            self.populate_recent()

    def choose_new(self):
        self.mode = "new"
        self.project_path = None
        self.accept()

    def choose_open(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Open Graph Maker project",
            "",
            "CBJ Project (*.cbj)",
        )
        if not file_name:
            return
        self.mode = "open"
        self.project_path = file_name
        self.accept()

    def open_recent_item(self, item):
        path = item.data(Qt.UserRole)
        if not path:
            return
        if not Path(path).exists():
            QMessageBox.warning(self, "Project not found", "The selected recent project no longer exists.")
            self.populate_recent()
            return
        self.mode = "open"
        self.project_path = path
        self.accept()


# =============================================================================
# 실행
# =============================================================================

def main():
    # 이미 QApplication이 있으면 재사용한다. Spyder/Qt 환경에서 singleton 충돌 방지.
    app = QApplication.instance()
    new_app = app is None
    if new_app:
        app = QApplication(sys.argv)

    launcher = ProjectLauncher()
    if launcher.exec() != QDialog.Accepted:
        if new_app:
            return None
        return None

    window = GraphMaker()
    windows = getattr(app, "_graphmaker_windows", [])
    windows.append(window)
    app._graphmaker_windows = windows
    if launcher.mode == "open" and launcher.project_path:
        if not window.load_project(launcher.project_path):
            # 열기에 실패해도 빈 프로젝트 창은 남겨 사용자가 다시 선택할 수 있게 한다.
            window.status_label.setText("Project open failed - new project ready")
    window.show()

    if new_app:
        sys.exit(app.exec())
    return window




# =============================================================================
# Standalone integration bridge
# =============================================================================
# The extension was originally implemented as a module layered on top of
# Graph_maker_beta.py. In this standalone build the base implementation above
# is the current module itself. Register the current module under the legacy
# module names so the extension can reuse the exact same code without requiring
# a second .py file beside this one.
import sys as _graph_maker_sys
_graph_maker_sys.modules["Graph_maker_beta"] = _graph_maker_sys.modules[__name__]
_graph_maker_sys.modules["Graph_maker_beta_recent"] = _graph_maker_sys.modules[__name__]

# =============================================================================
# Integrated Line / Bar / Area v3.13 extension
# =============================================================================
"""
Graph Maker - Integrated Line / Bar / Area Extension v3.13
================================================

Place this file in the same folder as either:
    Graph_maker_beta_recent.py
or:
    Graph_maker_beta.py

Run this file instead of the original Graph Maker file.
The original source file is not modified.

Main additions
--------------
- Ribbon tab renamed from "Line" to "Line / Bar"
- Data-series list replaced by a draggable No / Data / Type table
- Table order controls both front/back plot priority and bar left-to-right order
- Per-series plot types: Line, Scatter, Bar, Bar-Overlay, Bar-Stacked
- Per-series bar geometry controls shown only for selected bar series
- Per-bar width plus group-level left/right gaps with automatic edge disabling
- Per-bar face solid/gradient, edge, opacity, and configurable patterns
- Bar face gradients support horizontal, vertical, diagonal, and radial directions
- Pattern types: dots, hatch, cross hatch, horizontal, vertical, and grid
- Custom patterns are rendered as per-bar RGBA textures, so they cannot extend beyond the bar
- Dot grids are centred left/right; edge dots may be symmetrically clipped
- Tick settings include a master On / Off control (default: On)
- Legend bar samples use the same custom face, pattern color, spacing, size, angle, and thickness as the plotted bars
- The GUI preview automatically fits the available window while preserving the absolute export canvas size and aspect ratio
- Legend item spacing, symbol-text spacing, and symbol width/height are independently adjustable
- Legend layout controls are shown in a dedicated visible group on the Legend page
- Legend symbols and labels are vertically centre-aligned while preserving plot line/pattern sizes
- Dragged Line / Bar series order is stored and restored with .cbj projects
- Typography family, per-element font sizes, and bold states are stored and restored
- Legend frame width is adjustable and stored in .cbj projects
- Legend symbols and labels use true vertical centre alignment
- X axis type supports Auto / Numeric / Categorical data
- Categorical axes support category ordering, label rotation/alignment, and label thinning
- Area editor modes: Line-coordinate, Line-Equation, Region-coordinate, Region-Equation, Region-Data
- Equation input accepts forms such as x^2+1 and safely evaluates supported mathematical functions
- Equation/Data regions support Above / Below selection while retaining existing fill, gradient, opacity, and border styles
- Settings are stored in .cbj projects

Bar type rules
--------------
- Bar starts a new left-to-right bar slot.
- Bar-Overlay overlaps the current bar group with its own independent width.
- Bar-Stacked stacks in the current bar group.
- A Bar starts a new group; leading Overlay/Stacked entries form their own first group.
"""

import copy
import json
import math
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.image import BboxImage
from matplotlib.legend_handler import HandlerBase, HandlerLine2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.transforms import Bbox, TransformedBbox
from matplotlib.ticker import NullLocator


# -----------------------------------------------------------------------------
# Use the integrated base implementation defined above.
# -----------------------------------------------------------------------------
# This file is a standalone build: the extension classes below inherit the
# GraphMaker implementation already present in this same module.  No separate
# Graph_maker_beta*.py file is required.
base = sys.modules[__name__]


QtCore = base.QtCore
QtWidgets = base.QtWidgets
QtGui = base.QtGui
Qt = base.Qt
QApplication = base.QApplication
QDialog = base.QDialog
QMessageBox = base.QMessageBox
QComboBox = base.QComboBox
QTableWidgetItem = base.QTableWidgetItem
QHeaderView = base.QHeaderView
QColorDialog = base.QColorDialog

Signal = getattr(QtCore, "Signal", None) or getattr(QtCore, "pyqtSignal")


LEGEND_LOCATION_MAP = {
    "Top Left": "upper left",
    "Top Center": "upper center",
    "Top Right": "upper right",
    "Center Left": "center left",
    "Center": "center",
    "Center Right": "center right",
    "Bottom Left": "lower left",
    "Bottom Center": "lower center",
    "Bottom Right": "lower right",
}

LEGEND_OUTSIDE_POSITION_MAP = {
    "Above Graph": {"loc": "lower center", "bbox_to_anchor": (0.5, 1.02)},
    "Right of Graph": {"loc": "center left", "bbox_to_anchor": (1.02, 0.5)},
}

PLOT_TYPES = (
    "Line",
    "Bar",
    "Bar-Overlay",
    "Bar-Stacked",
    "Scatter",
)
BAR_TYPES = {"Bar", "Bar-Overlay", "Bar-Stacked"}
PATTERN_TYPES = (
    "None",
    "Dots",
    "Hatch",
    "Cross hatch (X)",
    "Horizontal",
    "Vertical",
    "Grid (+)",
)

# Bar textures and their legend swatches must use the same rasterisation scale.
# Keeping this shared avoids a visually different hatch thickness in the legend.
PATTERN_TEXTURE_SUPERSAMPLE = 4.0
# Antialias transition measured in final display pixels.  The previous code used
# a fixed 0.75 *texture* pixel, so changing supersampling changed the apparent
# hatch thickness.  Scale this value with the texture instead.
PATTERN_AA_DISPLAY_PX = 0.375


class BarLegendProxy:
    """Lightweight legend handle carrying the exact visual settings of one bar."""

    def __init__(
        self,
        setting: dict[str, Any],
        face_mode: str,
        face_color: str,
        edge_color: str,
        opacity: float,
        edge_width: float,
        label: str,
    ) -> None:
        self.setting = copy.deepcopy(setting)
        self.face_mode = face_mode
        self.face_color = face_color
        self.edge_color = edge_color
        self.opacity = float(opacity)
        self.edge_width = float(edge_width)
        self.label = label

    def get_label(self) -> str:
        return self.label


def _pattern_periodic_distance(values: np.ndarray, spacing: float) -> np.ndarray:
    """Distance to the nearest line/point of a periodic centre-anchored pattern."""
    spacing = max(1.0, float(spacing))
    return np.abs((values + spacing / 2.0) % spacing - spacing / 2.0)


def _pattern_coverage_texture(
    width: int,
    height: int,
    setting: dict[str, Any],
    dpi: float,
    scale: float,
    *,
    phase_mode: str = "center",
) -> np.ndarray:
    """Return pattern alpha coverage for both plotted bars and legend swatches.

    ``width`` / ``height`` are texture pixels and ``scale`` is texture pixels per
    final display pixel.  All user-facing dimensions (spacing, dot diameter and
    hatch thickness) are converted from points exactly once here.  Using this
    single renderer for the plot and legend prevents their hatch scale from
    drifting apart.

    ``phase_mode='center'`` anchors a representative motif at the rectangle
    centre: a dot for Dots, a centreline for Hatch/Horizontal/Vertical, and a
    crossing for Cross hatch/Grid.  This is also the legend policy.  It never
    rescales or alters pattern spacing, dot diameter, stroke thickness, angle,
    colour or opacity.  Those values are converted once above/below and shared
    verbatim by plot bars and legends.
    """
    pattern = setting.get("pattern", "None")
    if pattern == "None":
        return np.zeros((height, width), dtype=float)

    width = max(1, int(width))
    height = max(1, int(height))
    scale = max(0.01, float(scale))
    dpi = max(1.0, float(dpi))

    spacing_display_px = max(
        1.0,
        float(setting.get("pattern_spacing", 10.0)) * dpi / 72.0,
    )
    spacing = spacing_display_px * scale

    # Pixel-centre coordinates anchored at the centre of the texture.
    x = np.arange(width, dtype=float) + 0.5 - width / 2.0
    y = np.arange(height, dtype=float) + 0.5 - height / 2.0
    xx, yy = np.meshgrid(x, y)
    aa_edge = PATTERN_AA_DISPLAY_PX * scale

    if pattern == "Dots":
        diameter_pt = max(0.1, float(setting.get("dot_size", 2.5)))
        radius = 0.5 * diameter_pt * dpi / 72.0 * scale

        phase_x = 0.0
        phase_y = 0.0
        if phase_mode == "best":
            # A phase shift is cosmetic only; it keeps the exact dot scale while
            # avoiding a tiny legend swatch that accidentally shows just one
            # clipped row/column.
            candidates = (0.0, 0.5 * spacing)

            def count_centres(length: float, phase: float) -> int:
                lo = -0.5 * length - radius
                hi = 0.5 * length + radius
                k_min = math.ceil((lo + phase) / spacing)
                k_max = math.floor((hi + phase) / spacing)
                return max(0, int(k_max - k_min + 1))

            phase_x = max(candidates, key=lambda p: count_centres(width, p))
            phase_y = max(candidates, key=lambda p: count_centres(height, p))

        dx = _pattern_periodic_distance(xx + phase_x, spacing)
        dy = _pattern_periodic_distance(yy + phase_y, spacing)
        distance = np.sqrt(dx * dx + dy * dy)
        return np.clip(radius + aa_edge - distance, 0.0, 1.0)

    width_pt = max(0.1, float(setting.get("pattern_width", 1.5)))
    half_width = 0.5 * width_pt * dpi / 72.0 * scale
    angle = float(setting.get("pattern_angle", 45.0))

    if pattern == "Cross hatch (X)":
        angles = [angle, -angle]
    elif pattern == "Horizontal":
        angles = [0.0]
    elif pattern == "Vertical":
        angles = [90.0]
    elif pattern == "Grid (+)":
        angles = [0.0, 90.0]
    else:
        angles = [angle]

    coverage = np.zeros((height, width), dtype=float)
    for line_angle in angles:
        radians = math.radians(float(line_angle))
        normal_coordinate = -math.sin(radians) * xx + math.cos(radians) * yy
        phase = 0.0

        if phase_mode == "best":
            normal_min = float(np.nanmin(normal_coordinate))
            normal_max = float(np.nanmax(normal_coordinate))

            def visible_centres(candidate_phase: float) -> int:
                lo = normal_min - half_width
                hi = normal_max + half_width
                k_min = math.ceil((lo + candidate_phase) / spacing)
                k_max = math.floor((hi + candidate_phase) / spacing)
                return max(0, int(k_max - k_min + 1))

            candidates = (0.0, 0.5 * spacing)
            phase = max(candidates, key=visible_centres)

        distance = _pattern_periodic_distance(normal_coordinate + phase, spacing)
        line_coverage = np.clip(half_width + aa_edge - distance, 0.0, 1.0)
        coverage = np.maximum(coverage, line_coverage)

    return coverage


def _pattern_rgba_texture(
    width: int,
    height: int,
    setting: dict[str, Any],
    dpi: float,
    scale: float,
    color: str,
    opacity: float,
    *,
    phase_mode: str = "center",
) -> np.ndarray | None:
    """Create the standalone RGBA pattern overlay shared by bar and legend."""
    coverage = _pattern_coverage_texture(
        width,
        height,
        setting,
        dpi,
        scale,
        phase_mode=phase_mode,
    )
    if not np.any(coverage > 0.0):
        return None

    rgba = np.zeros((height, width, 4), dtype=float)
    resolved = np.asarray(to_rgba(color), dtype=float)
    alpha = max(0.0, min(1.0, float(opacity)))
    rgba[..., :3] = resolved[:3]
    rgba[..., 3] = resolved[3] * alpha * coverage
    return rgba


class BarPatternImage(AxesImage):
    """Pattern overlay regenerated from the bar's final display dimensions.

    Axes layout and canvas auto-fit may change after bars are created.  A static
    texture would then be stretched in data coordinates, changing its apparent
    spacing and size.  Rebuilding immediately before every draw keeps all
    physical point measurements identical to the legend renderer.
    """

    def __init__(self, axis, patch, setting, color, opacity, zorder):
        self._bar_patch = patch
        self._pattern_setting = copy.deepcopy(setting)
        self._pattern_color = color
        self._pattern_opacity = float(opacity)
        x0 = float(patch.get_x())
        x1 = x0 + float(patch.get_width())
        y0 = float(patch.get_y())
        y1 = y0 + float(patch.get_height())
        super().__init__(
            axis,
            origin="lower",
            interpolation="bilinear",
            extent=[min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)],
            zorder=zorder,
        )
        self.set_data(np.zeros((2, 2, 4), dtype=float))
        self.set_clip_path(patch)

    def draw(self, renderer):
        bbox = self._bar_patch.get_window_extent(renderer)
        width_px = max(1.0, abs(float(bbox.width)))
        height_px = max(1.0, abs(float(bbox.height)))
        supersample = PATTERN_TEXTURE_SUPERSAMPLE
        max_dimension = 1600
        texture_width = max(2, min(max_dimension, int(math.ceil(width_px * supersample))))
        texture_height = max(2, min(max_dimension, int(math.ceil(height_px * supersample))))
        actual_scale = min(
            texture_width / width_px,
            texture_height / height_px,
        )
        texture = _pattern_rgba_texture(
            texture_width,
            texture_height,
            self._pattern_setting,
            float(self.axes.figure.dpi),
            max(0.25, float(actual_scale)),
            self._pattern_color,
            self._pattern_opacity,
            phase_mode="center",
        )
        if texture is not None:
            self.set_data(texture)
        super().draw(renderer)


def _make_bar_legend_face_rgba(
    proxy: BarLegendProxy,
    width: int,
    height: int,
) -> np.ndarray:
    """Render only the bar face; pattern is a separate overlay like the plot."""
    opacity = max(0.0, min(1.0, float(proxy.opacity)))
    setting = proxy.setting

    if proxy.face_mode == "gradient":
        stops = base.normalize_gradient_stops(
            setting.get("gradient_stops"),
            setting.get("gradient_start", proxy.face_color),
            setting.get("gradient_end", proxy.face_color),
        )
        cmap = LinearSegmentedColormap.from_list("bar_legend_gradient", stops)
        field = base.gradient_field(
            setting.get("gradient_direction", "Bottom → Top"),
            height,
            width,
        )
        rgba = np.asarray(cmap(field), dtype=float)
        rgba[..., 3] *= opacity
        return rgba

    face_rgba = np.asarray(to_rgba(proxy.face_color), dtype=float)
    face_rgba[3] *= opacity
    rgba = np.empty((height, width, 4), dtype=float)
    rgba[...] = face_rgba
    return rgba


class BarLegendHandler(HandlerBase):
    """Legend handler that reproduces the custom bar texture instead of MPL hatch."""

    def create_artists(
        self,
        legend,
        orig_handle,
        xdescent,
        ydescent,
        width,
        height,
        fontsize,
        trans,
    ):
        x0 = -xdescent
        y0 = -ydescent
        display_bbox = TransformedBbox(
            Bbox.from_bounds(x0, y0, width, height),
            trans,
        )
        # Legend handler dimensions ultimately resolve to display pixels. Build
        # the face and pattern as separate layers, exactly like plotted bars.
        # Pattern geometry stays at its absolute plot size. Only its phase is
        # chosen so the representative motif passes through the swatch centre.
        # Handler ``width``/``height`` are point-like legend units. BboxImage
        # applies the figure's pt→px transform when it is finally drawn. Using
        # the pre-transform bbox size here made the texture too small and then
        # enlarged it by dpi/72 (1.3889× at 100 dpi), which enlarged dots,
        # strokes and spacing whenever the legend symbol was displayed.
        points_to_display = float(legend.figure.dpi) / 72.0
        width_px = max(1.0, abs(float(width)) * points_to_display)
        height_px = max(1.0, abs(float(height)) * points_to_display)
        supersample = PATTERN_TEXTURE_SUPERSAMPLE
        texture_width = max(3, int(math.ceil(width_px * supersample)))
        texture_height = max(3, int(math.ceil(height_px * supersample)))
        actual_scale = min(
            texture_width / width_px if width_px > 0.0 else supersample,
            texture_height / height_px if height_px > 0.0 else supersample,
        )

        face_image = BboxImage(
            display_bbox,
            origin="lower",
            interpolation="bilinear",
            zorder=1,
        )
        face_image.set_data(
            _make_bar_legend_face_rgba(
                orig_handle,
                texture_width,
                texture_height,
            )
        )

        artists = [face_image]
        setting = orig_handle.setting
        pattern_color = setting.get("pattern_color") or orig_handle.edge_color
        pattern_texture = _pattern_rgba_texture(
            texture_width,
            texture_height,
            setting,
            float(legend.figure.dpi),
            actual_scale,
            pattern_color,
            orig_handle.opacity,
            phase_mode="center",
        )
        if pattern_texture is not None:
            pattern_image = BboxImage(
                display_bbox,
                origin="lower",
                interpolation="bilinear",
                zorder=1.5,
            )
            pattern_image.set_data(pattern_texture)
            artists.append(pattern_image)

        border = Rectangle(
            (x0, y0),
            width,
            height,
            facecolor="none",
            edgecolor=orig_handle.edge_color,
            linewidth=orig_handle.edge_width,
            alpha=orig_handle.opacity,
            transform=trans,
            zorder=2,
        )
        artists.append(border)
        return artists


class CleanDashLegendHandler(HandlerLine2D):
    """Draw complete legend dash motifs without rescaling the line pattern."""

    @staticmethod
    def motif_width(handle) -> float:
        if not isinstance(handle, Line2D):
            return 0.0
        style_name = getattr(handle, "_graph_maker_style_name", "Solid")
        pattern = getattr(handle, "_dash_pattern", (0.0, None))[1]
        if not pattern:
            return 0.0
        lengths = [float(value) for value in pattern]
        if style_name == "Dashed" and len(lengths) >= 2:
            # dash - gap - dash
            return 2.0 * lengths[0] + lengths[1]
        if style_name == "Dotted" and len(lengths) >= 2:
            # dot - gap - dot - gap - dot
            return 3.0 * lengths[0] + 2.0 * lengths[1]
        if style_name == "Dash-dot" and len(lengths) >= 4:
            # dash - gap - dot - gap - dash
            return sum(lengths[:4]) + lengths[0]
        return 0.0

    def create_artists(
        self, legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans
    ):
        artists = super().create_artists(
            legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans
        )
        if not artists:
            return artists

        line = artists[0]
        motif_width = self.motif_width(orig_handle)
        if motif_width <= 0.0:
            return artists

        # The legend allocates at least this width in _rebuild_combo_legend.
        # Use exactly one complete motif and centre it inside that allocation.
        # Only the path length changes: linewidth, dash lengths, gaps, caps,
        # colour and marker styling remain copied from the plotted Line2D.
        draw_width = min(float(width), motif_width)
        x0 = -float(xdescent) + max(0.0, (float(width) - draw_width) / 2.0)
        x1 = x0 + draw_width
        xdata = np.asarray(line.get_xdata(), dtype=float)
        if xdata.size >= 3:
            line.set_xdata([x0, (x0 + x1) / 2.0, x1])
        else:
            line.set_xdata([x0, x1])
        return artists


class SeriesOrderTable(QtWidgets.QTableWidget):
    """Draggable series table with a small QListWidget compatibility layer."""

    currentRowChanged = Signal(int)
    orderChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(0, 3, parent)
        self.setHorizontalHeaderLabels(["No", "Data", "Type"])
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        # Do not use QTableWidget.InternalMove here.  Its source-side cleanup
        # deletes the original row after our manual move, which makes the dragged
        # series disappear.  A private MIME type and a custom QDrag are used
        # instead, so the table model never performs its own row deletion.
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DragDrop)
        self.setDragDropOverwriteMode(False)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumHeight(150)

        header = self.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)

        self.currentCellChanged.connect(self._emit_current_row)

    def _emit_current_row(self, current_row, _current_col, previous_row, _previous_col):
        if current_row != previous_row:
            self.currentRowChanged.emit(current_row)

    # QListWidget-like helpers used by the original GraphMaker methods.
    def count(self):
        return self.rowCount()

    def item(self, row, column=None):  # type: ignore[override]
        if column is None:
            column = 1
        return super().item(row, column)

    def currentItem(self):
        row = self.currentRow()
        return self.item(row) if row >= 0 else None

    def setCurrentRow(self, row):
        if 0 <= row < self.rowCount():
            self.setCurrentCell(row, 1)
            self.selectRow(row)
        else:
            self.clearSelection()
            self.setCurrentCell(-1, -1)

    def clear(self):  # Preserve headers.
        self.setRowCount(0)

    def _row_payload(self, row: int):
        payload = []
        for column in range(self.columnCount()):
            item = super().item(row, column)
            payload.append(item.clone() if item is not None else QTableWidgetItem(""))
        return payload

    def _renumber(self):
        for row in range(self.rowCount()):
            item = super().item(row, 0)
            if item is None:
                item = QTableWidgetItem()
                super().setItem(row, 0, item)
            item.setText(str(row + 1))
            item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)

    MIME_TYPE = "application/x-graph-maker-series-row"

    def startDrag(self, _supported_actions):
        """Start a row drag without invoking QTableWidget's model move logic."""
        source_row = self.currentRow()
        if source_row < 0:
            return

        mime = QtCore.QMimeData()
        mime.setData(self.MIME_TYPE, str(source_row).encode("ascii"))

        drag = QtGui.QDrag(self)
        drag.setMimeData(mime)

        # A row snapshot makes it clear which complete series is being moved.
        row_rect = self.visualRect(self.model().index(source_row, 0))
        for column in range(1, self.columnCount()):
            row_rect = row_rect.united(
                self.visualRect(self.model().index(source_row, column))
            )
        if row_rect.isValid():
            pixmap = self.viewport().grab(row_rect)
            drag.setPixmap(pixmap)
            drag.setHotSpot(QtCore.QPoint(12, max(1, pixmap.height() // 2)))

        exec_method = getattr(drag, "exec", None) or getattr(drag, "exec_", None)
        exec_method(Qt.MoveAction)

    def dragEnterEvent(self, event):
        if event.source() is self and event.mimeData().hasFormat(self.MIME_TYPE):
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.source() is self and event.mimeData().hasFormat(self.MIME_TYPE):
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Move one complete row using only the custom drag payload."""
        if event.source() is not self or not event.mimeData().hasFormat(self.MIME_TYPE):
            event.ignore()
            return

        try:
            raw = bytes(event.mimeData().data(self.MIME_TYPE)).decode("ascii")
            source_row = int(raw)
        except (TypeError, ValueError, UnicodeDecodeError):
            event.ignore()
            return

        if not 0 <= source_row < self.rowCount():
            event.ignore()
            return

        position = event.position().toPoint() if hasattr(event, "position") else event.pos()
        target_row = self.rowAt(position.y())
        indicator = self.dropIndicatorPosition()

        if (
            target_row < 0
            or indicator
            == QtWidgets.QAbstractItemView.DropIndicatorPosition.OnViewport
        ):
            insertion_index = self.rowCount()
        elif indicator == QtWidgets.QAbstractItemView.DropIndicatorPosition.BelowItem:
            insertion_index = target_row + 1
        else:
            # AboveItem and OnItem both insert before the indicated row.
            insertion_index = target_row

        # Convert the pre-removal insertion index to the post-removal table.
        if insertion_index > source_row:
            insertion_index -= 1
        insertion_index = max(0, min(insertion_index, self.rowCount() - 1))

        if insertion_index == source_row:
            event.setDropAction(Qt.MoveAction)
            event.accept()
            return

        payload = self._row_payload(source_row)
        previous_block = self.blockSignals(True)
        try:
            self.removeRow(source_row)
            insertion_index = max(0, min(insertion_index, self.rowCount()))
            self.insertRow(insertion_index)
            for column, item in enumerate(payload):
                super().setItem(insertion_index, column, item)
            self._renumber()
            self.setCurrentCell(insertion_index, 1)
            self.selectRow(insertion_index)
        finally:
            self.blockSignals(previous_block)

        event.setDropAction(Qt.MoveAction)
        event.accept()
        self.currentRowChanged.emit(insertion_index)
        self.orderChanged.emit()



class FitToWindowFigureCanvas(base.FigureCanvasQTAgg):
    """Matplotlib preview that scales visually without changing figure inches.

    The preview can also draw editor-only centimetre rulers and physical-region
    guides.  These guides are painted by Qt *after* the Matplotlib image is
    rendered, so they are never part of the Figure and therefore never appear
    in SVG/PNG/PDF exports.
    """

    def __init__(self, figure, parent=None):
        super().__init__(figure)
        if parent is not None:
            self.setParent(parent)

        policy_enum = getattr(QtWidgets.QSizePolicy, "Policy", QtWidgets.QSizePolicy)
        self.setSizePolicy(policy_enum.Ignored, policy_enum.Ignored)
        self.setMinimumSize(80, 80)
        self.setAutoFillBackground(True)
        self._fit_preview_image = None
        self._fit_preview_margin = 6.0
        self._base_preview_dpi = max(72.0, float(figure.dpi))
        self._preview_dpi_cap = 360.0
        self._resize_render_timer = QtCore.QTimer(self)
        self._resize_render_timer.setSingleShot(True)
        self._resize_render_timer.setInterval(120)
        self._resize_render_timer.timeout.connect(self.draw_idle)

        # Preview-only layout aids. They do not modify the Matplotlib Figure.
        self._layout_guides_enabled = True
        self._layout_geometry_provider = None
        self._ruler_size = 28.0
        self._last_target_rect = None

    def sizeHint(self):
        # Do not report the physical figure pixel dimensions to the Qt layout.
        # A moderate hint lets the splitter allocate the available GUI area.
        return QtCore.QSize(800, 520)

    def minimumSizeHint(self):
        return QtCore.QSize(80, 80)

    def set_layout_guides_enabled(self, enabled):
        self._layout_guides_enabled = bool(enabled)
        self.update()

    def set_layout_geometry_provider(self, provider):
        """Set a callable returning the last-applied physical layout in cm."""
        self._layout_geometry_provider = provider if callable(provider) else None
        self.update()

    def _layout_geometry(self):
        if not callable(self._layout_geometry_provider):
            return None
        try:
            geometry = self._layout_geometry_provider()
            if not isinstance(geometry, dict):
                return None
            if float(geometry.get("canvas_width_cm", 0.0)) <= 0.0:
                return None
            if float(geometry.get("canvas_height_cm", 0.0)) <= 0.0:
                return None
            return geometry
        except Exception:
            return None

    def resizeEvent(self, event):
        # Intentionally do not call FigureCanvasQT.resizeEvent(): that method
        # converts the widget pixel size back into figure inches.
        event.accept()
        self.update()
        self._resize_render_timer.start()

    def _canvas_summary_layout(self, geometry=None):
        geometry = geometry if geometry is not None else self._layout_geometry() or {}
        width_cm, height_cm = geometry.get("graph_body_size_cm", (
            geometry.get("canvas_width_cm", 0.0), geometry.get("canvas_height_cm", 0.0)))
        lines = ("Total Canvas Size (excluding legend)", f"Width: {width_cm:.3f} cm",
                 f"Height: {height_cm:.3f} cm")
        fonts = []
        for index in range(3):
            font = QtGui.QFont(self.font())
            font.setPointSizeF(9.0)
            font.setBold(index == 0)
            fonts.append(font)
        preferred = max(QtGui.QFontMetricsF(font).horizontalAdvance(line)
                        for font, line in zip(fonts, lines)) + 24.0
        box_width = min(max(24.0, self.width() - 2*self._fit_preview_margin), preferred)
        text_width = max(1.0, box_width-20.0)
        rows = []
        for font, line in zip(fonts, lines):
            bounds = QtGui.QFontMetricsF(font).boundingRect(
                QtCore.QRectF(0, 0, text_width, 10000), int(Qt.TextWordWrap), line)
            rows.append((font, line, bounds.height()))
        return box_width, rows

    def _preview_header_height(self):
        """Reserve enough height for fully displayed, possibly wrapped text."""
        _width, rows = self._canvas_summary_layout()
        return sum(height for _font, _line, height in rows) + 20.0

    def _preview_render_dpi(self):
        """Choose enough DPI for a sharp fitted preview at the current size."""
        figure_width = max(1e-6, float(self.figure.get_figwidth()))
        figure_height = max(1e-6, float(self.figure.get_figheight()))
        ruler = float(self._ruler_size) if self._layout_guides_enabled else 0.0
        margin = float(self._fit_preview_margin)
        available_width = max(1.0, float(self.width()) - 2.0 * margin - ruler)
        available_height = max(1.0, float(self.height()) - 2.0 * margin - ruler - self._preview_header_height())
        fit_scale = min(available_width / figure_width, available_height / figure_height)
        try:
            device_ratio = max(1.0, float(self.devicePixelRatioF()))
        except Exception:
            device_ratio = 1.0
        requested = fit_scale * device_ratio
        requested = float(int(np.ceil(requested / 10.0)) * 10)
        return min(self._preview_dpi_cap, max(self._base_preview_dpi, requested))

    def draw(self):
        # Render at a DPI appropriate for the fitted on-screen size while
        # retaining the exact figure dimensions in inches.
        preview_dpi = self._preview_render_dpi()
        if abs(float(self.figure.dpi) - preview_dpi) >= 0.5:
            self.figure.set_dpi(preview_dpi)
        super().draw()
        try:
            rgba = np.asarray(self.buffer_rgba())
            if rgba.ndim == 3 and rgba.shape[2] == 4 and rgba.size:
                height, width = rgba.shape[:2]
                image_format = getattr(QtGui.QImage, "Format", QtGui.QImage)
                qimage = QtGui.QImage(
                    rgba.data,
                    int(width),
                    int(height),
                    int(width) * 4,
                    image_format.Format_RGBA8888,
                )
                self._fit_preview_image = qimage.copy()
        except Exception:
            self._fit_preview_image = None
        self.update()

    @staticmethod
    def _nice_ruler_step(px_per_cm):
        """Choose a readable major ruler interval while retaining cm units."""
        px_per_cm = max(1e-9, float(px_per_cm))
        requested = 60.0 / px_per_cm
        candidates = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0)
        for candidate in candidates:
            if candidate >= requested:
                return candidate
        return candidates[-1]

    @staticmethod
    def _dedupe_guides(values, maximum):
        result = []
        for value in values or []:
            try:
                value = min(float(maximum), max(0.0, float(value)))
            except (TypeError, ValueError):
                continue
            if value <= 1e-9 or value >= float(maximum) - 1e-9:
                continue
            if not result or abs(result[-1] - value) > 1e-7:
                result.append(value)
        return result

    def _draw_rulers(self, painter, target, geometry):
        canvas_w = float(geometry["canvas_width_cm"])
        canvas_h = float(geometry["canvas_height_cm"])
        if canvas_w <= 0.0 or canvas_h <= 0.0:
            return

        ruler = float(self._ruler_size)
        horizontal_rect = QtCore.QRectF(target.left(), target.top() - ruler, target.width(), ruler)
        vertical_rect = QtCore.QRectF(target.left() - ruler, target.top(), ruler, target.height())
        corner_rect = QtCore.QRectF(target.left() - ruler, target.top() - ruler, ruler, ruler)

        palette_role = getattr(QtGui.QPalette, "ColorRole", QtGui.QPalette)
        ruler_bg = self.palette().color(palette_role.Base)
        if not ruler_bg.isValid():
            ruler_bg = QtGui.QColor(248, 248, 248)
        painter.fillRect(horizontal_rect, ruler_bg)
        painter.fillRect(vertical_rect, ruler_bg)
        painter.fillRect(corner_rect, ruler_bg)

        border_color = self.palette().color(palette_role.Mid)
        if not border_color.isValid():
            border_color = QtGui.QColor(135, 135, 135)
        pen = QtGui.QPen(border_color)
        pen.setWidthF(0.8)
        painter.setPen(pen)
        horizontal_axis_y = horizontal_rect.bottom()
        vertical_axis_x = vertical_rect.right()
        painter.drawLine(
            QtCore.QPointF(horizontal_rect.left(), horizontal_axis_y),
            QtCore.QPointF(horizontal_rect.right(), horizontal_axis_y),
        )
        painter.drawLine(
            QtCore.QPointF(vertical_axis_x, vertical_rect.top()),
            QtCore.QPointF(vertical_axis_x, vertical_rect.bottom()),
        )
        painter.drawRect(corner_rect)

        font = QtGui.QFont(painter.font())
        font.setPointSizeF(7.5)
        painter.setFont(font)
        text_color = self.palette().color(palette_role.Text)
        if not text_color.isValid():
            text_color = QtGui.QColor(55, 55, 55)
        painter.setPen(QtGui.QPen(text_color))

        px_per_cm_x = target.width() / canvas_w
        px_per_cm_y = target.height() / canvas_h
        step_x = self._nice_ruler_step(px_per_cm_x)
        step_y = self._nice_ruler_step(px_per_cm_y)
        minor_x = step_x / 2.0 if px_per_cm_x * step_x / 2.0 >= 8.0 else None
        minor_y = step_y / 2.0 if px_per_cm_y * step_y / 2.0 >= 8.0 else None

        def format_value(value, step):
            if step < 1.0:
                return f"{value:.1f}"
            return f"{value:g}"

        # Horizontal ruler: 0 cm at the left canvas edge.
        value = 0.0
        while value <= canvas_w + 1e-9:
            x = target.left() + (value / canvas_w) * target.width()
            painter.drawLine(QtCore.QPointF(x, horizontal_axis_y), QtCore.QPointF(x, horizontal_axis_y - 9.0))
            label_rect = QtCore.QRectF(x - 22.0, horizontal_rect.top() + 1.0, 44.0, horizontal_axis_y - horizontal_rect.top() - 10.0)
            painter.drawText(label_rect, int(Qt.AlignHCenter | Qt.AlignVCenter), format_value(value, step_x))
            value += step_x

        if minor_x is not None:
            value = minor_x
            while value < canvas_w - 1e-9:
                ratio = value / step_x
                if abs(ratio - round(ratio)) > 1e-7:
                    x = target.left() + (value / canvas_w) * target.width()
                    painter.drawLine(QtCore.QPointF(x, horizontal_axis_y), QtCore.QPointF(x, horizontal_axis_y - 5.0))
                value += minor_x

        # Editor coordinates follow page-layout convention: origin at the
        # canvas top-left, with Y increasing downward.
        value = 0.0
        while value <= canvas_h + 1e-9:
            y = target.top() + (value / canvas_h) * target.height()
            painter.drawLine(QtCore.QPointF(vertical_axis_x, y), QtCore.QPointF(vertical_axis_x - 9.0, y))
            label_rect = QtCore.QRectF(vertical_rect.left() + 1.0, y - 8.0, vertical_axis_x - vertical_rect.left() - 10.0, 16.0)
            painter.drawText(label_rect, int(Qt.AlignRight | Qt.AlignVCenter), format_value(value, step_y))
            value += step_y

        if minor_y is not None:
            value = minor_y
            while value < canvas_h - 1e-9:
                ratio = value / step_y
                if abs(ratio - round(ratio)) > 1e-7:
                    y = target.top() + (value / canvas_h) * target.height()
                    painter.drawLine(QtCore.QPointF(vertical_axis_x, y), QtCore.QPointF(vertical_axis_x - 5.0, y))
                value += minor_y

        unit_font = QtGui.QFont(font)
        unit_font.setPointSizeF(7.0)
        unit_font.setBold(True)
        painter.setFont(unit_font)
        painter.drawText(corner_rect, int(Qt.AlignCenter), "cm")

    def _draw_artist_boxes(self, painter, target, geometry):
        """Outline actual rendered text, tick and legend groups in the preview."""
        try:
            renderer = self.figure.canvas.get_renderer()
            source_w = float(self._fit_preview_image.width())
            source_h = float(self._fit_preview_image.height())
        except Exception:
            return
        if source_w <= 0.0 or source_h <= 0.0:
            return

        groups = []

        def add_artist(artist):
            if artist is None or not artist.get_visible():
                return
            try:
                box = artist.get_window_extent(renderer)
                if box is not None and box.width > 0.0 and box.height > 0.0:
                    groups.append(box)
            except Exception:
                pass

        def add_group(artists):
            boxes = []
            for artist in artists:
                if not artist.get_visible():
                    continue
                try:
                    box = artist.get_window_extent(renderer)
                    if box is not None and (box.width > 0.0 or box.height > 0.0):
                        boxes.append(box)
                except Exception:
                    pass
            if boxes:
                groups.append(mpl.transforms.Bbox.union(boxes))

        def add_in_range_tick_labels(axis_object):
            """Add only ticks that Matplotlib actually draws inside the view."""
            try:
                locations = np.asarray(axis_object.get_majorticklocs(), dtype=float)
                labels = list(axis_object.get_ticklabels(which="major"))
                view_min, view_max = map(float, axis_object.get_view_interval())
                low, high = sorted((view_min, view_max))
                tolerance = max(1e-10, abs(high - low) * 1e-10)
                for location, label in zip(locations, labels):
                    if low - tolerance <= float(location) <= high + tolerance:
                        add_artist(label)
            except Exception:
                # Conservative fallback for unusual custom Axis subclasses.
                for label in axis_object.get_ticklabels(which="major"):
                    add_artist(label)

        visible_axes = [axis for axis in self.figure.axes if axis.get_visible()]
        for axis in visible_axes:
            if not axis.get_visible():
                continue
            add_artist(axis.title)
            if axis.xaxis.get_visible():
                add_artist(axis.xaxis.label)
            if axis.yaxis.get_visible():
                add_artist(axis.yaxis.label)
            # Each displayed axis value gets its own exact text box. Exclude
            # locator ticks outside the current limits: they remain visible
            # objects internally but Matplotlib does not paint them.
            if axis.xaxis.get_visible():
                add_in_range_tick_labels(axis.xaxis)
            if axis.yaxis.get_visible():
                add_in_range_tick_labels(axis.yaxis)
            add_artist(axis.get_legend())

        # Matplotlib's Line2D tick bbox is marker-centred even for one-sided
        # tick markers. Build tick group boxes explicitly from direction and
        # physical length so Outside/Inside/In & Out occupy the correct side.
        direction = str(geometry.get("tick_direction", "Outside"))
        canvas_w_cm = max(1e-9, float(geometry.get("canvas_width_cm", 1.0)))
        canvas_h_cm = max(1e-9, float(geometry.get("canvas_height_cm", 1.0)))
        px_per_cm_x = source_w / canvas_w_cm
        px_per_cm_y = source_h / canvas_h_cm

        def directional_span(origin, length, inside_sign):
            length = max(0.0, float(length))
            if direction == "Inside":
                return sorted((origin, origin + inside_sign * length))
            if direction == "In & Out":
                half = length / 2.0
                return sorted((origin - inside_sign * half, origin + inside_sign * half))
            return sorted((origin, origin - inside_sign * length))

        primary = visible_axes[0] if visible_axes else None
        secondary = visible_axes[1] if len(visible_axes) > 1 else None
        if primary is not None:
            axis_box = primary.get_window_extent(renderer)
            x_length = float(geometry.get("x_tick_full_cm", 0.0)) * px_per_cm_y
            y_length = float(geometry.get("y_tick_full_cm", 0.0)) * px_per_cm_x
            if x_length > 0.0:
                y0, y1 = directional_span(axis_box.y0, x_length, +1.0)
                groups.append(mpl.transforms.Bbox.from_extents(axis_box.x0, y0, axis_box.x1, y1))
            if y_length > 0.0:
                x0, x1 = directional_span(axis_box.x0, y_length, +1.0)
                groups.append(mpl.transforms.Bbox.from_extents(x0, axis_box.y0, x1, axis_box.y1))
        if secondary is not None:
            axis_box = secondary.get_window_extent(renderer)
            y2_length = float(geometry.get("y2_tick_full_cm", 0.0)) * px_per_cm_x
            if y2_length > 0.0:
                # Right-axis inside points left, hence inside_sign=-1.
                x0, x1 = directional_span(axis_box.x1, y2_length, -1.0)
                groups.append(mpl.transforms.Bbox.from_extents(x0, axis_box.y0, x1, axis_box.y1))

        pen = QtGui.QPen(QtGui.QColor(105, 110, 118, 185))
        pen_style_enum = getattr(QtCore.Qt, "PenStyle", QtCore.Qt)
        pen.setStyle(pen_style_enum.DashLine)
        pen.setWidthF(0.9)
        painter.setPen(pen)
        painter.setBrush(getattr(QtCore.Qt, "BrushStyle", QtCore.Qt).NoBrush)
        for box in groups:
            x = target.left() + box.x0 / source_w * target.width()
            y = target.top() + (source_h - box.y1) / source_h * target.height()
            width = box.width / source_w * target.width()
            height = box.height / source_h * target.height()
            if width > 0.5 and height > 0.5:
                painter.drawRect(QtCore.QRectF(x, y, width, height))

    def _draw_canvas_size_summary(self, painter, geometry):
        """Show the final rendered/export size including visible overflow."""
        try:
            width_cm = float(geometry["canvas_width_cm"])
            height_cm = float(geometry["canvas_height_cm"])
        except Exception:
            return

        box_width, rows = self._canvas_summary_layout(geometry)
        margin = float(self._fit_preview_margin)
        box_height = sum(height for _font, _line, height in rows) + 16.0
        rect = QtCore.QRectF(margin, margin, box_width, box_height)
        painter.fillRect(rect, QtGui.QColor(255, 255, 255, 235))
        painter.setPen(QtGui.QPen(QtGui.QColor(110, 115, 122), 0.8))
        painter.drawRect(rect)
        painter.setPen(QtGui.QPen(QtGui.QColor(45, 48, 54)))
        top = rect.top() + 6.0
        for font, text, height in rows:
            painter.setFont(font)
            painter.drawText(QtCore.QRectF(rect.left()+10, top, box_width-20, height),
                             int(Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop), text)
            top += height

    def paintEvent(self, event):
        # FigureCanvasQT.draw_idle() defers drawing until paint time. Execute that
        # pending render first, but use our own aspect-fit paint operation.
        try:
            self._draw_idle()
        except Exception:
            pass

        if self._fit_preview_image is None:
            try:
                self.draw()
            except Exception:
                pass

        painter = QtGui.QPainter(self)
        try:
            palette_role = getattr(QtGui.QPalette, "ColorRole", QtGui.QPalette)
            background = self.palette().color(palette_role.Window)
            painter.fillRect(self.rect(), background)

            image = self._fit_preview_image
            if image is None or image.isNull():
                return

            guides_on = bool(self._layout_guides_enabled)
            ruler = float(self._ruler_size) if guides_on else 0.0
            margin = float(self._fit_preview_margin)

            left_bound = margin + ruler
            top_bound = margin + self._preview_header_height() + ruler
            right_bound = max(left_bound + 1.0, float(self.width()) - margin)
            bottom_bound = max(top_bound + 1.0, float(self.height()) - margin)

            available_width = max(1.0, right_bound - left_bound)
            available_height = max(1.0, bottom_bound - top_bound)
            source_width = max(1.0, float(image.width()))
            source_height = max(1.0, float(image.height()))
            scale = min(available_width / source_width, available_height / source_height)

            target_width = source_width * scale
            target_height = source_height * scale
            target_x = left_bound + (available_width - target_width) / 2.0
            target_y = top_bound + (available_height - target_height) / 2.0

            render_hint = getattr(QtGui.QPainter, "RenderHint", QtGui.QPainter)
            painter.setRenderHint(render_hint.SmoothPixmapTransform, True)
            target = QtCore.QRectF(target_x, target_y, target_width, target_height)
            source = QtCore.QRectF(0.0, 0.0, source_width, source_height)
            painter.drawImage(target, image, source)
            self._last_target_rect = QtCore.QRectF(target)

            geometry = self._layout_geometry()
            if geometry is not None:
                if guides_on:
                    self._draw_rulers(painter, target, geometry)
                    self._draw_artist_boxes(painter, target, geometry)
                self._draw_canvas_size_summary(painter, geometry)
        finally:
            painter.end()


class LineBarGraphMaker(base.GraphMaker):
    """Graph Maker with an integrated per-series line/bar editor."""

    PLOT_TYPE_COLUMN = 4

    def __init__(self):
        self._pending_plot_types: dict[str, str] = {}
        self._captured_data_dict: dict[str, Any] = {}
        self._captured_line_settings: dict[str, dict[str, Any]] = {}
        self.bar_settings: dict[str, dict[str, Any]] = {}
        self._updating_bar_details = False
        self._resolved_x_axis_type = "Numeric"
        self._categorical_labels: list[str] = []
        self._preview_geometry_snapshot: dict[str, Any] | None = None

        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.figure._apply_axis_spacing = self._apply_axis_spacing

        self._install_fit_to_window_preview()
        self._build_preview_guide_controls()
        self._make_design_page_scrollable()
        self._build_tick_master_toggle()
        self._build_x_axis_type_controls()
        self._make_axis_page_scrollable()
        self._build_legend_layout_controls()
        self._install_typography_persistence()
        self._rename_line_ui()
        self._replace_line_list_with_table()
        self._build_integrated_bar_controls()
        self._make_line_page_scrollable()
        self._install_plot_type_column()
        self._install_series_x_column()
        self.update_line_series_list()
        self._install_wheel_value_guard()
        self._apply_interface_polish()

    def _install_wheel_value_guard(self):
        """Make the mouse wheel scroll settings without editing hovered values."""
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def _apply_interface_polish(self) -> None:
        """Apply a flat, modern editor theme without hiding units."""
        self.setStyleSheet(self.styleSheet() + """
            QWidget {
                color: #25282D;
                font-size: 12px;
            }
            QGroupBox {
                font-weight: 600;
                border: none;
                border-top: 1px solid #DDE1E6;
                margin-top: 16px;
                padding: 12px 2px 2px 2px;
                background: transparent;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 0px;
                padding: 0 8px 0 0;
                color: #34383E;
                background: #F4F5F7;
            }
            QLineEdit, QComboBox, QAbstractSpinBox {
                min-height: 27px;
                border: 1px solid #D0D5DC;
                border-radius: 5px;
                padding: 0 8px;
                background: #FFFFFF;
                color: #25282D;
            }
            QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus {
                border: 1px solid #4A80D8;
                background: #FFFFFF;
            }
            QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled {
                border-color: #E0E3E7;
                background: #ECEFF2;
                color: #949AA3;
            }
            QComboBox { padding-right: 28px; }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 27px;
                border: none;
                background: transparent;
            }
            QComboBox:hover { border-color: #AAB2BD; }
            QComboBox QAbstractItemView {
                border: 1px solid #C9CFD7;
                border-radius: 5px;
                padding: 4px;
                background: #FFFFFF;
                selection-background-color: #E8F0FD;
                selection-color: #1F4F91;
                outline: none;
            }
            QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
                width: 22px;
                border: none;
                background: transparent;
            }
            QPushButton {
                min-height: 27px;
                border: 1px solid #D0D5DC;
                border-radius: 5px;
                padding: 1px 10px;
                background: #FFFFFF;
                color: #30343A;
            }
            QPushButton:hover { background: #F0F4FA; border-color: #A8B4C4; }
            QPushButton:pressed { background: #E4EBF5; }
            QPushButton:disabled { background: #ECEFF2; color: #999FA7; border-color: #E0E3E7; }
            QTableView, QTableWidget {
                border: 1px solid #D7DBE1;
                border-radius: 5px;
                background: #FFFFFF;
                alternate-background-color: #F8F9FB;
                gridline-color: transparent;
                selection-background-color: #E7EFFB;
                selection-color: #25282D;
                outline: none;
            }
            QHeaderView::section {
                min-height: 28px;
                border: none;
                border-bottom: 1px solid #D7DBE1;
                padding: 2px 7px;
                background: #F3F5F7;
                color: #4B515A;
                font-weight: 600;
            }
            QTabBar::tab {
                min-height: 34px;
                border: none;
                border-bottom: 2px solid transparent;
                padding: 3px 12px;
                background: transparent;
                color: #646A73;
            }
            QTabBar::tab:hover { color: #2F5F9F; background: #EEF3F9; }
            QTabBar::tab:selected { color: #245FAE; border-bottom-color: #3979D1; font-weight: 600; }
            QScrollArea { background: transparent; }
            QScrollBar:vertical {
                width: 10px;
                margin: 2px;
                border: none;
                background: transparent;
            }
            QScrollBar::handle:vertical {
                min-height: 30px;
                border-radius: 3px;
                background: #C3C8CF;
            }
            QScrollBar::handle:vertical:hover { background: #A8AEB7; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
        """)

        for table in self.findChildren(QtWidgets.QTableView):
            table.setAlternatingRowColors(True)
            if hasattr(table, "setShowGrid"):
                table.setShowGrid(False)
            table.verticalHeader().setDefaultSectionSize(32)

        # The bottom action is always visible, so give it a clear hierarchy.
        for button in self.findChildren(QPushButton):
            if button.text().strip() == "Plot" and button.parentWidget() is not None:
                button.setMinimumHeight(34)
                button.setStyleSheet(
                    "QPushButton { background:#2F6FCA; color:white; font-weight:600; "
                    "border:1px solid #275FAE; border-radius:5px; } "
                    "QPushButton:hover { background:#2864BA; }"
                )

    def _make_design_page_scrollable(self) -> None:
        """Prevent Design groups from being compressed or clipped."""
        design_index = -1
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index).strip() == "Design":
                design_index = index
                break
        if design_index < 0:
            return

        page = self.settings_stack.widget(design_index)
        if page is None or isinstance(page, QtWidgets.QScrollArea):
            return
        page_layout = page.layout()
        if page_layout is None:
            return

        constraint_enum = getattr(QtWidgets.QLayout, "SizeConstraint", QtWidgets.QLayout)
        page_layout.setSizeConstraint(constraint_enum.SetMinimumSize)
        page_layout.activate()
        page.setMinimumHeight(page_layout.sizeHint().height())

        current_index = self.settings_stack.currentIndex()
        self.settings_stack.removeWidget(page)
        scroll = QtWidgets.QScrollArea()
        scroll.setObjectName("designScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setWidget(page)
        self.settings_stack.insertWidget(design_index, scroll)
        self.settings_stack.setCurrentIndex(current_index)

        def _finalize_design_height():
            layout = page.layout()
            if layout is not None:
                layout.activate()
                page.setMinimumHeight(layout.sizeHint().height())

        QtCore.QTimer.singleShot(0, _finalize_design_height)

    def eventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.Wheel:
            value_widget = isinstance(
                watched, (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)
            )
            settings_stack = getattr(self, "settings_stack", None)
            in_settings = bool(
                settings_stack is not None
                and isinstance(watched, QtWidgets.QWidget)
                and (watched is settings_stack or settings_stack.isAncestorOf(watched))
            )
            if value_widget and in_settings:
                # Forward the wheel movement to the nearest settings scroll
                # area. If the current page is not scrollable, simply consume
                # it so a hovered value can never change accidentally.
                parent = watched.parentWidget()
                while parent is not None and parent is not settings_stack:
                    if isinstance(parent, QtWidgets.QAbstractScrollArea):
                        scrollbar = parent.verticalScrollBar()
                        pixel_delta = event.pixelDelta().y()
                        angle_delta = event.angleDelta().y()
                        if pixel_delta:
                            movement = pixel_delta
                        else:
                            movement = (
                                angle_delta / 120.0
                                * max(1, scrollbar.singleStep())
                                * 3
                            )
                        scrollbar.setValue(
                            scrollbar.value() - int(round(movement))
                        )
                        break
                    parent = parent.parentWidget()
                event.accept()
                return True
        return super().eventFilter(watched, event)

    # ------------------------------------------------------------------
    # Manual plot + project-wide undo / redo
    # ------------------------------------------------------------------
    def _install_live_plot_and_history(self) -> None:
        """Track editor changes for undo/redo; preview redraw is manual."""
        if getattr(self, "_history_installed", False):
            return
        self._history_installed = True
        self._history_restoring = False
        self._undo_stack: list[dict[str, Any]] = []
        self._redo_stack: list[dict[str, Any]] = []
        self._history_limit = 100

        self._live_plot_timer = QtCore.QTimer(self)
        self._live_plot_timer.setSingleShot(True)
        # Restart this single-shot timer for every incoming change. It now only
        # records undo/redo history; preview redraw is manual via the Plot button.
        # A slightly longer debounce reduces needless snapshot work while editing.
        self._live_plot_timer.setInterval(300)
        self._live_plot_timer.timeout.connect(self._commit_live_change)

        self._history_connected_widgets: set[int] = set()
        self._connect_live_history_widgets()

        for key, slot in (
            ("Ctrl+Z", self.undo_current_change),
            ("Ctrl+Y", self.redo_current_change),
        ):
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.setShortcutContext(Qt.ApplicationShortcut)
            action.triggered.connect(slot)
            self.addAction(action)
            self._project_actions.append(action)

        self._reset_edit_history()

    def _connect_live_history_widgets(self) -> None:
        """Connect current controls, including table-embedded dynamic widgets."""
        excluded_widgets = {
            id(widget) for widget in (
                getattr(self, "project_file_edit", None),
                getattr(self, "save_project_button", None),
                getattr(self, "save_project_as_button", None),
            ) if widget is not None
        }
        candidates = self.findChildren(QtWidgets.QWidget)
        for widget in candidates:
            if id(widget) in excluded_widgets or id(widget) in self._history_connected_widgets:
                continue
            signal = None
            if isinstance(widget, QLineEdit) and not widget.isReadOnly():
                # The spin box emits its committed value. Watching its embedded
                # text editor would snapshot/reload a half-entered number.
                if isinstance(widget.parentWidget(), QtWidgets.QAbstractSpinBox):
                    continue
                signal = widget.textChanged
            elif isinstance(widget, QComboBox):
                signal = widget.currentTextChanged
            elif isinstance(widget, (QDoubleSpinBox, QSpinBox)):
                widget.setKeyboardTracking(False)
                signal = widget.valueChanged
            elif isinstance(widget, QtWidgets.QAbstractButton):
                if widget.text().strip() in {
                    "Plot", "Save File", "Save As...", "Export", "Browse"
                }:
                    continue
                signal = widget.toggled if widget.isCheckable() else widget.clicked
            elif isinstance(widget, QTableWidget):
                signal = widget.itemChanged
            if signal is not None:
                try:
                    signal.connect(self._schedule_live_change)
                    self._history_connected_widgets.add(id(widget))
                except Exception:
                    pass

    def _history_snapshot(self) -> dict[str, Any]:
        """Capture the editable project state without changing its file identity."""
        target = self.project_path or str(Path.cwd() / "Untitled.cbj")
        payload = self._build_project_payload(target)
        return copy.deepcopy({
            "data": payload.get("data", {}),
            "models": payload.get("models", {}),
            "widgets": payload.get("widgets", {}),
            "chart": payload.get("chart", {}),
        })

    @staticmethod
    def _history_fingerprint(snapshot: dict[str, Any]) -> str:
        return json.dumps(snapshot, ensure_ascii=False, sort_keys=True, default=str)

    def _reset_edit_history(self) -> None:
        if not getattr(self, "_history_installed", False):
            return
        self._live_plot_timer.stop()
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._history_current = self._history_snapshot()

    def _schedule_live_change(self, *_args: Any) -> None:
        if (
            getattr(self, "_loading_project", False)
            or getattr(self, "_history_restoring", False)
            or getattr(self, "_area_loading", False)
        ):
            return
        self._live_plot_timer.start()

    def _can_live_plot(self) -> bool:
        file_name = self.file_edit.text().strip()
        return not self.get_selected_y_data()[0] or bool(
            file_name
            and Path(file_name).is_file()
            and self.x_combo.currentText()
            and self.get_selected_y_data()[0]
        )

    def _commit_live_change(self) -> None:
        if getattr(self, "_history_restoring", False):
            return
        focused = QApplication.focusWidget()
        spin = focused.parentWidget() if isinstance(focused, QLineEdit) else focused
        if isinstance(spin, (QDoubleSpinBox, QSpinBox)):
            committed_text = spin.prefix() + spin.textFromValue(spin.value()) + spin.suffix()
            if spin.lineEdit().text() != committed_text:
                # A timer from an earlier change can still fire during typing.
                # Wait for Enter/focus-out instead of flushing old model values.
                self._live_plot_timer.start()
                return
        current = self._history_snapshot()
        previous = getattr(self, "_history_current", None)
        if previous is None:
            self._history_current = current
        elif self._history_fingerprint(current) != self._history_fingerprint(previous):
            self._undo_stack.append(previous)
            if len(self._undo_stack) > self._history_limit:
                del self._undo_stack[0]
            self._redo_stack.clear()
            self._history_current = current
        if LIVE_PLOT_ENABLED and self._can_live_plot():
            self.plot_graph()

    def _restore_history_snapshot(self, snapshot: dict[str, Any]) -> None:
        self._live_plot_timer.stop()
        previous_loading = getattr(self, "_loading_project", False)
        self._loading_project = True
        self._history_restoring = True
        try:
            models = snapshot.get("models", {})
            self.line_settings = copy.deepcopy(models.get("line_settings", {}))
            self.line_order = copy.deepcopy(models.get("line_order", []))
            self.error_label_settings = copy.deepcopy(models.get("error_label_settings", {}))
            self.point_settings = copy.deepcopy(models.get("point_settings", []))
            self.area_lines = copy.deepcopy(models.get("area_lines", []))
            self.area_regions = copy.deepcopy(models.get("area_regions", []))

            self._restore_simple_widget_state(snapshot.get("widgets", {}))
            data = snapshot.get("data", {})
            saved_x = str(data.get("x_data", ""))
            if self.x_combo.findText(saved_x) >= 0:
                self.x_combo.setCurrentText(saved_x)
            self._restore_additional_x_data(data.get("additional_x_data", []))
            self._restore_y_table_state(data.get("y_rows", []))
            self.sync_y2_from_data_table()
            self._restore_chart_state(snapshot.get("chart", {}))
            self._connect_live_history_widgets()

            self.update_line_series_list()
            self.update_error_label_choices()
            self.update_point_label_choices()
            self.refresh_point_table(0 if self.point_settings else -1)
            if hasattr(self, "_migrate_area_models"):
                self._migrate_area_models()
            if hasattr(self, "_refresh_all_area_tables"):
                self._refresh_all_area_tables()
            if hasattr(self, "_refresh_region_data_choices"):
                self._refresh_region_data_choices()
        finally:
            self._loading_project = previous_loading
            self._history_restoring = False

        self._project_dirty = True
        self._update_project_title()
        if LIVE_PLOT_ENABLED and self._can_live_plot():
            self.plot_graph()

    def undo_current_change(self) -> None:
        if not getattr(self, "_history_installed", False):
            return
        if self._live_plot_timer.isActive():
            self._live_plot_timer.stop()
            self._commit_live_change()
        if not self._undo_stack:
            self.status_label.setText("Nothing to undo")
            return
        current = self._history_snapshot()
        target = self._undo_stack.pop()
        self._redo_stack.append(current)
        self._restore_history_snapshot(target)
        self._history_current = copy.deepcopy(target)
        self.status_label.setText("Undo applied")

    def redo_current_change(self) -> None:
        if not getattr(self, "_history_installed", False):
            return
        if not self._redo_stack:
            self.status_label.setText("Nothing to redo")
            return
        current = self._history_snapshot()
        target = self._redo_stack.pop()
        self._undo_stack.append(current)
        self._restore_history_snapshot(target)
        self._history_current = copy.deepcopy(target)
        self.status_label.setText("Redo applied")

    # ------------------------------------------------------------------
    # Preview: fit physical canvas into the GUI without changing export size
    # ------------------------------------------------------------------
    def _install_fit_to_window_preview(self) -> None:
        old_canvas = getattr(self, "canvas", None)
        figure = getattr(self, "figure", None)
        if old_canvas is None or figure is None:
            return
        if isinstance(old_canvas, FitToWindowFigureCanvas):
            return

        parent = old_canvas.parentWidget()
        layout = parent.layout() if parent is not None else None
        if layout is None:
            return

        index = layout.indexOf(old_canvas)
        if index < 0:
            return

        stretch = 0
        if isinstance(layout, QtWidgets.QBoxLayout):
            try:
                stretch = layout.stretch(index)
            except Exception:
                stretch = 0

        new_canvas = FitToWindowFigureCanvas(figure, parent)
        layout.removeWidget(old_canvas)
        if isinstance(layout, QtWidgets.QBoxLayout):
            layout.insertWidget(index, new_canvas, stretch)
        else:
            layout.addWidget(new_canvas)

        old_canvas.hide()
        old_canvas.setParent(None)
        old_canvas.deleteLater()
        self.canvas = new_canvas
        self.canvas.set_layout_geometry_provider(self._preview_layout_geometry)

        # The Figure constructor now points to the new canvas. Render once so a
        # project that already contains a graph is immediately visible.
        self.canvas.draw_idle()

    def _build_preview_guide_controls(self) -> None:
        """Add an editor-only ruler/region-guide switch to the Design page."""
        if hasattr(self, "preview_guides_on_radio"):
            self._update_preview_guides()
            return

        design_index = -1
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index).strip() == "Design":
                design_index = index
                break
        if design_index < 0:
            return

        page = self.settings_stack.widget(design_index)
        layout = page.layout() if page is not None else None
        if layout is None:
            return

        group = QGroupBox("Preview guides")
        form = QFormLayout(group)

        self.preview_guides_on_radio = QRadioButton("On")
        self.preview_guides_off_radio = QRadioButton("Off")
        self.preview_guides_group = QButtonGroup(self)
        self.preview_guides_group.setExclusive(True)
        self.preview_guides_group.addButton(self.preview_guides_on_radio)
        self.preview_guides_group.addButton(self.preview_guides_off_radio)
        self.preview_guides_on_radio.setChecked(True)

        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(10)
        row_layout.addWidget(self.preview_guides_on_radio)
        row_layout.addWidget(self.preview_guides_off_radio)
        row_layout.addStretch(1)
        form.addRow("Ruler + element boxes", row)

        note = QLabel(
            "Shows cm rulers and gray boxes around labels, values, ticks and legends. "
            "They are never included in exported images."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #666666;")
        form.addRow(note)

        # Design page ends with addStretch(1); insert immediately before it.
        insert_index = max(0, layout.count() - 1)
        layout.insertWidget(insert_index, group)

        self.preview_guides_on_radio.toggled.connect(self._update_preview_guides)
        self.preview_guides_off_radio.toggled.connect(self._update_preview_guides)
        self.preview_guides_on_radio.toggled.connect(self.mark_project_dirty)
        self.preview_guides_off_radio.toggled.connect(self.mark_project_dirty)
        self._update_preview_guides()

    def _update_preview_guides(self, *_args) -> None:
        canvas = getattr(self, "canvas", None)
        if not isinstance(canvas, FitToWindowFigureCanvas):
            return
        enabled = True
        if hasattr(self, "preview_guides_on_radio"):
            enabled = bool(self.preview_guides_on_radio.isChecked())
        canvas.set_layout_guides_enabled(enabled)

    def _make_preview_geometry_snapshot(self, settings=None):
        """Capture the physical region boundaries used by the last Plot action."""
        if settings is None:
            settings = self.get_design_settings()
        geometry = dict(settings)

        canvas_w = float(geometry["canvas_width_cm"])
        canvas_h = float(geometry["canvas_height_cm"])
        plot_w = float(geometry["plot_width_cm"])
        plot_h = float(geometry["plot_height_cm"])
        outer_left = float(geometry.get("outer_left_cm", 0.0))
        outer_right = float(geometry.get("outer_right_cm", 0.0))
        outer_top = float(geometry.get("outer_top_cm", 0.0))
        outer_bottom = float(geometry.get("outer_bottom_cm", 0.0))
        x_tick = float(geometry.get("x_tick_cm", 0.0))
        y_tick = float(geometry.get("y_tick_cm", 0.0))
        y2_tick = float(geometry.get("y2_tick_cm", 0.0))

        y_label = float(self.y_label_region_spin.value())
        y_values = float(self.y_values_region_spin.value())
        x_label = float(self.x_label_region_spin.value())
        x_values = float(self.x_values_region_spin.value())
        title = float(self.title_region_height_spin.value())
        y2_on = bool(getattr(self, "y2_on_radio", None) and self.y2_on_radio.isChecked())
        y2_values = float(self.y2_values_region_spin.value()) if y2_on else 0.0
        y2_label = float(self.y2_label_region_spin.value()) if y2_on else 0.0

        # Canvas X boundaries, from the left edge toward the right edge.
        extents = getattr(self, "_axis_text_extents_cm", {})
        y_values += extents.get("y", (0.0, 0.0))[0]
        y_label += extents.get("y", (0.0, 0.0))[1]
        x_values += extents.get("x", (0.0, 0.0))[0]
        x_label += extents.get("x", (0.0, 0.0))[1]
        if y2_on:
            y2_values += extents.get("y2", (0.0, 0.0))[0]
            y2_label += extents.get("y2", (0.0, 0.0))[1]
        x = 0.0
        x_guides = []
        x_measurements = []
        x_regions = (
            (outer_left, "Outer left", "outer_left"),
            (y_label, "Y label", "y_label"),
            (y_values, "Y values", "y_values"),
            (y_tick, "Y tick", "y_tick"),
            (plot_w, "Plot width", "plot_width"),
            (y2_tick, "Y2 tick", "y2_tick"),
            (y2_values, "Y2 values", "y2_values"),
            (y2_label, "Y2 label", "y2_label"),
            (outer_right, "Outer right", "outer_right"),
        )
        for width, name, key in x_regions:
            start = x
            x += max(0.0, float(width))
            x_guides.append(min(canvas_w, x))
            if x > start:
                x_measurements.append((start, min(canvas_w, x), name, key))

        # Canvas Y boundaries measured from the bottom edge upward.
        y = 0.0
        y_guides = []
        y_measurements = []
        y_regions = (
            (outer_bottom, "Outer bottom", "outer_bottom"),
            (x_label, "X label", "x_label"),
            (x_values, "X values", "x_values"),
            (x_tick, "X tick", "x_tick"),
            (plot_h, "Plot height", "plot_height"),
            (title, "Title", "title"),
            (outer_top, "Outer top", "outer_top"),
        )
        for height, name, key in y_regions:
            start = y
            y += max(0.0, float(height))
            y_guides.append(min(canvas_h, y))
            if y > start:
                y_measurements.append((start, min(canvas_h, y), name, key))

        geometry["x_guides_cm"] = x_guides
        geometry["y_guides_cm_from_bottom"] = y_guides
        geometry["x_measurements_cm"] = x_measurements
        geometry["y_measurements_cm_from_bottom"] = y_measurements
        geometry["tick_direction"] = (
            self.tick_direction_combo.currentText()
            if hasattr(self, "tick_direction_combo") else "Outside"
        )
        geometry["x_tick_full_cm"] = (
            float(self.tick_length_spin.value())
            if self._tick_axis_visible("x") else 0.0
        )
        geometry["y_tick_full_cm"] = (
            float(self.tick_length_spin.value())
            if self._tick_axis_visible("y") else 0.0
        )
        geometry["y2_tick_full_cm"] = (
            float(self.tick_length_spin.value())
            if y2_on and self._tick_axis_visible("y2") else 0.0
        )
        geometry["plot_rect_cm"] = (
            float(geometry["left_cm"]),
            float(geometry["bottom_cm"]),
            plot_w,
            plot_h,
        )
        return geometry

    def _preview_layout_geometry(self):
        # Match the overlay to the actual rendered figure. Design edits are
        # manual-Plot, so keep using the last-applied snapshot until Plot runs.
        if isinstance(self._preview_geometry_snapshot, dict):
            geometry = dict(self._preview_geometry_snapshot)
            try:
                # Canvas auto-fit may add space after the Design snapshot was
                # captured. Derive the displayed Plot rectangle from the actual
                # rendered Axes so the solid guide never lags behind it.
                figure_w_cm, figure_h_cm = (
                    float(value) * 2.54 for value in self.figure.get_size_inches()
                )
                position = self.ax.get_position()
                actual_left = position.x0 * figure_w_cm
                actual_bottom = position.y0 * figure_h_cm
                actual_width = position.width * figure_w_cm
                actual_height = position.height * figure_h_cm

                old_rect = geometry.get("plot_rect_cm", (actual_left, actual_bottom, actual_width, actual_height))
                old_left = float(old_rect[0])
                old_bottom = float(old_rect[1])
                shift_x = actual_left - old_left
                shift_y = actual_bottom - old_bottom

                geometry["graph_body_size_cm"] = getattr(self, "_graph_body_size_cm", (figure_w_cm, figure_h_cm))
                geometry["canvas_width_cm"] = figure_w_cm
                geometry["canvas_height_cm"] = figure_h_cm
                geometry["plot_rect_cm"] = (
                    actual_left, actual_bottom, actual_width, actual_height
                )
                geometry["x_guides_cm"] = [
                    float(value) + shift_x
                    for value in geometry.get("x_guides_cm", [])
                ]
                geometry["y_guides_cm_from_bottom"] = [
                    float(value) + shift_y
                    for value in geometry.get("y_guides_cm_from_bottom", [])
                ]
                x_measurements = [
                    [float(start) + shift_x, float(end) + shift_x, name, key]
                    for start, end, name, key in geometry.get("x_measurements_cm", [])
                ]
                y_measurements = [
                    [float(start) + shift_y, float(end) + shift_y, name, key]
                    for start, end, name, key in geometry.get("y_measurements_cm_from_bottom", [])
                ]
                # Auto-fit overflow is part of the outer margin in the preview.
                if x_measurements:
                    x_measurements[0][0] = 0.0
                    x_measurements[-1][1] = figure_w_cm
                if y_measurements:
                    y_measurements[0][0] = 0.0
                    y_measurements[-1][1] = figure_h_cm
                geometry["x_measurements_cm"] = x_measurements
                geometry["y_measurements_cm_from_bottom"] = y_measurements
            except Exception:
                pass
            try:
                calculated = self._region_geometry_cm()
                geometry["calculated_canvas_width_cm"] = float(
                    calculated["canvas_width_cm"]
                )
                geometry["calculated_canvas_height_cm"] = float(
                    calculated["canvas_height_cm"]
                )
            except Exception:
                pass
            return geometry
        try:
            return self._make_preview_geometry_snapshot()
        except Exception:
            return None

    def apply_design_settings(self, settings):
        """Apply physical geometry and snapshot it for preview-only rulers."""
        super().apply_design_settings(settings)
        try:
            self._preview_geometry_snapshot = self._make_preview_geometry_snapshot(settings)
        except Exception:
            self._preview_geometry_snapshot = None
        canvas = getattr(self, "canvas", None)
        if isinstance(canvas, FitToWindowFigureCanvas):
            canvas.set_layout_geometry_provider(self._preview_layout_geometry)
            canvas.update()

    def _make_axis_page_scrollable(self) -> None:
        """Keep Typography at full height and scroll the whole Axis page."""
        axis_index = -1
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index).strip() == "Axis":
                axis_index = index
                break
        if axis_index < 0:
            return

        page = self.settings_stack.widget(axis_index)
        if page is None or isinstance(page, QtWidgets.QScrollArea):
            return

        # QScrollArea with widgetResizable=True may compress nested widgets
        # unless the content widget exposes an explicit minimum layout size.
        # Fix the Typography controls first, then make the page minimum follow
        # the complete layout.  The outer scroll area handles any overflow.
        table = getattr(self, "text_style_table", None)
        if table is not None:
            table.verticalHeader().setDefaultSectionSize(32)
            for row in range(table.rowCount()):
                table.setRowHeight(row, 32)
            table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            table.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Expanding,
                QtWidgets.QSizePolicy.Policy.Fixed,
            )
            table.setFixedHeight(236)

        typography_group = getattr(self, "typography_group", None)
        if typography_group is None and table is not None:
            parent = table.parentWidget()
            while parent is not None:
                if isinstance(parent, QtWidgets.QGroupBox) and parent.title() == "Typography":
                    typography_group = parent
                    break
                parent = parent.parentWidget()
        if typography_group is not None:
            typography_group.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Expanding,
                QtWidgets.QSizePolicy.Policy.Fixed,
            )
            typography_group.setFixedHeight(266)

        page_layout = page.layout()
        if page_layout is not None:
            constraint_enum = getattr(QtWidgets.QLayout, "SizeConstraint", QtWidgets.QLayout)
            page_layout.setSizeConstraint(constraint_enum.SetMinimumSize)
            page_layout.activate()
            page.setMinimumHeight(max(1100, page_layout.sizeHint().height()))

        current_index = self.settings_stack.currentIndex()
        self.settings_stack.removeWidget(page)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setWidget(page)
        self.settings_stack.insertWidget(axis_index, scroll)
        self.settings_stack.setCurrentIndex(current_index)

        # Re-evaluate once Qt has completed the first layout pass.  This also
        # handles Windows display scaling and different Qt bindings reliably.
        def _finalize_axis_minimum_height():
            content = scroll.widget()
            layout = content.layout() if content is not None else None
            if content is None or layout is None:
                return
            layout.activate()
            content.setMinimumHeight(max(1100, layout.sizeHint().height()))

        QtCore.QTimer.singleShot(0, _finalize_axis_minimum_height)

    # ------------------------------------------------------------------
    # General helpers
    # ------------------------------------------------------------------
    def _mark_project_changed(self, *_args: Any) -> None:
        if getattr(self, "_loading_project", False):
            return
        marker = getattr(self, "mark_project_dirty", None)
        if callable(marker):
            marker()
        elif hasattr(self, "_project_dirty"):
            self._project_dirty = True
            updater = getattr(self, "_update_project_title", None)
            if callable(updater):
                updater()

    @staticmethod
    def _connect_spin(widget, callback):
        widget.valueChanged.connect(callback)

    @staticmethod
    def _is_bar_type(plot_type: str) -> bool:
        return plot_type in BAR_TYPES

    # ------------------------------------------------------------------
    # X axis type: Auto / Numeric / Categorical
    # ------------------------------------------------------------------
    def _build_x_axis_type_controls(self) -> None:
        """Add X-axis data-type and categorical-label controls to the Axis page."""
        if hasattr(self, "x_axis_type_combo"):
            return

        axis_page = None
        if hasattr(self, "ribbon_tabs") and hasattr(self, "settings_stack"):
            for index in range(self.ribbon_tabs.count()):
                if self.ribbon_tabs.tabText(index).strip() == "Axis":
                    axis_page = self.settings_stack.widget(index)
                    break
        if axis_page is None:
            return

        page_layout = axis_page.layout()
        if page_layout is None:
            page_layout = QtWidgets.QVBoxLayout(axis_page)
            page_layout.setContentsMargins(0, 0, 0, 0)

        self.x_axis_type_group = QtWidgets.QGroupBox("X axis data", axis_page)
        form = QtWidgets.QFormLayout(self.x_axis_type_group)

        self.x_axis_type_combo = ModernComboBox()
        self.x_axis_type_combo.addItems(["Auto", "Numeric", "Categorical"])
        self.x_axis_type_combo.setCurrentText("Auto")
        self.x_axis_type_combo.setToolTip(
            "Auto treats the X column as Numeric only when every non-empty value "
            "can be converted to a number. Otherwise it uses Categorical."
        )
        form.addRow("X axis type", self.x_axis_type_combo)

        self.x_axis_detected_label = QtWidgets.QLabel("Numeric")
        self.x_axis_detected_label.setStyleSheet("color: #666666;")
        form.addRow("Resolved type", self.x_axis_detected_label)

        self.x_category_order_combo = ModernComboBox()
        self.x_category_order_combo.addItems([
            "Excel order",
            "Ascending",
            "Descending",
        ])
        form.addRow("Category order", self.x_category_order_combo)

        self.x_category_rotation_spin = QtWidgets.QDoubleSpinBox()
        self.x_category_rotation_spin.setRange(-90.0, 90.0)
        self.x_category_rotation_spin.setDecimals(1)
        self.x_category_rotation_spin.setSingleStep(5.0)
        self.x_category_rotation_spin.setValue(0.0)
        self.x_category_rotation_spin.setSuffix("°")
        self.x_category_rotation_spin.setKeyboardTracking(False)
        form.addRow("Label rotation", self.x_category_rotation_spin)

        self.x_category_alignment_combo = ModernComboBox()
        self.x_category_alignment_combo.addItems(["Center", "Left", "Right"])
        form.addRow("Label alignment", self.x_category_alignment_combo)

        self.x_category_every_spin = QtWidgets.QSpinBox()
        self.x_category_every_spin.setRange(1, 1000)
        self.x_category_every_spin.setValue(1)
        self.x_category_every_spin.setSuffix(" label(s)")
        self.x_category_every_spin.setToolTip(
            "Show one X-axis label for every N categories. All data points remain plotted."
        )
        form.addRow("Show every", self.x_category_every_spin)

        if isinstance(page_layout, QtWidgets.QBoxLayout):
            page_layout.insertWidget(0, self.x_axis_type_group)
        else:
            page_layout.addWidget(self.x_axis_type_group)

        self.x_axis_type_combo.currentTextChanged.connect(self._on_x_axis_mode_changed)
        for widget, signal_name in (
            (self.x_category_order_combo, "currentTextChanged"),
            (self.x_category_rotation_spin, "valueChanged"),
            (self.x_category_alignment_combo, "currentTextChanged"),
            (self.x_category_every_spin, "valueChanged"),
        ):
            getattr(widget, signal_name).connect(self._mark_project_changed)

        for widget, signal_name in (
            (getattr(self, "file_edit", None), "textChanged"),
            (getattr(self, "sheet_combo", None), "currentTextChanged"),
            (getattr(self, "header_spin", None), "valueChanged"),
            (getattr(self, "x_combo", None), "currentTextChanged"),
        ):
            if widget is not None and hasattr(widget, signal_name):
                getattr(widget, signal_name).connect(self._update_x_axis_type_states)

        self._update_x_axis_type_states()

    @staticmethod
    def _category_text(value: Any) -> str:
        if hasattr(base, "pd") and base.pd.isna(value):
            return ""
        if isinstance(value, (float, np.floating)) and float(value).is_integer():
            return str(int(value))
        return str(value).strip()

    def _read_x_raw_series(self):
        file_name = self.file_edit.text().strip()
        sheet_name = self.sheet_combo.currentText().strip()
        x_data = self.x_combo.currentText().strip()
        selected_y, _ = self.get_selected_y_data()
        series_x = self.get_series_x_data()
        x_columns = list(dict.fromkeys(series_x.get(name) or x_data for name in selected_y)) or [x_data]
        if not file_name or not sheet_name or not x_data or not hasattr(base, "pd"):
            return None
        try:
            df = read_table(
                file_name,
                sheet_name=sheet_name,
                header=int(self.header_spin.value()) - 1,
                usecols=lambda column: str(column).strip() in x_columns,
            )
            df.columns = [
                str(column).strip() if base.pd.notna(column) else column
                for column in df.columns
            ]
            if any(column not in df.columns for column in x_columns):
                return None
            return base.pd.concat([df[column] for column in x_columns], ignore_index=True)
        except Exception:
            return None

    def _detect_x_axis_type(self, raw_series=None) -> str:
        if raw_series is None:
            raw_series = self._read_x_raw_series()
        if raw_series is None or not hasattr(base, "pd"):
            return "Numeric"

        non_empty = raw_series[
            raw_series.notna()
            & raw_series.map(lambda value: self._category_text(value) != "")
        ]
        if len(non_empty) == 0:
            return "Numeric"
        numeric = base.pd.to_numeric(non_empty, errors="coerce")
        return "Numeric" if bool(numeric.notna().all()) else "Categorical"

    def _effective_x_axis_type(self) -> str:
        requested = (
            self.x_axis_type_combo.currentText()
            if hasattr(self, "x_axis_type_combo")
            else "Auto"
        )
        if requested == "Auto":
            return self._detect_x_axis_type()
        return requested

    def _on_x_axis_mode_changed(self, *_args: Any) -> None:
        self._update_x_axis_type_states()
        self._mark_project_changed()

    def _set_widget_enabled(self, name: str, enabled: bool) -> None:
        widget = getattr(self, name, None)
        if widget is not None:
            widget.setEnabled(enabled)

    def _update_x_axis_type_states(self, *_args: Any) -> None:
        if not hasattr(self, "x_axis_type_combo"):
            return
        requested = self.x_axis_type_combo.currentText()
        effective = self._effective_x_axis_type()
        categorical = effective == "Categorical"
        self._resolved_x_axis_type = effective

        suffix = " (Auto)" if requested == "Auto" else " (forced)"
        self.x_axis_detected_label.setText(effective + suffix)

        for widget in (
            self.x_category_order_combo,
            self.x_category_rotation_spin,
            self.x_category_alignment_combo,
            self.x_category_every_spin,
        ):
            widget.setEnabled(categorical)

        # Numeric-only X controls. Y/Y2 controls are unaffected.
        for name in (
            "x_min_edit",
            "x_max_edit",
            "x_decimals_spin",
            "origin_x_edit",
            "axis_x_major_step_edit",
        ):
            self._set_widget_enabled(name, not categorical)

        if categorical:
            self._set_widget_enabled("axis_x_minor_step_edit", False)
        else:
            # Reapply the Tick master/custom/minor logic for this control.
            self.update_axis_tick_option_states()
        self.update_axis_scale_option_states()

    def _x_axis_state(self) -> dict[str, Any]:
        if not hasattr(self, "x_axis_type_combo"):
            return {}
        return {
            "type": self.x_axis_type_combo.currentText(),
            "category_order": self.x_category_order_combo.currentText(),
            "label_rotation": float(self.x_category_rotation_spin.value()),
            "label_alignment": self.x_category_alignment_combo.currentText(),
            "show_every": int(self.x_category_every_spin.value()),
        }

    def _restore_x_axis_state(self, state: dict[str, Any] | None) -> None:
        if not hasattr(self, "x_axis_type_combo"):
            return
        state = dict(state or {})
        widgets = (
            self.x_axis_type_combo,
            self.x_category_order_combo,
            self.x_category_rotation_spin,
            self.x_category_alignment_combo,
            self.x_category_every_spin,
        )
        old_blocks = [widget.blockSignals(True) for widget in widgets]
        try:
            axis_type = str(state.get("type", "Auto"))
            if axis_type in {"Auto", "Numeric", "Categorical"}:
                self.x_axis_type_combo.setCurrentText(axis_type)
            order = str(state.get("category_order", "Excel order"))
            if order in {"Excel order", "Ascending", "Descending"}:
                self.x_category_order_combo.setCurrentText(order)
            self.x_category_rotation_spin.setValue(float(state.get("label_rotation", 0.0)))
            alignment = str(state.get("label_alignment", "Center"))
            if alignment in {"Center", "Left", "Right"}:
                self.x_category_alignment_combo.setCurrentText(alignment)
            self.x_category_every_spin.setValue(max(1, int(state.get("show_every", 1))))
        finally:
            for widget, blocked in zip(widgets, old_blocks):
                widget.blockSignals(blocked)
        self._update_x_axis_type_states()

    def _categorical_load_datasets(
        self,
        file_name,
        sheet_name,
        header_row,
        x_data,
        y_data,
        legend_labels=None,
        series_x_data=None,
    ):
        """Load a string/categorical X column and encode categories as 0..N-1."""
        if not hasattr(base, "pd"):
            raise RuntimeError("Categorical X data requires pandas.")
        pd = base.pd
        df = read_table(
            file_name,
            sheet_name=sheet_name,
            header=int(header_row) - 1,
        )
        df.columns = [
            str(column).strip() if pd.notna(column) else column
            for column in df.columns
        ]
        if x_data not in df.columns:
            raise ValueError(f"X 데이터 '{x_data}'를 찾을 수 없습니다.")
        if legend_labels is None:
            legend_labels = [""] * len(y_data)
        if len(y_data) != len(legend_labels):
            raise ValueError("Y 데이터와 범례 레이블의 개수가 같아야 합니다.")

        x_columns = list(dict.fromkeys((series_x_data or {}).get(name) or x_data for name in y_data))
        labels_by_column = {}
        for column in x_columns:
            if column not in df.columns:
                raise ValueError(f"X 데이터 '{column}'를 찾을 수 없습니다.")
            labels_by_column[column] = df[column].map(self._category_text)
        unique_labels = list(dict.fromkeys(
            label for labels in labels_by_column.values() for label in labels if label != ""
        ))
        order_mode = self.x_category_order_combo.currentText()
        if order_mode == "Ascending":
            unique_labels = sorted(unique_labels, key=lambda label: label.casefold())
        elif order_mode == "Descending":
            unique_labels = sorted(
                unique_labels, key=lambda label: label.casefold(), reverse=True
            )

        mapping = {label: float(index) for index, label in enumerate(unique_labels)}
        self._categorical_labels = unique_labels
        self._resolved_x_axis_type = "Categorical"

        data_dict = {}
        for y_name, legend_name in zip(y_data, legend_labels):
            if y_name not in df.columns:
                raise ValueError(f"Y 데이터 '{y_name}'를 찾을 수 없습니다.")
            y_values = pd.to_numeric(df[y_name], errors="coerce")
            column = (series_x_data or {}).get(y_name) or x_data
            x_positions = labels_by_column[column].map(mapping)
            display_label = str(legend_name).strip() or str(y_name)

            # Sorting by encoded position makes Line/Scatter follow the selected
            # category order while retaining stable order for duplicate categories.
            position_array = pd.to_numeric(
                x_positions, errors="coerce"
            ).to_numpy(dtype=float)
            valid_rows = np.flatnonzero(np.isfinite(position_array) & np.isfinite(y_values))
            order = valid_rows[np.argsort(position_array[valid_rows], kind="stable")]
            data_dict[y_name] = {
                "x": x_positions.iloc[order].reset_index(drop=True),
                "y": y_values.iloc[order].reset_index(drop=True),
                "label": display_label,
            }
        return data_dict

    def _suspend_numeric_x_inputs(self) -> dict[Any, Any]:
        snapshot: dict[Any, Any] = {}
        for name in (
            "x_min_edit",
            "x_max_edit",
            "origin_x_edit",
            "axis_x_major_step_edit",
            "axis_x_minor_step_edit",
        ):
            widget = getattr(self, name, None)
            if widget is None:
                continue
            snapshot[widget] = widget.text()
            blocked = widget.blockSignals(True)
            widget.setText("")
            widget.blockSignals(blocked)
        widget = getattr(self, "x_decimals_spin", None)
        if widget is not None:
            snapshot[widget] = widget.value()
            blocked = widget.blockSignals(True)
            widget.setValue(-1)
            widget.blockSignals(blocked)
        return snapshot

    @staticmethod
    def _restore_suspended_inputs(snapshot: dict[Any, Any]) -> None:
        for widget, value in snapshot.items():
            blocked = widget.blockSignals(True)
            if hasattr(widget, "setText") and isinstance(value, str):
                widget.setText(value)
            elif hasattr(widget, "setValue"):
                widget.setValue(value)
            widget.blockSignals(blocked)

    def _apply_categorical_axis_labels(self) -> None:
        if self._resolved_x_axis_type != "Categorical":
            return
        labels = list(self._categorical_labels)
        if not labels:
            return

        every = max(1, int(self.x_category_every_spin.value()))
        indices = np.arange(len(labels), dtype=float)[::every]
        visible_labels = labels[::every]
        rotation = float(self.x_category_rotation_spin.value())
        alignment_map = {"Center": "center", "Left": "left", "Right": "right"}
        horizontal_alignment = alignment_map.get(
            self.x_category_alignment_combo.currentText(), "center"
        )

        self.ax.set_xticks(indices)
        tick_texts = self.ax.set_xticklabels(
            visible_labels,
            rotation=rotation,
            ha=horizontal_alignment,
            va="top",
            rotation_mode="anchor",
        )
        self.ax.xaxis.set_minor_locator(NullLocator())

        # Preserve the application's typography settings after replacing labels.
        text_style = {}
        try:
            text_style = self.get_text_styles().get("axis_values", {})
        except Exception:
            text_style = {}
        family = self.axis_font_combo.currentText().strip()
        for label in tick_texts:
            if family and family != "Default":
                label.set_fontfamily(family)
            if "size" in text_style:
                label.set_fontsize(float(text_style["size"]))
            label.set_fontweight("bold" if text_style.get("bold", False) else "normal")

        current_left, current_right = self.ax.get_xlim()
        desired_left = -0.5
        desired_right = max(0.5, len(labels) - 0.5)
        self.ax.set_xlim(min(current_left, desired_left), max(current_right, desired_right))

    # ------------------------------------------------------------------
    # Axis tick master On / Off
    # ------------------------------------------------------------------
    def _build_tick_master_toggle(self) -> None:
        """Insert independent X/Y/Y2 tick visibility buttons."""
        if hasattr(self, "tick_x_on_button"):
            return

        self.tick_x_on_button = QtWidgets.QPushButton("X On")
        self.tick_y_on_button = QtWidgets.QPushButton("Y On")
        self.tick_y2_on_button = QtWidgets.QPushButton("Y2 On")
        for button in (
            self.tick_x_on_button,
            self.tick_y_on_button,
            self.tick_y2_on_button,
        ):
            button.setCheckable(True)
            button.setChecked(True)

        self.tick_master_widget = QtWidgets.QWidget()
        row_layout = QtWidgets.QHBoxLayout(self.tick_master_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)
        row_layout.addWidget(self.tick_x_on_button)
        row_layout.addWidget(self.tick_y_on_button)
        row_layout.addWidget(self.tick_y2_on_button)
        row_layout.addStretch(1)

        tick_group = None
        widget = getattr(self, "tick_mode_combo", None)
        parent = widget.parentWidget() if widget is not None else None
        while parent is not None:
            if isinstance(parent, QtWidgets.QGroupBox) and parent.title() == "Tick settings":
                tick_group = parent
                break
            parent = parent.parentWidget()

        if tick_group is None:
            for group in self.findChildren(QtWidgets.QGroupBox):
                if group.title() == "Tick settings":
                    tick_group = group
                    break

        if tick_group is None:
            return

        layout = tick_group.layout()
        if isinstance(layout, QtWidgets.QFormLayout):
            layout.insertRow(0, "Visible axes", self.tick_master_widget)
            self.tick_direction_combo = ModernComboBox()
            self.tick_direction_combo.addItems(["Outside", "Inside", "In & Out"])
            self.tick_direction_combo.setCurrentText("Outside")
            layout.insertRow(1, "Direction", self.tick_direction_combo)
        else:
            return

        self.tick_x_on_button.toggled.connect(self._on_tick_master_toggled)
        self.tick_y_on_button.toggled.connect(self._on_tick_master_toggled)
        self.tick_y2_on_button.toggled.connect(self._on_tick_master_toggled)
        self.tick_direction_combo.currentTextChanged.connect(
            self._on_tick_direction_changed
        )
        self.update_axis_tick_option_states()

    def _on_tick_master_toggled(self, *_args: Any) -> None:
        # Manual-plot mode: changing a setting must not mutate/redraw the
        # currently displayed graph.  Only update the control state and mark
        # the project dirty; the new tick visibility is applied by Plot.
        self.update_axis_tick_option_states()
        if hasattr(self, "_update_calculated_canvas_size"):
            self._update_calculated_canvas_size()
        self._mark_project_changed()

    def _on_tick_direction_changed(self, *_args: Any) -> None:
        # Manual-plot mode: defer the visual change until Plot is pressed.
        if hasattr(self, "_update_calculated_canvas_size"):
            self._update_calculated_canvas_size()
        self._mark_project_changed()

    def update_axis_tick_option_states(self, *_args: Any) -> None:
        """Enable subordinate tick controls only when master Tick is On."""
        # This override is also called during the parent constructor, before the
        # master radio buttons have been created. In that phase, treat Tick as On.
        tick_on = (
            not hasattr(self, "tick_x_on_button")
            or any(button.isChecked() for button in (
                self.tick_x_on_button,
                self.tick_y_on_button,
                self.tick_y2_on_button,
            ))
        )
        custom = (
            hasattr(self, "tick_mode_combo")
            and self.tick_mode_combo.currentText() == "Custom"
        )
        minor_on = (
            hasattr(self, "minor_tick_combo")
            and self.minor_tick_combo.currentText() == "On"
        )
        y2_on = (
            getattr(self, "y2_on_radio", None) is not None
            and self.y2_on_radio.isChecked()
        )

        controls = [
            getattr(self, "tick_mode_combo", None),
            getattr(self, "minor_tick_combo", None),
            getattr(self, "tick_direction_combo", None),
        ]
        for control in controls:
            if control is not None:
                control.setEnabled(tick_on)

        if hasattr(self, "tick_width_spin"):
            self.tick_width_spin.setEnabled(False)
        if hasattr(self, "tick_length_spin"):
            self.tick_length_spin.setEnabled(tick_on)
        if hasattr(self, "axis_x_minor_step_edit"):
            categorical_x = (
                hasattr(self, "x_axis_type_combo")
                and self._effective_x_axis_type() == "Categorical"
            )
            self.axis_x_minor_step_edit.setEnabled(
                tick_on and custom and minor_on and not categorical_x
            )
        if hasattr(self, "axis_y_minor_step_edit"):
            self.axis_y_minor_step_edit.setEnabled(tick_on and custom and minor_on)
        if hasattr(self, "axis_y2_minor_step_edit"):
            self.axis_y2_minor_step_edit.setEnabled(
                tick_on and custom and minor_on and y2_on
            )
        self.update_axis_scale_option_states()

    def _apply_tick_master_visibility(self) -> None:
        """Apply independent X/Y/Y2 tick visibility without hiding labels."""
        x_on = not hasattr(self, "tick_x_on_button") or self.tick_x_on_button.isChecked()
        y_on = not hasattr(self, "tick_y_on_button") or self.tick_y_on_button.isChecked()
        y2_on = not hasattr(self, "tick_y2_on_button") or self.tick_y2_on_button.isChecked()
        custom = (
            hasattr(self, "tick_mode_combo")
            and self.tick_mode_combo.currentText() == "Custom"
        )
        direction_text = (
            self.tick_direction_combo.currentText()
            if hasattr(self, "tick_direction_combo")
            else "Outside"
        )
        direction = {
            "Outside": "out",
            "Inside": "in",
            "In & Out": "inout",
        }.get(direction_text, "out")

        if custom:
            major_width = float(self.axis_line_width_spin.value())
            x_major_length = cm_to_points(self.tick_length_spin.value())
            y_major_length = cm_to_points(self.tick_length_spin.value())
            y2_major_length = cm_to_points(self.tick_length_spin.value())
            x_minor_width = y_minor_width = major_width
            x_minor_length = max(0.0, x_major_length * 0.5)
            y_minor_length = max(0.0, y_major_length * 0.5)
            y2_minor_length = max(0.0, y2_major_length * 0.5)
        else:
            major_width = float(self.axis_line_width_spin.value())
            x_major_length = cm_to_points(self.tick_length_spin.value())
            y_major_length = cm_to_points(self.tick_length_spin.value())
            y2_major_length = cm_to_points(self.tick_length_spin.value())
            x_minor_width = major_width
            y_minor_width = major_width
            x_minor_length = x_major_length * 0.5
            y_minor_length = y_major_length * 0.5
            y2_minor_length = y2_major_length * 0.5

        def apply_dimension(axis, dimension, visible, major_length, minor_length, minor_width):
            if axis is None:
                return
            axis.tick_params(
                axis=dimension, which="major", width=major_width,
                length=major_length if visible else 0.0, direction=direction,
            )
            axis.tick_params(
                axis=dimension, which="minor", width=minor_width,
                length=minor_length if visible else 0.0, direction=direction,
            )

        primary_axis = getattr(self, "ax", None)
        secondary_axis = getattr(self, "ax2", None)
        apply_dimension(primary_axis, "x", x_on, x_major_length, x_minor_length, x_minor_width)
        apply_dimension(primary_axis, "y", y_on, y_major_length, y_minor_length, y_minor_width)
        apply_dimension(secondary_axis, "y", y2_on, y2_major_length, y2_minor_length, y_minor_width)

    # ------------------------------------------------------------------
    # Legend layout / symbol sizing
    # ------------------------------------------------------------------
    @staticmethod
    def _configure_legend_spin(
        widget,
        minimum: float,
        maximum: float,
        value: float,
        step: float = 0.05,
    ) -> None:
        widget.setRange(minimum, maximum)
        widget.setDecimals(2)
        widget.setSingleStep(step)
        widget.setValue(value)
        widget.setKeyboardTracking(False)

    def _build_legend_layout_controls(self) -> None:
        """Add visible legend-spacing and symbol-size controls to the Legend page.

        Earlier versions tried to locate the Position combo's QFormLayout.  The
        original Graph Maker actually places those controls in a nested layout,
        so that search can fail silently and no controls appear.  This version
        creates a dedicated group box and inserts it directly into the Legend
        page's top-level layout.
        """
        if hasattr(self, "legend_item_gap_spin"):
            return

        legend_page = None
        legend_index = -1
        if hasattr(self, "ribbon_tabs") and hasattr(self, "settings_stack"):
            for index in range(self.ribbon_tabs.count()):
                if self.ribbon_tabs.tabText(index).strip() == "Legend":
                    legend_index = index
                    legend_page = self.settings_stack.widget(index)
                    break
        if legend_page is None:
            return

        page_layout = legend_page.layout()
        if page_layout is None:
            page_layout = QtWidgets.QVBoxLayout(legend_page)
            page_layout.setContentsMargins(0, 0, 0, 0)

        self.legend_layout_group = QtWidgets.QGroupBox("Layout & Frame", legend_page)
        form_layout = QtWidgets.QFormLayout(self.legend_layout_group)

        self.legend_frame_width_spin = QtWidgets.QDoubleSpinBox()
        self.legend_item_gap_spin = QtWidgets.QDoubleSpinBox()
        self.legend_horizontal_gap_spin = QtWidgets.QDoubleSpinBox()
        self.legend_symbol_text_gap_spin = QtWidgets.QDoubleSpinBox()
        self.legend_symbol_width_spin = QtWidgets.QDoubleSpinBox()
        self.legend_symbol_height_spin = QtWidgets.QDoubleSpinBox()
        self.legend_rows_spin = QtWidgets.QSpinBox()
        self.legend_columns_spin = QtWidgets.QSpinBox()

        self._configure_legend_spin(self.legend_frame_width_spin, 0.00, 20.00, 1.50, 0.10)
        em_cm = self._legend_font_size_points() * 2.54 / 72.0
        for widget, default in (
            (self.legend_item_gap_spin, 0.50),
            (self.legend_horizontal_gap_spin, 2.00),
            (self.legend_symbol_text_gap_spin, 0.80),
            (self.legend_symbol_width_spin, 2.00),
            (self.legend_symbol_height_spin, 0.70),
        ):
            self._configure_legend_spin(widget, 0.00, 100.00, default * em_cm, 0.01)
            widget.setDecimals(4)
            widget.setValue(default * em_cm)
        self.legend_rows_spin.setRange(1, 50)
        self.legend_columns_spin.setRange(1, 50)
        self.legend_rows_spin.setValue(50)
        self.legend_columns_spin.setValue(1)
        self.legend_rows_spin.setToolTip(
            "Maximum rows in the legend grid. More rows are added automatically if needed."
        )
        self.legend_columns_spin.setToolTip("Number of columns in the legend grid.")
        for widget in (self.legend_rows_spin, self.legend_columns_spin):
            widget.setKeyboardTracking(False)
            widget.valueChanged.connect(self._mark_project_changed)

        self.legend_frame_width_spin.setSuffix(" pt")
        self.legend_frame_width_spin.setKeyboardTracking(False)
        self.legend_frame_width_spin.valueChanged.connect(self._mark_project_changed)

        for widget in (
            self.legend_item_gap_spin,
            self.legend_horizontal_gap_spin,
            self.legend_symbol_text_gap_spin,
            self.legend_symbol_width_spin,
            self.legend_symbol_height_spin,
        ):
            widget.setSuffix(" cm")
            widget.setKeyboardTracking(False)
            widget.valueChanged.connect(self._mark_project_changed)

        self.legend_frame_width_spin.setToolTip(
            "Thickness of the legend frame in points. Enabled only when Frame is On."
        )
        self.legend_item_gap_spin.setToolTip(
            "Vertical gap between legend rows in cm. Click Plot to apply."
        )
        self.legend_horizontal_gap_spin.setToolTip(
            "Horizontal gap between legend columns in cm. Click Plot to apply."
        )
        self.legend_symbol_text_gap_spin.setToolTip(
            "Horizontal distance between the symbol and its label."
        )
        self.legend_symbol_width_spin.setToolTip(
            "Legend symbol width. Line thickness and bar pattern size are unchanged."
        )
        self.legend_symbol_height_spin.setToolTip(
            "Legend symbol height. Line thickness and bar pattern size are unchanged."
        )

        form_layout.addRow("Frame width", self.legend_frame_width_spin)
        form_layout.addRow("Item vertical gap", self.legend_item_gap_spin)
        form_layout.addRow("Item horizontal gap", self.legend_horizontal_gap_spin)
        form_layout.addRow("Symbol-text gap", self.legend_symbol_text_gap_spin)
        form_layout.addRow("Symbol width", self.legend_symbol_width_spin)
        form_layout.addRow("Symbol height", self.legend_symbol_height_spin)
        form_layout.addRow("Grid rows", self.legend_rows_spin)
        form_layout.addRow("Grid columns", self.legend_columns_spin)

        for radio_name in ("legend_frame_on_radio", "legend_frame_off_radio"):
            radio = getattr(self, radio_name, None)
            if radio is not None:
                radio.toggled.connect(self._update_legend_layout_control_states)
        self._update_legend_layout_control_states()

        # Insert immediately after the existing basic legend controls whenever
        # possible; otherwise append it.  The page has ample vertical space and
        # the group remains visible without relying on a fragile nested layout.
        inserted = False
        if isinstance(page_layout, QtWidgets.QBoxLayout):
            position_combo = getattr(self, "legend_position_combo", None)
            if position_combo is not None:
                direct_child = position_combo
                while direct_child.parentWidget() is not None and direct_child.parentWidget() is not legend_page:
                    direct_child = direct_child.parentWidget()
                index = page_layout.indexOf(direct_child)
                if index >= 0:
                    page_layout.insertWidget(index + 1, self.legend_layout_group)
                    inserted = True
            if not inserted:
                page_layout.addWidget(self.legend_layout_group)
                inserted = True
        elif isinstance(page_layout, QtWidgets.QGridLayout):
            row = page_layout.rowCount()
            page_layout.addWidget(self.legend_layout_group, row, 0, 1, max(1, page_layout.columnCount()))
            inserted = True
        elif isinstance(page_layout, QtWidgets.QFormLayout):
            page_layout.addRow(self.legend_layout_group)
            inserted = True

        if not inserted:
            # Last-resort fallback for unusual parent layouts.
            self.legend_layout_group.setParent(legend_page)
            self.legend_layout_group.show()

    def _update_legend_layout_control_states(self, *_args: Any) -> None:
        if not hasattr(self, "legend_frame_width_spin"):
            return
        frame_on = (
            not hasattr(self, "legend_frame_on_radio")
            or self.legend_frame_on_radio.isChecked()
        )
        self.legend_frame_width_spin.setEnabled(frame_on)

    def _legend_font_size_points(self) -> float:
        size = self.get_text_styles().get("legend", {}).get("size")
        return float(size) if size is not None else mpl.font_manager.FontProperties(
            size=mpl.rcParams["legend.fontsize"]
        ).get_size_in_points()

    def _legend_layout_state(self) -> dict[str, Any]:
        return {
            "units": "cm",
            "horizontal_gap": float(self.legend_horizontal_gap_spin.value()),
            "frame_width": float(self.legend_frame_width_spin.value())
            if hasattr(self, "legend_frame_width_spin")
            else 0.80,
            "item_gap": float(self.legend_item_gap_spin.value())
            if hasattr(self, "legend_item_gap_spin")
            else 0.50,
            "symbol_text_gap": float(self.legend_symbol_text_gap_spin.value())
            if hasattr(self, "legend_symbol_text_gap_spin")
            else 0.80,
            "symbol_width": float(self.legend_symbol_width_spin.value())
            if hasattr(self, "legend_symbol_width_spin")
            else 2.00,
            "symbol_height": float(self.legend_symbol_height_spin.value())
            if hasattr(self, "legend_symbol_height_spin")
            else 0.70,
            "rows": int(self.legend_rows_spin.value())
            if hasattr(self, "legend_rows_spin") else 50,
            "columns": int(self.legend_columns_spin.value())
            if hasattr(self, "legend_columns_spin") else 1,
        }

    def _restore_legend_layout_state(self, state: dict[str, Any] | None) -> None:
        if not hasattr(self, "legend_item_gap_spin"):
            return
        state = dict(state or {})
        if state.get("units") != "cm":
            em_cm = self._legend_font_size_points() * 2.54 / 72.0
            for key, default in (("item_gap", 0.50), ("horizontal_gap", 2.00),
                                 ("symbol_text_gap", 0.80), ("symbol_width", 2.00),
                                 ("symbol_height", 0.70)):
                legacy_value = float(state.get(key, default))
                # Matplotlib uses height = (0.65 * handleheight + 0.245) em.
                if key == "symbol_height":
                    legacy_value = 0.65 * legacy_value + 0.245
                state[key] = legacy_value * em_cm
        values = (
            (self.legend_horizontal_gap_spin, state.get("horizontal_gap", 0.70)),
            (self.legend_frame_width_spin, state.get("frame_width", 1.50)),
            (self.legend_item_gap_spin, state.get("item_gap", 0.50)),
            (
                self.legend_symbol_text_gap_spin,
                state.get("symbol_text_gap", 0.80),
            ),
            (self.legend_symbol_width_spin, state.get("symbol_width", 2.00)),
            (self.legend_symbol_height_spin, state.get("symbol_height", 0.70)),
        )
        for widget, value in values:
            previous = widget.blockSignals(True)
            try:
                widget.setValue(float(value))
            except (TypeError, ValueError):
                pass
            finally:
                widget.blockSignals(previous)
        for widget, value in (
            (getattr(self, "legend_rows_spin", None), state.get("rows", 50)),
            (getattr(self, "legend_columns_spin", None), state.get("columns", 1)),
        ):
            if widget is None:
                continue
            previous = widget.blockSignals(True)
            try:
                widget.setValue(max(1, int(value)))
            except (TypeError, ValueError):
                pass
            finally:
                widget.blockSignals(previous)
        self._update_legend_layout_control_states()

    @staticmethod
    def _centre_legend_items(legend) -> None:
        """Vertically centre symbols and labels without shifting the text baseline.

        Matplotlib creates each legend label inside a baseline-based TextArea.
        Changing the Text artist itself to ``verticalalignment='center'`` moves
        the glyphs inside that already-sized box and makes the symbol appear low.
        Centre the two boxes in the HPacker, but keep the text on its original
        baseline so their visual centres coincide.
        """
        if legend is None:
            return
        handle_box = getattr(legend, "_legend_handle_box", None)
        if handle_box is not None:
            for column in handle_box.get_children():
                for item_box in column.get_children():
                    if hasattr(item_box, "align"):
                        item_box.align = "center"
        for text in legend.get_texts():
            text.set_verticalalignment("baseline")

    # ------------------------------------------------------------------
    # Typography persistence
    # ------------------------------------------------------------------
    def _install_typography_persistence(self) -> None:
        """Track nested typography controls that the base widget scan cannot see."""
        controls = getattr(self, "text_style_controls", {})
        for size_spin, bold_control in controls.values():
            try:
                size_spin.valueChanged.connect(self._mark_project_changed)
            except Exception:
                pass
            try:
                bold_control.toggled.connect(self._mark_project_changed)
            except Exception:
                pass

    def _typography_state(self) -> dict[str, Any]:
        styles: dict[str, dict[str, Any]] = {}
        for key, pair in getattr(self, "text_style_controls", {}).items():
            try:
                size_spin, bold_control = pair
                styles[str(key)] = {
                    "size": float(size_spin.value()),
                    "bold": bool(bold_control.isChecked()),
                }
            except Exception:
                continue

        font_family = "Default"
        if hasattr(self, "axis_font_combo"):
            font_family = self.axis_font_combo.currentText().strip() or "Default"
        return {"font_family": font_family, "styles": styles}

    def _restore_typography_state(self, state: dict[str, Any] | None) -> None:
        if not isinstance(state, dict) or not state:
            return

        font_family = str(state.get("font_family", "")).strip()
        if font_family and hasattr(self, "axis_font_combo"):
            combo = self.axis_font_combo
            previous = combo.blockSignals(True)
            try:
                index = combo.findText(font_family)
                if index >= 0:
                    combo.setCurrentIndex(index)
                elif combo.isEditable():
                    combo.setEditText(font_family)
            finally:
                combo.blockSignals(previous)

        raw_styles = state.get("styles", {})
        if not isinstance(raw_styles, dict):
            return
        controls = getattr(self, "text_style_controls", {})
        for key, info in raw_styles.items():
            if key not in controls or not isinstance(info, dict):
                continue
            size_spin, bold_control = controls[key]
            old_size = size_spin.blockSignals(True)
            old_bold = bold_control.blockSignals(True)
            try:
                if "size" in info:
                    size_spin.setValue(float(info["size"]))
                if "bold" in info:
                    bold_control.setChecked(bool(info["bold"]))
            except (TypeError, ValueError):
                pass
            finally:
                size_spin.blockSignals(old_size)
                bold_control.blockSignals(old_bold)

    def _rename_line_ui(self) -> None:
        line_page = None
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index) == "Line":
                self.ribbon_tabs.setTabText(index, "Data Series")
                line_page = self.settings_stack.widget(index)
                break

        if line_page is not None:
            for label in line_page.findChildren(QtWidgets.QLabel):
                if label.text().strip() == "Line":
                    label.setText("Data Series")
                    break
            for label in line_page.findChildren(QtWidgets.QLabel):
                if label.text().strip() == "Data series":
                    label.hide()

        if hasattr(self, "line_detail_group"):
            self.line_detail_group.setTitle("Selected data series")

    def _make_line_page_scrollable(self) -> None:
        """Wrap the expanded Line / Bar page in a scroll area."""
        line_index = -1
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index) == "Data Series":
                line_index = index
                break
        if line_index < 0:
            return

        page = self.settings_stack.widget(line_index)
        if page is None or isinstance(page, QtWidgets.QScrollArea):
            return

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.settings_stack.removeWidget(page)
        scroll.setWidget(page)
        self.settings_stack.insertWidget(line_index, scroll)

    # ------------------------------------------------------------------
    # Data table: Plot type column
    # ------------------------------------------------------------------
    @staticmethod
    def _migrate_plot_type(value: str, old_arrangement: str = "Grouped") -> str:
        value = str(value or "Line")
        # v2 stored every bar series as "Bar" and kept the arrangement globally.
        if value == "Bar" and old_arrangement == "Overlay":
            return "Bar-Overlay"
        if value == "Bar" and old_arrangement == "Stacked":
            return "Bar-Stacked"
        if value in PLOT_TYPES:
            return value
        return "Line"

    def _capture_plot_type_state(self) -> dict[str, str]:
        result: dict[str, str] = {}
        if not hasattr(self, "y_table"):
            return result

        for row in range(self.y_table.rowCount()):
            data_item = self.y_table.item(row, 1)
            combo = self.y_table.cellWidget(row, self.PLOT_TYPE_COLUMN)
            if data_item is None:
                continue
            source = data_item.text().strip()
            if not source:
                continue
            value = combo.currentText() if isinstance(combo, QComboBox) else "Line"
            result[source] = self._migrate_plot_type(value)
        return result

    def _install_plot_type_column(
        self,
        saved_types: dict[str, str] | None = None,
    ) -> None:
        if not hasattr(self, "y_table"):
            return

        preserved = self._capture_plot_type_state()
        preserved.update(self._pending_plot_types)
        preserved.update(saved_types or {})

        table = self.y_table
        old_block = table.blockSignals(True)
        try:
            if table.columnCount() < self.PLOT_TYPE_COLUMN + 1:
                table.setColumnCount(self.PLOT_TYPE_COLUMN + 1)

            table.setHorizontalHeaderItem(
                self.PLOT_TYPE_COLUMN,
                QTableWidgetItem("Plot type"),
            )

            header = table.horizontalHeader()
            try:
                header.setSectionResizeMode(
                    self.PLOT_TYPE_COLUMN,
                    QHeaderView.ResizeToContents,
                )
            except Exception:
                pass

            for row in range(table.rowCount()):
                data_item = table.item(row, 1)
                if data_item is None:
                    continue

                source = data_item.text().strip()
                previous = self._migrate_plot_type(preserved.get(source, "Line"))

                combo = table.cellWidget(row, self.PLOT_TYPE_COLUMN)
                if not isinstance(combo, QComboBox):
                    combo = QComboBox()
                    table.setCellWidget(row, self.PLOT_TYPE_COLUMN, combo)

                old = combo.blockSignals(True)
                combo.clear()
                combo.addItems(PLOT_TYPES)
                combo.setCurrentText(previous)
                combo.blockSignals(old)

                # Reconnect each newly installed combo exactly once.
                if not bool(combo.property("lineBarTypeConnected")):
                    combo.currentTextChanged.connect(
                        lambda value, name=source: self._on_plot_type_changed(name, value)
                    )
                    combo.setProperty("lineBarTypeConnected", True)

            self._pending_plot_types = {}
        finally:
            table.blockSignals(old_block)

    def _on_plot_type_changed(self, source: str, value: str) -> None:
        value = self._migrate_plot_type(value)
        if value in BAR_TYPES:
            self.ensure_bar_setting(source)
        self.update_line_series_list()
        current = self.get_current_line_source()
        if current == source:
            self.load_line_setting(self.line_list.currentRow())
        self._mark_project_changed()

    def refresh_columns(self):
        previous = self._capture_plot_type_state()
        previous.update(self._pending_plot_types)
        previous_x = {
            self.y_table.item(row, 1).text().strip(): self.y_table.cellWidget(row, 3).currentText()
            for row in range(self.y_table.rowCount())
            if self.y_table.item(row, 1) is not None and isinstance(self.y_table.cellWidget(row, 3), QComboBox)
        }
        super().refresh_columns()
        self._install_plot_type_column(previous)
        for combo in self._additional_x_combos:
            selected = combo.currentText()
            blocked = combo.blockSignals(True)
            combo.clear()
            combo.addItems([self.x_combo.itemText(i) for i in range(self.x_combo.count())])
            combo.setCurrentText(selected)
            combo.blockSignals(blocked)
        self._install_series_x_column(previous_x)
        self.update_line_series_list()

    def _install_series_x_column(self, saved=None):
        table = self.y_table
        table.setHorizontalHeaderItem(3, QTableWidgetItem("Type"))
        count = len(self._additional_x_combos) + 1
        choices = [f"Y{side}.{index}" for index in range(1, count + 1) for side in (1, 2)] if count > 1 else ["Y1", "Y2"]
        for row in range(table.rowCount()):
            item = table.item(row, 1)
            if item is None:
                continue
            combo = table.cellWidget(row, 3)
            if not isinstance(combo, QComboBox):
                continue
            previous = (saved or {}).get(item.text().strip(), combo.currentText()) or "Y1"
            side = previous.split(".")[0]
            if count > 1 and "." not in previous:
                previous += ".1"
            if count == 1:
                previous = side
            blocked = combo.blockSignals(True)
            combo.clear()
            combo.addItems(choices)
            combo.setCurrentText(previous if previous in choices else choices[0])
            combo.blockSignals(blocked)
            combo.setToolTip("Y1 = left axis; Y2 = right axis. After adding X data, the suffix selects its number (Y1.2 uses X data 2 on the left axis).")
            if not combo.property("seriesXConnected"):
                combo.currentIndexChanged.connect(self._on_series_x_changed)
                combo.setProperty("seriesXConnected", True)
        self.sync_y2_from_data_table()
        if getattr(self, "_history_installed", False):
            self._connect_live_history_widgets()

    def _on_series_x_changed(self, *_args):
        self._update_x_axis_type_states()
        self._mark_project_changed()

    def get_plot_type_for_source(self, source_name: str) -> str:
        for row in range(self.y_table.rowCount()):
            data_item = self.y_table.item(row, 1)
            if data_item is None or data_item.text().strip() != source_name:
                continue
            combo = self.y_table.cellWidget(row, self.PLOT_TYPE_COLUMN)
            value = combo.currentText() if isinstance(combo, QComboBox) else "Line"
            return self._migrate_plot_type(value)
        return "Line"

    def _selected_series_info(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for row in range(self.y_table.rowCount()):
            use_item = self.y_table.item(row, 0)
            data_item = self.y_table.item(row, 1)
            legend_item = self.y_table.item(row, 2)
            axis_combo = self.y_table.cellWidget(row, 3)
            plot_combo = self.y_table.cellWidget(row, self.PLOT_TYPE_COLUMN)

            if use_item is None or use_item.checkState() != Qt.Checked:
                continue
            if data_item is None:
                continue

            source = data_item.text().strip()
            label = legend_item.text().strip() if legend_item is not None else source
            if not label:
                label = source
            y_type = axis_combo.currentText() if isinstance(axis_combo, QComboBox) else "Y1"
            plot_type = plot_combo.currentText() if isinstance(plot_combo, QComboBox) else "Line"

            rows.append({
                "source": source,
                "label": label,
                "y_type": "Y2" if y_type.split(".")[0] == "Y2" else "Y1",
                "plot_type": self._migrate_plot_type(plot_type),
            })
        return rows

    # ------------------------------------------------------------------
    # Line / Bar series-order table
    # ------------------------------------------------------------------
    def _replace_line_list_with_table(self) -> None:
        old_list = self.line_list
        parent = old_list.parentWidget()
        layout = parent.layout() if parent is not None else None

        table = SeriesOrderTable(parent)
        if layout is not None:
            layout.replaceWidget(old_list, table)
        old_list.setParent(None)
        old_list.deleteLater()

        self.line_list = table
        self.line_list.currentRowChanged.connect(self.load_line_setting)
        self.line_list.orderChanged.connect(self.on_line_series_reordered)

    @staticmethod
    def _read_table_source(table: SeriesOrderTable, row: int) -> str | None:
        item = table.item(row, 1)
        if item is None:
            return None
        source = item.data(Qt.UserRole)
        return str(source) if source else item.text().strip()

    def update_line_series_list(self):
        if not hasattr(self, "line_list"):
            return
        if not isinstance(self.line_list, SeriesOrderTable):
            return super().update_line_series_list()

        current_source = self.get_current_line_source()
        series = self.get_selected_series_info()
        selected_sources = [source for source, _label in series]
        display_map = {source: label for source, label in series}

        ordered_sources = [
            source for source in self.line_order if source in selected_sources
        ]
        ordered_sources += [
            source for source in selected_sources if source not in ordered_sources
        ]
        self.line_order = ordered_sources

        self.line_list.blockSignals(True)
        try:
            self.line_list.setRowCount(len(ordered_sources))
            selected_row = -1
            for row, source in enumerate(ordered_sources):
                number_item = QTableWidgetItem(str(row + 1))
                number_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                number_item.setFlags(number_item.flags() & ~Qt.ItemIsEditable)

                data_item = QTableWidgetItem(source)
                data_item.setData(Qt.UserRole, source)
                data_item.setFlags(data_item.flags() & ~Qt.ItemIsEditable)
                label = display_map.get(source, source)
                if label != source:
                    data_item.setToolTip(f"Legend: {label}")

                type_item = QTableWidgetItem(self.get_plot_type_for_source(source))
                type_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                type_item.setFlags(type_item.flags() & ~Qt.ItemIsEditable)

                self.line_list.setItem(row, 0, number_item)
                self.line_list.setItem(row, 1, data_item)
                self.line_list.setItem(row, 2, type_item)

                self.ensure_line_setting(source)
                if self._is_bar_type(type_item.text()):
                    self.ensure_bar_setting(source)
                if source == current_source:
                    selected_row = row
        finally:
            self.line_list.blockSignals(False)

        if self.line_list.rowCount() > 0:
            if selected_row < 0:
                selected_row = 0
            self.line_list.setCurrentRow(selected_row)
            self.load_line_setting(selected_row)
        else:
            self.line_detail_group.setEnabled(False)

    def on_line_series_reordered(self, *_args):
        if not isinstance(getattr(self, "line_list", None), SeriesOrderTable):
            return super().on_line_series_reordered(*_args)
        self.line_order = []
        for row in range(self.line_list.rowCount()):
            source = self._read_table_source(self.line_list, row)
            if source:
                self.line_order.append(source)
        self._mark_project_changed()
        current_row = self.line_list.currentRow()
        if current_row >= 0:
            self.load_line_setting(current_row)

    def get_line_order(self, selected_y):
        ordered = [source for source in self.line_order if source in selected_y]
        ordered += [source for source in selected_y if source not in ordered]
        self.line_order = list(ordered)
        return ordered

    def get_current_line_source(self):
        if not hasattr(self, "line_list"):
            return None
        if not isinstance(self.line_list, SeriesOrderTable):
            return super().get_current_line_source()
        row = self.line_list.currentRow()
        return self._read_table_source(self.line_list, row) if row >= 0 else None

    def _automatic_series_color(self, source: str | None) -> str:
        """Return the actual Matplotlib cycle colour used by a series."""
        cycle = mpl.rcParams["axes.prop_cycle"].by_key().get("color", ["#1F77B4"])
        sources = [item["source"] for item in self._selected_series_info()]
        try:
            index = sources.index(source)
        except (ValueError, TypeError):
            index = 0
        return mpl.colors.to_hex(cycle[index % len(cycle)], keep_alpha=False).upper()

    def _effective_line_color(self, source: str | None, setting=None) -> str:
        setting = setting or (self.ensure_line_setting(source) if source else {})
        return (setting.get("color") or self._automatic_series_color(source)).upper()

    def update_line_color_button(self, setting_or_color):
        if isinstance(setting_or_color, dict):
            setting = setting_or_color
            mode = setting.get("color_mode", "auto" if not setting.get("color") else "solid")
            if mode == "auto":
                self._set_color_button(
                    self.line_color_button,
                    self._automatic_series_color(self.get_current_line_source()),
                )
                return
        return super().update_line_color_button(setting_or_color)

    def update_line_marker_face_button(self, setting):
        mode = setting.get("marker_face_mode", "auto" if not setting.get("marker_face_color") else "solid")
        if mode == "auto":
            self._set_color_button(
                self.line_marker_face_button,
                self._effective_line_color(self.get_current_line_source(), setting),
            )
            return
        return super().update_line_marker_face_button(setting)

    def reset_line_marker_edge_color(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_line_setting(source)
        setting["marker_edge_color"] = None
        self._set_color_button(
            self.line_marker_edge_button,
            self._effective_line_color(source, setting),
        )
        self._mark_project_changed()

    # ------------------------------------------------------------------
    # Integrated bar controls
    # ------------------------------------------------------------------
    def _build_integrated_bar_controls(self) -> None:
        # Geometry and style are both per-series and live inside Selected Series.
        # They are visible only while a Bar / Bar-Overlay / Bar-Stacked series is selected.
        self.bar_geometry_group = QtWidgets.QGroupBox("Bar geometry")
        geometry_form = QtWidgets.QFormLayout(self.bar_geometry_group)

        self.bar_width_ratio_spin = QtWidgets.QDoubleSpinBox()
        self.bar_width_ratio_spin.setRange(0.01, 1.50)
        self.bar_width_ratio_spin.setDecimals(3)
        self.bar_width_ratio_spin.setSingleStep(0.01)
        self.bar_width_ratio_spin.setValue(0.18)
        self.bar_width_ratio_spin.setToolTip(
            "선택한 막대 자체의 폭을 인접 X 간격에 대한 비율로 지정합니다.\n"
            "Overlay 계열도 각자 다른 폭을 가질 수 있습니다."
        )
        geometry_form.addRow("Bar width ratio", self.bar_width_ratio_spin)

        self.bar_left_gap_spin = QtWidgets.QDoubleSpinBox()
        self.bar_left_gap_spin.setRange(0.0, 1.50)
        self.bar_left_gap_spin.setDecimals(3)
        self.bar_left_gap_spin.setSingleStep(0.01)
        self.bar_left_gap_spin.setValue(0.04)
        self.bar_left_gap_spin.setToolTip(
            "현재 막대 그룹과 왼쪽 막대 그룹 사이의 추가 간격입니다.\n"
            "같은 Overlay / Stacked 그룹의 모든 계열에 함께 적용됩니다."
        )
        geometry_form.addRow("Left gap ratio", self.bar_left_gap_spin)

        self.bar_right_gap_spin = QtWidgets.QDoubleSpinBox()
        self.bar_right_gap_spin.setRange(0.0, 1.50)
        self.bar_right_gap_spin.setDecimals(3)
        self.bar_right_gap_spin.setSingleStep(0.01)
        self.bar_right_gap_spin.setValue(0.04)
        self.bar_right_gap_spin.setToolTip(
            "현재 막대 그룹과 오른쪽 막대 그룹 사이의 추가 간격입니다.\n"
            "같은 Overlay / Stacked 그룹의 모든 계열에 함께 적용됩니다."
        )
        geometry_form.addRow("Right gap ratio", self.bar_right_gap_spin)

        bar_rule = QtWidgets.QLabel(
            "Bar = 새 그룹 · Bar-Overlay = 현재 그룹 중심에 겹침 · "
            "Bar-Stacked = 현재 그룹 위에 누적"
        )
        bar_rule.setWordWrap(True)
        bar_rule.setStyleSheet("color: #666666;")
        geometry_form.addRow(bar_rule)

        self.line_detail_group.layout().addWidget(self.bar_geometry_group)
        self.bar_geometry_group.setVisible(False)

        self.bar_detail_group = QtWidgets.QGroupBox("Bar Color & Pattern")
        detail_form = QtWidgets.QFormLayout(self.bar_detail_group)

        self.bar_face_button = QtWidgets.QPushButton("Auto")
        self.bar_face_auto_button = QtWidgets.QPushButton("Auto color")
        self.bar_face_button.clicked.connect(self.choose_bar_face)
        self.bar_face_auto_button.clicked.connect(self.reset_bar_face)
        face_widget = QtWidgets.QWidget()
        face_layout = QtWidgets.QHBoxLayout(face_widget)
        face_layout.setContentsMargins(0, 0, 0, 0)
        face_layout.setSpacing(6)
        face_layout.addWidget(self.bar_face_button, 1)
        face_layout.addWidget(self.bar_face_auto_button)
        detail_form.addRow("Face / gradient", face_widget)

        self.bar_edge_button = QtWidgets.QPushButton("#000000")
        self.bar_edge_auto_button = QtWidgets.QPushButton("Auto color")
        self.bar_edge_button.clicked.connect(self.choose_bar_edge_color)
        self.bar_edge_auto_button.clicked.connect(self.reset_bar_edge_color)
        edge_widget = QtWidgets.QWidget()
        edge_layout = QtWidgets.QHBoxLayout(edge_widget)
        edge_layout.setContentsMargins(0, 0, 0, 0)
        edge_layout.setSpacing(6)
        edge_layout.addWidget(self.bar_edge_button, 1)
        edge_layout.addWidget(self.bar_edge_auto_button)
        detail_form.addRow("Edge color", edge_widget)

        self.bar_edge_width_spin = QtWidgets.QDoubleSpinBox()
        self.bar_edge_width_spin.setRange(0.0, 10.0)
        self.bar_edge_width_spin.setDecimals(2)
        self.bar_edge_width_spin.setSingleStep(0.1)
        self.bar_edge_width_spin.setValue(1.5)
        detail_form.addRow("Edge width", self.bar_edge_width_spin)

        self.bar_opacity_spin = QtWidgets.QDoubleSpinBox()
        self.bar_opacity_spin.setRange(0.0, 1.0)
        self.bar_opacity_spin.setDecimals(2)
        self.bar_opacity_spin.setSingleStep(0.05)
        self.bar_opacity_spin.setValue(1.0)
        detail_form.addRow("Opacity", self.bar_opacity_spin)

        self.bar_pattern_combo = QComboBox()
        self.bar_pattern_combo.addItems(PATTERN_TYPES)
        detail_form.addRow("Pattern", self.bar_pattern_combo)

        self.bar_pattern_color_button = QtWidgets.QPushButton("#000000")
        self.bar_pattern_color_auto_button = QtWidgets.QPushButton("Auto color")
        self.bar_pattern_color_button.clicked.connect(self.choose_bar_pattern_color)
        self.bar_pattern_color_auto_button.clicked.connect(self.reset_bar_pattern_color)
        pattern_color_widget = QtWidgets.QWidget()
        pattern_color_layout = QtWidgets.QHBoxLayout(pattern_color_widget)
        pattern_color_layout.setContentsMargins(0, 0, 0, 0)
        pattern_color_layout.setSpacing(6)
        pattern_color_layout.addWidget(self.bar_pattern_color_button, 1)
        pattern_color_layout.addWidget(self.bar_pattern_color_auto_button)
        detail_form.addRow("Pattern color", pattern_color_widget)

        self.bar_pattern_spacing_spin = QtWidgets.QDoubleSpinBox()
        self.bar_pattern_spacing_spin.setRange(2.0, 100.0)
        self.bar_pattern_spacing_spin.setDecimals(1)
        self.bar_pattern_spacing_spin.setSingleStep(1.0)
        self.bar_pattern_spacing_spin.setValue(10.0)
        self.bar_pattern_spacing_spin.setSuffix(" pt")
        detail_form.addRow("Pattern spacing", self.bar_pattern_spacing_spin)

        self.bar_dot_size_spin = QtWidgets.QDoubleSpinBox()
        self.bar_dot_size_spin.setRange(0.2, 30.0)
        self.bar_dot_size_spin.setDecimals(1)
        self.bar_dot_size_spin.setSingleStep(0.5)
        self.bar_dot_size_spin.setValue(2.5)
        self.bar_dot_size_spin.setSuffix(" pt")
        detail_form.addRow("Dot size", self.bar_dot_size_spin)

        self.bar_pattern_angle_spin = QtWidgets.QDoubleSpinBox()
        self.bar_pattern_angle_spin.setRange(0.0, 180.0)
        self.bar_pattern_angle_spin.setDecimals(1)
        self.bar_pattern_angle_spin.setSingleStep(5.0)
        self.bar_pattern_angle_spin.setValue(45.0)
        self.bar_pattern_angle_spin.setSuffix("°")
        detail_form.addRow("Hatch angle", self.bar_pattern_angle_spin)

        self.bar_pattern_width_spin = QtWidgets.QDoubleSpinBox()
        self.bar_pattern_width_spin.setRange(0.1, 10.0)
        self.bar_pattern_width_spin.setDecimals(2)
        self.bar_pattern_width_spin.setSingleStep(0.1)
        self.bar_pattern_width_spin.setValue(1.5)
        detail_form.addRow("Pattern thickness", self.bar_pattern_width_spin)

        self.line_detail_group.layout().addWidget(self.bar_detail_group)
        self.bar_detail_group.setVisible(False)

        for widget in (
            self.bar_width_ratio_spin,
            self.bar_left_gap_spin,
            self.bar_right_gap_spin,
            self.bar_edge_width_spin,
            self.bar_opacity_spin,
            self.bar_pattern_spacing_spin,
            self.bar_dot_size_spin,
            self.bar_pattern_angle_spin,
            self.bar_pattern_width_spin,
        ):
            widget.valueChanged.connect(self.save_current_line_setting)

        self.bar_pattern_combo.currentTextChanged.connect(self.on_bar_pattern_changed)

        self._set_color_button(self.bar_edge_button, "#000000")
        self._set_color_button(self.bar_pattern_color_button, "#000000")
        self.update_bar_pattern_option_states()

    def ensure_bar_setting(self, source_name: str) -> dict[str, Any]:
        if source_name not in self.bar_settings:
            self.bar_settings[source_name] = {
                "bar_width_ratio": 0.18,
                "left_gap_ratio": 0.04,
                "right_gap_ratio": 0.04,
                "face_mode": "auto",
                "face_color": None,
                "gradient_start": "#0072BD",
                "gradient_end": "#D95319",
                "gradient_stops": [
                    {"position": 0.0, "color": "#0072BD"},
                    {"position": 100.0, "color": "#D95319"},
                ],
                "gradient_direction": "Bottom → Top",
                "edge_color": "#000000",
                "edge_width": 1.5,
                "opacity": 1.0,
                "pattern": "None",
                "pattern_color": "#000000",
                "pattern_spacing": 10.0,
                "dot_size": 2.5,
                "pattern_angle": 45.0,
                "pattern_width": 1.5,
            }
        return self.bar_settings[source_name]

    def _bar_groups_by_axis(self) -> dict[str, list[list[dict[str, str]]]]:
        """Return one shared bar-group plan across Y1 and Y2.

        Y1 and Y2 share the same X axis, so their horizontal bar slots must be
        planned together.  Planning each vertical axis independently makes the
        first Y1 Bar and the first Y2 Bar occupy the same X position and overlap.

        A plain Bar starts a new shared left-to-right group. Bar-Overlay and
        Bar-Stacked attach to the current shared group, regardless of whether the
        series uses Y1 or Y2. Heights are still rendered against their own axis.
        """
        ordered = self._ordered_selected_items(self._selected_series_info())
        groups: list[list[dict[str, str]]] = []
        for item in ordered:
            if not self._is_bar_type(item["plot_type"]):
                continue
            if item["plot_type"] == "Bar" or not groups:
                groups.append([])
            groups[-1].append(item)
        return {"shared": groups} if groups else {}

    def _bar_group_context(self, source: str | None):
        if not source:
            return None
        for y_type, groups in self._bar_groups_by_axis().items():
            for group_index, group in enumerate(groups):
                sources = [item["source"] for item in group]
                if source in sources:
                    return {
                        "y_type": y_type,
                        "group_index": group_index,
                        "group_count": len(groups),
                        "sources": sources,
                    }
        return None

    def _sync_group_gap_settings(
        self,
        source: str,
        left_gap: float,
        right_gap: float,
    ) -> None:
        context = self._bar_group_context(source)
        sources = context["sources"] if context else [source]
        for group_source in sources:
            setting = self.ensure_bar_setting(group_source)
            setting["left_gap_ratio"] = float(left_gap)
            setting["right_gap_ratio"] = float(right_gap)

    def _update_bar_geometry_option_states(self) -> None:
        if not hasattr(self, "bar_left_gap_spin"):
            return
        source = self.get_current_line_source()
        context = self._bar_group_context(source)
        if context is None:
            self.bar_left_gap_spin.setEnabled(False)
            self.bar_right_gap_spin.setEnabled(False)
            return

        group_index = int(context["group_index"])
        group_count = int(context["group_count"])
        self.bar_left_gap_spin.setEnabled(group_index > 0)
        self.bar_right_gap_spin.setEnabled(group_index < group_count - 1)

    def load_line_setting(self, row):
        # During the parent constructor the original QListWidget may still exist.
        if not isinstance(getattr(self, "line_list", None), SeriesOrderTable):
            return super().load_line_setting(row)
        super().load_line_setting(row)
        if not hasattr(self, "bar_detail_group"):
            return

        source = self.get_current_line_source()
        if source is None:
            self.bar_geometry_group.setVisible(False)
            self.bar_detail_group.setVisible(False)
            return

        line_setting = self.ensure_line_setting(source)
        if not line_setting.get("marker_edge_color"):
            self._set_color_button(
                self.line_marker_edge_button,
                self._effective_line_color(source, line_setting),
            )

        plot_type = self.get_plot_type_for_source(source)
        self.line_detail_group.setTitle(f"Selected data series — {plot_type}")
        is_bar = self._is_bar_type(plot_type)

        if is_bar:
            setting = self.ensure_bar_setting(source)
            context = self._bar_group_context(source)
            if context and context["sources"]:
                group_setting = self.ensure_bar_setting(context["sources"][0])
            else:
                group_setting = setting

            self._updating_bar_details = True
            try:
                self.bar_width_ratio_spin.setValue(float(setting.get("bar_width_ratio", 0.18)))
                self.bar_left_gap_spin.setValue(float(group_setting.get("left_gap_ratio", 0.04)))
                self.bar_right_gap_spin.setValue(float(group_setting.get("right_gap_ratio", 0.04)))
                self.bar_edge_width_spin.setValue(float(setting.get("edge_width", 1.5)))
                self.bar_opacity_spin.setValue(float(setting.get("opacity", 1.0)))
                self.bar_pattern_combo.setCurrentText(setting.get("pattern", "None"))
                self.bar_pattern_spacing_spin.setValue(float(setting.get("pattern_spacing", 10.0)))
                self.bar_dot_size_spin.setValue(float(setting.get("dot_size", 2.5)))
                self.bar_pattern_angle_spin.setValue(float(setting.get("pattern_angle", 45.0)))
                self.bar_pattern_width_spin.setValue(float(setting.get("pattern_width", 1.5)))
                self.update_bar_face_button(setting)
                auto_color = self._automatic_series_color(source)
                edge_color = setting.get("edge_color") or auto_color
                self._set_color_button(self.bar_edge_button, edge_color)
                self._set_color_button(
                    self.bar_pattern_color_button,
                    setting.get("pattern_color") or edge_color,
                )
            finally:
                self._updating_bar_details = False

        self.update_line_option_states()
        self.update_bar_pattern_option_states()
        self._update_bar_geometry_option_states()

    def update_line_option_states(self):
        super().update_line_option_states()
        if not hasattr(self, "bar_detail_group"):
            return

        source = self.get_current_line_source()
        plot_type = self.get_plot_type_for_source(source) if source else "Line"
        is_bar = self._is_bar_type(plot_type)
        is_scatter = plot_type == "Scatter"
        if is_scatter and self.line_marker_combo.currentText() == "None":
            # Rendering already defaults Scatter to Circle. Show the same
            # shape in the editor so its size and stroke controls are usable.
            blocked = self.line_marker_combo.blockSignals(True)
            self.line_marker_combo.setCurrentText("Circle")
            self.line_marker_combo.blockSignals(blocked)
            if source:
                self.ensure_line_setting(source)["marker"] = "Circle"
        none_index = self.line_marker_combo.findText("None")
        if none_index >= 0:
            self.line_marker_combo.model().item(none_index).setEnabled(not is_scatter)

        line_widgets = [
            self.line_color_button,
            self.line_color_auto_button,
            self.line_width_spin,
            self.line_style_combo,
            self.line_gap_spin,
            self.line_marker_combo,
            self.line_marker_width_spin,
            self.line_marker_height_spin,
            self.line_marker_ratio_lock,
            self.line_marker_edge_width_spin,
            self.line_marker_rotation_spin,
            self.line_marker_arm_ratio_spin,
            self.line_marker_polygon_sides_spin,
            self.line_marker_polygon_diameter_spin,
            self.line_marker_edge_button,
            self.line_marker_edge_auto_button,
            self.line_marker_face_button,
            self.line_marker_face_auto_button,
        ]
        if is_bar:
            for widget in line_widgets:
                widget.setEnabled(False)
        else:
            for widget in line_widgets:
                widget.setEnabled(True)
            super().update_line_option_states()

        self.bar_geometry_group.setVisible(is_bar)
        self.bar_detail_group.setVisible(is_bar)
        for group_name in (
            "line_style_group", "line_marker_geometry_group", "line_color_stroke_group"
        ):
            group = getattr(self, group_name, None)
            if group is not None:
                group.setVisible(not is_bar)
        self.line_style_group.setEnabled(not is_scatter and not is_bar)
        self._update_bar_geometry_option_states()

    def save_current_line_setting(self, *_args):
        # Selecting another series reloads the Line controls first and then the
        # Bar controls.  QSpinBox/QComboBox emit their normal change signals
        # during that reload.  In the subclass those signals used to continue
        # past the parent guard and write the previously displayed Bar values
        # into the newly selected series, making all series appear to share one
        # setting.  Never persist either half of the detail panel while it is
        # being populated programmatically.
        if self._updating_line_details or self._updating_bar_details:
            return

        super().save_current_line_setting()
        if not hasattr(self, "bar_detail_group"):
            return

        source = self.get_current_line_source()
        if source is None or not self._is_bar_type(self.get_plot_type_for_source(source)):
            return

        setting = self.ensure_bar_setting(source)
        setting["bar_width_ratio"] = float(self.bar_width_ratio_spin.value())

        context = self._bar_group_context(source)
        left_gap = float(self.bar_left_gap_spin.value())
        right_gap = float(self.bar_right_gap_spin.value())
        if context is not None:
            if int(context["group_index"]) == 0:
                left_gap = 0.0
            if int(context["group_index"]) == int(context["group_count"]) - 1:
                right_gap = 0.0
        self._sync_group_gap_settings(source, left_gap, right_gap)

        setting["edge_width"] = float(self.bar_edge_width_spin.value())
        setting["opacity"] = float(self.bar_opacity_spin.value())
        setting["pattern"] = self.bar_pattern_combo.currentText()
        setting["pattern_spacing"] = float(self.bar_pattern_spacing_spin.value())
        setting["dot_size"] = float(self.bar_dot_size_spin.value())
        setting["pattern_angle"] = float(self.bar_pattern_angle_spin.value())
        setting["pattern_width"] = float(self.bar_pattern_width_spin.value())
        self._mark_project_changed()

    def update_bar_face_button(self, setting: dict[str, Any]) -> None:
        mode = setting.get("face_mode", "auto")
        if mode == "auto":
            self._set_color_button(
                self.bar_face_button,
                self._automatic_series_color(self.get_current_line_source()),
            )
        elif mode == "gradient":
            stops = base.normalize_gradient_stops(
                setting.get("gradient_stops"),
                setting.get("gradient_start", "#0072BD"),
                setting.get("gradient_end", "#D95319"),
            )
            self._set_gradient_stops_button(
                self.bar_face_button,
                stops,
                "Gradient",
                setting.get("gradient_direction", "Bottom → Top"),
            )
        else:
            self._set_color_button(
                self.bar_face_button,
                setting.get("face_color") or "#000000",
            )

    def choose_bar_face(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        mode = setting.get("face_mode", "auto")
        spec = {
            "mode": "gradient" if mode == "gradient" else "solid",
            "color": setting.get("face_color") or "#0072BD",
            "start_color": setting.get("gradient_start", "#0072BD"),
            "end_color": setting.get("gradient_end", "#D95319"),
            "stops": setting.get("gradient_stops"),
            "direction": setting.get("gradient_direction", "Bottom → Top"),
        }
        dialog = base.GradientColorDialog(
            self,
            "Bar face / gradient",
            spec,
            base.MARKER_GRADIENT_DIRECTIONS,
        )
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        if result["mode"] == "gradient":
            setting["face_mode"] = "gradient"
            setting["face_color"] = result["start_color"]
            setting["gradient_start"] = result["start_color"]
            setting["gradient_end"] = result["end_color"]
            setting["gradient_stops"] = result["stops"]
            setting["gradient_direction"] = result["direction"]
        else:
            setting["face_mode"] = "solid"
            setting["face_color"] = result["color"]
        self.update_bar_face_button(setting)
        self._mark_project_changed()

    def reset_bar_face(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        setting["face_mode"] = "auto"
        setting["face_color"] = None
        self.update_bar_face_button(setting)
        self._mark_project_changed()

    def choose_bar_edge_color(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        initial = setting.get("edge_color") or "#000000"
        color = QColorDialog.getColor(QtGui.QColor(initial), self, "Bar edge color")
        if color.isValid():
            setting["edge_color"] = color.name()
            self._set_color_button(self.bar_edge_button, color.name())
            self._mark_project_changed()

    def reset_bar_edge_color(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        setting["edge_color"] = None
        self._set_color_button(self.bar_edge_button, self._automatic_series_color(source))
        self._mark_project_changed()

    def choose_bar_pattern_color(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        initial = setting.get("pattern_color") or "#000000"
        color = QColorDialog.getColor(QtGui.QColor(initial), self, "Bar pattern color")
        if color.isValid():
            setting["pattern_color"] = color.name()
            self._set_color_button(self.bar_pattern_color_button, color.name())
            self._mark_project_changed()

    def reset_bar_pattern_color(self):
        source = self.get_current_line_source()
        if source is None:
            return
        setting = self.ensure_bar_setting(source)
        setting["pattern_color"] = None
        edge_color = setting.get("edge_color") or self._automatic_series_color(source)
        self._set_color_button(self.bar_pattern_color_button, edge_color)
        self._mark_project_changed()

    def on_bar_pattern_changed(self, *_args):
        self.update_bar_pattern_option_states()
        self.save_current_line_setting()

    def update_bar_pattern_option_states(self):
        if not hasattr(self, "bar_pattern_combo"):
            return
        pattern = self.bar_pattern_combo.currentText()
        enabled = pattern != "None"
        for widget in (
            self.bar_pattern_color_button,
            self.bar_pattern_color_auto_button,
            self.bar_pattern_spacing_spin,
            self.bar_pattern_width_spin,
        ):
            widget.setEnabled(enabled)
        self.bar_dot_size_spin.setEnabled(pattern == "Dots")
        self.bar_pattern_angle_spin.setEnabled(
            pattern in {"Hatch", "Cross hatch (X)"}
        )

    # ------------------------------------------------------------------
    # Project persistence
    # ------------------------------------------------------------------
    def _chart_state(self) -> dict[str, Any]:
        self.save_current_line_setting()
        return {
            "plot_types": self._capture_plot_type_state(),
            "bar_settings": copy.deepcopy(self.bar_settings),
            "tick_axes": {
                "x": self.tick_x_on_button.isChecked(),
                "y": self.tick_y_on_button.isChecked(),
                "y2": self.tick_y2_on_button.isChecked(),
            } if hasattr(self, "tick_x_on_button") else {"x": True, "y": True, "y2": True},
            "tick_direction": (
                self.tick_direction_combo.currentText()
                if hasattr(self, "tick_direction_combo")
                else "Outside"
            ),
            "legend_layout": self._legend_layout_state(),
            "typography": self._typography_state(),
            "x_axis": self._x_axis_state(),
            "series_order": list(getattr(self, "line_order", [])),
        }

    def _restore_chart_state(self, state: dict[str, Any] | None) -> None:
        state = dict(state or {})
        self._update_size_mode_controls()

        raw_order = state.get("series_order", [])
        if isinstance(raw_order, (list, tuple)):
            self.line_order = [
                str(source) for source in raw_order
                if str(source).strip()
            ]

        legacy_tick_on = bool(state.get("tick_on", True))
        tick_axes = state.get("tick_axes")
        if not isinstance(tick_axes, dict):
            tick_axes = {"x": legacy_tick_on, "y": legacy_tick_on, "y2": legacy_tick_on}
        if hasattr(self, "tick_x_on_button"):
            for key, button in (
                ("x", self.tick_x_on_button),
                ("y", self.tick_y_on_button),
                ("y2", self.tick_y2_on_button),
            ):
                previous = button.blockSignals(True)
                button.setChecked(bool(tick_axes.get(key, True)))
                button.blockSignals(previous)
            self.update_axis_tick_option_states()

        if hasattr(self, "tick_direction_combo"):
            tick_direction = str(state.get("tick_direction", "Outside"))
            if tick_direction not in {"Outside", "Inside", "In & Out"}:
                tick_direction = "Outside"
            previous = self.tick_direction_combo.blockSignals(True)
            self.tick_direction_combo.setCurrentText(tick_direction)
            self.tick_direction_combo.blockSignals(previous)

        self._restore_typography_state(state.get("typography"))
        self._restore_legend_layout_state(state.get("legend_layout"))
        self._restore_x_axis_state(state.get("x_axis"))

        old_arrangement = str(state.get("bar_arrangement", "Grouped"))
        raw_types = state.get("plot_types", {})
        if isinstance(raw_types, dict):
            self._pending_plot_types = {
                str(source): self._migrate_plot_type(str(value), old_arrangement)
                for source, value in raw_types.items()
            }

        old_width = float(state.get("bar_width_ratio", 0.18))
        old_gap = float(state.get("bar_inner_gap_ratio", 0.04))
        old_overlay = float(state.get("bar_overlay_width_ratio", 0.70))
        raw_bar_settings = state.get("bar_settings", {})
        if isinstance(raw_bar_settings, dict):
            self.bar_settings = {
                str(source): dict(setting)
                for source, setting in raw_bar_settings.items()
                if isinstance(setting, dict)
            }

        for source, setting in self.bar_settings.items():
            plot_type = self._pending_plot_types.get(source, "Bar")
            default_width = old_width * old_overlay if plot_type == "Bar-Overlay" else old_width
            setting.setdefault("bar_width_ratio", default_width)
            setting.setdefault("left_gap_ratio", old_gap)
            setting.setdefault("right_gap_ratio", old_gap)

        self._install_plot_type_column(self._pending_plot_types)
        self.update_line_series_list()

    def _build_project_payload(self, target_path):
        payload = super()._build_project_payload(target_path)
        payload["chart"] = self._chart_state()
        return payload

    def load_project(self, file_name):
        chart_state: dict[str, Any] = {}
        try:
            payload = json.loads(Path(file_name).read_text(encoding="utf-8"))
            raw = payload.get("chart", {})
            if isinstance(raw, dict):
                chart_state = raw
                raw_order = raw.get("series_order", [])
                if isinstance(raw_order, (list, tuple)):
                    self.line_order = [
                        str(source) for source in raw_order
                        if str(source).strip()
                    ]
                raw_types = raw.get("plot_types", {})
                old_arrangement = str(raw.get("bar_arrangement", "Grouped"))
                if isinstance(raw_types, dict):
                    self._pending_plot_types = {
                        str(source): self._migrate_plot_type(str(value), old_arrangement)
                        for source, value in raw_types.items()
                    }
        except Exception:
            chart_state = {}

        ok = super().load_project(file_name)
        if not ok:
            return False

        previous_loading = getattr(self, "_loading_project", False)
        self._loading_project = True
        try:
            self._restore_chart_state(chart_state)
            # The parent loader plots before extension-specific state is restored.
            # Plot once more so restored typography, legend geometry, bar order,
            # and frame width are visible immediately after opening a project.
            if self._can_live_plot():
                self.plot_graph()
        finally:
            self._loading_project = previous_loading

        self._update_preview_guides()
        if hasattr(self, "_project_dirty"):
            self._project_dirty = False
        updater = getattr(self, "_update_project_title", None)
        if callable(updater):
            updater()
        return True

    def new_project_window(self):
        if not self._maybe_save_changes():
            return
        self._project_dirty = False
        new_window = AreaExtendedGraphMaker()
        self._replacement_window = new_window
        app = QApplication.instance()
        if app is not None:
            windows = getattr(app, "_graphmaker_windows", [])
            windows.append(new_window)
            app._graphmaker_windows = windows
        new_window.show()
        self.close()

    # ------------------------------------------------------------------
    # Parent rendering hooks
    # ------------------------------------------------------------------
    def _combo_line_settings(self, selected_y):
        original = self._original_get_line_settings(selected_y)
        settings = copy.deepcopy(original)

        for source in selected_y:
            plot_type = self.get_plot_type_for_source(source)
            setting = settings.setdefault(source, {})

            if self._is_bar_type(plot_type):
                # Keep a hidden solid Line2D placeholder so color, data, axis,
                # z-order, error bar, and legend logic from the parent remain usable.
                if setting.get("color_mode") == "gradient":
                    stops = setting.get("gradient_stops") or []
                    gradient_color = setting.get("gradient_start")
                    if stops and isinstance(stops[0], dict):
                        gradient_color = stops[0].get("color") or gradient_color
                    setting["color"] = gradient_color or setting.get("color")
                    setting["color_mode"] = "solid"
                setting["style"] = "None"
                setting["marker"] = "None"

            elif plot_type == "Scatter":
                setting["style"] = "None"
                if setting.get("marker", "None") == "None":
                    setting["marker"] = "Circle"

        self._captured_line_settings = copy.deepcopy(settings)
        return settings

    @staticmethod
    def _to_numeric(values) -> np.ndarray:
        try:
            if hasattr(base, "pd"):
                return np.asarray(base.pd.to_numeric(values, errors="coerce"), dtype=float)
            return np.asarray(values, dtype=float)
        except Exception:
            return np.asarray([], dtype=float)

    @staticmethod
    def _arrays_match(a, b) -> bool:
        aa = LineBarGraphMaker._to_numeric(a)
        bb = LineBarGraphMaker._to_numeric(b)
        if aa.shape != bb.shape:
            return False
        return bool(np.allclose(aa, bb, equal_nan=True))

    def _find_placeholder_line(self, axis, label: str, x, y, used: set[int]):
        for line in list(axis.lines):
            if id(line) in used:
                continue
            if str(line.get_label() or "") != label:
                continue
            if self._arrays_match(line.get_xdata(), x) and self._arrays_match(line.get_ydata(), y):
                used.add(id(line))
                return line

        for line in list(axis.lines):
            if id(line) in used:
                continue
            if str(line.get_label() or "") == label:
                used.add(id(line))
                return line
        return None

    @staticmethod
    def _minimum_positive_spacing(records: list[dict[str, Any]]) -> float:
        spacings: list[float] = []
        for record in records:
            x = record["x"]
            x = x[np.isfinite(x)]
            if x.size < 2:
                continue
            unique_x = np.unique(x)
            differences = np.diff(np.sort(unique_x))
            positive = differences[differences > 0]
            if positive.size:
                spacings.append(float(np.min(positive)))
        return min(spacings) if spacings else 1.0

    def _ordered_selected_items(self, selected: list[dict[str, str]]) -> list[dict[str, str]]:
        by_source = {item["source"]: item for item in selected}
        ordered_sources = [source for source in self.line_order if source in by_source]
        ordered_sources += [item["source"] for item in selected if item["source"] not in ordered_sources]
        return [by_source[source] for source in ordered_sources]

    def _axis_for_y_type(self, y_type: str):
        if y_type == "Y2" and getattr(self, "ax2", None) is not None:
            return self.ax2
        return self.ax

    # ------------------------------------------------------------------
    # Legend
    # ------------------------------------------------------------------
    def _capture_old_legend_handles(self):
        legend = self.ax.get_legend()
        if legend is None:
            return defaultdict(deque)

        handles = getattr(legend, "legend_handles", None)
        if handles is None:
            handles = getattr(legend, "legendHandles", [])
        labels = [text.get_text() for text in legend.get_texts()]

        mapping: dict[str, deque] = defaultdict(deque)
        for handle, label in zip(handles, labels):
            mapping[label].append(handle)
        return mapping

    def _make_line_proxy(self, source: str, label: str):
        setting = self._captured_line_settings.get(source, {})
        color = setting.get("color") or setting.get("gradient_start") or "C0"
        marker_map = {
            "None": None,
            "Circle": "o",
            "Square": "s",
            "Triangle": "^",
            "Diamond": "D",
            "X": "x",
            "Plus": "+",
            "Filled Cross": None,
        }
        plot_type = self.get_plot_type_for_source(source)
        style_name = setting.get("style", "Solid")
        gap = max(0.0, float(setting.get("dash_spacing", 3.0)))
        style_map = {
            "Solid": "-",
            "Dashed": (0, (6.0, gap)),
            "Dotted": (0, (1.0, gap)),
            "Dash-dot": (0, (6.0, gap, 1.0, gap)),
            "None": "none",
        }
        linestyle = "none" if plot_type == "Scatter" else style_map.get(style_name, "-")
        marker_name = setting.get("marker", "None")
        legacy_size = float(setting.get("marker_size", 6.0))
        width_cm = float(setting.get("marker_width_cm", points_to_cm(legacy_size)))
        height_cm = float(setting.get("marker_height_cm", width_cm))
        if marker_name == "Regular Polygon":
            width_cm = float(setting.get("marker_polygon_diameter_cm", width_cm))
            height_cm = width_cm
        marker = marker_geometry_path(
            marker_name,
            height_cm / max(1e-9, width_cm),
            float(setting.get("marker_rotation", 0.0)),
            float(setting.get("marker_arm_ratio", 0.35)),
            int(setting.get("marker_polygon_sides", 6)),
        )
        if plot_type == "Scatter" and marker is None:
            marker = "o"
        proxy = base.Line2D(
            [], [],
            label=label,
            color=color,
            linestyle=linestyle,
            linewidth=float(setting.get("width", 1.5)),
            marker=marker,
            markersize=cm_to_points(width_cm),
            markeredgewidth=float(setting.get("marker_edge_width", 1.5)),
        )
        proxy._graph_maker_style_name = style_name
        proxy._graph_maker_dash_spacing = gap
        return proxy

    @staticmethod
    def _fit_line_pattern_to_legend(handle, style_name: str, dash_spacing: float):
        """Copy a line and restore the plot's exact dash scale for the legend."""
        if not isinstance(handle, Line2D):
            return handle
        normalized = Line2D([], [])
        normalized.update_from(handle)
        normalized.set_data([], [])
        gap = max(0.0, float(dash_spacing))
        style_map = {
            "Solid": "-",
            "Dashed": (0, (6.0, gap)),
            "Dotted": (0, (1.0, gap)),
            "Dash-dot": (0, (6.0, gap, 1.0, gap)),
            "None": "none",
        }
        normalized.set_linestyle(style_map.get(style_name, "-"))
        normalized._graph_maker_style_name = style_name
        normalized._graph_maker_dash_spacing = gap
        return normalized

    def _apply_legend_text_style(self, legend) -> None:
        if legend is None:
            return

        font_family = None
        if hasattr(self, "axis_font_combo"):
            selected = self.axis_font_combo.currentText().strip()
            if selected and selected != "Default":
                font_family = selected

        styles = {}
        getter = getattr(self, "get_text_styles", None)
        if callable(getter):
            try:
                styles = dict(getter().get("legend", {}))
            except Exception:
                styles = {}

        for text in legend.get_texts():
            if font_family:
                text.set_fontfamily(font_family)
            if styles.get("size") is not None:
                text.set_fontsize(styles["size"])
            text.set_fontweight("bold" if styles.get("bold", False) else "normal")

    def _element_legend_entries(self):
        return []

    def _rebuild_combo_legend(
        self,
        selected: list[dict[str, str]],
        old_handles,
        bar_handles: dict[str, Any],
    ) -> None:
        old_legend = self.ax.get_legend()
        if old_legend is not None:
            old_legend.remove()

        legend_on = True
        frame_on = True
        location = "Top Right"
        if hasattr(self, "legend_show_on_radio"):
            legend_on = self.legend_show_on_radio.isChecked()
        if hasattr(self, "legend_frame_on_radio"):
            frame_on = self.legend_frame_on_radio.isChecked()
        if hasattr(self, "legend_position_combo"):
            location = self.legend_position_combo.currentText()
        if not legend_on:
            return

        handles = []
        labels = []
        for item in self._ordered_selected_items(selected):
            source = item["source"]
            label = item["label"]
            if self._is_bar_type(item["plot_type"]) and source in bar_handles:
                if old_handles[label]:
                    old_handles[label].popleft()
                handle = bar_handles[source]
            elif old_handles[label]:
                handle = old_handles[label].popleft()
            else:
                handle = self._make_line_proxy(source, label)
            if not self._is_bar_type(item["plot_type"]):
                line_setting = self._captured_line_settings.get(source, {})
                style_name = line_setting.get("style", "Solid")
                dash_spacing = line_setting.get("dash_spacing", 3.0)
                handle = self._fit_line_pattern_to_legend(
                    handle, style_name, dash_spacing
                )
            handles.append(handle)
            labels.append(label)

        for handle, label in self._element_legend_entries():
            handles.append(handle)
            labels.append(label)

        if not handles:
            return
        legend_layout = self._legend_layout_state()
        requested_rows = max(1, int(legend_layout.get("rows", 50)))
        requested_columns = max(1, int(legend_layout.get("columns", 1)))
        columns = min(requested_columns, len(handles))
        rows_needed = int(np.ceil(len(handles) / columns))
        if rows_needed > requested_rows:
            columns = min(len(handles), int(np.ceil(len(handles) / requested_rows)))
            rows_needed = int(np.ceil(len(handles) / columns))

        # Matplotlib fills legend columns from top to bottom. Reorder the input
        # so the visible grid reads naturally from left to right, row by row.
        order = [
            row * columns + column
            for column in range(columns)
            for row in range(rows_needed)
            if row * columns + column < len(handles)
        ]
        source_handles, source_labels = list(handles), list(labels)
        handles = [handles[index] for index in order]
        labels = [labels[index] for index in order]
        outside_position = LEGEND_OUTSIDE_POSITION_MAP.get(location)
        position_kwargs = (
            dict(outside_position)
            if outside_position is not None
            else {"loc": LEGEND_LOCATION_MAP.get(location, "upper right")}
        )
        line_handler = CleanDashLegendHandler()

        # Build the legend with the *final* typography from the beginning.
        # Previously the legend was packed using Matplotlib's default font size
        # and only afterwards were its Text artists enlarged (e.g. to 30 pt).
        # That leaves the internal row/box geometry too short and can visibly
        # clip the glyphs.  Passing ``prop`` here makes Matplotlib calculate the
        # legend box using the actual requested font metrics.
        legend_style = {}
        try:
            legend_style = dict(self.get_text_styles().get("legend", {}))
        except Exception:
            legend_style = {}

        requested_legend_size = legend_style.get("size")
        if requested_legend_size is None:
            legend_fontsize = mpl.font_manager.FontProperties(
                size=mpl.rcParams["legend.fontsize"]
            ).get_size_in_points()
        else:
            legend_fontsize = float(requested_legend_size)

        legend_prop = mpl.font_manager.FontProperties(
            size=legend_fontsize,
            weight="bold" if legend_style.get("bold", False) else "normal",
        )
        if hasattr(self, "axis_font_combo"):
            selected_family = self.axis_font_combo.currentText().strip()
            if selected_family and selected_family != "Default":
                legend_prop.set_family(selected_family)

        cm_to_em = 72.0 / (2.54 * legend_fontsize)
        required_line_width = max(
            (line_handler.motif_width(handle) for handle in handles),
            default=0.0,
        )
        # handlelength is measured in legend-font-size units.  Expand only the
        # available symbol box when necessary; the line pattern itself is kept
        # at the exact plotted scale.
        clean_handlelength = max(
            float(legend_layout["symbol_width"]) * cm_to_em,
            required_line_width / max(1.0, float(legend_fontsize)),
        )
        legend = self.ax.legend(
            handles,
            labels,
            frameon=frame_on,
            labelspacing=legend_layout["item_gap"] * cm_to_em,
            columnspacing=legend_layout["horizontal_gap"] * cm_to_em,
            handletextpad=legend_layout["symbol_text_gap"] * cm_to_em,
            handlelength=clean_handlelength,
            handleheight=(legend_layout["symbol_height"] * cm_to_em - 0.245) / 0.65,
            ncols=columns,
            handler_map={
                BarLegendProxy: BarLegendHandler(),
                Line2D: line_handler,
            },
            prop=legend_prop,
            **position_kwargs,
        )
        legend._graph_maker_requested_columns = columns
        legend._graph_maker_source_handles = source_handles
        legend._graph_maker_source_labels = source_labels
        legend.get_frame().set_linewidth(legend_layout["frame_width"])
        # Keep text unclipped and preserve the existing symbol/text centering.
        for legend_text in legend.get_texts():
            legend_text.set_clip_on(False)
        self._centre_legend_items(legend)
        # Never let a legend participate in Matplotlib's automatic geometry
        # calculation.  An outside legend is anchored to the axes, so feeding
        # it back into constrained/tight layout makes every live update shrink
        # the axes a little more.  Outside space is reserved once, explicitly,
        # by ``_apply_outside_legend_margin`` below.
        legend.set_in_layout(False)

    def _reset_live_layout_geometry(self) -> None:
        """Remove geometry left behind by the preceding live-preview draw."""
        try:
            self.figure.set_layout_engine(None)
        except Exception:
            try:
                self.figure.set_constrained_layout(False)
            except Exception:
                pass

        # Matplotlib layout engines write their result back to Axes.position.
        # Restore the canonical subplot box before calculating the next frame,
        # otherwise that result becomes the next frame's input (cumulative
        # shrinking).  twinx axes are recreated later and share this position.
        self.ax.set_position([0.125, 0.11, 0.775, 0.77])
        # Axes.set_position() intentionally removes the Axes from Matplotlib's
        # layout engine. Re-enable it so Auto/constrained layout can reserve
        # space for the X/Y axis labels and tick labels.
        self.ax.set_in_layout(True)

    def _apply_outside_legend_margin(self) -> None:
        """Keep the exact region-based plot rectangle unchanged.

        The old implementation used ``subplots_adjust`` for outside legends,
        which resized the physical plot area. Region layout intentionally keeps
        Plot Width/Height invariant, so outside legends are anchored without
        changing the axes rectangle.
        """
        return

    def _restore_axis_labels_after_postprocess(self) -> None:
        """Re-assert axis-label artists after combo/legend post-processing.

        The base plot already creates these labels.  This final pass is a
        defensive guard for the fitted preview and any extension code that
        changes Axes geometry after the base draw.
        """
        if not hasattr(self, "ax"):
            return
        try:
            x_label_pad = cm_to_points(self.x_label_region_spin.value())
            y_label_pad = cm_to_points(self.y_label_region_spin.value())
            y2_label_pad = cm_to_points(self.y2_label_region_spin.value())
        except Exception:
            x_label_pad = y_label_pad = y2_label_pad = DEFAULT_TEXT_SPACING

        self.ax.set_xlabel(self.x_axis_edit.text().strip(), labelpad=x_label_pad)
        self.ax.set_ylabel(self.y_axis_edit.text().strip(), labelpad=y_label_pad)
        self.ax.set_in_layout(True)
        self.ax.xaxis.label.set_in_layout(True)
        self.ax.yaxis.label.set_in_layout(True)
        self.ax.xaxis.label.set_visible(True)
        self.ax.yaxis.label.set_visible(True)

        if getattr(self, "ax2", None) is not None:
            self.ax2.set_ylabel(self.y2_axis_edit.text().strip(), labelpad=y2_label_pad)
            self.ax2.yaxis.label.set_in_layout(True)
            self.ax2.yaxis.label.set_visible(True)
        self._apply_axis_spacing()
        # Text occupies its own space in addition to the requested gaps.
        # Rebuild the canvas without changing the physical plot dimensions.
        self.apply_design_settings(self.get_design_settings())

    @staticmethod
    def _axis_value_box(axis, renderer):
        """Measure only the value labels actually displayed inside the limits."""
        low, high = sorted(axis.get_view_interval())
        boxes = []
        for tick in [*axis.get_major_ticks(), *axis.get_minor_ticks()]:
            location = tick.get_loc()
            if location < low and not np.isclose(location, low, rtol=1e-10, atol=0):
                continue
            if location > high and not np.isclose(location, high, rtol=1e-10, atol=0):
                continue
            for label in (tick.label1, tick.label2):
                if label.get_visible() and label.get_text():
                    boxes.append(label.get_window_extent(renderer))
        return mpl.transforms.Bbox.union(boxes) if boxes else None

    def _apply_axis_spacing(self):
        """Set physical gaps between the axis, value text, and title edges."""
        spacing = getattr(self, "_axis_spacing_cm", None)
        if not spacing:
            return
        axes = [("x", self.ax.xaxis, self.ax, "bottom"),
                ("y", self.ax.yaxis, self.ax, "left")]
        if getattr(self, "ax2", None) is not None:
            axes.append(("y2", self.ax2.yaxis, self.ax2, "right"))
        dpi = float(self.figure.dpi)
        px_per_cm = dpi / 2.54
        px_per_pt = dpi / 72.0
        for key, axis, target, side in axes:
            data_gap, label_gap = spacing[key]
            target.tick_params(axis="x" if key == "x" else "y", which="both", pad=cm_to_points(data_gap))
            axis.labelpad = cm_to_points(label_gap)
        self.canvas.draw()
        renderer = self.canvas.get_renderer()
        # Tick padding is relative to the marker center/length. Include stroke
        # edges and compensate for math-text alignment using measured bounds.
        for key, axis, target, side in axes:
            box = self._axis_value_box(axis, renderer)
            if box is None:
                continue
            coordinate = 1 if key == "x" else 0
            sign = 1 if side == "right" else -1
            spine = target.spines[side]
            spine_points = spine.get_transform().transform(spine.get_path().vertices)
            spine_edge = spine_points[0][coordinate]
            outer_edge = sign * spine_edge + (spine.get_linewidth() * px_per_pt / 2 if spine.get_visible() else 0)
            for tick in [*axis.get_major_ticks(), *axis.get_minor_ticks()]:
                line = tick.tick2line if side == "right" else tick.tick1line
                if not line.get_visible() or line.get_markersize() <= 0:
                    continue
                point = line.get_transform().transform(line.get_xydata())[0][coordinate]
                fraction = {"in": 0, "out": 1, "inout": 0.5}.get(tick.get_tickdir(), 1)
                edge = sign * point + (line.get_markersize() * fraction + line.get_markeredgewidth() / 2) * px_per_pt
                outer_edge = max(outer_edge, edge)
            near_edge = -box.y1 if key == "x" else box.x0 if side == "right" else -box.x1
            correction_pt = (spacing[key][0] * px_per_cm - (near_edge - outer_edge)) / px_per_pt
            for tick in [*axis.get_major_ticks(), *axis.get_minor_ticks()]:
                tick.set_pad(tick.get_pad() + correction_pt)
            # Persist the corrected padding for ticks created on later draws.
            target.tick_params(axis="x" if key == "x" else "y", which="both",
                               pad=cm_to_points(spacing[key][0]) + correction_pt)
        self.canvas.draw()
        renderer = self.canvas.get_renderer()
        for key, axis, target, side in axes:
            box = self._axis_value_box(axis, renderer)
            label = axis.label
            if box is None or not label.get_visible() or not label.get_text():
                continue
            label_box = label.get_window_extent(renderer)
            gap = (box.y0 - label_box.y1 if key == "x" else
                   label_box.x0 - box.x1 if side == "right" else box.x0 - label_box.x1)
            axis.labelpad += (spacing[key][1] * px_per_cm - gap) / px_per_pt
        self.canvas.draw()
        renderer = self.canvas.get_renderer()
        extents = {}
        for key, axis, target, side in axes:
            box = self._axis_value_box(axis, renderer)
            label_box = axis.label.get_window_extent(renderer) if axis.label.get_visible() and axis.label.get_text() else None
            extents[key] = (
                (box.height if key == "x" else box.width) / px_per_cm if box is not None else 0.0,
                (label_box.height if key == "x" else label_box.width) / px_per_cm if label_box is not None else 0.0,
            )
        self._axis_text_extents_cm = extents

    def _keep_axis_labels_inside_canvas(self) -> None:
        """No geometry mutation in exact region mode.

        X/Y1/Y2 values and label space are explicitly reserved in Design and
        the total canvas is their sum.  Automatically shrinking the plot area
        here would violate the requested physical Plot Width/Height.
        """
        return

    # ------------------------------------------------------------------
    # Bar planning and drawing
    # ------------------------------------------------------------------
    @staticmethod
    def _line_edit_is_blank(widget) -> bool:
        return widget is None or widget.text().strip() == ""

    def _plan_bar_records(self, records: list[dict[str, Any]]):
        spacing = self._minimum_positive_spacing(records)

        # Build one shared left-to-right bar layout for both Y1 and Y2.
        # ``records`` is already in the Line / Bar table order, so each plain
        # Bar starts the next horizontal slot regardless of its vertical axis:
        # B1 -> left slot, B2 -> right slot, B3 -> next slot, ...
        # Overlay/Stacked entries remain attached to the most recent plain Bar.
        groups: list[list[dict[str, Any]]] = []
        for record in records:
            if record["plot_type"] == "Bar" or not groups:
                groups.append([])
            groups[-1].append(record)

        if not groups:
            return [], 0.0

        group_meta: list[dict[str, Any]] = []
        for group_index, group in enumerate(groups):
            widths = []
            for record in group:
                setting = self.ensure_bar_setting(record["source"])
                width = spacing * float(setting.get("bar_width_ratio", 0.18))
                record["resolved_bar_width"] = max(width, spacing * 0.001)
                widths.append(record["resolved_bar_width"])

            left_gap = max(
                float(self.ensure_bar_setting(item["source"]).get("left_gap_ratio", 0.04))
                for item in group
            ) * spacing
            right_gap = max(
                float(self.ensure_bar_setting(item["source"]).get("right_gap_ratio", 0.04))
                for item in group
            ) * spacing
            if group_index == 0:
                left_gap = 0.0
            if group_index == len(groups) - 1:
                right_gap = 0.0

            group_meta.append({
                "records": group,
                "width": max(widths),
                "left_gap": left_gap,
                "right_gap": right_gap,
            })

        raw_centers: list[float] = []
        left_edge = 0.0
        for index, meta in enumerate(group_meta):
            if index > 0:
                previous = group_meta[index - 1]
                left_edge += (
                    float(previous["width"])
                    + float(previous["right_gap"])
                    + float(meta["left_gap"])
                )
            raw_centers.append(left_edge + float(meta["width"]) / 2.0)

        total_group_width = left_edge + float(group_meta[-1]["width"])
        center_shift = total_group_width / 2.0
        offsets = [center - center_shift for center in raw_centers]

        # Stack baselines are axis-specific. Y1 and Y2 share horizontal
        # positions, but their numerical scales are independent and must never
        # contribute to each other's stack heights.
        stack_positive: dict[tuple[int, int], dict[float, float]] = defaultdict(
            lambda: defaultdict(float)
        )
        stack_negative: dict[tuple[int, int], dict[float, float]] = defaultdict(
            lambda: defaultdict(float)
        )
        planned = []

        for group_index, group in enumerate(groups):
            for record_index, record in enumerate(group):
                x = record["x"]
                y = record["y"]
                positions = x + offsets[group_index]
                bottoms = np.zeros_like(y, dtype=float)
                starts_group = record_index == 0
                contributes_to_stack = (
                    record["plot_type"] in {"Bar", "Bar-Stacked"}
                    or starts_group
                )

                axis_stack_key = (group_index, id(record.get("axis")))
                positive_stack = stack_positive[axis_stack_key]
                negative_stack = stack_negative[axis_stack_key]

                if record["plot_type"] == "Bar-Stacked" and not starts_group:
                    for index, (x_value, y_value) in enumerate(zip(x, y)):
                        key = float(x_value)
                        if y_value >= 0:
                            bottoms[index] = positive_stack.get(key, 0.0)
                        else:
                            bottoms[index] = negative_stack.get(key, 0.0)

                if contributes_to_stack:
                    for index, (x_value, y_value) in enumerate(zip(x, y)):
                        key = float(x_value)
                        value = float(y_value)
                        if value >= 0:
                            positive_stack[key] = float(bottoms[index]) + value
                        else:
                            negative_stack[key] = float(bottoms[index]) + value

                item = dict(record)
                item.update({
                    "group": group_index,
                    "starts_group": starts_group,
                    "positions": positions,
                    "bottoms": bottoms,
                    "bar_width": float(record["resolved_bar_width"]),
                })
                planned.append(item)

        return planned, total_group_width

    def _expand_limits_for_bar_plan(self, axis, planned: list[dict[str, Any]]) -> None:
        if not planned:
            return

        left_values = []
        right_values = []
        lower_values = [0.0]
        upper_values = [0.0]
        for record in planned:
            width = float(record["bar_width"])
            positions = record["positions"]
            bottoms = record["bottoms"]
            y = record["y"]
            valid = np.isfinite(positions) & np.isfinite(bottoms) & np.isfinite(y)
            if not np.any(valid):
                continue
            left_values.extend((positions[valid] - width / 2.0).tolist())
            right_values.extend((positions[valid] + width / 2.0).tolist())
            y0 = bottoms[valid]
            y1 = y0 + y[valid]
            lower_values.extend(np.minimum(y0, y1).tolist())
            upper_values.extend(np.maximum(y0, y1).tolist())

        if left_values and right_values:
            if axis.get_xscale() == "log":
                left_values = [value for value in left_values if value > 0]
                right_values = [value for value in right_values if value > 0]
        if left_values and right_values:
            current_left, current_right = axis.get_xlim()
            x_min_blank = self._line_edit_is_blank(getattr(self, "x_min_edit", None))
            x_max_blank = self._line_edit_is_blank(getattr(self, "x_max_edit", None))
            axis.set_xlim(
                min(current_left, min(left_values)) if x_min_blank else current_left,
                max(current_right, max(right_values)) if x_max_blank else current_right,
            )

        current_min, current_max = axis.get_ylim()
        if axis.get_yscale() == "log":
            lower_values = [value for value in lower_values if value > 0] or [current_min]
            upper_values = [value for value in upper_values if value > 0] or [current_max]
        is_y2 = axis is getattr(self, "ax2", None)
        min_widget = getattr(self, "y2_min_edit" if is_y2 else "y_min_edit", None)
        max_widget = getattr(self, "y2_max_edit" if is_y2 else "y_max_edit", None)
        min_blank = self._line_edit_is_blank(min_widget)
        max_blank = self._line_edit_is_blank(max_widget)
        lower = min(current_min, min(lower_values)) if min_blank else current_min
        upper = max(current_max, max(upper_values)) if max_blank else current_max
        if lower < upper:
            axis.set_ylim(lower, upper)

    @staticmethod
    def _resolved_face(setting: dict[str, Any], auto_color: str):
        mode = setting.get("face_mode", "auto")
        if mode == "gradient":
            return mode, setting.get("gradient_start") or auto_color
        if mode == "solid":
            return mode, setting.get("face_color") or auto_color
        return "auto", auto_color

    @staticmethod
    def _resolved_edge(setting: dict[str, Any], auto_color: str):
        return setting.get("edge_color") or auto_color

    @staticmethod
    def _resolved_pattern_color(setting: dict[str, Any], edge_color: str):
        return setting.get("pattern_color") or edge_color

    def _add_gradient_to_patch(
        self,
        axis,
        patch,
        setting: dict[str, Any],
        opacity: float,
        zorder: float,
    ) -> None:
        x0 = float(patch.get_x())
        x1 = x0 + float(patch.get_width())
        y0 = float(patch.get_y())
        y1 = y0 + float(patch.get_height())
        if x0 == x1 or y0 == y1:
            return

        xmin, xmax = sorted((x0, x1))
        ymin, ymax = sorted((y0, y1))
        stops = base.normalize_gradient_stops(
            setting.get("gradient_stops"),
            setting.get("gradient_start", "#0072BD"),
            setting.get("gradient_end", "#D95319"),
        )
        cmap = LinearSegmentedColormap.from_list("bar_gradient", stops)
        field = base.gradient_field(
            setting.get("gradient_direction", "Bottom → Top"),
            160,
            256,
        )
        image = axis.imshow(
            field,
            extent=[xmin, xmax, ymin, ymax],
            origin="lower",
            aspect="auto",
            cmap=cmap,
            alpha=opacity,
            interpolation="bicubic",
            zorder=zorder,
        )
        image.set_clip_path(patch)

    @staticmethod
    def _patch_display_bbox(axis, patch):
        """Return the current patch size in display pixels.

        This is used only to choose a suitable texture resolution.  The pattern
        itself is inserted with the exact data-coordinate bar extent, so a later
        axis-limit or layout change cannot make it spill outside the bar.
        """
        x0 = float(patch.get_x())
        x1 = x0 + float(patch.get_width())
        y0 = float(patch.get_y())
        y1 = y0 + float(patch.get_height())
        corners = axis.transData.transform(np.array([[x0, y0], [x1, y1]], dtype=float))
        xmin, xmax = sorted((float(corners[0, 0]), float(corners[1, 0])))
        ymin, ymax = sorted((float(corners[0, 1]), float(corners[1, 1])))
        return xmin, xmax, ymin, ymax

    @staticmethod
    def _rgba_from_color(color: str, alpha: float) -> np.ndarray:
        """Convert a Matplotlib colour to one RGBA float vector."""
        rgba = np.asarray(to_rgba(color), dtype=float)
        rgba[3] *= max(0.0, min(1.0, float(alpha)))
        return rgba

    @staticmethod
    def _periodic_distance(values: np.ndarray, spacing: float) -> np.ndarray:
        """Distance to the closest line of a periodic, centre-anchored grid."""
        spacing = max(1.0, float(spacing))
        return np.abs((values + spacing / 2.0) % spacing - spacing / 2.0)

    def _pattern_texture_shape(self, axis, patch) -> tuple[int, int, float]:
        """Resolve a bounded texture size and its display-pixel scale.

        A 2x supersampling factor gives cleaner dots and diagonal edges.  Very
        large bars are capped to avoid excessive memory use.
        """
        xmin, xmax, ymin, ymax = self._patch_display_bbox(axis, patch)
        width_px = max(1.0, xmax - xmin)
        height_px = max(1.0, ymax - ymin)
        supersample = PATTERN_TEXTURE_SUPERSAMPLE
        max_dimension = 1600
        texture_width = max(2, min(max_dimension, int(math.ceil(width_px * supersample))))
        texture_height = max(2, min(max_dimension, int(math.ceil(height_px * supersample))))
        actual_scale = min(
            texture_width / width_px if width_px > 0 else supersample,
            texture_height / height_px if height_px > 0 else supersample,
        )
        return texture_height, texture_width, max(0.25, float(actual_scale))

    def _make_pattern_rgba(
        self,
        axis,
        patch,
        setting: dict[str, Any],
        color: str,
        opacity: float,
    ) -> np.ndarray | None:
        """Create one bounded RGBA texture using the shared pattern renderer.

        Plot bars and legend swatches now use the exact same point-to-pixel
        conversion, coverage calculation and antialias width.  Only the legend
        may shift the periodic phase to make a tiny symbol more representative.
        """
        if setting.get("pattern", "None") == "None":
            return None

        height, width, scale = self._pattern_texture_shape(axis, patch)
        return _pattern_rgba_texture(
            width,
            height,
            setting,
            float(axis.figure.dpi),
            scale,
            color,
            opacity,
            phase_mode="center",
        )

    def _add_pattern_to_patch(
        self,
        axis,
        patch,
        setting: dict[str, Any],
        edge_color: str,
        opacity: float,
        zorder: float,
    ) -> None:
        pattern = setting.get("pattern", "None")
        if pattern == "None":
            return

        color = self._resolved_pattern_color(setting, edge_color)
        x0 = float(patch.get_x())
        x1 = x0 + float(patch.get_width())
        y0 = float(patch.get_y())
        y1 = y0 + float(patch.get_height())
        xmin, xmax = sorted((x0, x1))
        ymin, ymax = sorted((y0, y1))
        if math.isclose(xmin, xmax) or math.isclose(ymin, ymax):
            return

        image = BarPatternImage(axis, patch, setting, color, opacity, zorder)
        image.set_label("_nolegend_")
        image.set_clip_on(True)
        axis.add_image(image)

    @staticmethod
    def _legend_hatch(pattern: str) -> str | None:
        return {
            "Dots": ".",
            "Hatch": "/",
            "Cross hatch (X)": "x",
            "Horizontal": "-",
            "Vertical": "|",
            "Grid (+)": "+",
        }.get(pattern)

    def _draw_bar_plan(self, axis, planned: list[dict[str, Any]]):
        handles: dict[str, Any] = {}
        self._expand_limits_for_bar_plan(axis, planned)

        for record in planned:
            source = record["source"]
            setting = self.ensure_bar_setting(source)
            auto_color = record["color"]
            face_mode, face_color = self._resolved_face(setting, auto_color)
            edge_color = self._resolved_edge(setting, auto_color)
            opacity = float(setting.get("opacity", 1.0))
            edge_width = float(setting.get("edge_width", 1.5))
            zorder = float(record.get("zorder", 2.0))

            solid_face = face_color if face_mode != "gradient" else "none"
            container = axis.bar(
                record["positions"],
                record["y"],
                width=float(record["bar_width"]),
                bottom=record["bottoms"],
                color=solid_face,
                edgecolor="none",
                linewidth=0.0,
                alpha=opacity if face_mode != "gradient" else 1.0,
                align="center",
                label="_nolegend_",
                zorder=zorder,
            )

            for patch in container.patches:
                # Gradient behind pattern and border.
                if face_mode == "gradient":
                    self._add_gradient_to_patch(
                        axis,
                        patch,
                        setting,
                        opacity,
                        zorder + 0.001,
                    )

                self._add_pattern_to_patch(
                    axis,
                    patch,
                    setting,
                    edge_color,
                    opacity,
                    zorder + 0.02,
                )

                if edge_width > 0.0:
                    x0 = float(patch.get_x())
                    y0 = float(patch.get_y())
                    width = float(patch.get_width())
                    height = float(patch.get_height())
                    outline = Rectangle(
                        (x0, y0),
                        width,
                        height,
                        facecolor="none",
                        edgecolor=edge_color,
                        linewidth=edge_width,
                        alpha=opacity,
                        zorder=zorder + 0.04,
                        label="_nolegend_",
                    )
                    axis.add_patch(outline)

            handles[source] = BarLegendProxy(
                setting=setting,
                face_mode=face_mode,
                face_color=face_color,
                edge_color=edge_color,
                opacity=opacity,
                edge_width=edge_width,
                label=record["label"],
            )

        return handles

    def _convert_selected_bars(self, selected: list[dict[str, str]]) -> int:
        ordered_selected = self._ordered_selected_items(selected)
        bar_info = [
            item for item in ordered_selected
            if self._is_bar_type(item["plot_type"])
        ]
        if not self._captured_data_dict:
            self._rebuild_combo_legend(ordered_selected, self._capture_old_legend_handles(), {})
            return 0

        old_handles = self._capture_old_legend_handles()
        # The base plot has already created a normal one-column legend.  The
        # custom rows/columns layout must also rebuild line/scatter-only
        # legends; previously this happened only as a side effect of bar
        # conversion, so Grid rows / Grid columns appeared to do nothing when
        # every selected series was a Line or Scatter.
        if not bar_info:
            self._rebuild_combo_legend(ordered_selected, old_handles, {})
            return 0

        used_lines: set[int] = set()
        all_records: list[dict[str, Any]] = []

        for item in bar_info:
            source = item["source"]
            dataset = self._captured_data_dict.get(source)
            if dataset is None:
                continue

            x = self._to_numeric(dataset["x"])
            y = self._to_numeric(dataset["y"])
            if x.size == 0 or x.shape != y.shape:
                continue
            valid = np.isfinite(x) & np.isfinite(y)
            if not np.any(valid):
                continue
            x = x[valid]
            y = y[valid]

            axis = self._axis_for_y_type(item["y_type"])
            placeholder = self._find_placeholder_line(
                axis,
                item["label"],
                dataset["x"],
                dataset["y"],
                used_lines,
            )

            setting = self._captured_line_settings.get(source, {})
            color = setting.get("color")
            zorder = 2.0
            if placeholder is not None:
                color = placeholder.get_color()
                zorder = placeholder.get_zorder()
                try:
                    placeholder.remove()
                except Exception:
                    pass
            if not color:
                color = setting.get("gradient_start") or "C0"

            all_records.append({
                "source": source,
                "label": item["label"],
                "plot_type": item["plot_type"],
                "axis": axis,
                "y_type": item["y_type"],
                "x": x,
                "y": y,
                "color": color,
                "zorder": zorder,
            })

        if not all_records:
            return 0

        # Horizontal slots are planned exactly once across both Y axes.
        # Therefore the first plain Bar (B1) is left and the second plain Bar
        # (B2) is right even when one uses Y1 and the other uses Y2. Only their
        # vertical heights/scales are axis-specific.
        planned_all, _total_width = self._plan_bar_records(all_records)
        planned_by_axis: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for record in planned_all:
            planned_by_axis[record["axis"]].append(record)

        bar_handles: dict[str, Any] = {}
        for axis, planned in planned_by_axis.items():
            bar_handles.update(self._draw_bar_plan(axis, planned))

        self._rebuild_combo_legend(selected, old_handles, bar_handles)
        return len(bar_handles)

    # ------------------------------------------------------------------
    # Plot
    # ------------------------------------------------------------------
    def plot_graph(self):
        # Start every live update from the same geometry.  In particular, do
        # this before ``super().plot_graph()`` can run a layout engine.
        self._reset_live_layout_geometry()
        selected = self._selected_series_info()
        self._captured_data_dict = {}
        self._captured_line_settings = {}
        self._categorical_labels = []
        self._resolved_x_axis_type = self._effective_x_axis_type()
        categorical_x = self._resolved_x_axis_type == "Categorical"

        self._original_get_line_settings = super().get_line_settings
        original_draw_graph = base.draw_graph
        original_load_datasets = base.load_datasets
        suspended_inputs: dict[Any, Any] = {}

        def capture_draw_graph(*args, **kwargs):
            data_dict = kwargs.get("data_dict")
            if data_dict is None and len(args) >= 2:
                data_dict = args[1]
            if categorical_x:
                # Categorical coordinates are generated internally as 0..N-1.
                # Numeric X-axis constraints must not be applied to those positions.
                for key in (
                    "x_min", "x_max", "origin_x", "major_x_step",
                    "minor_x_step", "x_decimals",
                ):
                    if key in kwargs:
                        kwargs[key] = None
            result = original_draw_graph(*args, **kwargs)
            self._captured_data_dict = dict(data_dict or {})
            # Exclude the temporary base legend before Auto/Tight layout runs.
            # Otherwise a wide final legend grid can permanently squeeze the
            # plotting axes into a narrow strip before it is rebuilt below.
            temporary_legend = self.ax.get_legend()
            if temporary_legend is not None:
                temporary_legend.set_in_layout(False)
            return result

        self.get_line_settings = self._combo_line_settings
        base.draw_graph = capture_draw_graph
        if categorical_x:
            base.load_datasets = self._categorical_load_datasets
            suspended_inputs = self._suspend_numeric_x_inputs()

        try:
            super().plot_graph()
        finally:
            base.draw_graph = original_draw_graph
            base.load_datasets = original_load_datasets
            self._restore_suspended_inputs(suspended_inputs)
            self._update_x_axis_type_states()
            try:
                del self.__dict__["get_line_settings"]
            except Exception:
                self.get_line_settings = self._original_get_line_settings

        if not getattr(self, "_plot_succeeded", False):
            return

        try:
            converted = self._convert_selected_bars(selected)
            self._apply_outside_legend_margin()
            self._apply_categorical_axis_labels()
            self._apply_tick_master_visibility()
            self._restore_axis_labels_after_postprocess()
            self._keep_axis_labels_inside_canvas()
            # Measure with the same text compensation used by editable SVGs.
            # The resulting Figure size is therefore the final canvas shown
            # in the preview and written to SVG/PowerPoint.
            if self._fixed_total_size():
                self._fit_plot_to_fixed_canvas()
            else:
                with scaled_svg_for_powerpoint(self.figure):
                    self._expand_canvas_to_fit_visible_artists()
            self.canvas.draw()
            counts = defaultdict(int)
            for item in selected:
                counts[item["plot_type"]] += 1
            self.status_label.setText(
                "Plotted: "
                f"{counts['Line']} line, "
                f"{counts['Scatter']} scatter, "
                f"{converted} bar series"
            )
        except Exception as error:
            QMessageBox.critical(self, "Line / Bar plot error", str(error))
            self.status_label.setText(f"Line / Bar plot error: {error}")


# =============================================================================
# Area editor extension: coordinate / equation / data based lines and regions
# =============================================================================
import ast
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch


class AreaExtendedGraphMaker(LineBarGraphMaker):
    """Line/Bar v3.12 plus five Area construction modes."""

    LINE_COORDINATE = "line_coordinate"
    LINE_EQUATION = "line_equation"
    REGION_COORDINATE = "region_coordinate"
    REGION_EQUATION = "region_equation"
    REGION_DATA = "region_data"

    AREA_TAB_ORDER = (
        LINE_COORDINATE,
        LINE_EQUATION,
        REGION_COORDINATE,
        REGION_EQUATION,
        REGION_DATA,
    )
    AREA_TAB_LABELS = {
        LINE_COORDINATE: "Line coordinate",
        LINE_EQUATION: "Line equation",
        REGION_COORDINATE: "Region coordinate",
        REGION_EQUATION: "Region equation",
        REGION_DATA: "Region from data",
    }

    _ALLOWED_EQUATION_FUNCTIONS = {
        "sin": np.sin,
        "cos": np.cos,
        "tan": np.tan,
        "arcsin": np.arcsin,
        "arccos": np.arccos,
        "arctan": np.arctan,
        "sinh": np.sinh,
        "cosh": np.cosh,
        "tanh": np.tanh,
        "exp": np.exp,
        "log": np.log,
        "ln": np.log,
        "log10": np.log10,
        "log2": np.log2,
        "sqrt": np.sqrt,
        "abs": np.abs,
        "floor": np.floor,
        "ceil": np.ceil,
    }
    _ALLOWED_EQUATION_CONSTANTS = {"pi": np.pi, "e": np.e}
    _ALLOWED_AST_NODES = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Call,
        ast.Name,
        ast.Load,
        ast.Constant,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.Mod,
        ast.UAdd,
        ast.USub,
    )

    def __init__(self):
        self._extended_area_ready = False
        self._area_mode_ui: dict[str, dict[str, Any]] = {}
        self._area_loading = False
        self._pending_extended_area_lines: list[dict[str, Any]] = []
        self._pending_extended_area_regions: list[dict[str, Any]] = []
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self._install_extended_area_editor()
        self._extended_area_ready = True
        self._migrate_area_models()
        self._refresh_all_area_tables()
        self._refresh_region_data_choices()
        self.update_y2_option_states()
        # Manual Plot remains in effect; this installs only debounced project
        # history plus Ctrl+Z / Ctrl+Y shortcuts after every editor exists.
        self._install_live_plot_and_history()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    @staticmethod
    def _radio_row(parent, first_text: str, second_text: str, first_checked=True):
        first = QtWidgets.QRadioButton(first_text, parent)
        second = QtWidgets.QRadioButton(second_text, parent)
        group = QtWidgets.QButtonGroup(parent)
        group.setExclusive(True)
        group.addButton(first)
        group.addButton(second)
        first.setChecked(bool(first_checked))
        second.setChecked(not bool(first_checked))
        widget = QtWidgets.QWidget(parent)
        layout = QtWidgets.QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(first)
        layout.addWidget(second)
        layout.addStretch(1)
        return widget, first, second, group

    @staticmethod
    def _line_edit(placeholder: str = ""):
        widget = QtWidgets.QLineEdit()
        widget.setPlaceholderText(placeholder)
        return widget

    @staticmethod
    def _readonly_table(headers: list[str], minimum_height: int = 145):
        table = QtWidgets.QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )
        table.setMinimumHeight(minimum_height)
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for index in range(len(headers)):
            header.setSectionResizeMode(index, QHeaderView.ResizeToContents)
        if len(headers) > 2:
            header.setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)
        elif len(headers) > 1:
            header.setSectionResizeMode(1, QHeaderView.Stretch)
        return table

    def _install_extended_area_editor(self) -> None:
        # Point markers and auxiliary lines/regions are all overlay elements.
        # Move the legacy Point page into this editor while keeping its model
        # and .cbj serialization fully backward compatible.
        point_page = None
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index).strip() == "Point":
                point_page = self.settings_stack.widget(index)
                self.settings_stack.removeWidget(point_page)
                self.ribbon_tabs.removeTab(index)
                break

        area_index = -1
        for index in range(self.ribbon_tabs.count()):
            if self.ribbon_tabs.tabText(index).strip() == "Area":
                area_index = index
                self.ribbon_tabs.setTabText(index, "Elements")
                break
        if area_index < 0:
            return
        area_page = self.settings_stack.widget(area_index)
        if area_page is None:
            return
        page_layout = area_page.layout()
        if page_layout is None:
            page_layout = QtWidgets.QVBoxLayout(area_page)

        for label in area_page.findChildren(QLabel):
            if label.text().strip() == "Area":
                label.setText("Elements")
                break

        old_tabs = getattr(self, "area_tabs", None)
        new_tabs = QtWidgets.QTabWidget(area_page)
        self.area_tabs = new_tabs
        new_tabs.tabBar().hide()

        # One persistent overview replaces the separate Point/Line/Region
        # list tables. Selecting a row switches only the editor shown below.
        self.element_summary_table = self._readonly_table(
            ["Show", "Type", "Details"], minimum_height=220
        )
        self.element_summary_table.setMaximumHeight(280)
        self.element_summary_table.currentCellChanged.connect(
            self._on_element_summary_row_changed
        )

        if point_page is not None:
            self._point_elements_page = point_page
            for label in point_page.findChildren(QLabel):
                if label.text().strip() in {"Point", "Points"}:
                    label.hide()
            point_layout = point_page.layout()
            if point_layout is not None:
                constraint_enum = getattr(QtWidgets.QLayout, "SizeConstraint", QtWidgets.QLayout)
                point_layout.setSizeConstraint(constraint_enum.SetMinimumSize)
                point_layout.activate()
                point_page.setMinimumHeight(max(1050, point_layout.sizeHint().height()))
            point_scroll = QtWidgets.QScrollArea(new_tabs)
            point_scroll.setWidgetResizable(True)
            point_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            point_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            point_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            point_scroll.setWidget(point_page)
            new_tabs.addTab(point_scroll, "Points")

        for mode in self.AREA_TAB_ORDER:
            page = self._build_area_mode_page(mode)
            new_tabs.addTab(page, self.AREA_TAB_LABELS[mode])

        # The individual tables remain as internal selection adapters for the
        # existing editor logic, but users see only the unified table above.
        if hasattr(self, "point_table"):
            self.point_table.hide()
        for ui in self._area_mode_ui.values():
            ui["table"].hide()

        navigation = QWidget(area_page)
        self.element_navigation_widget = navigation
        navigation_layout = QFormLayout(navigation)
        navigation_layout.setContentsMargins(0, 0, 0, 4)
        self.element_type_combo = ModernComboBox()
        self.element_type_combo.addItems(["Point", "Line", "Region"])
        self.element_method_combo = ModernComboBox()
        navigation_layout.addRow("Element type", self.element_type_combo)
        navigation_layout.addRow("Definition", self.element_method_combo)

        if old_tabs is not None and page_layout.indexOf(old_tabs) >= 0:
            old_index = page_layout.indexOf(old_tabs)
            page_layout.replaceWidget(old_tabs, new_tabs)
            page_layout.insertWidget(old_index, self.element_summary_table)
            old_tabs.hide()
            old_tabs.setParent(None)
        else:
            page_layout.addWidget(self.element_summary_table)
            page_layout.addWidget(new_tabs)

        new_tabs.currentChanged.connect(self.on_area_tab_changed)
        new_tabs.currentChanged.connect(self._sync_element_navigation_from_page)
        new_tabs.currentChanged.connect(self._place_element_navigation_below_table)
        self.element_type_combo.currentTextChanged.connect(self._refresh_element_methods)
        self.element_method_combo.currentTextChanged.connect(self._activate_selected_element_page)
        self.point_method_combo.currentIndexChanged.connect(self._sync_element_point_method_navigation)
        self._refresh_element_methods("Point")
        self._place_element_navigation_below_table(0)

        # Coordinate widgets retain the original attribute names so the base
        # project loader and option-state hooks remain backward compatible.
        line_ui = self._area_mode_ui[self.LINE_COORDINATE]
        self.area_line_table = line_ui["table"]
        self.area_line_detail_group = line_ui["detail_group"]
        self.area_line_y1_radio = line_ui["axis_y1"]
        self.area_line_y2_radio = line_ui["axis_y2"]
        self.area_line_show_on = line_ui["show_on"]
        self.area_line_show_off = line_ui["show_off"]
        self.area_x1_edit = line_ui["x1"]
        self.area_y1_edit = line_ui["y1"]
        self.area_x2_edit = line_ui["x2"]
        self.area_y2_edit = line_ui["y2"]
        self.area_line_color_btn = line_ui["color_button"]
        self.area_line_style_combo = line_ui["style"]
        self.area_line_width_spin = line_ui["width"]
        self.area_line_gap_spin = line_ui["gap"]
        self.area_break_on = line_ui["break_on"]
        self.area_break_off = line_ui["break_off"]
        self.area_break_start_spin = line_ui["break_start"]
        self.area_break_end_spin = line_ui["break_end"]

        region_ui = self._area_mode_ui[self.REGION_COORDINATE]
        self.area_region_table = region_ui["table"]
        self.area_region_detail_group = region_ui["detail_group"]
        self.area_region_y1_radio = region_ui["axis_y1"]
        self.area_region_y2_radio = region_ui["axis_y2"]
        self.area_region_show_on = region_ui["show_on"]
        self.area_region_show_off = region_ui["show_off"]
        self.area_rxmin_edit = region_ui["x_min"]
        self.area_rxmax_edit = region_ui["x_max"]
        self.area_rymin_edit = region_ui["y_min"]
        self.area_rymax_edit = region_ui["y_max"]
        self.area_fill_btn = region_ui["fill_button"]
        self.area_alpha_spin = region_ui["alpha"]
        self.area_border_style_combo = region_ui["border_style"]
        self.area_border_btn = region_ui["border_button"]
        self.area_border_width_spin = region_ui["border_width"]
        self.area_border_gap_spin = region_ui["border_gap"]

    def _refresh_element_methods(self, element_type: str) -> None:
        if not hasattr(self, "element_method_combo"):
            return
        methods = {
            "Point": ["From data", "Coordinate"],
            "Line": ["Coordinate", "Equation"],
            "Region": ["Coordinate", "Equation", "From data"],
        }.get(element_type, ["Coordinate"])
        blocked = self.element_method_combo.blockSignals(True)
        self.element_method_combo.clear()
        self.element_method_combo.addItems(methods)
        self.element_method_combo.blockSignals(blocked)
        self._activate_selected_element_page()

    def _place_element_navigation_below_table(self, page_index: int) -> None:
        navigation = getattr(self, "element_navigation_widget", None)
        table = getattr(self, "element_summary_table", None)
        if navigation is None or table is None:
            return
        target_page = self.settings_stack.widget(
            next(
                (i for i in range(self.ribbon_tabs.count())
                 if self.ribbon_tabs.tabText(i).strip() == "Elements"),
                -1,
            )
        )
        target_layout = target_page.layout() if target_page is not None else None
        if target_layout is None:
            return
        old_parent = navigation.parentWidget()
        old_layout = old_parent.layout() if old_parent is not None else None
        if old_layout is not None:
            old_layout.removeWidget(navigation)
        navigation.setParent(target_page)
        target_layout.insertWidget(target_layout.indexOf(table) + 1, navigation)
        navigation.show()

    def _activate_selected_element_page(self, *_args) -> None:
        if not hasattr(self, "element_type_combo"):
            return
        element_type = self.element_type_combo.currentText()
        method = self.element_method_combo.currentText()
        page_index = {
            ("Point", "From data"): 0,
            ("Point", "Coordinate"): 0,
            ("Line", "Coordinate"): 1,
            ("Line", "Equation"): 2,
            ("Region", "Coordinate"): 3,
            ("Region", "Equation"): 4,
            ("Region", "From data"): 5,
        }.get((element_type, method), 0)
        self.area_tabs.setCurrentIndex(page_index)
        if element_type == "Point" and hasattr(self, "point_method_combo"):
            data_value = "data" if method == "From data" else "coordinate"
            index = self.point_method_combo.findData(data_value)
            if index >= 0:
                self.point_method_combo.setCurrentIndex(index)
            self.point_method_combo.hide()
            label = getattr(self, "point_method_label", None)
            if label is not None:
                label.hide()

    def _sync_element_navigation_from_page(self, index: int) -> None:
        if not hasattr(self, "element_type_combo"):
            return
        mapping = {
            0: ("Point", None),
            1: ("Line", "Coordinate"),
            2: ("Line", "Equation"),
            3: ("Region", "Coordinate"),
            4: ("Region", "Equation"),
            5: ("Region", "From data"),
        }
        element_type, method = mapping.get(index, ("Point", None))
        type_blocked = self.element_type_combo.blockSignals(True)
        self.element_type_combo.setCurrentText(element_type)
        self.element_type_combo.blockSignals(type_blocked)
        method_blocked = self.element_method_combo.blockSignals(True)
        choices = {
            "Point": ["From data", "Coordinate"],
            "Line": ["Coordinate", "Equation"],
            "Region": ["Coordinate", "Equation", "From data"],
        }[element_type]
        self.element_method_combo.clear()
        self.element_method_combo.addItems(choices)
        if element_type == "Point":
            point_mode = self.point_method_combo.currentData() if hasattr(self, "point_method_combo") else "data"
            method = "Coordinate" if point_mode == "coordinate" else "From data"
        self.element_method_combo.setCurrentText(method or choices[0])
        self.element_method_combo.blockSignals(method_blocked)

    def _sync_element_point_method_navigation(self, *_args) -> None:
        if not hasattr(self, "element_type_combo") or self.element_type_combo.currentText() != "Point":
            return
        method = "Coordinate" if self.point_method_combo.currentData() == "coordinate" else "From data"
        self.element_method_combo.setCurrentText(method)

    def _refresh_element_summary_table(self, preferred_key=None) -> None:
        table = getattr(self, "element_summary_table", None)
        if table is None:
            return
        current = table.item(table.currentRow(), 0) if table.currentRow() >= 0 else None
        current_key = current.data(Qt.UserRole) if current is not None else None
        wanted = preferred_key if preferred_key is not None else current_key
        rows = []
        for index, setting in enumerate(getattr(self, "point_settings", [])):
            placement = setting.get(
                "placement",
                "coordinate" if setting.get("y") not in (None, "") else "data",
            )
            definition = "From data" if placement == "data" else "Coordinate"
            source = setting.get("source", "")
            display = self.get_series_display_label(source) if source else ""
            if placement == "data":
                position = f"{display}: x={setting.get('x', '')}"
            else:
                position = f"({setting.get('x', '')}, {setting.get('y', '')})"
            details = f"{position} · {setting.get('marker_style', 'Circle')}"
            rows.append((
                ("point", index),
                "On" if setting.get("show", True) else "Off",
                f"Point - {definition}",
                details,
            ))
        for mode in self.AREA_TAB_ORDER:
            model_list = self._model_list_for_mode(mode)
            for model_index in self._mode_model_indices(mode):
                summary = self._summary_for_item(mode, model_list[model_index])
                rows.append((
                    ("area", mode, model_index),
                    summary[0],
                    f"{summary[1]} - {summary[2]}",
                    summary[3],
                ))

        table.blockSignals(True)
        active_row = -1
        try:
            table.setRowCount(len(rows))
            selected_row = -1
            for row, (key, shown, type_text, details) in enumerate(rows):
                for column, value in enumerate((shown, type_text, details)):
                    cell = QTableWidgetItem(str(value))
                    cell.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
                    if column == 0:
                        cell.setData(Qt.UserRole, key)
                    table.setItem(row, column, cell)
                if key == wanted:
                    selected_row = row
            if rows:
                active_row = selected_row if selected_row >= 0 else 0
                table.setCurrentCell(active_row, 0)
                table.selectRow(active_row)
        finally:
            table.blockSignals(False)
        if active_row >= 0:
            self._on_element_summary_row_changed(active_row, 0, -1, -1)

    def _on_element_summary_row_changed(self, row, _column, _old_row, _old_column) -> None:
        table = getattr(self, "element_summary_table", None)
        if table is None or row < 0:
            return
        cell = table.item(row, 0)
        key = cell.data(Qt.UserRole) if cell is not None else None
        if not key:
            return
        if key[0] == "point":
            index = int(key[1])
            setting = self.point_settings[index]
            method = "Coordinate" if setting.get("placement") == "coordinate" else "From data"
            self.element_type_combo.setCurrentText("Point")
            self.element_method_combo.setCurrentText(method)
            self.point_table.setCurrentCell(index, 0)
            self.point_table.selectRow(index)
            self.load_point_setting(index)
            return

        mode, model_index = key[1], int(key[2])
        summary = self._summary_for_item(mode, self._model_list_for_mode(mode)[model_index])
        self.element_type_combo.setCurrentText(summary[1])
        self.element_method_combo.setCurrentText(summary[2])
        ui = self._area_mode_ui[mode]
        indices = self._mode_model_indices(mode)
        if model_index in indices:
            local_row = indices.index(model_index)
            ui["table"].setCurrentCell(local_row, 0)
            ui["table"].selectRow(local_row)
            self._load_area_mode(mode, local_row)

    def _build_area_mode_page(self, mode: str):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(8)

        headers = ["Show", "Type", "Definition", "Details"]

        table = self._readonly_table(headers)
        layout.addWidget(table)

        button_row = QtWidgets.QHBoxLayout()
        add_button = QtWidgets.QPushButton("+ Add")
        remove_button = QtWidgets.QPushButton("Remove")
        button_row.addWidget(add_button, 1)
        button_row.addWidget(remove_button, 1)
        layout.addLayout(button_row)

        detail = QtWidgets.QGroupBox("Selected item")
        form = QtWidgets.QFormLayout(detail)
        layout.addWidget(detail)
        layout.addStretch(1)

        show_widget, show_on, show_off, show_group = self._radio_row(
            detail, "On", "Off", True
        )
        axis_widget, axis_y1, axis_y2, axis_group = self._radio_row(
            detail, "Y1", "Y2", True
        )
        form.addRow("Show", show_widget)
        form.addRow("Y basis", axis_widget)

        ui: dict[str, Any] = {
            "mode": mode,
            "table": table,
            "detail_group": detail,
            "add_button": add_button,
            "remove_button": remove_button,
            "show_on": show_on,
            "show_off": show_off,
            "show_group": show_group,
            "axis_y1": axis_y1,
            "axis_y2": axis_y2,
            "axis_group": axis_group,
        }

        if mode == self.LINE_COORDINATE:
            for key, label in (("x1", "X1"), ("y1", "Y1"), ("x2", "X2"), ("y2", "Y2")):
                ui[key] = self._line_edit()
                form.addRow(label, ui[key])
            self._add_line_style_controls(form, ui)
        elif mode == self.LINE_EQUATION:
            ui["equation"] = self._line_edit("x^2+1")
            ui["equation"].setToolTip(
                "Enter only the right-hand side, e.g. x^2+1, sin(x), exp(-x)."
            )
            ui["x_min"] = self._line_edit("Auto")
            ui["x_max"] = self._line_edit("Auto")
            ui["samples"] = QtWidgets.QSpinBox()
            ui["samples"].setRange(50, 10000)
            ui["samples"].setValue(600)
            ui["samples"].setToolTip(
                "Number of calculation points, evenly spaced in the displayed X scale "
                "(logarithmic spacing on a log X axis). "
                "Higher values make complex curves smoother but require more processing."
            )
            form.addRow("y =", ui["equation"])
            form.addRow("X min", ui["x_min"])
            form.addRow("X max", ui["x_max"])
            form.addRow("Curve resolution", ui["samples"])
            self._add_line_style_controls(form, ui)
        elif mode == self.REGION_COORDINATE:
            for key, label in (
                ("x_min", "X min"), ("x_max", "X max"),
                ("y_min", "Y min"), ("y_max", "Y max"),
            ):
                ui[key] = self._line_edit()
                form.addRow(label, ui[key])
            self._add_region_style_controls(form, ui)
        elif mode == self.REGION_EQUATION:
            ui["equation"] = self._line_edit("x^2+1")
            ui["equation"].setToolTip(
                "Enter only the right-hand side, e.g. x^2+1, sin(x), exp(-x)."
            )
            side_widget, above, below, side_group = self._radio_row(
                detail, "Above (y ≥ curve)", "Below (y ≤ curve)", False
            )
            ui.update({"side_above": above, "side_below": below, "side_group": side_group})
            ui["x_min"] = self._line_edit("Auto")
            ui["x_max"] = self._line_edit("Auto")
            ui["samples"] = QtWidgets.QSpinBox()
            ui["samples"].setRange(50, 10000)
            ui["samples"].setValue(600)
            ui["samples"].setToolTip(
                "Number of calculation points, evenly spaced in the displayed X scale "
                "(logarithmic spacing on a log X axis). "
                "Higher values make complex curves smoother but require more processing."
            )
            form.addRow("y =", ui["equation"])
            form.addRow("Region side", side_widget)
            form.addRow("X min", ui["x_min"])
            form.addRow("X max", ui["x_max"])
            form.addRow("Curve resolution", ui["samples"])
            self._add_region_style_controls(form, ui)
        else:
            ui["source"] = ModernComboBox()
            side_widget, above, below, side_group = self._radio_row(
                detail, "Above (y ≥ data)", "Below (y ≤ data)", False
            )
            ui.update({"side_above": above, "side_below": below, "side_group": side_group})
            form.addRow("Data", ui["source"])
            form.addRow("Region side", side_widget)
            self._add_region_style_controls(form, ui)

        detail.setEnabled(False)
        self._area_mode_ui[mode] = ui
        self._connect_area_mode_signals(mode)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    def _add_line_style_controls(self, form, ui: dict[str, Any]) -> None:
        ui["add_legend"] = QtWidgets.QCheckBox("Add legend")
        ui["legend_label"] = self._line_edit("Auto (equation or coordinates)")
        form.addRow("", ui["add_legend"])
        form.addRow("Legend name", ui["legend_label"])
        ui["color_button"] = QtWidgets.QPushButton("#000000")
        self._set_color_button(ui["color_button"], "#000000")
        ui["style"] = ModernComboBox()
        ui["style"].addItems(["Solid", "Dashed", "Dotted", "Dash-dot", "None"])
        ui["width"] = QtWidgets.QDoubleSpinBox()
        ui["width"].setRange(0.0, 20.0)
        ui["width"].setDecimals(2)
        ui["width"].setSingleStep(0.1)
        ui["width"].setValue(1.5)
        ui["gap"] = QtWidgets.QDoubleSpinBox()
        ui["gap"].setRange(0.0, 100.0)
        ui["gap"].setDecimals(1)
        ui["gap"].setValue(3.0)
        break_widget, break_on, break_off, break_group = self._radio_row(
            form.parentWidget(), "On", "Off", False
        )
        ui.update({"break_on": break_on, "break_off": break_off, "break_group": break_group})
        ui["break_start"] = QtWidgets.QDoubleSpinBox()
        ui["break_start"].setRange(0.0, 100.0)
        ui["break_start"].setValue(40.0)
        ui["break_start"].setSuffix(" %")
        ui["break_end"] = QtWidgets.QDoubleSpinBox()
        ui["break_end"].setRange(0.0, 100.0)
        ui["break_end"].setValue(60.0)
        ui["break_end"].setSuffix(" %")
        form.addRow("Color / gradient", ui["color_button"])
        form.addRow("Style", ui["style"])
        form.addRow("Width", ui["width"])
        form.addRow("Dash gap", ui["gap"])
        form.addRow("Break", break_widget)
        form.addRow("Break start", ui["break_start"])
        form.addRow("Break end", ui["break_end"])

    def _add_region_style_controls(self, form, ui: dict[str, Any]) -> None:
        ui["fill_button"] = QtWidgets.QPushButton("#D9D9D9")
        self._set_color_button(ui["fill_button"], "#D9D9D9")
        ui["alpha"] = QtWidgets.QDoubleSpinBox()
        ui["alpha"].setRange(0.0, 1.0)
        ui["alpha"].setDecimals(2)
        ui["alpha"].setSingleStep(0.05)
        ui["alpha"].setValue(0.30)
        ui["border_style"] = ModernComboBox()
        ui["border_style"].addItems(["None", "Solid", "Dashed", "Dotted", "Dash-dot"])
        ui["border_button"] = QtWidgets.QPushButton("#000000")
        self._set_color_button(ui["border_button"], "#000000")
        ui["border_width"] = QtWidgets.QDoubleSpinBox()
        ui["border_width"].setRange(0.0, 20.0)
        ui["border_width"].setDecimals(2)
        ui["border_width"].setSingleStep(0.1)
        ui["border_width"].setValue(1.5)
        ui["border_gap"] = QtWidgets.QDoubleSpinBox()
        ui["border_gap"].setRange(0.0, 100.0)
        ui["border_gap"].setDecimals(1)
        ui["border_gap"].setValue(3.0)
        form.addRow("Fill / gradient", ui["fill_button"])
        form.addRow("Opacity", ui["alpha"])
        form.addRow("Border style", ui["border_style"])
        form.addRow("Border color", ui["border_button"])
        form.addRow("Border width", ui["border_width"])
        form.addRow("Border gap", ui["border_gap"])

    def _connect_area_mode_signals(self, mode: str) -> None:
        ui = self._area_mode_ui[mode]
        ui["add_button"].clicked.connect(lambda _checked=False, m=mode: self._add_area_item(m))
        ui["remove_button"].clicked.connect(lambda _checked=False, m=mode: self._remove_area_item(m))
        ui["table"].currentCellChanged.connect(
            lambda row, _col, _prev_row, _prev_col, m=mode: self._load_area_mode(m, row)
        )
        if "add_legend" in ui:
            ui["add_legend"].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))

        for key in ("show_on", "show_off", "axis_y1", "axis_y2"):
            ui[key].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))

        for key, widget in ui.items():
            if key in {
                "mode", "table", "detail_group", "add_button", "remove_button",
                "show_on", "show_off", "axis_y1", "axis_y2", "show_group", "axis_group",
                "color_button", "fill_button", "border_button", "side_group",
                "side_above", "side_below", "break_group", "break_on", "break_off",
            }:
                continue
            if isinstance(widget, QtWidgets.QLineEdit):
                widget.editingFinished.connect(lambda m=mode: self._save_area_mode(m))
            elif isinstance(widget, QtWidgets.QComboBox):
                widget.currentTextChanged.connect(lambda _text, m=mode: self._save_area_mode(m))
            elif isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)):
                widget.valueChanged.connect(lambda _value, m=mode: self._save_area_mode(m))

        if "break_on" in ui:
            ui["break_on"].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))
            ui["break_off"].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))
            ui["style"].currentTextChanged.connect(lambda _text, m=mode: self._update_area_mode_states(m))
            ui["break_on"].toggled.connect(lambda _checked=False, m=mode: self._update_area_mode_states(m))
            ui["break_off"].toggled.connect(lambda _checked=False, m=mode: self._update_area_mode_states(m))
            ui["color_button"].clicked.connect(lambda _checked=False, m=mode: self._choose_area_line_color(m))

        if "side_above" in ui:
            ui["side_above"].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))
            ui["side_below"].toggled.connect(lambda _checked=False, m=mode: self._save_area_mode(m))

        if "fill_button" in ui:
            ui["fill_button"].clicked.connect(lambda _checked=False, m=mode: self._choose_area_fill(m))
            ui["border_button"].clicked.connect(lambda _checked=False, m=mode: self._choose_area_border(m))
            ui["border_style"].currentTextChanged.connect(lambda _text, m=mode: self._update_area_mode_states(m))

    # ------------------------------------------------------------------
    # Model helpers / migration
    # ------------------------------------------------------------------
    @staticmethod
    def _line_defaults(mode: str) -> dict[str, Any]:
        data = {
            "add_legend": False,
            "legend_label": "",
            "mode": "equation" if mode == AreaExtendedGraphMaker.LINE_EQUATION else "coordinate",
            "show": True,
            "axis": "Y",
            "color": "#000000",
            "color_mode": "solid",
            "gradient_start": "#000000",
            "gradient_end": "#FFFFFF",
            "gradient_stops": [
                {"position": 0.0, "color": "#000000"},
                {"position": 100.0, "color": "#FFFFFF"},
            ],
            "gradient_direction": "Start → End",
            "style": "Solid",
            "width": 1.5,
            "gap": 3.0,
            "break_on": False,
            "break_start": 40.0,
            "break_end": 60.0,
        }
        if mode == AreaExtendedGraphMaker.LINE_EQUATION:
            data.update({"equation": "x", "x_min": "", "x_max": "", "samples": 600})
        else:
            data.update({"x1": "", "y1": "", "x2": "", "y2": ""})
        return data

    @staticmethod
    def _region_defaults(mode: str) -> dict[str, Any]:
        model_mode = {
            AreaExtendedGraphMaker.REGION_COORDINATE: "coordinate",
            AreaExtendedGraphMaker.REGION_EQUATION: "equation",
            AreaExtendedGraphMaker.REGION_DATA: "data",
        }[mode]
        data = {
            "mode": model_mode,
            "show": True,
            "axis": "Y",
            "fill_color": "#D9D9D9",
            "fill_mode": "solid",
            "fill_start_color": "#D9D9D9",
            "fill_end_color": "#FFFFFF",
            "fill_stops": [
                {"position": 0.0, "color": "#D9D9D9"},
                {"position": 100.0, "color": "#FFFFFF"},
            ],
            "fill_direction": "Left → Right",
            "alpha": 0.30,
            "border_style": "None",
            "border_color": "#000000",
            "border_width": 1.5,
            "border_gap": 3.0,
        }
        if mode == AreaExtendedGraphMaker.REGION_COORDINATE:
            data.update({"x_min": "", "x_max": "", "y_min": "", "y_max": ""})
        elif mode == AreaExtendedGraphMaker.REGION_EQUATION:
            data.update({
                "equation": "x", "side": "Below", "x_min": "", "x_max": "", "samples": 600
            })
        else:
            data.update({"source": "", "side": "Below"})
        return data

    def _migrate_area_models(self) -> None:
        for item in self.area_lines:
            item.setdefault("mode", "coordinate")
            defaults = self._line_defaults(
                self.LINE_EQUATION if item.get("mode") == "equation" else self.LINE_COORDINATE
            )
            for key, value in defaults.items():
                item.setdefault(key, copy.deepcopy(value))
        for item in self.area_regions:
            item.setdefault("mode", "coordinate")
            mode = {
                "equation": self.REGION_EQUATION,
                "data": self.REGION_DATA,
            }.get(item.get("mode"), self.REGION_COORDINATE)
            defaults = self._region_defaults(mode)
            for key, value in defaults.items():
                item.setdefault(key, copy.deepcopy(value))

    def _model_list_for_mode(self, mode: str):
        return self.area_lines if mode.startswith("line_") else self.area_regions

    @staticmethod
    def _model_mode_for_ui(mode: str) -> str:
        if mode.endswith("coordinate"):
            return "coordinate"
        if mode.endswith("equation"):
            return "equation"
        return "data"

    def _mode_model_indices(self, mode: str) -> list[int]:
        expected = self._model_mode_for_ui(mode)
        return [
            index for index, item in enumerate(self._model_list_for_mode(mode))
            if str(item.get("mode", "coordinate")) == expected
        ]

    def _table_model_index(self, mode: str, row: int | None = None) -> int | None:
        ui = self._area_mode_ui.get(mode)
        if not ui:
            return None
        table = ui["table"]
        if row is None:
            row = table.currentRow()
        if row is None or row < 0:
            return None
        item = table.item(row, 0)
        if item is None:
            return None
        value = item.data(Qt.UserRole)
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _active_area_mode(self) -> str:
        if not self._extended_area_ready or not hasattr(self, "area_tabs"):
            return self.LINE_COORDINATE
        index = self.area_tabs.currentIndex() - (1 if self.area_tabs.count() > len(self.AREA_TAB_ORDER) else 0)
        if 0 <= index < len(self.AREA_TAB_ORDER):
            return self.AREA_TAB_ORDER[index]
        return self.LINE_COORDINATE

    # ------------------------------------------------------------------
    # Table refresh / item loading
    # ------------------------------------------------------------------
    def _summary_for_item(self, mode: str, item: dict[str, Any]) -> list[str]:
        shown = "On" if item.get("show", True) else "Off"
        axis = "Y2" if item.get("axis") == "Y2" else "Y1"
        if mode == self.LINE_COORDINATE:
            details = (
                f"({item.get('x1', '')}, {item.get('y1', '')}) → "
                f"({item.get('x2', '')}, {item.get('y2', '')}) · {axis}"
            )
            return [shown, "Line", "Coordinate", details]
        if mode == self.LINE_EQUATION:
            details = f"y={item.get('equation', '')} · {axis}"
            return [shown, "Line", "Equation", details]
        if mode == self.REGION_COORDINATE:
            details = (
                f"X {item.get('x_min', '')}–{item.get('x_max', '')}, "
                f"Y {item.get('y_min', '')}–{item.get('y_max', '')} · {axis}"
            )
            return [shown, "Region", "Coordinate", details]
        if mode == self.REGION_EQUATION:
            details = f"y={item.get('equation', '')} · {item.get('side', 'Below')} · {axis}"
            return [shown, "Region", "Equation", details]
        details = f"{item.get('source', '')} · {item.get('side', 'Below')} · {axis}"
        return [shown, "Region", "From data", details]

    def _refresh_area_mode_table(self, mode: str, select_model_index: int | None = None) -> None:
        if not self._extended_area_ready and mode not in self._area_mode_ui:
            return
        ui = self._area_mode_ui.get(mode)
        if not ui:
            return
        table = ui["table"]
        previous_model = self._table_model_index(mode)
        if select_model_index is None:
            select_model_index = previous_model
        indices = self._mode_model_indices(mode)
        model_list = self._model_list_for_mode(mode)
        table.blockSignals(True)
        try:
            table.setRowCount(len(indices))
            selected_row = -1
            for row, model_index in enumerate(indices):
                values = self._summary_for_item(mode, model_list[model_index])
                for column, value in enumerate(values):
                    cell = QTableWidgetItem(str(value))
                    cell.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
                    if column == 0:
                        cell.setData(Qt.UserRole, model_index)
                    table.setItem(row, column, cell)
                if model_index == select_model_index:
                    selected_row = row
        finally:
            table.blockSignals(False)

        if indices:
            if selected_row < 0:
                selected_row = 0
            table.setCurrentCell(selected_row, 0)
            table.selectRow(selected_row)
            self._load_area_mode(mode, selected_row)
        else:
            ui["detail_group"].setEnabled(False)
        preferred = (
            ("area", mode, select_model_index)
            if select_model_index is not None else None
        )
        self._refresh_element_summary_table(preferred)

    def _refresh_all_area_tables(self) -> None:
        if not self._area_mode_ui:
            return
        for mode in self.AREA_TAB_ORDER:
            self._refresh_area_mode_table(mode)
        self._refresh_element_summary_table()

    def refresh_point_table(self, select_row=None):
        super().refresh_point_table(select_row)
        if getattr(self, "_extended_area_ready", False):
            row = self.point_table.currentRow() if hasattr(self, "point_table") else -1
            preferred = ("point", row) if row >= 0 else None
            self._refresh_element_summary_table(preferred)

    def refresh_area_line_table(self, select_row=None):
        if not self._extended_area_ready:
            return super().refresh_area_line_table(select_row)
        self._migrate_area_models()
        select_index = select_row if isinstance(select_row, int) and select_row >= 0 else None
        self._refresh_area_mode_table(self.LINE_COORDINATE, select_index)
        self._refresh_area_mode_table(self.LINE_EQUATION, select_index)

    def refresh_area_region_table(self, select_row=None):
        if not self._extended_area_ready:
            return super().refresh_area_region_table(select_row)
        self._migrate_area_models()
        select_index = select_row if isinstance(select_row, int) and select_row >= 0 else None
        for mode in (self.REGION_COORDINATE, self.REGION_EQUATION, self.REGION_DATA):
            self._refresh_area_mode_table(mode, select_index)

    def _add_area_item(self, mode: str) -> None:
        self._save_area_mode(mode)
        model_list = self._model_list_for_mode(mode)
        item = self._line_defaults(mode) if mode.startswith("line_") else self._region_defaults(mode)
        model_list.append(item)
        model_index = len(model_list) - 1
        self._refresh_area_mode_table(mode, model_index)
        self._mark_project_changed()
        ui = self._area_mode_ui[mode]
        focus_key = {
            self.LINE_COORDINATE: "x1",
            self.LINE_EQUATION: "equation",
            self.REGION_COORDINATE: "x_min",
            self.REGION_EQUATION: "equation",
            self.REGION_DATA: "source",
        }[mode]
        ui[focus_key].setFocus()

    def _remove_area_item(self, mode: str) -> None:
        model_index = self._table_model_index(mode)
        if model_index is None:
            return
        model_list = self._model_list_for_mode(mode)
        if 0 <= model_index < len(model_list):
            del model_list[model_index]
            self._refresh_all_area_tables()
            self._mark_project_changed()

    def _load_area_mode(self, mode: str, row: int) -> None:
        if not self._extended_area_ready:
            return
        ui = self._area_mode_ui.get(mode)
        if not ui:
            return
        model_index = self._table_model_index(mode, row)
        model_list = self._model_list_for_mode(mode)
        valid = model_index is not None and 0 <= model_index < len(model_list)
        ui["detail_group"].setEnabled(valid)
        if not valid:
            return
        item = model_list[model_index]
        self._area_loading = True
        try:
            (ui["axis_y2"] if item.get("axis") == "Y2" and self.y2_on_radio.isChecked() else ui["axis_y1"]).setChecked(True)
            ui["show_on"].setChecked(bool(item.get("show", True)))
            ui["show_off"].setChecked(not bool(item.get("show", True)))

            if mode == self.LINE_COORDINATE:
                for key in ("x1", "y1", "x2", "y2"):
                    ui[key].setText(str(item.get(key, "")))
                self._load_line_style_ui(ui, item)
            elif mode == self.LINE_EQUATION:
                ui["equation"].setText(str(item.get("equation", "")))
                ui["x_min"].setText(str(item.get("x_min", "")))
                ui["x_max"].setText(str(item.get("x_max", "")))
                ui["samples"].setValue(int(item.get("samples", 600)))
                self._load_line_style_ui(ui, item)
            elif mode == self.REGION_COORDINATE:
                for key in ("x_min", "x_max", "y_min", "y_max"):
                    ui[key].setText(str(item.get(key, "")))
                self._load_region_style_ui(ui, item)
            elif mode == self.REGION_EQUATION:
                ui["equation"].setText(str(item.get("equation", "")))
                ui["x_min"].setText(str(item.get("x_min", "")))
                ui["x_max"].setText(str(item.get("x_max", "")))
                ui["samples"].setValue(int(item.get("samples", 600)))
                self._load_side_ui(ui, item)
                self._load_region_style_ui(ui, item)
            else:
                self._refresh_region_data_choices()
                source = str(item.get("source", ""))
                if source and ui["source"].findText(source) < 0:
                    ui["source"].addItem(source)
                if source:
                    ui["source"].setCurrentText(source)
                self._load_side_ui(ui, item)
                self._load_region_style_ui(ui, item)
        finally:
            self._area_loading = False
        self._update_area_mode_states(mode)

    def _load_line_style_ui(self, ui: dict[str, Any], item: dict[str, Any]) -> None:
        ui["add_legend"].setChecked(bool(item.get("add_legend", False)))
        ui["legend_label"].setText(str(item.get("legend_label", "")))
        ui["style"].setCurrentText(str(item.get("style", "Solid")))
        ui["width"].setValue(float(item.get("width", 1.5)))
        ui["gap"].setValue(float(item.get("gap", 3.0)))
        break_on = bool(item.get("break_on", False))
        ui["break_on"].setChecked(break_on)
        ui["break_off"].setChecked(not break_on)
        ui["break_start"].setValue(float(item.get("break_start", 40.0)))
        ui["break_end"].setValue(float(item.get("break_end", 60.0)))
        self._update_line_color_button(ui["color_button"], item)

    def _load_region_style_ui(self, ui: dict[str, Any], item: dict[str, Any]) -> None:
        ui["alpha"].setValue(float(item.get("alpha", 0.30)))
        ui["border_style"].setCurrentText(str(item.get("border_style", "None")))
        ui["border_width"].setValue(float(item.get("border_width", 1.5)))
        ui["border_gap"].setValue(float(item.get("border_gap", 3.0)))
        self._update_region_fill_button(ui["fill_button"], item)
        self._set_color_button(ui["border_button"], item.get("border_color", "#000000"))

    @staticmethod
    def _load_side_ui(ui: dict[str, Any], item: dict[str, Any]) -> None:
        above = str(item.get("side", "Below")) == "Above"
        ui["side_above"].setChecked(above)
        ui["side_below"].setChecked(not above)

    # ------------------------------------------------------------------
    # Saving current controls to model
    # ------------------------------------------------------------------
    def _save_area_mode(self, mode: str) -> None:
        if self._area_loading or not self._extended_area_ready:
            return
        ui = self._area_mode_ui.get(mode)
        if not ui:
            return
        model_index = self._table_model_index(mode)
        model_list = self._model_list_for_mode(mode)
        if model_index is None or not 0 <= model_index < len(model_list):
            return
        item = model_list[model_index]
        before = copy.deepcopy(item)
        item["show"] = ui["show_on"].isChecked()
        item["axis"] = "Y2" if ui["axis_y2"].isChecked() and self.y2_on_radio.isChecked() else "Y"

        if mode == self.LINE_COORDINATE:
            for key in ("x1", "y1", "x2", "y2"):
                item[key] = ui[key].text().strip()
            self._save_line_style_ui(ui, item)
        elif mode == self.LINE_EQUATION:
            item.update({
                "equation": ui["equation"].text().strip(),
                "x_min": ui["x_min"].text().strip(),
                "x_max": ui["x_max"].text().strip(),
                "samples": int(ui["samples"].value()),
            })
            self._save_line_style_ui(ui, item)
        elif mode == self.REGION_COORDINATE:
            for key in ("x_min", "x_max", "y_min", "y_max"):
                item[key] = ui[key].text().strip()
            self._save_region_style_ui(ui, item)
        elif mode == self.REGION_EQUATION:
            item.update({
                "equation": ui["equation"].text().strip(),
                "side": "Above" if ui["side_above"].isChecked() else "Below",
                "x_min": ui["x_min"].text().strip(),
                "x_max": ui["x_max"].text().strip(),
                "samples": int(ui["samples"].value()),
            })
            self._save_region_style_ui(ui, item)
        else:
            item.update({
                "source": ui["source"].currentText().strip(),
                "side": "Above" if ui["side_above"].isChecked() else "Below",
            })
            self._save_region_style_ui(ui, item)

        self._update_area_mode_states(mode)
        self._update_table_row(mode, model_index)
        if item != before:
            self._mark_project_changed()

    @staticmethod
    def _save_line_style_ui(ui: dict[str, Any], item: dict[str, Any]) -> None:
        item.update({
            "add_legend": ui["add_legend"].isChecked(),
            "legend_label": ui["legend_label"].text().strip(),
            "style": ui["style"].currentText(),
            "width": float(ui["width"].value()),
            "gap": float(ui["gap"].value()),
            "break_on": ui["break_on"].isChecked(),
            "break_start": float(ui["break_start"].value()),
            "break_end": float(ui["break_end"].value()),
        })

    @staticmethod
    def _save_region_style_ui(ui: dict[str, Any], item: dict[str, Any]) -> None:
        item.update({
            "alpha": float(ui["alpha"].value()),
            "border_style": ui["border_style"].currentText(),
            "border_width": float(ui["border_width"].value()),
            "border_gap": float(ui["border_gap"].value()),
        })

    def _update_table_row(self, mode: str, model_index: int) -> None:
        ui = self._area_mode_ui[mode]
        table = ui["table"]
        model_list = self._model_list_for_mode(mode)
        for row in range(table.rowCount()):
            cell = table.item(row, 0)
            if cell is not None and cell.data(Qt.UserRole) == model_index:
                values = self._summary_for_item(mode, model_list[model_index])
                table.blockSignals(True)
                try:
                    for column, value in enumerate(values):
                        target = table.item(row, column) or QTableWidgetItem()
                        target.setText(str(value))
                        target.setFlags(target.flags() & ~Qt.ItemIsEditable)
                        if column == 0:
                            target.setData(Qt.UserRole, model_index)
                        table.setItem(row, column, target)
                finally:
                    table.blockSignals(False)
                break

    def save_current_area_line(self, *_args):
        if not self._extended_area_ready:
            return super().save_current_area_line(*_args)
        self._save_area_mode(self.LINE_COORDINATE)
        self._save_area_mode(self.LINE_EQUATION)

    def save_current_area_region(self, *_args):
        if not self._extended_area_ready:
            return super().save_current_area_region(*_args)
        for mode in (self.REGION_COORDINATE, self.REGION_EQUATION, self.REGION_DATA):
            self._save_area_mode(mode)

    # ------------------------------------------------------------------
    # Color / style dialogs
    # ------------------------------------------------------------------
    def _update_line_color_button(self, button, item: dict[str, Any]) -> None:
        if item.get("color_mode", "solid") == "gradient":
            stops = base.normalize_gradient_stops(
                item.get("gradient_stops"),
                item.get("gradient_start", "#000000"),
                item.get("gradient_end", "#FFFFFF"),
            )
            self._set_gradient_stops_button(
                button, stops, "Gradient", item.get("gradient_direction", "Start → End")
            )
        else:
            self._set_color_button(button, item.get("color", "#000000"))

    def _update_region_fill_button(self, button, item: dict[str, Any]) -> None:
        if item.get("fill_mode", "solid") == "gradient":
            stops = base.normalize_gradient_stops(
                item.get("fill_stops"),
                item.get("fill_start_color", "#D9D9D9"),
                item.get("fill_end_color", "#FFFFFF"),
            )
            self._set_gradient_stops_button(
                button, stops, "Gradient", item.get("fill_direction", "Left → Right")
            )
        else:
            self._set_color_button(button, item.get("fill_color", "#D9D9D9"))

    def _choose_area_line_color(self, mode: str) -> None:
        model_index = self._table_model_index(mode)
        model_list = self._model_list_for_mode(mode)
        if model_index is None or not 0 <= model_index < len(model_list):
            return
        item = model_list[model_index]
        spec = {
            "mode": item.get("color_mode", "solid"),
            "color": item.get("color", "#000000"),
            "start_color": item.get("gradient_start", item.get("color", "#000000")),
            "end_color": item.get("gradient_end", "#FFFFFF"),
            "stops": item.get("gradient_stops"),
            "direction": item.get("gradient_direction", "Start → End"),
        }
        dialog = base.GradientColorDialog(
            self, "Area line color", spec, base.LINE_GRADIENT_DIRECTIONS
        )
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        item.update({
            "color_mode": result["mode"],
            "color": result["color"],
            "gradient_start": result["start_color"],
            "gradient_end": result["end_color"],
            "gradient_stops": result["stops"],
            "gradient_direction": result["direction"],
        })
        self._update_line_color_button(self._area_mode_ui[mode]["color_button"], item)
        self._mark_project_changed()

    def _choose_area_fill(self, mode: str) -> None:
        model_index = self._table_model_index(mode)
        model_list = self._model_list_for_mode(mode)
        if model_index is None or not 0 <= model_index < len(model_list):
            return
        item = model_list[model_index]
        spec = {
            "mode": item.get("fill_mode", "solid"),
            "color": item.get("fill_color", "#D9D9D9"),
            "start_color": item.get("fill_start_color", item.get("fill_color", "#D9D9D9")),
            "end_color": item.get("fill_end_color", "#FFFFFF"),
            "stops": item.get("fill_stops"),
            "direction": item.get("fill_direction", "Left → Right"),
        }
        dialog = base.GradientColorDialog(
            self, "Area fill color", spec, base.AREA_GRADIENT_DIRECTIONS
        )
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return
        result = dialog.result_spec()
        item.update({
            "fill_mode": result["mode"],
            "fill_color": result["color"],
            "fill_start_color": result["start_color"],
            "fill_end_color": result["end_color"],
            "fill_stops": result["stops"],
            "fill_direction": result["direction"],
        })
        self._update_region_fill_button(self._area_mode_ui[mode]["fill_button"], item)
        self._mark_project_changed()

    def _choose_area_border(self, mode: str) -> None:
        model_index = self._table_model_index(mode)
        model_list = self._model_list_for_mode(mode)
        if model_index is None or not 0 <= model_index < len(model_list):
            return
        item = model_list[model_index]
        current = item.get("border_color", "#000000")
        color = QColorDialog.getColor(QtGui.QColor(current), self, "Area border color")
        if color.isValid():
            item["border_color"] = color.name()
            self._set_color_button(self._area_mode_ui[mode]["border_button"], color.name())
            self._mark_project_changed()

    # Backward-compatible public slots for the coordinate tabs.
    def choose_area_line_color(self):
        if self._extended_area_ready:
            self._choose_area_line_color(self.LINE_COORDINATE)
        else:
            return super().choose_area_line_color()

    def choose_area_fill_color(self):
        if self._extended_area_ready:
            self._choose_area_fill(self.REGION_COORDINATE)
        else:
            return super().choose_area_fill_color()

    def choose_area_border_color(self):
        if self._extended_area_ready:
            self._choose_area_border(self.REGION_COORDINATE)
        else:
            return super().choose_area_border_color()

    # ------------------------------------------------------------------
    # Option states / Y2 state
    # ------------------------------------------------------------------
    def _update_area_mode_states(self, mode: str) -> None:
        ui = self._area_mode_ui.get(mode)
        if not ui:
            return
        ui["axis_y2"].setEnabled(self.y2_on_radio.isChecked())
        if "add_legend" in ui:
            ui["legend_label"].setEnabled(ui["add_legend"].isChecked())
        if "gap" in ui:
            ui["gap"].setEnabled(ui["style"].currentText() in {"Dashed", "Dotted", "Dash-dot"})
            break_on = ui["break_on"].isChecked()
            ui["break_start"].setEnabled(break_on)
            ui["break_end"].setEnabled(break_on)
        if "border_style" in ui:
            style = ui["border_style"].currentText()
            has_border = style != "None"
            ui["border_button"].setEnabled(has_border)
            ui["border_width"].setEnabled(has_border)
            ui["border_gap"].setEnabled(style in {"Dashed", "Dotted", "Dash-dot"})

    def update_area_line_option_states(self, *_args):
        if not self._extended_area_ready:
            return super().update_area_line_option_states(*_args)
        self._update_area_mode_states(self.LINE_COORDINATE)
        self._update_area_mode_states(self.LINE_EQUATION)

    def update_area_region_option_states(self, *_args):
        if not self._extended_area_ready:
            return super().update_area_region_option_states(*_args)
        for mode in (self.REGION_COORDINATE, self.REGION_EQUATION, self.REGION_DATA):
            self._update_area_mode_states(mode)

    def update_y2_option_states(self, *_args):
        result = super().update_y2_option_states(*_args)
        if self._extended_area_ready:
            for mode in self.AREA_TAB_ORDER:
                self._update_area_mode_states(mode)
                ui = self._area_mode_ui[mode]
                if not self.y2_on_radio.isChecked() and ui["axis_y2"].isChecked():
                    self._area_loading = True
                    ui["axis_y1"].setChecked(True)
                    self._area_loading = False
                    self._save_area_mode(mode)
        return result

    def current_area_line_axis(self):
        if self._extended_area_ready:
            mode = self._active_area_mode()
            if not mode.startswith("line_"):
                mode = self.LINE_COORDINATE
            ui = self._area_mode_ui[mode]
            return "Y2" if ui["axis_y2"].isChecked() and self.y2_on_radio.isChecked() else "Y"
        return super().current_area_line_axis()

    def current_area_region_axis(self):
        if self._extended_area_ready:
            mode = self._active_area_mode()
            if not mode.startswith("region_"):
                mode = self.REGION_COORDINATE
            ui = self._area_mode_ui[mode]
            return "Y2" if ui["axis_y2"].isChecked() and self.y2_on_radio.isChecked() else "Y"
        return super().current_area_region_axis()

    def on_area_tab_changed(self, index):
        if not self._extended_area_ready:
            return
        index -= 1 if self.area_tabs.count() > len(self.AREA_TAB_ORDER) else 0
        if 0 <= index < len(self.AREA_TAB_ORDER):
            mode = self.AREA_TAB_ORDER[index]
            table = self._area_mode_ui[mode]["table"]
            self._load_area_mode(mode, table.currentRow())

    # ------------------------------------------------------------------
    # Data choice synchronization
    # ------------------------------------------------------------------
    def _refresh_region_data_choices(self) -> None:
        if not self._area_mode_ui or self.REGION_DATA not in self._area_mode_ui:
            return
        combo = self._area_mode_ui[self.REGION_DATA].get("source")
        if combo is None:
            return
        current = combo.currentText().strip()
        sources = [item["source"] for item in self._selected_series_info()]
        blocked = combo.blockSignals(True)
        combo.clear()
        combo.addItems(sources)
        if current and current not in sources:
            combo.addItem(current)
        if current:
            combo.setCurrentText(current)
        combo.blockSignals(blocked)

    def update_line_series_list(self):
        result = super().update_line_series_list()
        if self._extended_area_ready:
            self._refresh_region_data_choices()
            self._refresh_area_mode_table(self.REGION_DATA)
        return result

    # ------------------------------------------------------------------
    # Equation parser
    # ------------------------------------------------------------------
    @classmethod
    def _normalize_equation(cls, expression: str) -> str:
        text = str(expression or "").strip()
        if "=" in text:
            left, right = text.split("=", 1)
            if left.strip().lower() == "y":
                text = right.strip()
        return text.replace("^", "**")

    @classmethod
    def _compile_equation(cls, expression: str):
        normalized = cls._normalize_equation(expression)
        if not normalized:
            raise ValueError("Equation is empty. Enter an expression such as x^2+1.")
        try:
            tree = ast.parse(normalized, mode="eval")
        except SyntaxError as error:
            raise ValueError(f"Invalid equation syntax: {expression}") from error
        allowed_names = {
            "x", *cls._ALLOWED_EQUATION_FUNCTIONS.keys(),
            *cls._ALLOWED_EQUATION_CONSTANTS.keys(),
        }
        for node in ast.walk(tree):
            if not isinstance(node, cls._ALLOWED_AST_NODES):
                raise ValueError(
                    "Equation contains an unsupported operation. Use x, numbers, + - * / ^, and standard functions such as sin, cos, exp, log, sqrt, abs."
                )
            if isinstance(node, ast.Name) and node.id not in allowed_names:
                raise ValueError(f"Unsupported equation name: {node.id}")
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.func.id not in cls._ALLOWED_EQUATION_FUNCTIONS:
                    raise ValueError("Only supported mathematical functions may be called.")
                if node.keywords:
                    raise ValueError("Equation functions do not accept keyword arguments.")
        return compile(tree, "<area-equation>", "eval")

    @classmethod
    def _evaluate_equation(cls, expression: str, x_values: np.ndarray) -> np.ndarray:
        code = cls._compile_equation(expression)
        namespace = {
            **cls._ALLOWED_EQUATION_FUNCTIONS,
            **cls._ALLOWED_EQUATION_CONSTANTS,
            "x": np.asarray(x_values, dtype=float),
        }
        with np.errstate(all="ignore"):
            result = eval(code, {"__builtins__": {}}, namespace)
        values = np.asarray(result, dtype=float)
        if values.ndim == 0:
            values = np.full_like(np.asarray(x_values, dtype=float), float(values))
        try:
            values = np.broadcast_to(values, np.asarray(x_values).shape).astype(float, copy=False)
        except ValueError as error:
            raise ValueError("Equation result does not match the X array shape.") from error
        return values

    @staticmethod
    def _optional_float_text(value: Any, field_name: str) -> float | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError as error:
            raise ValueError(f"{field_name} must be numeric or blank.") from error

    # ------------------------------------------------------------------
    # Area validation / conversion passed to the base renderer
    # ------------------------------------------------------------------
    def get_area_settings(self):
        if not self._extended_area_ready:
            return super().get_area_settings()
        self.save_current_area_line()
        self.save_current_area_region()
        self._migrate_area_models()
        coordinate_lines: list[dict[str, Any]] = []
        coordinate_regions: list[dict[str, Any]] = []
        extended_lines: list[dict[str, Any]] = []
        extended_regions: list[dict[str, Any]] = []
        y2_on = self.y2_on_radio.isChecked()

        for index, item in enumerate(self.area_lines, 1):
            if not item.get("show", True):
                continue
            axis = str(item.get("axis", "Y"))
            if axis == "Y2" and not y2_on:
                raise ValueError(f"Area Line {index} uses Y2, but the Y2 axis is Off.")
            mode = str(item.get("mode", "coordinate"))
            break_start = float(item.get("break_start", 40.0))
            break_end = float(item.get("break_end", 60.0))
            if item.get("break_on", False) and not (0.0 <= break_start < break_end <= 100.0):
                raise ValueError(f"Area Line {index}: break must satisfy 0 ≤ start < end ≤ 100.")
            if mode == "equation":
                self._compile_equation(item.get("equation", ""))
                x_min = self._optional_float_text(item.get("x_min", ""), f"Area Line {index} X min")
                x_max = self._optional_float_text(item.get("x_max", ""), f"Area Line {index} X max")
                if x_min is not None and x_max is not None and x_min >= x_max:
                    raise ValueError(f"Area Line {index}: X min must be smaller than X max.")
                extended_lines.append({
                    **copy.deepcopy(item), "axis": axis, "x_min": x_min, "x_max": x_max,
                    "samples": max(50, int(item.get("samples", 600))),
                    "break_start": break_start, "break_end": break_end,
                })
            else:
                values = {
                    key: self.parse_required_float_text(item.get(key, ""), f"Area Line {index} {key}")
                    for key in ("x1", "y1", "x2", "y2")
                }
                coordinate_lines.append({
                    **copy.deepcopy(item), **values, "axis": axis,
                    "break_start": break_start, "break_end": break_end,
                })

        selected_sources = {item["source"] for item in self._selected_series_info()}
        for index, item in enumerate(self.area_regions, 1):
            if not item.get("show", True):
                continue
            axis = str(item.get("axis", "Y"))
            if axis == "Y2" and not y2_on:
                raise ValueError(f"Area Region {index} uses Y2, but the Y2 axis is Off.")
            mode = str(item.get("mode", "coordinate"))
            if mode == "equation":
                self._compile_equation(item.get("equation", ""))
                x_min = self._optional_float_text(item.get("x_min", ""), f"Area Region {index} X min")
                x_max = self._optional_float_text(item.get("x_max", ""), f"Area Region {index} X max")
                if x_min is not None and x_max is not None and x_min >= x_max:
                    raise ValueError(f"Area Region {index}: X min must be smaller than X max.")
                extended_regions.append({
                    **copy.deepcopy(item), "axis": axis, "x_min": x_min, "x_max": x_max,
                    "samples": max(50, int(item.get("samples", 600))),
                })
            elif mode == "data":
                source = str(item.get("source", "")).strip()
                if not source:
                    raise ValueError(f"Area Region {index}: select a Data series.")
                if source not in selected_sources:
                    raise ValueError(
                        f"Area Region {index}: '{source}' must be checked in the Data page so it is available to Region-Data."
                    )
                extended_regions.append({**copy.deepcopy(item), "axis": axis, "source": source})
            else:
                values = {
                    key: self.parse_required_float_text(item.get(key, ""), f"Area Region {index} {key}")
                    for key in ("x_min", "x_max", "y_min", "y_max")
                }
                if values["x_min"] >= values["x_max"]:
                    raise ValueError(f"Area Region {index}: X min must be smaller than X max.")
                if values["y_min"] >= values["y_max"]:
                    raise ValueError(f"Area Region {index}: Y min must be smaller than Y max.")
                coordinate_regions.append({**copy.deepcopy(item), **values, "axis": axis})

        self._pending_extended_area_lines = extended_lines
        self._pending_extended_area_regions = extended_regions
        return coordinate_lines, coordinate_regions

    # ------------------------------------------------------------------
    # Rendering helpers
    # ------------------------------------------------------------------
    def _element_legend_entries(self):
        entries = []
        for item in self.area_lines:
            if not item.get("show", True) or not item.get("add_legend", False):
                continue
            style_name = item.get("style", "Solid")
            width = float(item.get("width", 1.5))
            if style_name == "None" or width <= 0:
                continue
            label = str(item.get("legend_label", "")).strip()
            if not label:
                if item.get("mode") == "equation":
                    label = "y = " + self._normalize_equation(item.get("equation", ""))
                else:
                    label = f"({item.get('x1', '')}, {item.get('y1', '')}) → ({item.get('x2', '')}, {item.get('y2', '')})"
            color = item.get("color", "#000000")
            if item.get("color_mode") == "gradient":
                stops = base.normalize_gradient_stops(
                    item.get("gradient_stops"), item.get("gradient_start", color),
                    item.get("gradient_end", "#FFFFFF"),
                )
                color = stops[-1 if item.get("gradient_direction") == "End → Start" else 0][1]
            proxy = Line2D([], [], color=color, linewidth=width, label=label)
            proxy = self._fit_line_pattern_to_legend(proxy, style_name, item.get("gap", 3.0))
            entries.append((proxy, label))
        return entries

    def get_element_bounds(self, points, lines, regions):
        bounds = super().get_element_bounds(points, lines, regions)
        coordinates = [point[0] for values in bounds.values() for point in values]
        logarithmic_x = self.x_log_on_radio.isChecked()
        default_min = min(coordinates) if coordinates else (1.0 if logarithmic_x else 0.0)
        default_max = max(coordinates) if coordinates else (10.0 if logarithmic_x else 1.0)
        if default_min == default_max:
            default_min, default_max = default_min - 0.5, default_max + 0.5
        axis_min = self.parse_optional_float(self.x_min_edit, "X min")
        axis_max = self.parse_optional_float(self.x_max_edit, "X max")
        for item in self._pending_extended_area_lines + self._pending_extended_area_regions:
            if item.get("mode") != "equation":
                continue
            # Freeze the sampling domain so later drawing uses exactly the
            # same interval that supplied the automatic axis bounds.
            if item.get("x_min") is None:
                item["x_min"] = default_min if axis_min is None else axis_min
            if item.get("x_max") is None:
                item["x_max"] = default_max if axis_max is None else axis_max
            if item["x_min"] >= item["x_max"]:
                raise ValueError("Equation X min must be smaller than X max.")
            x = self._equation_x_samples(
                item["x_min"], item["x_max"], item["samples"], logarithmic_x
            )
            y = self._evaluate_equation(item.get("equation", ""), x)
            axis_name = item.get("axis", "Y")
            valid = np.isfinite(x) & np.isfinite(y)
            if self.x_log_on_radio.isChecked():
                valid &= x > 0
            log_y = self.y2_log_on_radio if axis_name == "Y2" else self.y_log_on_radio
            if log_y.isChecked():
                valid &= y > 0
            if not np.any(valid):
                raise ValueError("함수의 X 범위에서 축에 표시할 유효한 값이 없습니다. 함수와 로그 축 설정을 확인하세요.")
            bounds.setdefault(axis_name, []).extend(zip(x[valid], y[valid]))
            if "side" in item and not log_y.isChecked():
                bounds[axis_name].extend([(x[valid][0], 0.0), (x[valid][-1], 0.0)])
        return bounds

    @staticmethod
    def _area_line_style(style_name: str, gap: float = 3.0):
        gap = max(0.0, float(gap))
        return {
            "Solid": "-",
            "Dashed": (0, (6.0, gap)),
            "Dotted": (0, (1.0, gap)),
            "Dash-dot": (0, (6.0, gap, 1.0, gap)),
            "None": "",
        }.get(style_name, "-")

    def _area_target_axis(self, axis_name: str):
        if axis_name == "Y2" and getattr(self, "ax2", None) is not None:
            return self.ax2
        return self.ax

    @staticmethod
    def _equation_x_samples(x_min, x_max, samples, logarithmic=False) -> np.ndarray:
        """Distribute equation samples evenly in the displayed X scale."""
        if not np.isfinite(x_min) or not np.isfinite(x_max) or x_min >= x_max:
            raise ValueError("Equation X min/max must be finite, with min smaller than max.")
        count = max(50, int(samples))
        if logarithmic:
            if x_min <= 0:
                raise ValueError("로그 X축에서 함수의 X min/max는 0보다 커야 합니다.")
            return np.geomspace(x_min, x_max, count)
        return np.linspace(x_min, x_max, count)

    @staticmethod
    def _resolved_equation_x(target, item: dict[str, Any]) -> np.ndarray:
        current_min, current_max = target.get_xlim()
        x_min = current_min if item.get("x_min") is None else float(item["x_min"])
        x_max = current_max if item.get("x_max") is None else float(item["x_max"])
        if x_min >= x_max:
            raise ValueError("Equation X min must be smaller than X max.")
        return AreaExtendedGraphMaker._equation_x_samples(
            x_min, x_max, item.get("samples", 600), target.get_xscale() == "log"
        )

    @staticmethod
    def _finite_runs(mask: np.ndarray) -> list[np.ndarray]:
        indices = np.flatnonzero(mask)
        if indices.size == 0:
            return []
        split_at = np.flatnonzero(np.diff(indices) > 1) + 1
        return [part for part in np.split(indices, split_at) if part.size >= 2]

    def _draw_extended_line(self, item: dict[str, Any]) -> None:
        target = self._area_target_axis(item.get("axis", "Y"))
        x = self._resolved_equation_x(target, item)
        y = self._evaluate_equation(item.get("equation", ""), x)
        valid = np.isfinite(x) & np.isfinite(y)
        if item.get("break_on", False):
            t = np.linspace(0.0, 100.0, len(x))
            valid &= ~(
                (t > float(item.get("break_start", 40.0)))
                & (t < float(item.get("break_end", 60.0)))
            )
        if not np.any(valid):
            return
        x_plot = x.copy()
        y_plot = y.copy()
        x_plot[~valid] = np.nan
        y_plot[~valid] = np.nan
        style = self._area_line_style(item.get("style", "Solid"), item.get("gap", 3.0))
        width = float(item.get("width", 1.5))
        if not style or width <= 0.0:
            return
        if item.get("color_mode", "solid") == "gradient":
            points = np.column_stack([x_plot, y_plot])
            pair_valid = np.isfinite(points[:-1]).all(axis=1) & np.isfinite(points[1:]).all(axis=1)
            if not np.any(pair_valid):
                return
            segments_all = np.stack([points[:-1], points[1:]], axis=1)
            stops = base.normalize_gradient_stops(
                item.get("gradient_stops"), item.get("gradient_start", "#000000"), item.get("gradient_end", "#FFFFFF")
            )
            cmap = LinearSegmentedColormap.from_list("area_equation_line", stops)
            t = np.linspace(0.0, 1.0, len(segments_all))
            if item.get("gradient_direction", "Start → End") == "End → Start":
                t = 1.0 - t
            collection = LineCollection(
                segments_all[pair_valid],
                colors=np.asarray(cmap(t), dtype=float)[pair_valid],
                linewidths=width,
                linestyles=style,
                zorder=1.7,
                capstyle="round",
                joinstyle="round",
            )
            target.add_collection(collection)
        else:
            target.plot(
                x_plot, y_plot,
                color=item.get("color", "#000000"), linewidth=width,
                linestyle=style, zorder=1.7, label="_nolegend_",
            )

    def _draw_region_segment(
        self,
        target,
        x: np.ndarray,
        curve: np.ndarray,
        item: dict[str, Any],
    ) -> None:
        y_min, y_max = target.get_ylim()
        data_low, data_high = sorted((float(y_min), float(y_max)))
        clipped = np.clip(curve, data_low, data_high)
        if item.get("side", "Below") == "Above":
            lower = clipped
            upper = np.full_like(clipped, data_high)
        else:
            lower = np.full_like(clipped, data_low)
            upper = clipped
        vertices = np.vstack([
            np.column_stack([x, lower]),
            np.column_stack([x[::-1], upper[::-1]]),
            np.array([[x[0], lower[0]]]),
        ])
        path = MplPath(vertices, closed=True)
        style_name = item.get("border_style", "None")
        edge_color = "none" if style_name == "None" else item.get("border_color", "#000000")
        line_style = "-" if style_name == "None" else self._area_line_style(style_name, item.get("border_gap", 3.0))
        line_width = 0.0 if style_name == "None" else float(item.get("border_width", 1.5))
        alpha = float(item.get("alpha", 0.30))
        gradient = item.get("fill_mode", "solid") == "gradient"
        patch = PathPatch(
            path,
            facecolor="none" if gradient else item.get("fill_color", "#D9D9D9"),
            edgecolor=edge_color,
            linewidth=line_width,
            linestyle=line_style,
            alpha=1.0 if gradient else alpha,
            zorder=0.50,
            label="_nolegend_",
        )
        target.add_patch(patch)
        if gradient:
            stops = base.normalize_gradient_stops(
                item.get("fill_stops"), item.get("fill_start_color", "#D9D9D9"), item.get("fill_end_color", "#FFFFFF")
            )
            cmap = LinearSegmentedColormap.from_list("area_curve_region", stops)
            field = base.gradient_field(item.get("fill_direction", "Left → Right"), 256, 256)
            image = target.imshow(
                field,
                extent=[float(np.min(x)), float(np.max(x)), data_low, data_high],
                origin="lower",
                aspect="auto",
                cmap=cmap,
                alpha=alpha,
                interpolation="bicubic",
                zorder=0.45,
                label="_nolegend_",
            )
            image.set_clip_path(patch)

    def _draw_extended_region(self, item: dict[str, Any]) -> None:
        target = self._area_target_axis(item.get("axis", "Y"))
        if item.get("mode") == "equation":
            x = self._resolved_equation_x(target, item)
            y = self._evaluate_equation(item.get("equation", ""), x)
        else:
            source = item.get("source", "")
            dataset = self._captured_data_dict.get(source)
            if dataset is None:
                return
            x = self._to_numeric(dataset.get("x"))
            y = self._to_numeric(dataset.get("y"))
            if x.shape != y.shape:
                return
            order = np.argsort(x, kind="stable")
            x = x[order]
            y = y[order]
            left, right = sorted(target.get_xlim())
            within = (x >= left) & (x <= right)
            x = x[within]
            y = y[within]
        valid = np.isfinite(x) & np.isfinite(y)
        for indices in self._finite_runs(valid):
            self._draw_region_segment(target, x[indices], y[indices], item)

    def _draw_extended_areas(self) -> int:
        if self._resolved_x_axis_type == "Categorical":
            equation_count = sum(
                1 for item in self._pending_extended_area_lines + self._pending_extended_area_regions
                if item.get("mode") == "equation"
            )
            if equation_count:
                raise ValueError(
                    "Line-Equation and Region-Equation require a Numeric X axis. Region-Data remains available for categorical data."
                )
        count = 0
        for item in self._pending_extended_area_regions:
            self._draw_extended_region(item)
            count += 1
        for item in self._pending_extended_area_lines:
            self._draw_extended_line(item)
            count += 1
        return count

    # ------------------------------------------------------------------
    # Plot / project window hooks
    # ------------------------------------------------------------------
    def _build_project_payload(self, target_path):
        payload = super()._build_project_payload(target_path)
        payload["area_editor"] = {"version": 3, "modes": ["points", *self.AREA_TAB_ORDER]}
        return payload

    def load_project(self, file_name):
        legacy_area_tab = None
        area_editor_version = 0
        try:
            raw_payload = json.loads(Path(file_name).read_text(encoding="utf-8"))
            area_editor_version = int(
                (raw_payload.get("area_editor") or {}).get("version", 0)
            )
            tab_state = (raw_payload.get("widgets") or {}).get("area_tabs")
            if isinstance(tab_state, dict):
                legacy_area_tab = int(tab_state.get("value", 0))
        except Exception:
            pass

        ok = super().load_project(file_name)
        if not ok:
            return False

        self._migrate_area_models()
        self._refresh_all_area_tables()
        self._refresh_region_data_choices()

        # In the former two-tab Area editor, index 1 meant Region. In the new
        # Elements includes a leading Points tab; Region coordinate follows
        # the two line tabs.
        offset = 1 if self.area_tabs.count() > len(self.AREA_TAB_ORDER) else 0
        if area_editor_version == 2 and legacy_area_tab is not None:
            self.area_tabs.setCurrentIndex(legacy_area_tab + offset)
        elif area_editor_version < 2 and legacy_area_tab is not None:
            self.area_tabs.setCurrentIndex((2 if legacy_area_tab == 1 else 0) + offset)
        self._reset_edit_history()
        return True

    def plot_graph(self):
        self._pending_extended_area_lines = []
        self._pending_extended_area_regions = []
        super().plot_graph()
        if not getattr(self, "_plot_succeeded", False):
            return
        try:
            count = self._draw_extended_areas()
            self._restore_axis_labels_after_postprocess()
            self._keep_axis_labels_inside_canvas()
            # Extended elements are added after the base plot pass, so include
            # any overflow they introduce in the same final-size calculation.
            if self._fixed_total_size():
                self._fit_plot_to_fixed_canvas()
            else:
                with scaled_svg_for_powerpoint(self.figure):
                    self._expand_canvas_to_fit_visible_artists()
            # Plot is manual: render only after the explicit Plot action.
            self.canvas.draw()
            if not self._captured_data_dict:
                point_count = sum(1 for item in self.point_settings if item.get("show", True))
                line_count = sum(1 for item in self.area_lines if item.get("show", True))
                region_count = sum(1 for item in self.area_regions if item.get("show", True))
                self.status_label.setText(
                    f"Plotted Elements: {point_count} point(s), {line_count} line(s), {region_count} region(s)"
                )
            elif count:
                self.status_label.setText(self.status_label.text() + f", {count} extended area item(s)")
        except Exception as error:
            QMessageBox.critical(self, "Area plot error", str(error))
            self.status_label.setText(f"Area plot error: {error}")

    def new_project_window(self):
        if not self._maybe_save_changes():
            return
        self._project_dirty = False
        new_window = AreaExtendedGraphMaker()
        self._replacement_window = new_window
        app = QApplication.instance()
        if app is not None:
            windows = getattr(app, "_graphmaker_windows", [])
            windows.append(new_window)
            app._graphmaker_windows = windows
        new_window.show()
        self.close()

# -----------------------------------------------------------------------------
# Application entry point
# -----------------------------------------------------------------------------
def main():
    app = QApplication.instance()
    new_app = app is None
    if new_app:
        app = QApplication(sys.argv)

    command_line_project = None
    if len(sys.argv) >= 2 and sys.argv[1]:
        try:
            candidate = Path(sys.argv[1]).expanduser().resolve()
            if candidate.suffix.lower() == ".cbj" and candidate.is_file():
                command_line_project = str(candidate)
        except Exception:
            command_line_project = None

    launcher_class = getattr(base, "ProjectLauncher", None)
    launcher = None

    # A .cbj passed as a command-line argument opens directly. Normal launches
    # retain the New/Open/Recent project launcher.
    if command_line_project is None and launcher_class is not None:
        launcher = launcher_class()
        if launcher.exec() != QDialog.Accepted:
            return None

    window = AreaExtendedGraphMaker()

    windows = getattr(app, "_graphmaker_windows", [])
    windows.append(window)
    app._graphmaker_windows = windows

    if command_line_project is not None:
        if not window.load_project(command_line_project):
            window.status_label.setText("Project open failed - new project ready")
    elif launcher is not None:
        if getattr(launcher, "mode", None) == "open" and getattr(
            launcher, "project_path", None
        ):
            if not window.load_project(launcher.project_path):
                window.status_label.setText("Project open failed - new project ready")

    window.show()

    if new_app:
        sys.exit(app.exec())
    return window


if __name__ == "__main__":
    window = main()
