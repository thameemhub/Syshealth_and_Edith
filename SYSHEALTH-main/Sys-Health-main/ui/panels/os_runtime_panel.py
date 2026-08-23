"""
SysHealth+ v4.0 — Panel 3: OS Runtime Metrics
Real-time system metrics from HotBuffer with multi-line graph.
"""

import logging
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QFrame
)
from PyQt6.QtCore import Qt, QTimer
import ui.styles as S

__all__ = ["OSRuntimePanel"]

logger = logging.getLogger("SysHealth.OSRuntime")


class MetricTile(QFrame):
    """A compact metric tile for the OS Runtime grid."""

    def __init__(self, label: str, unit: str = "%", color: str = S.ACCENT_PRIMARY, parent=None):
        super().__init__(parent)
        self.unit = unit
        self.setObjectName("MetricTile")
        self.setStyleSheet(
            f"QFrame#MetricTile {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; padding: {S.SPACE_MD}px; }}"
        )
        self.setMinimumHeight(90)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_MD, S.SPACE_MD, S.SPACE_MD, S.SPACE_MD)
        layout.setSpacing(2)

        self.title_lbl = QLabel(label.upper())
        self.title_lbl.setStyleSheet(S.overline_style())
        layout.addWidget(self.title_lbl)

        val_row = QHBoxLayout()
        self.value_lbl = QLabel("--")
        self.value_lbl.setStyleSheet(
            f"font-size: 22px; font-weight: 700; color: {color}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        val_row.addWidget(self.value_lbl)

        self.unit_lbl = QLabel(unit)
        self.unit_lbl.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_MUTED}; background: transparent;"
        )
        val_row.addWidget(self.unit_lbl, alignment=Qt.AlignmentFlag.AlignBottom)
        val_row.addStretch()
        layout.addLayout(val_row)

        self.sub_lbl = QLabel("")
        self.sub_lbl.setStyleSheet(
            f"font-size: 11px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        layout.addWidget(self.sub_lbl)

    def set_value(self, value: str, sub: str = "", color: str = None):
        self.value_lbl.setText(value)
        if sub:
            self.sub_lbl.setText(sub)
        if color:
            self.value_lbl.setStyleSheet(
                f"font-size: 22px; font-weight: 700; color: {color}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )


class OSRuntimePanel(QWidget):
    """Panel 3: OS Runtime Metrics.

    6 metric tiles + multi-line graph, all from HotBuffer via 1s QTimer.
    """

    def __init__(self, buffer=None, parent=None):
        super().__init__(parent)
        self.buffer = buffer
        self._prev_net_sent = 0
        self._prev_net_recv = 0
        self._setup_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update)
        self._timer.start(1000)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # ── Header ──
        title = QLabel("OS Runtime Metrics")
        title.setStyleSheet(S.section_title_style())
        layout.addWidget(title)

        # ── Metric grid (2 rows × 3 cols) ──
        grid = QGridLayout()
        grid.setSpacing(S.SPACE_MD)

        self.cpu_tile = MetricTile("CPU", "%", S.CHART_CPU)
        self.ram_tile = MetricTile("Memory", "GB", S.CHART_RAM)
        self.gpu_tile = MetricTile("GPU", "%", S.CHART_GPU)
        self.disk_tile = MetricTile("Disk I/O", "MB/s", S.CHART_DISK)
        self.net_tile = MetricTile("Network", "MB/s", S.CHART_NETWORK)
        self.temp_tile = MetricTile("Thermals", "°C", S.CHART_TEMP)

        grid.addWidget(self.cpu_tile, 0, 0)
        grid.addWidget(self.ram_tile, 0, 1)
        grid.addWidget(self.gpu_tile, 0, 2)
        grid.addWidget(self.disk_tile, 1, 0)
        grid.addWidget(self.net_tile, 1, 1)
        grid.addWidget(self.temp_tile, 1, 2)

        layout.addLayout(grid)

        # ── Multi-line graph ──
        try:
            from ui.graphs import MultiLineGraph
            self.graph = MultiLineGraph(
                "System Metrics (5 min)",
                traces={
                    "CPU": S.CHART_CPU,
                    "RAM": S.CHART_RAM,
                    "GPU": S.CHART_GPU,
                    "Temp": S.CHART_TEMP,
                },
                y_range=(0, 100)
            )
            layout.addWidget(self.graph, 1)
        except Exception as e:
            logger.warning(f"Could not create graph: {e}")
            self.graph = None
            layout.addStretch(1)

    def _update(self):
        """Pull from HotBuffer and update tiles + graph."""
        if not self.buffer:
            return
        try:
            data = self.buffer.get_all_latest()
        except Exception:
            return

        # CPU
        cpu = data.get("cpu_load", 0)
        cpu_color = S.CRITICAL if cpu > 90 else (S.WARNING if cpu > 70 else S.CHART_CPU)
        self.cpu_tile.set_value(f"{cpu:.0f}", color=cpu_color)

        # RAM
        ram_used = data.get("ram_used_gb", 0)
        ram_total = data.get("ram_total_gb", 1)
        ram_pct = data.get("ram_usage", 0)
        self.ram_tile.set_value(
            f"{ram_used:.1f}/{ram_total:.0f}",
            sub=f"{ram_pct:.0f}% used"
        )

        # GPU
        gpu = data.get("gpu_load", 0)
        gpu_temp = data.get("gpu_temp", 0)
        vram = data.get("gpu_vram_used_mb", 0)
        self.gpu_tile.set_value(f"{gpu:.0f}", sub=f"VRAM: {vram:.0f}MB")

        # Network (delta-based)
        sent = data.get("net_bytes_sent", 0)
        recv = data.get("net_bytes_recv", 0)
        delta_sent = max(0, sent - self._prev_net_sent) / (1024**2) if self._prev_net_sent > 0 else 0
        delta_recv = max(0, recv - self._prev_net_recv) / (1024**2) if self._prev_net_recv > 0 else 0
        self._prev_net_sent = sent
        self._prev_net_recv = recv
        net_total = delta_sent + delta_recv
        self.net_tile.set_value(
            f"{net_total:.1f}",
            sub=f"↑{delta_sent:.1f} ↓{delta_recv:.1f}"
        )

        # Disk I/O
        disk_read = data.get("disk_read_bytes", 0)
        disk_write = data.get("disk_write_bytes", 0)
        self.disk_tile.set_value(
            f"{(disk_read + disk_write) / (1024**2):.1f}",
            sub=f"R: {disk_read/(1024**2):.0f} W: {disk_write/(1024**2):.0f}"
        )

        # Thermals
        cpu_temp = data.get("cpu_temp")
        if cpu_temp is not None:
            temp_color = S.CRITICAL if cpu_temp > 85 else (S.WARNING if cpu_temp > 75 else S.CHART_TEMP)
            gpu_t = data.get("gpu_temp", 0)
            self.temp_tile.set_value(f"{cpu_temp:.0f}", sub=f"GPU: {gpu_t:.0f}°C", color=temp_color)
        else:
            self.temp_tile.set_value("N/A", sub="No sensor detected")

        # Update graph
        if self.graph:
            self.graph.update_all({
                "CPU": cpu,
                "RAM": ram_pct,
                "GPU": gpu,
                "Temp": cpu_temp if cpu_temp is not None else 0,
            })
