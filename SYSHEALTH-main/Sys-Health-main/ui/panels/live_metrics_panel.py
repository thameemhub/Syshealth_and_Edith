"""
SysHealth+ v4.0 — Panel 1: Command Overview
Top-level dashboard overview with real metrics. No chat widget (moved to Panel 9).
4 StatCards + EDITH status + multi-line graph + alerts feed.
"""

import logging
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
    QFrame, QScrollArea
)
from PyQt6.QtCore import Qt, QTimer
import ui.styles as S

__all__ = ["LiveMetricsPanel"]

logger = logging.getLogger("SysHealth.CommandOverview")


class LiveMetricsPanel(QWidget):
    """Panel 1: Command Overview.

    4 StatCards (SII, Processes, RAM, Thermal) +
    EDITH status + multi-line graph + alerts feed.
    All data from HotBuffer via 1s QTimer. No hardcoded values.
    """

    def __init__(self, db=None, buffer=None, sii_calc=None, rul_calc=None,
                 edith_agent=None, alert_engine=None, chatbot=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.buffer = buffer
        self.sii_calc = sii_calc
        self.rul_calc = rul_calc
        self.edith_agent = edith_agent
        self.alert_engine = alert_engine
        self._recent_alerts = []
        self._edith_status = "Active"
        self._edith_detections = []
        self._setup_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_from_buffer)
        self._timer.start(1000)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # ── Header ──
        header = QHBoxLayout()
        title = QLabel("Command Overview")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        # ── Top row: 4 StatCards ──
        from ui.widgets.stat_card import StatCard
        cards_row = QHBoxLayout()
        cards_row.setSpacing(S.SPACE_MD)

        self.sii_card = StatCard("System Integrity", "--", color=S.HEALTHY)
        self.proc_card = StatCard("Active Processes", "--", color=S.ACCENT_PRIMARY)
        self.ram_card = StatCard("Memory Pressure", "--", color=S.CHART_RAM)
        self.thermal_card = StatCard("Thermal State", "--", color=S.CHART_TEMP)

        cards_row.addWidget(self.sii_card)
        cards_row.addWidget(self.proc_card)
        cards_row.addWidget(self.ram_card)
        cards_row.addWidget(self.thermal_card)

        layout.addLayout(cards_row)

        # ── Main content: 3-column layout ──
        content = QHBoxLayout()
        content.setSpacing(S.SPACE_MD)

        # ── Left column: EDITH status + recent detections ──
        left = QFrame()
        left.setObjectName("OverviewLeft")
        left.setStyleSheet(
            f"QFrame#OverviewLeft {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        left.setFixedWidth(260)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)
        left_layout.setSpacing(S.SPACE_SM)

        edith_title = QLabel("EDITH STATUS")
        edith_title.setStyleSheet(S.overline_style())
        left_layout.addWidget(edith_title)

        self.edith_status_lbl = QLabel("● Active")
        self.edith_status_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {S.HEALTHY}; background: transparent;"
        )
        left_layout.addWidget(self.edith_status_lbl)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {S.BORDER_DEFAULT};")
        left_layout.addWidget(divider)

        det_title = QLabel("RECENT DETECTIONS")
        det_title.setStyleSheet(S.overline_style())
        left_layout.addWidget(det_title)

        self.detections_container = QVBoxLayout()
        self.detections_container.setSpacing(S.SPACE_XS)
        left_layout.addLayout(self.detections_container)

        # RUL summary
        divider2 = QFrame()
        divider2.setFixedHeight(1)
        divider2.setStyleSheet(f"background: {S.BORDER_DEFAULT};")
        left_layout.addWidget(divider2)

        rul_title = QLabel("COMPONENT RUL")
        rul_title.setStyleSheet(S.overline_style())
        left_layout.addWidget(rul_title)

        self.rul_container = QVBoxLayout()
        self.rul_container.setSpacing(S.SPACE_XS)
        for comp in ["CPU", "Disk", "Battery", "Fan"]:
            row = QHBoxLayout()
            name_lbl = QLabel(comp)
            name_lbl.setStyleSheet(
                f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
            )
            row.addWidget(name_lbl)
            row.addStretch()
            val_lbl = QLabel("N/A")
            val_lbl.setObjectName(f"rul_{comp.lower()}")
            val_lbl.setStyleSheet(
                f"font-size: 12px; font-weight: 600; color: {S.TEXT_PRIMARY}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
            row.addWidget(val_lbl)
            self.rul_container.addLayout(row)
        left_layout.addLayout(self.rul_container)

        left_layout.addStretch()
        content.addWidget(left)

        # ── Center column: Multi-line graph ──
        try:
            from ui.graphs import MultiLineGraph
            self.overview_graph = MultiLineGraph(
                "System Metrics (5 min)",
                traces={
                    "CPU": S.CHART_CPU,
                    "RAM": S.CHART_RAM,
                    "GPU": S.CHART_GPU,
                },
                y_range=(0, 100)
            )
            content.addWidget(self.overview_graph, 1)
        except Exception:
            self.overview_graph = None
            placeholder = QLabel("Graph unavailable")
            placeholder.setStyleSheet(f"color: {S.TEXT_MUTED}; background: transparent;")
            content.addWidget(placeholder, 1)

        # ── Right column: Live alerts feed ──
        right = QFrame()
        right.setObjectName("OverviewRight")
        right.setStyleSheet(
            f"QFrame#OverviewRight {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        right.setFixedWidth(280)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)
        right_layout.setSpacing(S.SPACE_SM)

        alert_title = QLabel("LIVE ALERTS")
        alert_title.setStyleSheet(S.overline_style())
        right_layout.addWidget(alert_title)

        self.alerts_container = QVBoxLayout()
        self.alerts_container.setSpacing(S.SPACE_XS)
        self.no_alerts_lbl = QLabel("No active alerts")
        self.no_alerts_lbl.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_MUTED}; background: transparent; padding: 10px;"
        )
        self.alerts_container.addWidget(self.no_alerts_lbl)
        right_layout.addLayout(self.alerts_container)
        right_layout.addStretch()
        content.addWidget(right)

        layout.addLayout(content, 1)

    def _update_from_buffer(self):
        """Pull live data from HotBuffer and update all widgets."""
        if not self.buffer:
            return
        try:
            data = self.buffer.get_all_latest()
        except Exception:
            return

        # SII Card
        sii = data.get("sii", 0)
        if self.sii_calc:
            sii = getattr(self.sii_calc, '_sii', sii) or sii
        sii_color = S.status_color(sii)
        self.sii_card.set_value(f"{sii:.0f}", color=sii_color)

        # Process count
        proc_count = data.get("proc_count", 0)
        self.proc_card.set_value(str(int(proc_count)) if proc_count else "--")

        # RAM
        ram_pct = data.get("ram_usage", 0)
        ram_color = S.CRITICAL if ram_pct > 90 else (S.WARNING if ram_pct > 75 else S.CHART_RAM)
        self.ram_card.set_value(f"{ram_pct:.0f}%", color=ram_color)

        # Thermal
        cpu_temp = data.get("cpu_temp")
        if cpu_temp is not None:
            if cpu_temp > 85:
                state = "Hot"
                temp_color = S.CRITICAL
            elif cpu_temp > 70:
                state = "Warm"
                temp_color = S.WARNING
            else:
                state = "Normal"
                temp_color = S.HEALTHY
            self.thermal_card.set_value(f"{cpu_temp:.0f}°C", color=temp_color, trend=state)
        else:
            self.thermal_card.set_value("N/A", color=S.TEXT_MUTED)

        # Graph
        if self.overview_graph:
            self.overview_graph.update_all({
                "CPU": data.get("cpu_load", 0),
                "RAM": ram_pct,
                "GPU": data.get("gpu_load", 0),
            })

        # RUL labels
        if self.rul_calc:
            try:
                ruls = self.rul_calc.get_latest() if hasattr(self.rul_calc, 'get_latest') else {}
                for comp in ["cpu", "disk", "battery", "fan"]:
                    lbl = self.findChild(QLabel, f"rul_{comp}")
                    if lbl:
                        rul_data = ruls.get(comp, {})
                        rul_days = rul_data.get("rul") if rul_data else None
                        rul_str = S.rul_human(rul_days)
                        lbl.setText(rul_str)
                        if rul_days is not None and rul_days < 30:
                            lbl.setStyleSheet(
                                f"font-size: 12px; font-weight: 600; color: {S.CRITICAL}; "
                                f"font-family: '{S.FONT_MONO}'; background: transparent;"
                            )
            except Exception:
                pass

        # Alerts (fetched in background)
        if self.db:
            try:
                if not hasattr(self, "_alerts_tick"):
                    self._alerts_tick = 0
                if self._alerts_tick % 5 == 0:
                    self._load_recent_alerts()
                self._alerts_tick += 1
            except Exception:
                pass

    def _update_alerts_feed(self, alerts: list):
        """Update the alerts sidebar."""
        # Clear existing alert labels
        while self.alerts_container.count() > 0:
            item = self.alerts_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not alerts:
            no_alert = QLabel("No active alerts")
            no_alert.setStyleSheet(
                f"font-size: 12px; color: {S.TEXT_MUTED}; background: transparent; padding: 10px;"
            )
            self.alerts_container.addWidget(no_alert)
            return

        for ts, fault_id, severity, component, dismissed in alerts[:5]:
            if dismissed:
                continue
            color = S.CRITICAL if severity == "CRITICAL" else (S.WARNING if severity == "WARNING" else S.TEXT_SECONDARY)
            lbl = QLabel(f"● {component}: {fault_id.replace('_', ' ')}")
            lbl.setStyleSheet(
                f"font-size: 11px; color: {color}; background: transparent; padding: 2px 0;"
            )
            self.alerts_container.addWidget(lbl)

    # Signal slots for EDITH integration
    def on_edith_status(self, status: str):
        self._edith_status = status
        color = S.HEALTHY if status.lower() in ("active", "monitoring") else S.TEXT_MUTED
        self.edith_status_lbl.setText(f"● {status.title()}")
        self.edith_status_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {color}; background: transparent;"
        )

    def on_anomaly_detected(self, anomalies):
        self._edith_detections = anomalies
        # Clear old
        while self.detections_container.count():
            item = self.detections_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for a in anomalies[:3]:
            if isinstance(a, dict):
                text = a.get("process_name", a.get("description", str(a)))
            else:
                text = str(a)
            lbl = QLabel(f"⚡ {text}")
            lbl.setStyleSheet(
                f"font-size: 11px; color: {S.AI_PURPLE}; background: transparent;"
            )
            lbl.setWordWrap(True)
            self.detections_container.addWidget(lbl)

    def _load_recent_alerts(self):
        if not self.db:
            return
        try:
            from ui.workers.db_load_worker import DBLoadWorker
            self._alerts_worker = DBLoadWorker(self.db, {
                "alerts": ("get_recent_alerts", [5], {})
            })
            self._alerts_worker.data_ready.connect(self._on_alerts_loaded)
            self._alerts_worker.start()
        except Exception:
            pass

    def _on_alerts_loaded(self, results: dict):
        alerts = results.get("alerts", [])
        self._update_alerts_feed(alerts)
