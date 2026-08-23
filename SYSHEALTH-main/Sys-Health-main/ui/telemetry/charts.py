import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtGui import QColor, QFont
import ui.styles as S
import numpy as np

class TelemetryChart(QWidget):
    def __init__(self, color=S.ACCENT_CYAN, max_samples=120, title="", parent=None):
        super().__init__(parent)
        self.color = color
        self.max_samples = max_samples
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground(S.BG_PRIMARY)
        
        # Grid
        self.plot_widget.showGrid(x=False, y=True, alpha=0.08)
        self.plot_widget.getAxis('left').setPen(pg.mkPen(color=S.BORDER_DEFAULT, width=1))
        self.plot_widget.getAxis('bottom').setPen(pg.mkPen(color=S.BORDER_DEFAULT, width=1))
        
        # Font
        font = QFont(S.FONT_MONO_STR.replace('"', ''), 9)
        self.plot_widget.getAxis('left').setTickFont(font)
        self.plot_widget.getAxis('bottom').setTickFont(font)
        self.plot_widget.getAxis('left').setTextPen(S.TEXT_MUTED)
        self.plot_widget.getAxis('bottom').setTextPen(S.TEXT_MUTED)
        
        if title:
            self.plot_widget.setTitle(title, color=S.TEXT_PRIMARY, size="10pt")
            
        self.plot_widget.getViewBox().setBorder(color=S.BORDER_DEFAULT)
        self.plot_widget.setDownsampling(auto=True, mode='peak')
        self.plot_widget.setClipToView(True)
        
        # Try OpenGL
        try:
            import OpenGL
            self.plot_widget.useOpenGL(True)
        except Exception:
            pass
            
        self.curve = self.plot_widget.plot(pen=pg.mkPen(color=self.color, width=2))
        
        self.data = np.zeros(self.max_samples)
        self.ptr = 0
        
        lay.addWidget(self.plot_widget)
        
    def push_value(self, val):
        self.data[:-1] = self.data[1:]
        self.data[-1] = val
        self.ptr += 1
        self.curve.setData(self.data)
        self.curve.setPos(max(0, self.ptr - self.max_samples), 0)
