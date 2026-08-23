from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath, QLinearGradient, QBrush
import ui.styles as S

class SparklineWidget(QWidget):
    def __init__(self, color=S.ACCENT_CYAN, parent=None):
        super().__init__(parent)
        self.color = color
        self.data = []
        
    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, event):
        if len(self.data) < 2: return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w, h = self.width(), self.height()
        path = QPainterPath()
        
        v_min, v_max = min(self.data), max(self.data)
        v_range = max(v_max - v_min, 1)
        
        pts = []
        for i, val in enumerate(self.data):
            x = (i / (len(self.data) - 1)) * w
            y = h - ((val - v_min) / v_range) * h
            pts.append(QPointF(x, y))
            if i == 0: path.moveTo(x, y)
            else: path.lineTo(x, y)
            
        p.setPen(QPen(QColor(self.color), 1.5))
        p.drawPath(path)
        
        # No gradient fill for simple flat theme
