from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
import ui.styles as S

class ExplainBlock(QFrame):
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {S.BG_INPUT};
                border-left: 3px solid {S.ACCENT_CYAN};
                border-radius: {S.RADIUS_SM}px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        
        title = QLabel("EDITH ANALYSIS")
        title.setStyleSheet(f"color: {S.ACCENT_CYAN}; font-size: 9px; font-weight: bold; font-family: {S.FONT_SANS_STR};")
        lay.addWidget(title)
        
        self.lbl = QLabel(text)
        self.lbl.setWordWrap(True)
        self.lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 12px; font-family: {S.FONT_SANS_STR};")
        lay.addWidget(self.lbl)
        
    def set_text(self, text):
        self.lbl.setText(text)
