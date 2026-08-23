from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QLabel, QFrame
import ui.styles as S
from ui.widgets.ring_meter import RingMeter

class OverviewPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        lay.setSpacing(S.SPACE_XL)
        
        # Row 0: Rings
        grid = QGridLayout()
        self.rings = {}
        for i, (name, title) in enumerate([("cpu", "CPU LOAD"), ("ram", "RAM USAGE"), 
                                           ("gpu", "GPU LOAD"), ("vram", "VRAM USE"),
                                           ("net", "NET UTIL"), ("temp", "THERMALS")]):
            f = QFrame()
            f.setStyleSheet(S.card_frame_style())
            flay = QVBoxLayout(f)
            t = QLabel(title)
            t.setStyleSheet(S.overline_style())
            ring = RingMeter(size=80)
            flay.addWidget(t)
            flay.addWidget(ring)
            self.rings[name] = ring
            grid.addWidget(f, 0, i)
            
        lay.addLayout(grid)
        lay.addStretch()
        
    def update_data(self, data):
        self.rings["cpu"].value = data.get("cpu_percent", 0)
        self.rings["ram"].value = data.get("ram_percent", 0)
        self.rings["gpu"].value = data.get("gpu_percent", 0)
        self.rings["vram"].value = data.get("gpu_mem_percent", 0)
        self.rings["temp"].value = data.get("cpu_temp", 0)
