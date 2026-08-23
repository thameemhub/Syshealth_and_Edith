"""
EDITH 3.0 — Crash Prediction Panel
Circular risk gauge with crash probability, ETA countdown, and risk-level badge.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

import math

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSizePolicy,
)
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QConicalGradient

import ui.styles as S

# ── Risk level → colour ──────────────────────────────────────────────────
_RISK_COLORS = {
    "LOW":      S.ACCENT_SUCCESS,
    "MEDIUM":   S.WARNING,
    "HIGH":     "#ff9100",
    "CRITICAL": S.CRITICAL,
}


class _RiskGauge(QWidget):
    """Custom-painted circular arc gauge (0-100 %)."""

    _ARC_WIDTH = 10
    _SIZE = 180

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value: float = 0.0
        self._color: str = S.ACCENT_SUCCESS
        self.setFixedSize(self._SIZE, self._SIZE)

    def set_value(self, value: float, color: str):
        self._value = max(0.0, min(100.0, value))
        self._color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height())
        margin = self._ARC_WIDTH / 2 + 4
        rect = QRectF(margin, margin, side - 2 * margin, side - 2 * margin)

        # -- Background arc (270° sweep, starting at bottom-left) ----------
        bg_pen = QPen(QColor(S.BORDER_SUBTLE), self._ARC_WIDTH)
        bg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(bg_pen)
        start_angle = 225 * 16  # Qt uses 1/16° units
        span_angle  = -270 * 16
        painter.drawArc(rect, start_angle, span_angle)

        # -- Foreground arc -----------------------------------------------
        if self._value > 0:
            fg_color = QColor(self._color)
            fg_pen = QPen(fg_color, self._ARC_WIDTH)
            fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(fg_pen)

            filled_span = int(-270 * 16 * (self._value / 100.0))
            painter.drawArc(rect, start_angle, filled_span)

        # -- Centre text ---------------------------------------------------
        painter.setPen(QColor(S.TEXT_PRIMARY))
        font = QFont("JetBrains Mono", 26, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{self._value:.0f}%")

        # -- Sub-label ("RISK") -------------------------------------------
        painter.setPen(QColor(S.TEXT_SECONDARY))
        sub_font = QFont("JetBrains Mono", 9, QFont.Weight.Normal)
        painter.setFont(sub_font)
        sub_rect = QRectF(rect.x(), rect.y() + 28, rect.width(), rect.height())
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, "CRASH RISK")

        painter.end()


# ══════════════════════════════════════════════════════════════════════════
class CrashPredictionPanel(QWidget):
    """
    Displays crash prediction details with a circular risk gauge.

    Feed data with ``update_prediction(prediction)`` where *prediction* is
    ``{process, probability, risk_level, estimated_tta_seconds}``.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._show_placeholder(True)

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Overline header -----------------------------------------------
        header_lay = QHBoxLayout()
        header_lay.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)
        title = QLabel("CRASH PREDICTION")
        title.setStyleSheet(S.overline_style())
        header_lay.addWidget(title)
        header_lay.addStretch()
        root.addLayout(header_lay)

        # -- Content card --------------------------------------------------
        self._card = QFrame()
        self._card.setStyleSheet(S.card_frame_style())
        card_lay = QHBoxLayout(self._card)
        card_lay.setContentsMargins(S.SPACE_XL, S.SPACE_LG, S.SPACE_XL, S.SPACE_LG)
        card_lay.setSpacing(S.SPACE_XL)

        # Left: gauge
        self._gauge = _RiskGauge()
        card_lay.addWidget(self._gauge, alignment=Qt.AlignmentFlag.AlignCenter)

        # Right: details
        details = QVBoxLayout()
        details.setSpacing(S.SPACE_SM)

        self._proc_label = QLabel("—")
        self._proc_label.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-size: 18px; font-weight: 700; "
            f"font-family: {S.FONT_SANS};"
        )
        details.addWidget(self._proc_label)

        self._eta_label = QLabel("Estimated time to failure: —")
        self._eta_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_MONO};"
        )
        details.addWidget(self._eta_label)

        self._risk_badge = QLabel("—")
        self._risk_badge.setFixedHeight(22)
        self._risk_badge.setStyleSheet(S.badge_style(S.ACCENT_SUCCESS))
        details.addWidget(self._risk_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        details.addStretch()
        card_lay.addLayout(details, stretch=1)

        root.addWidget(self._card)

        # -- Placeholder ---------------------------------------------------
        self._placeholder = QLabel("All processes stable — no crash risk detected")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_SANS}; padding: {S.SPACE_XL}px;"
        )
        root.addWidget(self._placeholder)

    # ── Public Slot ───────────────────────────────────────────────────────
    def update_prediction(self, prediction: dict | None):
        """
        Update the panel with a new crash prediction.

        Parameters
        ----------
        prediction : dict or None
            ``{process, probability, risk_level, estimated_tta_seconds}``
            Pass *None* or an empty dict to clear.
        """
        if not prediction:
            self._show_placeholder(True)
            return

        self._show_placeholder(False)

        prob = float(prediction.get("probability", 0))
        risk = str(prediction.get("risk_level", "LOW")).upper()
        colour = _RISK_COLORS.get(risk, S.ACCENT_SUCCESS)

        self._gauge.set_value(prob, colour)

        self._proc_label.setText(str(prediction.get("process", "Unknown")))

        tta = prediction.get("estimated_tta_seconds")
        if tta is not None:
            tta = float(tta)
            mins = int(tta // 60)
            secs = int(tta % 60)
            self._eta_label.setText(f"Estimated time to failure: {mins}m {secs}s")
        else:
            self._eta_label.setText("Estimated time to failure: —")

        self._risk_badge.setText(risk)
        self._risk_badge.setStyleSheet(S.badge_style(colour))

    # ── Internal ──────────────────────────────────────────────────────────
    def _show_placeholder(self, show: bool):
        self._placeholder.setVisible(show)
        self._card.setVisible(not show)
