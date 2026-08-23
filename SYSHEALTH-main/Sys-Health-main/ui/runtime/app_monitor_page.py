from PyQt6.QtWidgets import QWidget, QVBoxLayout, QScrollArea, QGridLayout
import ui.styles as S
from ui.widgets.app_card import AppCard

class AppMonitorPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.content = QWidget()
        self.grid = QGridLayout(self.content)
        self.scroll.setWidget(self.content)
        lay.addWidget(self.scroll)
        
        self.cards = {}
        
    def update_processes(self, procs):
        pass
