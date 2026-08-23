"""
SysHealth+ v4.0 — Panel 6: Prediction Center
Component failure predictions, RUL estimates, and confidence indicators.
"""

import logging
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
import ui.styles as S

__all__ = ["PredictionPanel"]

logger = logging.getLogger("SysHealth.Prediction")


class PredictionCard(QFrame):
    """A prediction card showing component, RUL, and confidence."""

    def __init__(self, title: str, color: str = S.ACCENT_PRIMARY, parent=None):
        super().__init__(parent)
        self.setObjectName("PredCard")
        self.setStyleSheet(
            f"QFrame#PredCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; padding: {S.SPACE_LG}px; }}"
        )
        self.setMinimumHeight(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)
        layout.setSpacing(S.SPACE_SM)

        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setStyleSheet(S.overline_style())
        layout.addWidget(self.title_lbl)

        self.value_lbl = QLabel("Calculating...")
        self.value_lbl.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {color}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        layout.addWidget(self.value_lbl)

        self.desc_lbl = QLabel("")
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        layout.addWidget(self.desc_lbl)

        # Confidence bar
        self.conf_frame = QFrame()
        self.conf_frame.setFixedHeight(4)
        self.conf_frame.setStyleSheet(f"background: {S.BG_BASE}; border-radius: 2px;")
        layout.addWidget(self.conf_frame)

        self.conf_lbl = QLabel("")
        self.conf_lbl.setStyleSheet(
            f"font-size: 10px; color: {S.TEXT_MUTED}; background: transparent;"
        )
        layout.addWidget(self.conf_lbl)

    def set_prediction(self, value: str, desc: str = "", confidence: float = 0,
                       color: str = None):
        self.value_lbl.setText(value)
        if color:
            self.value_lbl.setStyleSheet(
                f"font-size: 20px; font-weight: 700; color: {color}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
        self.desc_lbl.setText(desc)
        conf_pct = min(100, max(0, confidence))
        conf_color = S.HEALTHY if conf_pct > 70 else (S.WARNING if conf_pct > 40 else S.TEXT_MUTED)
        self.conf_lbl.setText(
            f"Confidence: {conf_pct:.0f}%"
            + (" — low confidence" if conf_pct < 60 else "")
        )
        self.conf_lbl.setStyleSheet(
            f"font-size: 10px; color: {conf_color}; background: transparent;"
        )


class PredictionPanel(QWidget):
    """Panel 6: Prediction Center.

    Shows crash probability, resource exhaustion, and thermal risk predictions.
    """

    def __init__(self, rul_calc=None, buffer=None, parent=None):
        super().__init__(parent)
        self.rul_calc = rul_calc
        self.buffer = buffer
        self._setup_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_predictions)
        self._timer.start(10000)  # Update every 10s
        QTimer.singleShot(1000, self._update_predictions)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        title = QLabel("Prediction Center")
        title.setStyleSheet(S.section_title_style())
        layout.addWidget(title)

        subtitle = QLabel("Component failure predictions based on telemetry analysis")
        subtitle.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        layout.addWidget(subtitle)

        # Prediction cards grid
        grid = QGridLayout()
        grid.setSpacing(S.SPACE_MD)

        self.crash_card = PredictionCard("Crash Probability", S.CRITICAL)
        self.exhaust_card = PredictionCard("Resource Exhaustion", S.WARNING)
        self.thermal_card = PredictionCard("Thermal Risk", S.CHART_TEMP)
        self.disk_card = PredictionCard("Storage Health", S.CHART_DISK)
        self.battery_card = PredictionCard("Battery RUL", S.CHART_BATTERY)
        self.overall_card = PredictionCard("Overall System RUL", S.ACCENT_PRIMARY)

        grid.addWidget(self.crash_card, 0, 0)
        grid.addWidget(self.exhaust_card, 0, 1)
        grid.addWidget(self.thermal_card, 0, 2)
        grid.addWidget(self.disk_card, 1, 0)
        grid.addWidget(self.battery_card, 1, 1)
        grid.addWidget(self.overall_card, 1, 2)

        layout.addLayout(grid)
        layout.addStretch()

    def _update_predictions(self):
        """Update prediction cards from RUL calculator and buffer data."""
        if not self.rul_calc:
            return
        try:
            ruls = self.rul_calc.get_latest() if hasattr(self.rul_calc, 'get_latest') else {}

            # Crash probability from recent data
            if self.buffer:
                data = self.buffer.get_all_latest()
                cpu_temp = data.get("cpu_temp")
                cpu_load = data.get("cpu_load", 0)

                # Simple heuristic
                crash_risk = 0
                if cpu_temp and cpu_temp > 90:
                    crash_risk += 40
                if cpu_load > 95:
                    crash_risk += 30
                crash_risk = min(100, crash_risk)

                color = S.CRITICAL if crash_risk > 50 else (S.WARNING if crash_risk > 20 else S.HEALTHY)
                self.crash_card.set_prediction(
                    f"{crash_risk:.0f}%",
                    "Based on thermal and load analysis",
                    confidence=70 if cpu_temp else 30,
                    color=color
                )

                # Thermal risk
                if cpu_temp is not None:
                    thermal_risk = max(0, (cpu_temp - 60) * 2.5)
                    t_color = S.CRITICAL if thermal_risk > 60 else (S.WARNING if thermal_risk > 30 else S.HEALTHY)
                    self.thermal_card.set_prediction(
                        f"{thermal_risk:.0f}%",
                        f"Current: {cpu_temp:.0f}°C",
                        confidence=80,
                        color=t_color
                    )
                else:
                    self.thermal_card.set_prediction("N/A", "No temperature sensor", confidence=0)

            # RUL components
            for comp, card in [("cpu", self.overall_card), ("disk", self.disk_card),
                               ("battery", self.battery_card)]:
                rul_data = ruls.get(comp, {})
                if rul_data:
                    rul_days = rul_data.get("rul")
                    if rul_days is not None:
                        rul_str = S.rul_human(rul_days)
                        color = S.CRITICAL if rul_days < 30 else (S.WARNING if rul_days < 90 else S.HEALTHY)
                        card.set_prediction(rul_str, f"~{rul_days} days remaining", confidence=65, color=color)
                    else:
                        card.set_prediction("Healthy", "No degradation detected", confidence=50, color=S.HEALTHY)
                else:
                    card.set_prediction("N/A", "Insufficient data", confidence=0)

        except Exception as e:
            logger.warning(f"Prediction update error: {e}")

    def on_crash_predicted(self, predictions):
        """Connected to edith_agent.crash_predicted signal."""
        if not predictions:
            return
        prediction = predictions[0]
        prob = prediction.get("probability", 0)
        reason = prediction.get("reason", "")
        conf = prediction.get("confidence", 50)
        color = S.CRITICAL if prob > 50 else (S.WARNING if prob > 20 else S.HEALTHY)
        self.crash_card.set_prediction(f"{prob:.0f}%", reason, confidence=conf, color=color)
