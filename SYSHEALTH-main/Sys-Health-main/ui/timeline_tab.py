"""
SysHealth+ v3.0 -- Timeline Tab
Full SII history with color-coded zones, per-component sub-charts,
event markers, and slope indicators. Embedded in main window stack.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QScrollArea, QFrame, QButtonGroup)
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QBrush, QLinearGradient, QPainterPath
import ui.styles as S
import time
import math


class SIIChartWidget(QWidget):
    """Main SII line chart with color-coded zones and event markers."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._data = []  # list of (ts_ms, sii_score)
        self._alerts = []  # list of (ts_ms, severity)
        self._hover_idx = -1

    def set_data(self, data, alerts=None):
        self._data = data or []
        self._alerts = alerts or []
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 50, 20, 16, 30

        chart_w = w - pad_l - pad_r
        chart_h = h - pad_t - pad_b

        if chart_w < 10 or chart_h < 10:
            p.end()
            return

        # Draw zone bands
        zones = [
            (0, 25, S.ZONE_CRITICAL_BG, "Critical"),
            (25, 50, S.ZONE_DEGRADED_BG, "Degraded"),
            (50, 75, S.ZONE_MONITOR_BG, "Monitor"),
            (75, 100, S.ZONE_HEALTHY_BG, "Healthy"),
        ]
        for y_min, y_max, bg_color, label in zones:
            y_top = pad_t + chart_h * (1 - y_max / 100)
            y_bot = pad_t + chart_h * (1 - y_min / 100)
            p.fillRect(QRectF(pad_l, y_top, chart_w, y_bot - y_top), QColor(bg_color))

        # Draw horizontal reference lines
        pen_grid = QPen(QColor(S.BORDER), 1, Qt.PenStyle.DotLine)
        p.setPen(pen_grid)
        for val in [0, 25, 50, 75, 100]:
            y = pad_t + chart_h * (1 - val / 100)
            p.drawLine(QPointF(pad_l, y), QPointF(w - pad_r, y))

        # Y-axis labels
        p.setPen(QColor(S.TEXT_MUTED))
        font_small = QFont("Inter", 9)
        p.setFont(font_small)
        for val in [0, 25, 50, 75, 100]:
            y = pad_t + chart_h * (1 - val / 100)
            p.drawText(QRectF(0, y - 8, pad_l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(val))

        if len(self._data) < 2:
            p.setPen(QColor(S.TEXT_SECONDARY))
            font_msg = QFont("Inter", 12)
            p.setFont(font_msg)
            p.drawText(QRectF(pad_l, pad_t, chart_w, chart_h),
                       Qt.AlignmentFlag.AlignCenter, "Not enough data yet.\nKeep monitoring to see trends.")
            p.end()
            return

        # Compute points
        ts_min = self._data[0][0]
        ts_max = self._data[-1][0]
        ts_range = max(ts_max - ts_min, 1)

        points = []
        for ts, sii in self._data:
            x = pad_l + ((ts - ts_min) / ts_range) * chart_w
            y = pad_t + chart_h * (1 - sii / 100)
            points.append((x, y, sii))

        # Draw SII line with color segments
        for i in range(len(points) - 1):
            x1, y1, sii1 = points[i]
            x2, y2, sii2 = points[i + 1]
            avg_sii = (sii1 + sii2) / 2
            color = QColor(S.status_color(avg_sii))
            pen = QPen(color, 2.5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Draw gradient fill under line
        if points:
            path = QPainterPath()
            path.moveTo(points[0][0], pad_t + chart_h)
            for x, y, _ in points:
                path.lineTo(x, y)
            path.lineTo(points[-1][0], pad_t + chart_h)
            path.closeSubpath()

            grad = QLinearGradient(0, pad_t, 0, pad_t + chart_h)
            avg_score = sum(s for _, s in self._data) / len(self._data)
            base_color = QColor(S.status_color(avg_score))
            grad.setColorAt(0, QColor(base_color.red(), base_color.green(), base_color.blue(), 40))
            grad.setColorAt(1, QColor(base_color.red(), base_color.green(), base_color.blue(), 5))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(grad))
            p.drawPath(path)

        # Draw alert markers
        for alert_ts, severity in self._alerts:
            if ts_min <= alert_ts <= ts_max:
                ax = pad_l + ((alert_ts - ts_min) / ts_range) * chart_w
                color = QColor(S.CRITICAL if severity == "CRITICAL" else S.WARNING)
                pen = QPen(color, 1, Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(QPointF(ax, pad_t), QPointF(ax, pad_t + chart_h))
                # Small triangle marker at top
                p.setBrush(QBrush(color))
                p.setPen(Qt.PenStyle.NoPen)
                tri = QPainterPath()
                tri.moveTo(ax - 4, pad_t)
                tri.lineTo(ax + 4, pad_t)
                tri.lineTo(ax, pad_t + 6)
                tri.closeSubpath()
                p.drawPath(tri)

        # X-axis date labels
        p.setPen(QColor(S.TEXT_MUTED))
        p.setFont(font_small)
        num_labels = min(7, len(self._data))
        for i in range(num_labels):
            idx = int(i * (len(self._data) - 1) / max(num_labels - 1, 1))
            ts = self._data[idx][0]
            x = pad_l + ((ts - ts_min) / ts_range) * chart_w
            date_str = time.strftime("%b %d", time.localtime(ts / 1000))
            p.drawText(QRectF(x - 25, pad_t + chart_h + 4, 50, 20),
                       Qt.AlignmentFlag.AlignCenter, date_str)

        p.end()


class MiniChartWidget(QWidget):
    """Small trend chart for a single component parameter."""

    def __init__(self, label: str, color: str, unit: str = "", parent=None):
        super().__init__(parent)
        self.setFixedHeight(80)
        self._label = label
        self._color = color
        self._unit = unit
        self._data = []
        self._safe_max = None
        self._warn_max = None

    def set_data(self, data, safe_max=None, warn_max=None):
        self._data = data or []
        self._safe_max = safe_max
        self._warn_max = warn_max
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 90, 60, 6, 6
        chart_w = w - pad_l - pad_r
        chart_h = h - pad_t - pad_b

        # Label
        p.setPen(QColor(S.TEXT_SECONDARY))
        font = QFont("Inter", 10)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(4, 0, pad_l - 8, h), Qt.AlignmentFlag.AlignVCenter, self._label)

        if len(self._data) < 2 or chart_w < 10:
            p.setPen(QColor(S.TEXT_MUTED))
            font2 = QFont("Inter", 9)
            p.setFont(font2)
            p.drawText(QRectF(pad_l, 0, chart_w, h), Qt.AlignmentFlag.AlignCenter, "Collecting...")
            p.end()
            return

        values = [d[1] for d in self._data]
        v_min = min(values)
        v_max = max(values)
        v_range = max(v_max - v_min, 1)

        # Expand range to include thresholds
        if self._safe_max and self._safe_max < v_max * 1.2:
            v_max = max(v_max, self._safe_max * 1.1)
            v_range = max(v_max - v_min, 1)
        if self._warn_max and self._warn_max < v_max * 1.2:
            v_max = max(v_max, self._warn_max * 1.1)
            v_range = max(v_max - v_min, 1)

        # Threshold bands
        if self._warn_max is not None:
            wy = pad_t + chart_h * (1 - (self._warn_max - v_min) / v_range)
            if 0 < wy < h:
                p.fillRect(QRectF(pad_l, pad_t, chart_w, wy - pad_t), QColor(239, 68, 68, 15))
                pen_th = QPen(QColor(S.CRITICAL), 1, Qt.PenStyle.DotLine)
                p.setPen(pen_th)
                p.drawLine(QPointF(pad_l, wy), QPointF(pad_l + chart_w, wy))

        if self._safe_max is not None:
            sy = pad_t + chart_h * (1 - (self._safe_max - v_min) / v_range)
            if 0 < sy < h:
                pen_th = QPen(QColor(S.WARNING), 1, Qt.PenStyle.DotLine)
                p.setPen(pen_th)
                p.drawLine(QPointF(pad_l, sy), QPointF(pad_l + chart_w, sy))

        # Draw line
        ts_min = self._data[0][0]
        ts_max = self._data[-1][0]
        ts_range = max(ts_max - ts_min, 1)

        pen = QPen(QColor(self._color), 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)

        pts = []
        for ts, val in self._data:
            x = pad_l + ((ts - ts_min) / ts_range) * chart_w
            y = pad_t + chart_h * (1 - (val - v_min) / v_range)
            pts.append(QPointF(x, y))

        for i in range(len(pts) - 1):
            p.drawLine(pts[i], pts[i + 1])

        # Min/Max/Current labels
        current = values[-1]
        p.setPen(QColor(S.TEXT_SECONDARY))
        font3 = QFont("Inter", 9)
        p.setFont(font3)
        right_x = pad_l + chart_w + 4
        p.drawText(QRectF(right_x, 2, 55, 16), Qt.AlignmentFlag.AlignLeft, f"H:{v_max:.0f}{self._unit}")
        p.setPen(QColor(self._color))
        font3.setWeight(QFont.Weight.DemiBold)
        p.setFont(font3)
        p.drawText(QRectF(right_x, h // 2 - 8, 55, 16), Qt.AlignmentFlag.AlignLeft, f"{current:.0f}{self._unit}")
        p.setPen(QColor(S.TEXT_MUTED))
        font3.setWeight(QFont.Weight.Normal)
        p.setFont(font3)
        p.drawText(QRectF(right_x, h - 18, 55, 16), Qt.AlignmentFlag.AlignLeft, f"L:{v_min:.0f}{self._unit}")

        p.end()


class TimelineTab(QWidget):
    """Full timeline history view with SII chart, component sub-charts, and event markers."""

    def __init__(self, db, buffer, sii_calc=None, rul_calc=None, alert_engine=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.buffer = buffer
        self.sii_calc = sii_calc
        self.rul_calc = rul_calc
        self.alert_engine = alert_engine
        self._days = 7
        self._setup_ui()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._load_data)
        self._refresh_timer.start(30000)  # Refresh every 30s
        QTimer.singleShot(500, self._load_data)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_LG)
        root.setSpacing(S.SPACE_LG)

        # Header
        header = QHBoxLayout()
        title = QLabel("System Health Timeline")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()

        # Segmented control for time range
        self._range_btns = []
        self._range_group = QButtonGroup(self)
        self._range_group.setExclusive(True)
        for i, (label, days) in enumerate([("7 Days", 7), ("30 Days", 30), ("90 Days", 90)]):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setFixedHeight(32)
            if i == 0:
                btn.setChecked(True)
                btn.setStyleSheet(S.segmented_control_style(True))
            else:
                btn.setStyleSheet(S.segmented_control_style(False))
            btn.clicked.connect(lambda checked, d=days, b=btn: self._set_range(d))
            self._range_group.addButton(btn, i)
            self._range_btns.append((btn, days))
            header.addWidget(btn)

        root.addLayout(header)

        # Slope indicator
        self._slope_lbl = QLabel("")
        self._slope_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        root.addWidget(self._slope_lbl)

        # Scroll area for charts
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        self._chart_layout = QVBoxLayout(scroll_widget)
        self._chart_layout.setSpacing(S.SPACE_MD)
        self._chart_layout.setContentsMargins(0, 0, 0, 0)

        # Main SII Chart
        sii_frame = QFrame()
        sii_frame.setStyleSheet(S.card_frame_style())
        sii_lay = QVBoxLayout(sii_frame)
        sii_lay.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)

        sii_header = QLabel("SYSTEM INTEGRITY INDEX")
        sii_header.setStyleSheet(S.overline_style())
        sii_lay.addWidget(sii_header)

        self._sii_chart = SIIChartWidget()
        sii_lay.addWidget(self._sii_chart)
        self._chart_layout.addWidget(sii_frame)

        # Component sub-charts
        comp_frame = QFrame()
        comp_frame.setStyleSheet(S.card_frame_style())
        comp_lay = QVBoxLayout(comp_frame)
        comp_lay.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)

        comp_header = QLabel("COMPONENT TRENDS")
        comp_header.setStyleSheet(S.overline_style())
        comp_lay.addWidget(comp_header)

        self._cpu_chart = MiniChartWidget("CPU Temp", S.CHART_CPU, " C")
        self._fan_chart = MiniChartWidget("Fan RPM", S.CHART_FAN)
        self._bat_chart = MiniChartWidget("Battery", S.CHART_BATTERY, "%")
        self._disk_chart = MiniChartWidget("Disk Health", S.CHART_DISK, "%")
        self._ram_chart = MiniChartWidget("RAM Usage", S.CHART_RAM, "%")

        for chart in [self._cpu_chart, self._fan_chart, self._bat_chart, self._disk_chart, self._ram_chart]:
            div = QFrame()
            div.setFixedHeight(1)
            div.setStyleSheet(f"background: {S.BORDER_SUBTLE};")
            comp_lay.addWidget(chart)
            comp_lay.addWidget(div)

        self._chart_layout.addWidget(comp_frame)

        # Alerts section
        alert_frame = QFrame()
        alert_frame.setStyleSheet(S.card_frame_style())
        alert_lay = QVBoxLayout(alert_frame)
        alert_lay.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)

        alert_header = QLabel("ALERTS IN THIS PERIOD")
        alert_header.setStyleSheet(S.overline_style())
        alert_lay.addWidget(alert_header)

        self._alerts_list_layout = QVBoxLayout()
        alert_lay.addLayout(self._alerts_list_layout)
        self._chart_layout.addWidget(alert_frame)

        self._chart_layout.addStretch()
        scroll.setWidget(scroll_widget)
        root.addWidget(scroll, 1)

    def _set_range(self, days):
        self._days = days
        for btn, d in self._range_btns:
            btn.setStyleSheet(S.segmented_control_style(d == days))
        self._load_data()

    def _load_data(self):
        # SII history
        history = self.db.get_sii_history(days=self._days)
        sii_data = [(h[0], h[1]) for h in history] if history else []
        
        # Alerts
        alerts = self.db.get_recent_alerts(limit=50)
        cutoff_ms = (time.time() - self._days * 86400) * 1000
        alert_markers = [(a[0], a[2]) for a in alerts if a[0] >= cutoff_ms]
        
        self._sii_chart.set_data(sii_data, alert_markers)

        # Slope indicator
        if len(sii_data) >= 2:
            scores = [s for _, s in sii_data]
            first_half = scores[:len(scores)//2]
            second_half = scores[len(scores)//2:]
            avg_first = sum(first_half) / len(first_half) if first_half else 0
            avg_second = sum(second_half) / len(second_half) if second_half else 0
            diff = avg_second - avg_first
            
            if diff < -2:
                self._slope_lbl.setText(f"Trend: Declining ({diff:.1f} pts). Monitor closely.")
                self._slope_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.CRITICAL};")
            elif diff > 2:
                self._slope_lbl.setText(f"Trend: Improving (+{diff:.1f} pts)")
                self._slope_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.HEALTHY};")
            else:
                self._slope_lbl.setText(f"Trend: Stable ({len(sii_data)} data points)")
                self._slope_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        else:
            self._slope_lbl.setText(f"Not enough data for trend analysis ({len(sii_data)} points)")
            self._slope_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_MUTED};")

        # Component data from sensor_stream
        since_ts = int((time.time() - self._days * 86400) * 1000)
        
        cpu_data = self.db.query_sensor("cpu_temp", since_ts, limit=2000)
        self._cpu_chart.set_data(cpu_data, safe_max=80, warn_max=95)
        
        fan_data = self.db.query_sensor("fan_rpm", since_ts, limit=2000)
        self._fan_chart.set_data(fan_data, safe_max=2000, warn_max=1000)
        
        bat_data = self.db.query_sensor("battery_health", since_ts, limit=2000)
        self._bat_chart.set_data(bat_data, safe_max=80, warn_max=60)
        
        disk_data = self.db.query_sensor("disk_health_pct", since_ts, limit=2000)
        self._disk_chart.set_data(disk_data, safe_max=80, warn_max=60)
        
        ram_data = self.db.query_sensor("ram_usage", since_ts, limit=2000)
        self._ram_chart.set_data(ram_data, safe_max=75, warn_max=90)

        # Alerts list
        self._clear_layout(self._alerts_list_layout)
        filtered_alerts = [a for a in alerts if a[0] >= cutoff_ms]
        
        if filtered_alerts:
            for ts_ms, fid, sev, comp, dismissed in filtered_alerts[:15]:
                row = QHBoxLayout()
                t_str = time.strftime("%b %d, %H:%M", time.localtime(ts_ms / 1000))
                
                t_lbl = QLabel(t_str)
                t_lbl.setFixedWidth(110)
                t_lbl.setStyleSheet(f"font-family: {S.FONT_MONO_STR}; font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_MUTED};")
                row.addWidget(t_lbl)
                
                s_color = S.CRITICAL if sev == "CRITICAL" else (S.WARNING if sev == "WARNING" else S.MONITOR)
                s_lbl = QLabel(sev)
                s_lbl.setFixedWidth(70)
                s_lbl.setStyleSheet(f"font-family: {S.FONT_MONO_STR}; font-size: {S.FONT_SIZE_CAPTION}px; font-weight: 600; color: {s_color};")
                row.addWidget(s_lbl)
                
                desc = QLabel(fid.replace("_", " ").title())
                desc.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
                row.addWidget(desc, 1)
                
                self._alerts_list_layout.addLayout(row)
        else:
            no_lbl = QLabel("No alerts recorded for this period.")
            no_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_MUTED};")
            self._alerts_list_layout.addWidget(no_lbl)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())
