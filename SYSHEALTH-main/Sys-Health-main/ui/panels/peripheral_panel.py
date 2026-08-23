from PyQt6.QtWidgets import QWidget, QGridLayout
import ui.styles as S
from ui.widgets.peripheral_card import PeripheralCard

class PeripheralPanel(QWidget):
    def __init__(self, monitor=None, parent=None):
        super().__init__(parent)
        self.monitor = monitor
        self._setup_ui()
        
    def _setup_ui(self):
        self.lay = QGridLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(S.SPACE_MD)
        self.cards = {}
        
    def update_devices(self):
        if not self.monitor: return
        data = self.monitor.get_detailed_devices() if hasattr(self.monitor, 'get_detailed_devices') else []
        
        # Clear layout if changed (simplified)
        while self.lay.count():
            item = self.lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        row, col = 0, 0
        for dev in data:
            card = PeripheralCard(dev.get("name", "Unknown"), dev.get("status", "Unknown"), dev.get("details", ""))
            self.lay.addWidget(card, row, col)
            col += 1
            if col > 2:
                col = 0
                row += 1
