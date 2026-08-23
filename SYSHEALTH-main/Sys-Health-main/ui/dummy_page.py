from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
import ui.styles as S

class DummyPage(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lbl = QLabel(title)
        lbl.setStyleSheet(S.section_title_style())
        lay.addWidget(lbl)
        lay.addStretch()
