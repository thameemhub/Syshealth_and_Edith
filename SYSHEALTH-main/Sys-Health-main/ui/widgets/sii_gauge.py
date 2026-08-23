import math
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, QPropertyAnimation, pyqtProperty, QRectF, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics, QPainterPath

import ui.styles as S
from ui.animations import AnimationHelper

class SIIGauge(QWidget):
    """
    Animated circular arc gauge for System Integrity Index (SII).
    Sweep from 225 to -45 (270 degrees).
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(200, 200)
        self._displayed_value = 0.0

    def set_value(self, value):
        self._displayed_value = max(0.0, min(100.0, value))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        rect = QRectF(15, 15, self.width() - 30, self.height() - 30)
        start_angle = 225 * 16
        span_angle = -270 * 16
        
        # Background arc
        pen_bg = QPen(QColor(S.BORDER_DEFAULT))
        pen_bg.setWidth(14)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_bg)
        p.drawArc(rect, start_angle, span_angle)
        
        # Value arc
        val_span = -int((self._displayed_value / 100.0) * 270) * 16
        color_str = S.status_color(self._displayed_value)
        color = QColor(color_str)
        
        # No Glow
        
        # Foreground arc
        pen_fg = QPen(color)
        pen_fg.setWidth(14)
        pen_fg.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_fg)
        p.drawArc(rect, start_angle, val_span)
        
        # Score Text
        p.setPen(QColor(S.TEXT_PRIMARY))
        font_score = QFont("EB Garamond", 36, QFont.Weight.Bold)
        p.setFont(font_score)
        score_text = f"{int(self._displayed_value)}"
        fm = QFontMetrics(font_score)
        tw = fm.horizontalAdvance(score_text)
        p.drawText(int(self.width()/2 - tw/2), int(self.height()/2 + 10), score_text)
        
        # Status Label
        status_text = S.status_label(self._displayed_value)
        font_status = QFont("Inter", 10, QFont.Weight.Bold)
        p.setFont(font_status)
        p.setPen(color)
        fm2 = QFontMetrics(font_status)
        tw2 = fm2.horizontalAdvance(status_text)
        p.drawText(int(self.width()/2 - tw2/2), int(self.height()/2 + 35), status_text)
        
        p.end()
