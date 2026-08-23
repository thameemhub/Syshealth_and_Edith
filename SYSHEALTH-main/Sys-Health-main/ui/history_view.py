"""
SysHealth+ v2.0 -- History & Trends Screen
Full-window overlay to show SII history and past alerts.
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QScrollArea, QWidget, QFrame,
                              QButtonGroup)
from PyQt6.QtCore import Qt
import ui.styles as S
import time


class HistoryDialog(QDialog):
    """View 90-Day Trends and past alerts."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("SysHealth+ History & Trends")
        self.setMinimumSize(800, 600)
        self.setStyleSheet(f"background: {S.BG_BASE};")
        self._days = 7
        self._build()
        self._load_data()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(16)

        # Top bar
        top = QHBoxLayout()
        back = QPushButton("<  Back")
        back.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 13px; padding: 4px 12px;")
        back.clicked.connect(self.close)
        top.addWidget(back)
        top.addStretch()
        title = QLabel("HOW HAS YOUR COMPUTER BEEN?")
        title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        top.addWidget(title)
        top.addStretch()
        
        # Time range toggles
        self.btn_group = QButtonGroup(self)
        for i, (text, days) in enumerate([("Last 7 Days", 7), ("Last 30 Days", 30), ("Last 90 Days", 90)]):
            btn = QPushButton(text)
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            btn.setStyleSheet(f"""
                QPushButton {{ background: {S.BG_SURFACE}; color: {S.TEXT_SECONDARY};
                              border: 1px solid {S.BORDER}; border-radius: 6px;
                              padding: 4px 12px; font-size: 11px; }}
                QPushButton:checked {{ background: {S.BG_ELEVATED}; color: {S.TEXT_PRIMARY}; border-color: {S.HEALTHY}; }}
            """)
            btn.clicked.connect(lambda checked, d=days: self._set_days(d))
            self.btn_group.addButton(btn, i)
            top.addWidget(btn)
        
        root.addLayout(top)

        # Main scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(24)
        lay.setContentsMargins(0, 10, 0, 10)

        # SII Chart Area (Placeholder for now, using a descriptive frame)
        chart_frame = QFrame()
        chart_frame.setFixedHeight(200)
        chart_frame.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 12px; border: 1px solid {S.BORDER};")
        cl = QVBoxLayout(chart_frame)
        ct = QLabel("SII HEALTH OVER TIME")
        ct.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        cl.addWidget(ct)
        
        self.chart_placeholder = QLabel("Loading chart data...")
        self.chart_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.chart_placeholder.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 12px;")
        cl.addWidget(self.chart_placeholder, 1)
        lay.addWidget(chart_frame)

        # Components Area
        comp_frame = QFrame()
        comp_frame.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 12px; border: 1px solid {S.BORDER};")
        c_lay = QVBoxLayout(comp_frame)
        c_title = QLabel("COMPONENT TRENDS")
        c_title.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        c_lay.addWidget(c_title)
        
        self.comp_rows = QVBoxLayout()
        c_lay.addLayout(self.comp_rows)
        lay.addWidget(comp_frame)

        # Alerts Area
        alert_frame = QFrame()
        alert_frame.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 12px; border: 1px solid {S.BORDER};")
        al = QVBoxLayout(alert_frame)
        at = QLabel("PAST ALERTS")
        at.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        al.addWidget(at)
        
        self.alerts_list = QVBoxLayout()
        al.addLayout(self.alerts_list)
        lay.addWidget(alert_frame)

        lay.addStretch()
        scroll.setWidget(w)
        root.addWidget(scroll, 1)

    def _set_days(self, days):
        self._days = days
        self._load_data()

    def _load_data(self):
        # Update Chart Placeholder
        history = self.db.get_sii_history(days=self._days)
        if history:
            self.chart_placeholder.setText(f"Chart data available: {len(history)} data points over last {self._days} days")
            self.chart_placeholder.setStyleSheet(f"color: {S.HEALTHY}; font-size: 12px;")
        else:
            self.chart_placeholder.setText("No data available for this period.")
            self.chart_placeholder.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 12px;")
            
        # Update Components
        self._clear_layout(self.comp_rows)
        for name, desc in [("Processor", "Stable over this period"), 
                           ("Battery", "Slowly declining - normal ageing"),
                           ("Cooling Fan", "Stable"),
                           ("Storage", "Healthy - no change")]:
            row = QHBoxLayout()
            n = QLabel(name)
            n.setFixedWidth(100)
            n.setStyleSheet(f"font-size: 13px; color: {S.TEXT_PRIMARY};")
            row.addWidget(n)
            
            spark = QLabel("~sparkline~")
            spark.setFixedWidth(120)
            spark.setStyleSheet(f"font-size: 10px; color: {S.BORDER};")
            row.addWidget(spark)
            
            d = QLabel(desc)
            d.setStyleSheet(f"font-size: 13px; color: {S.TEXT_SECONDARY};")
            row.addWidget(d, 1)
            self.comp_rows.addLayout(row)

        # Update Alerts
        self._clear_layout(self.alerts_list)
        alerts = self.db.get_recent_alerts(limit=20)
        
        # Filter alerts by days (simple approximation: current time - alert time)
        cutoff_ms = (time.time() - self._days * 86400) * 1000
        valid_alerts = [a for a in alerts if a[0] >= cutoff_ms]
        
        if valid_alerts:
            for i, a in enumerate(valid_alerts):
                ts, fid, sev, comp, dismissed = a
                row = QHBoxLayout()
                
                t_str = time.strftime("%b %d, %H:%M", time.localtime(ts / 1000))
                t_lbl = QLabel(t_str)
                t_lbl.setFixedWidth(100)
                t_lbl.setStyleSheet(f"font-size: 12px; color: {S.TEXT_SECONDARY};")
                row.addWidget(t_lbl)
                
                desc = QLabel(fid.replace("_", " ").title())
                desc.setStyleSheet(f"font-size: 13px; color: {S.TEXT_PRIMARY};")
                row.addWidget(desc, 1)
                
                s_color = S.HEALTHY if sev == "OK" else (S.CRITICAL if sev == "CRITICAL" else S.MONITOR)
                s_lbl = QLabel(sev)
                s_lbl.setFixedWidth(60)
                s_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {s_color};")
                row.addWidget(s_lbl)
                
                d_lbl = QLabel("Dismissed" if dismissed else "")
                d_lbl.setFixedWidth(60)
                d_lbl.setStyleSheet(f"font-size: 11px; color: {S.TEXT_SECONDARY};")
                row.addWidget(d_lbl)
                
                self.alerts_list.addLayout(row)
        else:
            n = QLabel("No alerts recorded for this period.")
            n.setStyleSheet(f"font-size: 12px; color: {S.TEXT_SECONDARY};")
            self.alerts_list.addWidget(n)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())
