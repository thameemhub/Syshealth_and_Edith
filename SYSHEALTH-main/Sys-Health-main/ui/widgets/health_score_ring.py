from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPropertyAnimation, pyqtProperty, QEasingCurve, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont
import ui.styles as S

class HealthScoreRing(QWidget):
    def __init__(self, size=100, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._score = 100.0
        self._anim = QPropertyAnimation(self, b"score")
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBounce)
        
    @pyqtProperty(float)
    def score(self):
        return self._score
        
    @score.setter
    def score(self, val):
        self._score = val
        self.update()
        
    def set_score(self, val):
        self._anim.stop()
        self._anim.setStartValue(self._score)
        self._anim.setEndValue(val)
        self._anim.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w = 8 if self.width() >= 100 else 5
        rect = QRectF(w, w, self.width() - w*2, self.height() - w*2)
        
        p.setPen(QPen(QColor(S.BORDER_DEFAULT), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 0, 360 * 16)
        
        color = QColor(S.status_color(self._score))
        
        span = int(self._score / 100 * 360 * 16)
        p.setPen(QPen(color, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 90 * 16, -span)
        
        p.setPen(QColor(S.TEXT_PRIMARY))
        font = QFont(S.FONT_SANS_STR.replace('"', ''), 18 if self.width() >= 100 else 12, QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{int(self._score)}")
