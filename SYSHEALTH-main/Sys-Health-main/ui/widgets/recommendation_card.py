from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt
import ui.styles as S

class RecommendationCard(QFrame):
    """
    Card for displaying actionable recommendations.
    """
    def __init__(self, title, explanation, priority="LOW", parent=None):
        super().__init__(parent)
        
        # Left border based on priority
        border_color = S.HEALTHY
        if priority == "HIGH": border_color = S.CRITICAL
        elif priority == "MEDIUM": border_color = S.WARNING
        
        self.setStyleSheet(f"""
            QFrame {{
                background: {S.BG_SURFACE};
                border-radius: {S.RADIUS_LG}px;
                border: 1px solid {S.BORDER_DEFAULT};
                border-left: 4px solid {border_color};
            }}
        """)
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        
        title_lbl = QLabel(title)
        title_lbl.setFont(S.get_font_card_title())
        lay.addWidget(title_lbl)
        
        exp_lbl = QLabel(explanation)
        exp_lbl.setWordWrap(True)
        exp_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 13px; margin: 4px 0px;")
        lay.addWidget(exp_lbl)
        
        # Action buttons
        btn_lay = QHBoxLayout()
        btn_lay.addStretch()
        
        self.dismiss_btn = QPushButton("Dismiss")
        self.dismiss_btn.setStyleSheet(f"color: {S.TEXT_SECONDARY}; background: transparent; border: none;")
        btn_lay.addWidget(self.dismiss_btn)
        
        self.action_btn = QPushButton("Auto-Fix")
        self.action_btn.setStyleSheet(f"background: {S.ACCENT_PRIMARY}; color: {S.BG_PRIMARY}; border-radius: 4px; padding: 4px 12px; font-weight: bold;")
        btn_lay.addWidget(self.action_btn)
        
        lay.addLayout(btn_lay)
