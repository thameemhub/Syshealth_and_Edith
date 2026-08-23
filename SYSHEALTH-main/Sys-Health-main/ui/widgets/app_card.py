from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt
import ui.styles as S
from ui.widgets.severity_badge import SeverityBadge
from ui.widgets.sparkline import SparklineWidget

class AppCard(QFrame):
    def __init__(self, process_data, parent=None):
        super().__init__(parent)
        self.pid = process_data.get("pid", 0)
        self.name = process_data.get("name", "Unknown")
        self.cpu = process_data.get("cpu_percent", 0.0)
        self.ram = process_data.get("memory_mb", 0.0)
        self.severity = process_data.get("severity", "NORMAL")
        
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {S.BG_CARD};
                border: 1px solid {S.BORDER_DEFAULT};
                border-radius: {S.RADIUS_MD}px;
            }}
            QFrame:hover {{
                border: 1px solid {S.ACCENT_CYAN};
            }}
        """)
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        
        # header
        hlay = QHBoxLayout()
        title = QLabel(self.name)
        title.setStyleSheet(f"color: {S.TEXT_PRIMARY}; font-size: 14px; font-weight: bold; font-family: {S.FONT_SANS_STR}; border: none;")
        self.badge = SeverityBadge(self.severity)
        hlay.addWidget(title)
        hlay.addStretch()
        hlay.addWidget(self.badge)
        lay.addLayout(hlay)
        
        # stats
        slay = QHBoxLayout()
        self.cpu_lbl = QLabel(f"CPU: {self.cpu:.1f}%")
        self.cpu_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 11px; font-family: {S.FONT_MONO_STR}; border: none;")
        self.ram_lbl = QLabel(f"RAM: {self.ram:.1f}MB")
        self.ram_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 11px; font-family: {S.FONT_MONO_STR}; border: none;")
        slay.addWidget(self.cpu_lbl)
        slay.addWidget(self.ram_lbl)
        slay.addStretch()
        lay.addLayout(slay)
        
        # sparkline
        self.spark = SparklineWidget(color=S.status_color(100 if self.severity == "NORMAL" else 50))
        self.spark.setFixedHeight(30)
        self.spark.set_data([0] * 10)  # init
        lay.addWidget(self.spark)
        
    def update_data(self, data, history):
        self.cpu = data.get("cpu_percent", 0.0)
        self.ram = data.get("memory_mb", 0.0)
        self.severity = data.get("severity", "NORMAL")
        self.badge.set_state(self.severity)
        self.cpu_lbl.setText(f"CPU: {self.cpu:.1f}%")
        self.ram_lbl.setText(f"RAM: {self.ram:.1f}MB")
        self.spark.set_data(history)
