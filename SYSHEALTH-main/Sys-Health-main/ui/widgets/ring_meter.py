from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPropertyAnimation, pyqtProperty, QEasingCurve, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont
import ui.styles as S

class RingMeter(QWidget):
    def __init__(self, size=64, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._value = 0.0
        self._anim = QPropertyAnimation(self, b"value")
        self._anim.setDuration(400)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        
    @pyqtProperty(float)
    def value(self):
        return self._value
        
    @value.setter
    def value(self, val):
        self._value = val
        self.update()
        
    def set_value(self, val):
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(val)
        self._anim.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        rect = QRectF(4, 4, self.width() - 8, self.height() - 8)
        
        # bg ring
        p.setPen(QPen(QColor(S.BORDER_DEFAULT), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 0, 360 * 16)
        
        color = QColor(S.ACCENT_CYAN)
        if self._value > 85: color = QColor(S.ACCENT_CRITICAL)
        elif self._value > 65: color = QColor(S.ACCENT_WARN)
        
        # value ring
        span = int(-self._value / 100 * 360 * 16)
        p.setPen(QPen(color, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 90 * 16, span)
        
        # label
        p.setPen(QColor(S.TEXT_PRIMARY))
        font = QFont(S.FONT_MONO_STR.replace('"', ''), 10)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{int(self._value)}%")
