from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
import ui.styles as S

class EdithIntelligencePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lbl = QLabel("EDITH Intelligence Center")
        lbl.setStyleSheet(S.section_title_style())
        lay.addWidget(lbl)
        lay.addStretch()
