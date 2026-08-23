from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
import ui.styles as S

class ChatBubble(QWidget):
    """
    Styled chat bubble for User or EDITH.
    """
    def __init__(self, text, is_user=False, parent=None):
        super().__init__(parent)
        
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        
        bubble = QLabel(text)
        bubble.setWordWrap(True)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bubble.setFont(S.get_font_body())
        
        if is_user:
            bubble.setStyleSheet(f"""
                background: {S.ACCENT_SECONDARY};
                color: {S.TEXT_PRIMARY};
                border-radius: 12px;
                padding: 10px 14px;
            """)
            lay.addStretch()
            lay.addWidget(bubble)
        else:
            bubble.setStyleSheet(f"""
                background: {S.BG_CARD};
                color: {S.TEXT_PRIMARY};
                border: 1px solid {S.ACCENT_PRIMARY};
                border-radius: 12px;
                padding: 10px 14px;
            """)
            lay.addWidget(bubble)
            lay.addStretch()
