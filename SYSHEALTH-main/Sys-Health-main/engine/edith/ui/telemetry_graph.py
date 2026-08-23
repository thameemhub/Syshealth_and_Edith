"""
EDITH 3.0 — Telemetry Graph Widget
Rolling 60-second pyqtgraph time-series for CPU, RAM, and GPU utilisation.
If pyqtgraph is not installed a graceful QLabel fallback is shown.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

from collections import deque
from typing import List

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt

import ui.styles as S

# ── Guard pyqtgraph import ────────────────────────────────────────────────
_PG_AVAILABLE = False
try:
    import pyqtgraph as pg
    _PG_AVAILABLE = True
except ImportError:
    pg = None  # type: ignore[assignment]

# ── Constants ─────────────────────────────────────────────────────────────
_WINDOW = 60          # rolling samples (seconds at 1 Hz)
_LINE_WIDTH = 2

_CPU_COLOR = "#00d4ff"   # Cyan
_RAM_COLOR = "#00e676"   # Green
_GPU_COLOR = "#ff9100"   # Orange


class TelemetryGraphWidget(QWidget):
    """
    Rolling 60-second time-series graph for CPU / RAM / GPU.

    Call ``update_data(cpu_data, ram_data, gpu_data)`` with lists of
    latest values (each list ≤ 60 samples).  The graph auto-scrolls.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Header --------------------------------------------------------
        header = QHBoxLayout()
        header.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)

        title = QLabel("SYSTEM TELEMETRY")
        title.setStyleSheet(S.overline_style())
        header.addWidget(title)

        header.addStretch()

        # Mini legend
        for name, color in [("CPU", _CPU_COLOR), ("RAM", _RAM_COLOR), ("GPU", _GPU_COLOR)]:
            dot = QLabel("●")
            dot.setStyleSheet(
                f"color: {color}; font-size: 10px; margin-left: 8px;"
            )
            lbl = QLabel(name)
            lbl.setStyleSheet(
                f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px; "
                f"font-family: {S.FONT_MONO}; margin-right: 4px;"
            )
            header.addWidget(dot)
            header.addWidget(lbl)

        root.addLayout(header)

        # -- Graph or fallback ---------------------------------------------
        if _PG_AVAILABLE:
            self._init_graph(root)
        else:
            fallback = QLabel("pyqtgraph not installed — telemetry graph unavailable")
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setStyleSheet(
                f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_BODY}px; "
                f"font-family: {S.FONT_SANS}; padding: {S.SPACE_XL}px; "
                f"background: {S.BG_PANEL}; border-radius: {S.RADIUS_MD}px; "
                f"border: 1px solid {S.BORDER_SUBTLE};"
            )
            fallback.setMinimumHeight(200)
            root.addWidget(fallback)

    def _init_graph(self, root_layout: QVBoxLayout):
        """Initialise pyqtgraph PlotWidget and data buffers."""
        pg.setConfigOptions(antialias=True)

        bg_color = pg.mkColor(S.BG_PANEL)
        grid_color = pg.mkColor(S.BORDER_SUBTLE)

        self._plot = pg.PlotWidget()
        self._plot.setBackground(bg_color)
        self._plot.setMinimumHeight(220)
        self._plot.showGrid(x=True, y=True, alpha=0.15)

        # Axis styling
        for axis_name in ("left", "bottom"):
            axis = self._plot.getAxis(axis_name)
            axis.setPen(pg.mkPen(color=S.TEXT_MUTED, width=1))
            axis.setTextPen(pg.mkPen(color=S.TEXT_SECONDARY))
            axis.setStyle(tickFont=pg.QtGui.QFont("JetBrains Mono", 9))

        self._plot.setYRange(0, 100, padding=0.02)
        self._plot.setXRange(0, _WINDOW, padding=0)
        self._plot.setLabel("left", "Utilisation %",
                            **{"color": S.TEXT_SECONDARY, "font-size": "10px"})
        self._plot.setLabel("bottom", "Seconds",
                            **{"color": S.TEXT_SECONDARY, "font-size": "10px"})
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.hideButtons()

        # Data curves
        self._x = list(range(_WINDOW))
        self._cpu_buf: deque = deque([0.0] * _WINDOW, maxlen=_WINDOW)
        self._ram_buf: deque = deque([0.0] * _WINDOW, maxlen=_WINDOW)
        self._gpu_buf: deque = deque([0.0] * _WINDOW, maxlen=_WINDOW)

        self._cpu_curve = self._plot.plot(
            self._x, list(self._cpu_buf),
            pen=pg.mkPen(color=_CPU_COLOR, width=_LINE_WIDTH),
            name="CPU",
        )
        self._ram_curve = self._plot.plot(
            self._x, list(self._ram_buf),
            pen=pg.mkPen(color=_RAM_COLOR, width=_LINE_WIDTH),
            name="RAM",
        )
        self._gpu_curve = self._plot.plot(
            self._x, list(self._gpu_buf),
            pen=pg.mkPen(color=_GPU_COLOR, width=_LINE_WIDTH),
            name="GPU",
        )

        root_layout.addWidget(self._plot)

    # ── Public Slot ───────────────────────────────────────────────────────
    def update_data(
        self,
        cpu_data: List[float],
        ram_data: List[float],
        gpu_data: List[float],
    ):
        """
        Push new samples into the rolling buffers and redraw.

        Each list may be a single value ``[val]`` (appended) or a full
        60-sample window (replaced).
        """
        if not _PG_AVAILABLE:
            return

        self._push(self._cpu_buf, cpu_data)
        self._push(self._ram_buf, ram_data)
        self._push(self._gpu_buf, gpu_data)

        self._cpu_curve.setData(self._x, list(self._cpu_buf))
        self._ram_curve.setData(self._x, list(self._ram_buf))
        self._gpu_curve.setData(self._x, list(self._gpu_buf))

    # ── Helpers ────────────────────────────────────────────────────────────
    @staticmethod
    def _push(buf: deque, data: List[float]):
        if len(data) >= _WINDOW:
            buf.clear()
            buf.extend(data[-_WINDOW:])
        else:
            for v in data:
                buf.append(float(v))
