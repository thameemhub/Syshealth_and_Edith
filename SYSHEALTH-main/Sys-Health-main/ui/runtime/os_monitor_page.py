from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
import ui.styles as S

class OSMonitorPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lbl = QLabel("OS Runtime Intelligence")
        lbl.setStyleSheet(S.section_title_style())
        lay.addWidget(lbl)
        lay.addStretch()
