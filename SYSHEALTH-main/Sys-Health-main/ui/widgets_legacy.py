"""
SysHealth+ v4.0 -- Custom Widgets
Mission Control Glass Aesthetics
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtProperty
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QBrush, QLinearGradient, QPainterPath
import ui.styles as S
from ui.animations import AnimationHelper

class CircularGauge(QWidget):
    """Aerospace-grade Circular Gauge for SII."""
    def __init__(self, size=240, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._value = 0.0
        self._disp_value = 0.0
        self._anim = None

    def set_value(self, v):
        target = max(0.0, min(100.0, v))
        if abs(target - self._value) > 0.1:
            self._value = target
            if self._anim:
                self._anim.stop()
            self._anim = AnimationHelper.create_variant_animation(
                self._disp_value, target, self._update_anim, duration=400
            )

    def _update_anim(self, v):
        self._disp_value = v
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        cx, cy = s / 2, s / 2
        r = s / 2 - 16
        arc_w = 8

        # Outer ring (thin)
        p.setPen(QPen(QColor(S.BORDER_SUBTLE), 3))
        rect = QRectF(cx - r - 4, cy - r - 4, (r + 4) * 2, (r + 4) * 2)
        p.drawEllipse(rect)

        # Inner ring (dashed)
        inner_r = r * 0.8
        pen_dashed = QPen(QColor(S.TEXT_DIM), 1, Qt.PenStyle.DashLine)
        p.setPen(pen_dashed)
        p.drawEllipse(QRectF(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2))

        # Ticks on inner ring
        p.setPen(QPen(QColor(S.TEXT_SECONDARY), 2))
        p.translate(cx, cy)
        for angle in [-135, -45, 45, 135]:
            p.save()
            p.rotate(angle)
            p.drawLine(int(inner_r - 4), 0, int(inner_r + 4), 0)
            p.restore()
        p.translate(-cx, -cy)

        # Background Arc
        p.setPen(QPen(QColor(S.BG_HOVER), arc_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        arc_rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        p.drawArc(arc_rect, -225 * 16, 270 * 16)

        # Value Arc
        color = QColor(S.status_color(self._disp_value))
        pen_val = QPen(color, arc_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        p.setPen(pen_val)
        sweep = int(-270 * (self._disp_value / 100) * 16)
        p.drawArc(arc_rect, 225 * 16, sweep)

        # Text
        p.setPen(color)
        font_val = QFont("JetBrains Mono", 32)
        font_val.setBold(True)
        p.setFont(font_val)
        p.drawText(QRectF(0, cy - 20, s, 40), Qt.AlignmentFlag.AlignCenter, f"{self._disp_value:.0f}")

        p.setPen(QColor(S.TEXT_SECONDARY))
        font_lbl = QFont("IBM Plex Sans", 10)
        font_lbl.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        p.setFont(font_lbl)
        p.drawText(QRectF(0, cy + 25, s, 20), Qt.AlignmentFlag.AlignCenter, "SYSTEM INTEGRITY")

        p.end()

class ParameterCard(QFrame):
    """Interactive KPI strip card."""
    def __init__(self, label: str, color: str, parent=None):
        super().__init__(parent)
        self._label = label
        self._color = color
        self._border_color = QColor(S.BORDER_SUBTLE)
        self._bg_color = QColor(S.BG_CARD)
        
        self.setFixedHeight(120)
        self.setStyleSheet(f"background: transparent; border: none;")
        self._setup_ui()

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 8)
        lay.setSpacing(2)

        # Top
        top = QHBoxLayout()
        lbl = QLabel(self._label.upper())
        font_lbl = QFont("IBM Plex Sans", 11)
        font_lbl.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        lbl.setFont(font_lbl)
        lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY};")
        top.addWidget(lbl)
        top.addStretch()
        self._badge = QLabel()
        top.addWidget(self._badge)
        lay.addLayout(top)

        # Value
        val_lay = QHBoxLayout()
        self._val_lbl = QLabel("--")
        self._val_lbl.setStyleSheet(f"font-family: {S.FONT_MONO_STR}; font-size: 28px; font-weight: bold; color: {S.TEXT_PRIMARY};")
        val_lay.addWidget(self._val_lbl)
        
        self._unit_lbl = QLabel("")
        self._unit_lbl.setStyleSheet(f"font-family: {S.FONT_MONO_STR}; font-size: 14px; color: {S.TEXT_DIM};")
        val_lay.addWidget(self._unit_lbl)
        val_lay.addStretch()
        lay.addLayout(val_lay)

        # Sparkline
        self._spark = SparklineWidget(self._color)
        self._spark.setFixedHeight(32)
        lay.addWidget(self._spark)

    def update_card(self, value: str, unit: str, status_text: str, status_color: str, spark_data: list):
        self._val_lbl.setText(value)
        self._unit_lbl.setText(unit)
        self._badge.setText(status_text.upper())
        self._badge.setStyleSheet(S.badge_style(status_color))
        self._spark.set_data(spark_data)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        p.setBrush(QBrush(self._bg_color))
        p.setPen(QPen(self._border_color, 1))
        p.drawRoundedRect(rect, 4, 4)
        p.end()

    def enterEvent(self, event):
        AnimationHelper.create_variant_animation(self._bg_color, QColor(S.BG_HOVER), self._set_bg, duration=150)
        AnimationHelper.create_variant_animation(self._border_color, QColor(S.BORDER_ACTIVE), self._set_border, duration=150)
        super().enterEvent(event)

    def leaveEvent(self, event):
        AnimationHelper.create_variant_animation(self._bg_color, QColor(S.BG_CARD), self._set_bg, duration=150)
        AnimationHelper.create_variant_animation(self._border_color, QColor(S.BORDER_SUBTLE), self._set_border, duration=150)
        super().leaveEvent(event)

    def _set_bg(self, color):
        self._bg_color = color
        self.update()

    def _set_border(self, color):
        self._border_color = color
        self.update()

class SparklineWidget(QWidget):
    """Line chart with gradient fill and moving dot."""
    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._data = []

    def set_data(self, data: list):
        self._data = data[-60:] if data else []
        self.update()

    def paintEvent(self, event):
        if len(self._data) < 2: return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad = 4

        # Grid lines
        p.setPen(QPen(QColor(S.TEXT_DIM), 1, Qt.PenStyle.DashLine))
        for y_pct in [0.25, 0.50, 0.75]:
            y_line = int(h * y_pct)
            p.drawLine(0, y_line, w, y_line)

        values = self._data
        v_min = min(values)
        v_max = max(values)
        v_range = max(v_max - v_min, 0.1)

        path = QPainterPath()
        pts = []
        n = len(values)
        for i in range(n):
            x = pad + (i / (n - 1)) * (w - 2 * pad)
            y = pad + (1 - (values[i] - v_min) / v_range) * (h - 2 * pad)
            pts.append(QPointF(x, y))
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        # Gradient Fill
        fill_path = QPainterPath(path)
        fill_path.lineTo(pts[-1].x(), h)
        fill_path.lineTo(pts[0].x(), h)
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        c_top = QColor(self._color)
        c_top.setAlpha(80)
        c_bot = QColor(self._color)
        c_bot.setAlpha(0)
        grad.setColorAt(0, c_top)
        grad.setColorAt(1, c_bot)
        
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(fill_path)

        # Line
        pen = QPen(self._color, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Moving dot
        last_pt = pts[-1]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._color))
        p.drawEllipse(last_pt, 3, 3)

        p.end()

class MultiLineChart(QWidget):
    """Live multi-line chart (CPU + RAM + Temp overlay)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._cpu = []
        self._ram = []
        self._temp = []
        self._c_cpu = QColor(S.CHART_CPU)
        self._c_ram = QColor(S.CHART_RAM)
        self._c_temp = QColor(S.CHART_GPU)

    def set_data(self, cpu: list, ram: list, temp: list):
        self._cpu = cpu[-100:]
        self._ram = ram[-100:]
        self._temp = temp[-100:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # Grid
        p.setPen(QPen(QColor(S.BORDER_SUBTLE), 1))
        for i in range(1, 4):
            y = int(h * i / 4)
            p.drawLine(0, y, w, y)

        # Draw legend in top-right corner
        p.setFont(QFont("IBM Plex Sans", 8, QFont.Weight.Bold))
        legend_items = [
            ("CPU", self._c_cpu),
            ("RAM", self._c_ram),
            ("GPU", self._c_temp)
        ]
        leg_x = w - 180
        leg_y = 18
        for text, col in legend_items:
            # Draw color dot
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(leg_x, leg_y - 4), 3.5, 3.5)
            # Draw text
            p.setPen(QColor(S.TEXT_SECONDARY))
            p.drawText(int(leg_x + 8), int(leg_y), text)
            leg_x += 55

        def draw_line(data, color, max_val):
            if len(data) < 2: return
            path = QPainterPath()
            n = len(data)
            for i in range(n):
                x = (i / (n - 1)) * w
                y = h - (min(data[i], max_val) / max_val) * h
                if i == 0: path.moveTo(x, y)
                else: path.lineTo(x, y)
            
            p.setPen(QPen(color, 2))
            p.drawPath(path)

        draw_line(self._cpu, self._c_cpu, 100.0)
        draw_line(self._ram, self._c_ram, 100.0)
        draw_line(self._temp, self._c_temp, 110.0)
        p.end()

class RULRow(QWidget):
    """Horizontal progress bar for Remaining Useful Life."""
    def __init__(self, component_name: str, parent=None):
        super().__init__(parent)
        self.setFixedHeight(40)
        self._name = component_name
        self._pct = 0.0
        self._days_text = "--"
        self._color = QColor(S.TEXT_DIM)

    def set_value(self, days, pct):
        self._pct = max(0.0, min(100.0, pct))
        if days > 1000:
            self._days_text = "HEALTHY"
        elif days <= 0:
            self._days_text = "CRITICAL"
        else:
            self._days_text = f"{days} DAYS"
            
        if self._pct > 70: self._color = QColor(S.ACCENT_SUCCESS)
        elif self._pct > 30: self._color = QColor(S.ACCENT_PRIMARY)
        else: self._color = QColor(S.ACCENT_DANGER)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Track
        bar_y = h - 6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(S.BG_HOVER)))
        p.drawRoundedRect(0, bar_y, w, 6, 3, 3)

        # Fill
        fill_w = w * (self._pct / 100.0)
        p.setBrush(QBrush(self._color))
        p.drawRoundedRect(0, bar_y, int(fill_w), 6, 3, 3)

        # Texts
        p.setPen(QColor(S.TEXT_PRIMARY))
        font_name = QFont("IBM Plex Sans", 10)
        p.setFont(font_name)
        p.drawText(QRectF(0, 0, w / 2, h - 10), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._name.upper())

        p.setPen(self._color)
        font_val = QFont("JetBrains Mono", 11)
        font_val.setBold(True)
        p.setFont(font_val)
        p.drawText(QRectF(w / 2, 0, w / 2, h - 10), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._days_text)

        p.end()
