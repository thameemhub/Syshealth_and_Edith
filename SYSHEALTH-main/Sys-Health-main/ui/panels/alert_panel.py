"""
SysHealth+ v4.0 — Panel 10: Alert Center
Deduplicated, severity-sorted alert feed from AlertEngine + EDITH signals.
Cards persist until condition resolves; resolved section below active.
"""

import logging
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
import ui.styles as S

__all__ = ["AlertPanel"]

logger = logging.getLogger("SysHealth.AlertPanel")


class AlertCardWidget(QFrame):
    """A single alert card with severity-coded left border."""

    def __init__(self, alert_data: dict, parent=None):
        super().__init__(parent)
        self.alert_data = alert_data
        self._setup_ui()

    def _setup_ui(self):
        d = self.alert_data
        severity = d.get("severity", "INFO")

        # Severity color mapping
        color_map = {
            "CRITICAL": S.CRITICAL,
            "WARNING": S.WARNING,
            "MONITOR": S.ACCENT_PRIMARY,
            "INFO": S.TEXT_SECONDARY,
        }
        severity_color = color_map.get(severity, S.TEXT_SECONDARY)

        self.setStyleSheet(
            f"AlertCardWidget {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-left: 3px solid {severity_color}; "
            f"border-radius: {S.RADIUS_LG}px; padding: {S.SPACE_LG}px; }}"
        )
        self.setMinimumHeight(80)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(S.SPACE_XS)

        # ── Top row: severity badge + component + timestamp ──
        top = QHBoxLayout()
        top.setSpacing(S.SPACE_SM)

        badge = QLabel(severity)
        badge.setStyleSheet(S.scan_badge_style(severity_color))
        badge.setFixedHeight(22)
        top.addWidget(badge)

        component = QLabel(d.get("component", "Unknown"))
        component.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {S.TEXT_PRIMARY}; background: transparent;"
        )
        top.addWidget(component)
        top.addStretch()

        ts = d.get("timestamp", 0)
        if ts > 0:
            ts_str = time.strftime("%H:%M:%S", time.localtime(ts / 1000 if ts > 1e12 else ts))
            time_label = QLabel(ts_str)
            time_label.setStyleSheet(
                f"font-size: 11px; color: {S.TEXT_MUTED}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
            top.addWidget(time_label)

        layout.addLayout(top)

        # ── Description ──
        fault_id = d.get("fault_id", "")
        desc_text = self._human_description(fault_id, d)
        desc = QLabel(desc_text)
        desc.setWordWrap(True)
        desc.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_SECONDARY}; line-height: 1.4; background: transparent;"
        )
        layout.addWidget(desc)

        # ── EDITH response (if available) ──
        edith_msg = d.get("edith_response", "")
        if edith_msg:
            edith = QLabel(f"⬤ EDITH: {edith_msg}")
            edith.setWordWrap(True)
            edith.setStyleSheet(
                f"font-size: 12px; color: {S.AI_PURPLE}; "
                f"font-style: italic; background: transparent;"
            )
            layout.addWidget(edith)

    def _human_description(self, fault_id: str, data: dict) -> str:
        """Generate human-readable description from fault_id."""
        descriptions = {
            "cpu_sustained_high": "CPU has been running above threshold for an extended period.",
            "ram_pressure": "Memory usage is critically high. System may begin paging to disk.",
            "cpu_temp_high": "Processor temperature is elevated. Thermal throttling may occur.",
            "fan_rpm_low": "Cooling fan speed is below safe minimum under load.",
            "disk_usage_high": "Primary storage is nearly full. Performance may degrade.",
            "battery_health_low": "Battery health is degraded. Consider replacement.",
            "gpu_temp_high": "GPU temperature is elevated beyond safe operating range.",
        }
        if fault_id in descriptions:
            return descriptions[fault_id]
        return fault_id.replace("_", " ").title() if fault_id else "System alert detected."


class AlertPanel(QWidget):
    """Panel 10: Alert Center.

    Displays active and resolved alerts from both AlertEngine and
    EDITH anomaly detection, deduplicated by (component, fault_id).
    """

    def __init__(self, alert_engine=None, db=None, parent=None):
        super().__init__(parent)
        self.alert_engine = alert_engine
        self.db = db
        self._active_alerts = {}   # key: (component, fault_id) → alert_data
        self._resolved_alerts = []
        self._setup_ui()

        # Poll alert engine every 5s for new alerts
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_alerts)
        self._poll_timer.start(5000)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # ── Header ──
        header = QHBoxLayout()
        title = QLabel("Alert Center")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)

        self.count_badge = QLabel("0 active")
        self.count_badge.setStyleSheet(S.badge_style(S.HEALTHY))
        header.addWidget(self.count_badge)

        header.addStretch()

        self.clear_resolved_btn = QPushButton("Clear Resolved")
        self.clear_resolved_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {S.TEXT_SECONDARY}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; border-radius: {S.RADIUS_SM}px; "
            f"padding: 4px 12px; font-size: 12px; }} "
            f"QPushButton:hover {{ color: {S.TEXT_PRIMARY}; border-color: {S.ACCENT_PRIMARY}; }}"
        )
        self.clear_resolved_btn.clicked.connect(self._clear_resolved)
        header.addWidget(self.clear_resolved_btn)

        layout.addLayout(header)

        # ── Scroll area ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(S.SPACE_SM)

        # Active section header
        self.active_header = QLabel("● ACTIVE ALERTS")
        self.active_header.setStyleSheet(S.overline_style())
        self.content_layout.addWidget(self.active_header)

        # Active alerts container
        self.active_container = QVBoxLayout()
        self.active_container.setSpacing(S.SPACE_SM)
        self.content_layout.addLayout(self.active_container)

        # Empty state
        self.empty_label = QLabel("No active alerts. System is operating normally.")
        self.empty_label.setStyleSheet(
            f"font-size: 14px; color: {S.TEXT_MUTED}; padding: 40px 0; background: transparent;"
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content_layout.addWidget(self.empty_label)

        # Resolved section
        self.resolved_header = QLabel("✓ RESOLVED")
        self.resolved_header.setStyleSheet(S.overline_style())
        self.resolved_header.setVisible(False)
        self.content_layout.addWidget(self.resolved_header)

        self.resolved_container = QVBoxLayout()
        self.resolved_container.setSpacing(S.SPACE_SM)
        self.content_layout.addLayout(self.resolved_container)

        self.content_layout.addStretch()
        scroll.setWidget(self.content)
        layout.addWidget(scroll, 1)

    def _poll_alerts(self):
        """Poll AlertEngine for current verdicts and update display."""
        if not self.db:
            return
        try:
            from ui.workers.db_load_worker import DBLoadWorker
            self._alerts_worker = DBLoadWorker(self.db, {
                "alerts": ("get_recent_alerts", [20], {})
            })
            self._alerts_worker.data_ready.connect(self._on_alerts_loaded)
            self._alerts_worker.start()
        except Exception as e:
            logger.warning(f"Failed to poll alerts in background: {e}")

    def _on_alerts_loaded(self, results: dict):
        recent = results.get("alerts", []) or []
        for row in recent:
            ts, fault_id, severity, component, dismissed = row
            key = (component, fault_id)
            if not dismissed and key not in self._active_alerts:
                self._active_alerts[key] = {
                    "fault_id": fault_id,
                    "severity": severity,
                    "component": component,
                    "timestamp": ts,
                    "dismissed": False,
                }
        self._refresh_display()

    def on_anomaly(self, anomalies):
        """Receive anomalies from edith_agent.anomaly_detected signal."""
        for a in anomalies:
            if not isinstance(a, dict):
                continue
            component = a.get("process_name", a.get("component", "Unknown"))
            category = a.get("category", "anomaly")
            key = (component, category)
            self._active_alerts[key] = {
                "fault_id": category,
                "severity": "WARNING",
                "component": component,
                "timestamp": int(time.time() * 1000),
                "edith_response": a.get("description", ""),
            }
        self._refresh_display()

    def _refresh_display(self):
        """Rebuild the alert card list from current data."""
        # Clear active container
        while self.active_container.count():
            item = self.active_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Sort: CRITICAL first, then WARNING, then MONITOR
        severity_order = {"CRITICAL": 0, "WARNING": 1, "MONITOR": 2, "INFO": 3}
        sorted_alerts = sorted(
            self._active_alerts.values(),
            key=lambda a: severity_order.get(a.get("severity", "INFO"), 9)
        )

        self.empty_label.setVisible(len(sorted_alerts) == 0)

        for alert_data in sorted_alerts:
            card = AlertCardWidget(alert_data)
            self.active_container.addWidget(card)

        # Update badge
        count = len(sorted_alerts)
        if count == 0:
            self.count_badge.setStyleSheet(S.badge_style(S.HEALTHY))
            self.count_badge.setText("0 active")
        else:
            has_critical = any(a.get("severity") == "CRITICAL" for a in sorted_alerts)
            color = S.CRITICAL if has_critical else S.WARNING
            self.count_badge.setStyleSheet(S.badge_style(color))
            self.count_badge.setText(f"{count} active")

    def _clear_resolved(self):
        """Clear all resolved alerts."""
        while self.resolved_container.count():
            item = self.resolved_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._resolved_alerts.clear()
        self.resolved_header.setVisible(False)
