"""
SysHealth+ — ForensicScoreRing widget.

QPainter donut-arc visualisation for forensic scan results.
Fill colour is derived from the score tier:

  ========  ============
  Score     Colour
  ========  ============
  ≥ 80      SCAN_OK
  ≥ 60      SCAN_WARN
  < 60      SCAN_RISK
  ========  ============

The arc animates from 0 → target on the first render using a QTimer-
driven interpolation (no asyncio).
"""

from __future__ import annotations

__all__ = ["ForensicScoreRing"]

import logging
from typing import Optional

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

import ui.styles as S

log = logging.getLogger(__name__)

_ARC_WIDTH = 10
_ANIM_INTERVAL_MS = 16  # ~60 fps
_ANIM_STEP = 2.0        # degrees per tick


class ForensicScoreRing(QWidget):
    """Donut arc showing a forensic scan score 0–100.

    Parameters
    ----------
    size : int
        Widget width and height in pixels.
    parent : QWidget | None
        Optional parent widget.
    """

    def __init__(
        self,
        size: int = 120,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

        self._target_score: float = 0.0
        self._display_score: float = 0.0
        self._current_angle: float = 0.0
        self._target_angle: float = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    # ── Public API ──

    def set_score(self, score: float) -> None:
        """Set the target score (0–100) and start the fill animation.

        Parameters
        ----------
        score : float
            Forensic score between 0 and 100.
        """
        self._target_score = max(0.0, min(100.0, float(score)))
        self._target_angle = (self._target_score / 100.0) * 360.0
        self._current_angle = 0.0
        self._display_score = 0.0
        if not self._timer.isActive():
            self._timer.start(_ANIM_INTERVAL_MS)

    # ── Private ──

    def _tick(self) -> None:
        if self._current_angle < self._target_angle:
            self._current_angle = min(
                self._current_angle + _ANIM_STEP,
                self._target_angle,
            )
            self._display_score = (self._current_angle / 360.0) * 100.0
            self.update()
        else:
            self._display_score = self._target_score
            self._timer.stop()
            self.update()

    def _tier_color(self) -> str:
        if self._target_score >= 80.0:
            return S.SCAN_OK
        if self._target_score >= 60.0:
            return S.SCAN_WARN
        return S.SCAN_RISK

    # ── Paint ──

    def paintEvent(self, event: object) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        size = min(self.width(), self.height())
        margin = _ARC_WIDTH / 2 + 2
        rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)

        # Background track
        track_pen = QPen(QColor(S.BORDER_DEFAULT), _ARC_WIDTH)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        # Foreground arc (Qt uses 1/16th-degree units, 90° = 12 o'clock)
        if self._current_angle > 0:
            fg_pen = QPen(QColor(self._tier_color()), _ARC_WIDTH)
            fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(fg_pen)
            start = 90 * 16  # 12 o'clock
            span = -int(self._current_angle * 16)
            painter.drawArc(rect, start, span)

        # Centre text
        painter.setPen(QColor(S.TEXT_PRIMARY))
        font = QFont(S.FONT_MONO_STR.split(",")[0].strip('" '), 18)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            f"{self._display_score:.0f}",
        )

        painter.end()
