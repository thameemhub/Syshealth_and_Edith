from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QFrame,
    QScrollArea, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
import ui.styles as styles


class DiagnosticsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.frame = QFrame()
        self.frame.setStyleSheet(f"""
            QFrame {{
                background-color: {styles.COLOR_SURFACE};
                border-radius: 8px;
                border: 1px solid #2d3748;
            }}
        """)

        # Flat formal look (no shadow)
        self.frame.setGraphicsEffect(None)

        frame_layout = QVBoxLayout(self.frame)
        frame_layout.setContentsMargins(20, 16, 20, 16)

        header = QLabel("DIAGNOSTICS & RECOMMENDATIONS")
        header.setStyleSheet(
            f"color: {styles.COLOR_PRIMARY}; font-weight: bold; "
            f"font-size: 11px; letter-spacing: 2.5px;"
        )
        frame_layout.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_layout.setSpacing(4)
        self.scroll.setWidget(self.scroll_content)
        frame_layout.addWidget(self.scroll)

        layout.addWidget(self.frame)
        self.update_content([], [])

    def _clear(self):
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _section_header(self, text, color):
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color: {color}; font-weight: 800; font-size: 10px; "
            f"letter-spacing: 2px; margin-top: 12px;"
        )
        return lbl

    def _row(self, prefix, text, color=None):
        lbl = QLabel(f"{prefix} {text}")
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color: {color or styles.COLOR_TEXT}; margin-left: 4px; font-size: 11px;"
        )
        return lbl

    def update_content(self, causes, recommendations,
                       cyber_alerts=None, peripheral_data=None,
                       smart_data=None, battery_data=None):
        """Update the panel with all v2.0 sections (Formal Dark Edition)."""
        self._clear()

        has_content = False

        # ── Component Fault Identification ────────────────────────────────────
        if causes:
            has_content = True
            self.scroll_layout.addWidget(
                self._section_header("[ FAULT IDENTIFICATION ]", styles.COLOR_ALERT_CRITICAL)
            )
            for cause in causes:
                self.scroll_layout.addWidget(self._row("-", cause, styles.COLOR_TEXT))

        # ── Recommendations ────────────────────────────────────────────────────
        if recommendations:
            has_content = True
            self.scroll_layout.addWidget(
                self._section_header("[ RECOMMENDED ACTIONS ]", styles.COLOR_PRIMARY)
            )
            for rec in recommendations:
                clean = rec.replace("ACTIONS: ", "").replace("URGENT: ", "")
                self.scroll_layout.addWidget(self._row(">", clean))

        # ── SMART Disk Summary ─────────────────────────────────────────────────
        if smart_data and smart_data.get('available'):
            has_content = True
            self.scroll_layout.addWidget(
                self._section_header("[ DISK SMART REPORT ]", styles.COLOR_SECONDARY)
            )
            health = smart_data.get('health_pct', 0)
            color = styles.get_sii_color(health)
            self.scroll_layout.addWidget(
                self._row("", f"HEALTH: {health:.0f}% | "
                           f"TEMP: {smart_data.get('disk_temp', 0):.0f}C | "
                           f"HOURS: {smart_data.get('power_on_hours', 0)}", color)
            )
            if smart_data.get('reallocated_sectors', 0) > 0:
                self.scroll_layout.addWidget(
                    self._row("!", f"REALLOCATED SECTORS: {smart_data['reallocated_sectors']}",
                               styles.COLOR_ALERT_CRITICAL)
                )
            if smart_data.get('pending_sectors', 0) > 0:
                self.scroll_layout.addWidget(
                    self._row("!", f"PENDING SECTORS: {smart_data['pending_sectors']}",
                               styles.COLOR_ALERT_WARNING)
                )

        # ── Battery Summary ────────────────────────────────────────────────────
        if battery_data and battery_data.get('available'):
            has_content = True
            self.scroll_layout.addWidget(
                self._section_header("[ POWER / BATTERY ]", styles.COLOR_SECONDARY)
            )
            bh = battery_data.get('health_pct', 100)
            bcolor = styles.get_sii_color(bh)
            charging_txt = "CHARGING" if battery_data.get('is_charging') else "ON BATTERY"
            self.scroll_layout.addWidget(
                self._row("", f"HEALTH: {bh:.0f}% | "
                           f"CHARGE: {battery_data.get('battery_pct', 0):.0f}% | "
                           f"{charging_txt}",
                          bcolor)
            )

        # ── Cyber Security Report ──────────────────────────────────────────────
        if cyber_alerts:
            has_content = True
            self.scroll_layout.addWidget(
                self._section_header("[ SECURITY REPORT ]", styles.COLOR_ALERT_WARNING)
            )
            for alert in cyber_alerts[:3]:
                sev_color = (styles.COLOR_ALERT_CRITICAL if alert.severity == 'CRITICAL'
                             else styles.COLOR_ALERT_WARNING)
                self.scroll_layout.addWidget(
                    self._row("#", f"[{alert.alert_type}] {alert.description[:80]}...",
                               sev_color)
                )

        # ── Peripheral Status ──────────────────────────────────────────────────
        if peripheral_data and peripheral_data.get('overall_status'):
            has_content = True
            overall = peripheral_data['overall_status']
            ph_color = (styles.COLOR_ALERT_CRITICAL if overall == 'CRITICAL' else
                        styles.COLOR_ALERT_WARNING if overall == 'WARNING' else
                        styles.COLOR_SII_EXCELLENT)
            self.scroll_layout.addWidget(
                self._section_header("[ PERIPHERAL STATUS ]", styles.COLOR_SECONDARY)
            )
            self.scroll_layout.addWidget(
                self._row("", f"STATUS: {overall} | "
                           f"DISPLAY: {peripheral_data.get('display_status','OK')} | "
                           f"USB: {peripheral_data.get('usb_status','OK')} | "
                           f"KEYBOARD: {peripheral_data.get('keyboard_status','OK')}",
                          ph_color)
            )
            for alert in peripheral_data.get('alerts', []):
                self.scroll_layout.addWidget(
                    self._row("-", alert, styles.COLOR_ALERT_WARNING)
                )

        if not has_content:
            lbl = QLabel("[ SYSTEM STATUS: NOMINAL ]")
            lbl.setStyleSheet(
                f"color: {styles.COLOR_SII_EXCELLENT}; font-weight: bold; font-size: 11px; letter-spacing: 1.5px;"
            )
            self.scroll_layout.addWidget(lbl)
