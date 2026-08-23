from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import Qt
import ui.styles as S

class SeverityBadge(QLabel):
    def __init__(self, state="NORMAL", parent=None):
        super().__init__(state, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_state(state)
        
    def set_state(self, state):
        self.setText(state)
        color = S.ACCENT_GREEN
        if state in ["WARNING", "UNSTABLE"]: color = S.ACCENT_WARN
        elif state == "CRITICAL": color = S.ACCENT_CRITICAL
        elif state == "RECOVERING": color = S.ACCENT_CYAN
        
        self.setStyleSheet(f"""
            background-color: {color}22;
            color: {color};
            border: 1px solid {color};
            border-radius: 4px;
            padding: 2px 6px;
            font-size: 10px;
            font-weight: bold;
            font-family: {S.FONT_SANS_STR};
        """)
