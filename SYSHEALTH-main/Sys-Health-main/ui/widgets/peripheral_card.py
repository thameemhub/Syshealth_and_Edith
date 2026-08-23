from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt
import ui.styles as S

class PeripheralCard(QFrame):
    """
    Card showing the status of a peripheral device.
    """
    def __init__(self, name, status, details, icon="●", parent=None):
        super().__init__(parent)
        self.setStyleSheet(S.card_frame_style())
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        
        # Header
        header = QHBoxLayout()
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY};")
        header.addWidget(icon_lbl)
        
        name_lbl = QLabel(name)
        name_lbl.setFont(S.get_font_card_title())
        header.addWidget(name_lbl)
        header.addStretch()
        
        color = S.HEALTHY if status.lower() in ["ok", "connected", "healthy"] else S.CRITICAL
        
        status_lbl = QLabel(status.upper())
        status_lbl.setStyleSheet(S.badge_style(color))
        header.addWidget(status_lbl)
        
        lay.addLayout(header)
        
        # Details
        det_lbl = QLabel(details)
        det_lbl.setWordWrap(True)
        det_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 12px; margin-top: 8px;")
        lay.addWidget(det_lbl)
