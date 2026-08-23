"""
SysHealth+ — Real-time graph widgets built on pyqtgraph.

Provides three graph classes:
  * RealTimeGraph  – single-trace scrolling chart with gradient fill
  * MultiLineGraph – multi-trace chart with per-trace toggle checkboxes
  * Sparkline      – tiny 80×40 px inline chart, no axes or labels

All data is backed by ``collections.deque(maxlen=300)`` instead of numpy
shift operations for O(1) amortised appends.
"""

from __future__ import annotations

__all__ = ["RealTimeGraph", "MultiLineGraph", "Sparkline"]

import logging
from collections import deque
from typing import Dict, Optional, Sequence

import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
)
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

import ui.styles as S

log = logging.getLogger(__name__)

# ── Shared helpers ──────────────────────────────────────────────────────────

_AXIS_PEN = "#30363D"
_TEXT_PEN = "#484F58"
_MAXLEN = 300


def _configure_plot(pw: pg.PlotWidget) -> None:
    """Apply shared visual defaults to a PlotWidget."""
    pw.setBackground(S.BG_SURFACE)
    pw.showGrid(x=False, y=True, alpha=0.15)
    for axis_name in ("left", "bottom"):
        ax = pw.getAxis(axis_name)
        ax.setPen(pg.mkPen(color=_AXIS_PEN, width=1))
        ax.setTextPen(_TEXT_PEN)
    pw.getViewBox().setBorder(None)
    pw.setMouseEnabled(x=False, y=False)
    pw.hideButtons()


def _make_gradient_brush(color_hex: str, alpha_top: int = 90, alpha_bot: int = 8) -> QBrush:
    """Create a vertical gradient brush for fill-under-curve."""
    base = QColor(color_hex)
    grad = QLinearGradient(0, 0, 0, 1)
    grad.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), alpha_top))
    grad.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), alpha_bot))
    grad.setCoordinateMode(QLinearGradient.CoordinateMode.ObjectBoundingMode)
    return QBrush(grad)


# ── RealTimeGraph ───────────────────────────────────────────────────────────


class RealTimeGraph(QWidget):
    """Single-trace scrolling chart with gradient fill and value overlay.

    Parameters
    ----------
    title : str
        Chart title shown above the plot.
    color : str
        Hex colour for the line and gradient fill.
    y_range : tuple[float, float]
        Explicit Y-axis range ``(min, max)``.  Defaults to ``(0, 100)``.
    maxlen : int
        Maximum number of data points kept.  Defaults to 300.
    parent : QWidget | None
        Optional parent widget.
    """

    def __init__(
        self,
        title: str,
        color: str = S.ACCENT_PRIMARY,
        y_range: tuple[float, float] = (0.0, 100.0),
        maxlen: int = _MAXLEN,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        self._data: deque[float] = deque([0.0] * maxlen, maxlen=maxlen)
        self._y_range = y_range

        # ── Layout ──
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setObjectName("GraphCard")
        frame.setStyleSheet(
            f"QFrame#GraphCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        frame_lay = QVBoxLayout(frame)
        frame_lay.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)

        # ── Plot widget ──
        self.plot_widget = pg.PlotWidget()
        _configure_plot(self.plot_widget)
        self.plot_widget.setTitle(title, color=S.TEXT_PRIMARY, size="10pt")
        self.plot_widget.setYRange(*y_range, padding=0)
        self.plot_widget.enableAutoRange(axis="y", enable=False)

        pen = pg.mkPen(color=color, width=1.5)
        brush = _make_gradient_brush(color)
        self.curve = self.plot_widget.plot(pen=pen, fillLevel=0, brush=brush)

        # Value overlay
        self.val_lbl = QLabel("0")
        self.val_lbl.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-size: 16px; font-weight: bold; "
            f"background: transparent; font-family: {S.FONT_MONO_STR};"
        )
        self.val_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
        )
        overlay = QVBoxLayout(self.plot_widget)
        overlay.setContentsMargins(10, 10, 10, 10)
        overlay.addWidget(
            self.val_lbl,
            alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )

        frame_lay.addWidget(self.plot_widget)
        root.addWidget(frame)

    # ── Public API ──

    def update_graph(self, new_value: float, display_text: str = "") -> None:
        """Append *new_value* and redraw."""
        self._data.append(float(new_value))
        self.curve.setData(list(self._data))
        self.val_lbl.setText(display_text or f"{new_value:.1f}")

    def set_y_range(self, y_min: float, y_max: float) -> None:
        """Change the fixed Y-axis range at runtime."""
        self._y_range = (y_min, y_max)
        self.plot_widget.setYRange(y_min, y_max, padding=0)

    def clear_data(self) -> None:
        """Reset the data buffer to zeros."""
        maxlen = self._data.maxlen or _MAXLEN
        self._data = deque([0.0] * maxlen, maxlen=maxlen)
        self.curve.setData(list(self._data))


# ── MultiLineGraph ──────────────────────────────────────────────────────────


class MultiLineGraph(QWidget):
    """Multi-trace scrolling chart with per-trace toggle checkboxes.

    Parameters
    ----------
    title : str
        Chart title.
    traces : dict[str, str]
        Mapping of ``{trace_name: hex_color}``.
    y_range : tuple[float, float]
        Fixed Y-axis range.
    maxlen : int
        Data-buffer length per trace.
    parent : QWidget | None
        Optional parent widget.
    """

    def __init__(
        self,
        title: str,
        traces: Dict[str, str],
        y_range: tuple[float, float] = (0.0, 100.0),
        maxlen: int = _MAXLEN,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        self._maxlen = maxlen
        self._data: Dict[str, deque[float]] = {}
        self._curves: Dict[str, pg.PlotDataItem] = {}
        self._checkboxes: Dict[str, QCheckBox] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setObjectName("MultiGraphCard")
        frame.setStyleSheet(
            f"QFrame#MultiGraphCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        frame_lay = QVBoxLayout(frame)
        frame_lay.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)

        # ── Plot ──
        self.plot_widget = pg.PlotWidget()
        _configure_plot(self.plot_widget)
        self.plot_widget.setTitle(title, color=S.TEXT_PRIMARY, size="10pt")
        self.plot_widget.setYRange(*y_range, padding=0)
        self.plot_widget.enableAutoRange(axis="y", enable=False)

        for name, color in traces.items():
            self._data[name] = deque([0.0] * maxlen, maxlen=maxlen)
            pen = pg.mkPen(color=color, width=1.5)
            self._curves[name] = self.plot_widget.plot(pen=pen, name=name)

        frame_lay.addWidget(self.plot_widget)

        # ── Checkbox row ──
        cb_row = QHBoxLayout()
        cb_row.setSpacing(S.SPACE_MD)
        for name, color in traces.items():
            cb = QCheckBox(name)
            cb.setChecked(True)
            cb.setStyleSheet(
                f"QCheckBox {{ color: {color}; font-family: {S.FONT_SANS_STR}; "
                f"font-size: 11px; }} "
                f"QCheckBox::indicator {{ width: 12px; height: 12px; }}"
            )
            cb.toggled.connect(lambda checked, n=name: self._toggle_trace(n, checked))
            self._checkboxes[name] = cb
            cb_row.addWidget(cb)
        cb_row.addStretch()
        frame_lay.addLayout(cb_row)

        root.addWidget(frame)

    # ── Private ──

    def _toggle_trace(self, name: str, visible: bool) -> None:
        curve = self._curves.get(name)
        if curve is not None:
            curve.setVisible(visible)

    # ── Public API ──

    def update_trace(self, name: str, value: float) -> None:
        """Append *value* to trace *name* and redraw that curve."""
        buf = self._data.get(name)
        if buf is None:
            log.warning("MultiLineGraph: unknown trace '%s'", name)
            return
        buf.append(float(value))
        self._curves[name].setData(list(buf))

    def update_all(self, values: Dict[str, float]) -> None:
        """Convenience: update multiple traces in one call."""
        for name, val in values.items():
            self.update_trace(name, val)

    def set_y_range(self, y_min: float, y_max: float) -> None:
        """Change the fixed Y-axis range at runtime."""
        self.plot_widget.setYRange(y_min, y_max, padding=0)

    def clear_data(self) -> None:
        """Reset every trace buffer to zeros."""
        for name, buf in self._data.items():
            maxlen = buf.maxlen or self._maxlen
            self._data[name] = deque([0.0] * maxlen, maxlen=maxlen)
            self._curves[name].setData(list(self._data[name]))


# ── Sparkline ───────────────────────────────────────────────────────────────


class Sparkline(QWidget):
    """Tiny inline chart – 80×40 px, no axes, no labels, no interaction.

    Parameters
    ----------
    color : str
        Line colour (hex).
    maxlen : int
        Buffer length.
    parent : QWidget | None
        Optional parent.
    """

    def __init__(
        self,
        color: str = S.ACCENT_PRIMARY,
        maxlen: int = 60,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(80, 40)

        self._data: deque[float] = deque(maxlen=maxlen)
        self._color = color

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self._pw = pg.PlotWidget()
        self._pw.setBackground("transparent")
        self._pw.hideAxis("left")
        self._pw.hideAxis("bottom")
        self._pw.setMouseEnabled(x=False, y=False)
        self._pw.hideButtons()
        self._pw.getViewBox().setBorder(None)
        self._pw.setMenuEnabled(False)

        pen = pg.mkPen(color=color, width=1.5)
        self._curve = self._pw.plot(pen=pen)

        lay.addWidget(self._pw)

    def append(self, value: float) -> None:
        """Push a single value and redraw."""
        self._data.append(float(value))
        self._curve.setData(list(self._data))

    def set_data(self, values: Sequence[float]) -> None:
        """Replace buffer contents wholesale."""
        self._data.clear()
        self._data.extend(float(v) for v in values)
        self._curve.setData(list(self._data))
