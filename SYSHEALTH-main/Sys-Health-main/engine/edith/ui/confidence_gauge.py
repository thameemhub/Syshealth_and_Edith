"""
EDITH 3.0 — Confidence Gauge Widget
Custom-painted circular gauge (0-100 %) with three colour zones
(red < 40 %, yellow 40-70 %, green > 70 %) and an autonomy mode label.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QSizePolicy
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont

import ui.styles as S


def _score_color(score: float) -> QColor:
    """Return an interpolated colour from red → yellow → green."""
    score = max(0.0, min(100.0, score))

    if score < 40:
        # Red to Yellow  (0-40)
        t = score / 40.0
        r = 255
        g = int(171 * t)   # 0 → 171
        b = 0
    else:
        # Yellow to Green (40-100)
        t = (score - 40.0) / 60.0
        r = int(255 * (1 - t))
        g = int(171 + (84 * t))  # 171 → 255
        b = int(100 * t)
    return QColor(r, g, b)


class ConfidenceGauge(QWidget):
    """
    Circular gauge showing EDITH confidence score (0-100 %) with an
    autonomy mode label.

    Call ``set_confidence(score, mode)`` to update.

    Fixed size: 200 × 240 px  (200 for gauge, 40 for mode label).
    """

    _GAUGE_SIZE = 200
    _LABEL_HEIGHT = 40
    _ARC_WIDTH = 12

    def __init__(self, parent=None):
        super().__init__(parent)
        self._score: float = 0.0
        self._mode: str = "SUGGEST ONLY"
        self.setFixedSize(self._GAUGE_SIZE, self._GAUGE_SIZE + self._LABEL_HEIGHT)

        # -- Mode label (below gauge) -------------------------------------
        self._mode_label = QLabel(self._mode, self)
        self._mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mode_label.setGeometry(
            0, self._GAUGE_SIZE, self._GAUGE_SIZE, self._LABEL_HEIGHT
        )
        self._mode_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_MONO}; "
            f"font-size: {S.FONT_SIZE_SMALL}px; font-weight: 700; "
            f"letter-spacing: 1.5px; background: transparent;"
        )

    # ── Public Slot ───────────────────────────────────────────────────────
    def set_confidence(self, score: float, mode: str = ""):
        """
        Parameters
        ----------
        score : float  — 0 .. 100
        mode  : str    — ``"SUGGEST ONLY"`` | ``"HYBRID"`` | ``"AUTONOMOUS"``
        """
        self._score = max(0.0, min(100.0, score))
        if mode:
            self._mode = mode.upper()
            self._mode_label.setText(self._mode)
        self.update()

    # ── Custom Paint ──────────────────────────────────────────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = self._GAUGE_SIZE
        margin = self._ARC_WIDTH / 2 + 6
        rect = QRectF(margin, margin, side - 2 * margin, side - 2 * margin)

        start_angle = 225 * 16  # 1/16° units — bottom-left
        full_span   = -270 * 16

        # -- Background arc ------------------------------------------------
        bg_pen = QPen(QColor(S.BORDER_SUBTLE), self._ARC_WIDTH)
        bg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(bg_pen)
        painter.drawArc(rect, start_angle, full_span)

        # -- Zone tick marks (thin lines at 40 % and 70 %) -----------------
        for pct in (40.0, 70.0):
            tick_angle_deg = 225 - (270 * pct / 100.0)
            tick_pen = QPen(QColor(S.BG_PANEL), 2)
            painter.setPen(tick_pen)
            import math
            cx, cy = rect.center().x(), rect.center().y()
            radius = rect.width() / 2
            rad = math.radians(tick_angle_deg)
            x1 = cx + (radius - 8) * math.cos(rad)
            y1 = cy - (radius - 8) * math.sin(rad)
            x2 = cx + (radius + 8) * math.cos(rad)
            y2 = cy - (radius + 8) * math.sin(rad)
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

        # -- Foreground arc ------------------------------------------------
        if self._score > 0:
            fg_color = _score_color(self._score)
            fg_pen = QPen(fg_color, self._ARC_WIDTH)
            fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(fg_pen)
            filled_span = int(full_span * (self._score / 100.0))
            painter.drawArc(rect, start_angle, filled_span)

        # -- Centre: percentage text ---------------------------------------
        painter.setPen(_score_color(self._score))
        font = QFont("JetBrains Mono", 30, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{self._score:.0f}%")

        # -- Sub-label: "CONFIDENCE" ---------------------------------------
        painter.setPen(QColor(S.TEXT_MUTED))
        sub_font = QFont("JetBrains Mono", 8, QFont.Weight.Normal)
        painter.setFont(sub_font)
        sub_rect = QRectF(rect.x(), rect.y() + 30, rect.width(), rect.height())
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, "CONFIDENCE")

        painter.end()
