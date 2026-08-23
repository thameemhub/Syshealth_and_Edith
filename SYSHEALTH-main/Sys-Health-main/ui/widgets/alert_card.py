"""
SysHealth+ — AlertCard widget.

Severity-coded alert notification card with:
  * 3 px coloured left border (green / amber / red)
  * Severity badge + timestamp
  * Trigger text describing the alert
  * Optional trend badge
  * Dismiss button
"""

from __future__ import annotations

__all__ = ["AlertCard"]

import logging
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

import ui.styles as S

log = logging.getLogger(__name__)

# Severity → left-border colour
_SEVERITY_COLORS: dict[str, str] = {
    "healthy":  S.HEALTHY,
    "warning":  S.ACCENT_WARN,
    "critical": S.CRITICAL,
    "info":     S.ACCENT_PRIMARY,
}


class AlertCard(QFrame):
    """Dismissable alert notification card.

    Signals
    -------
    dismissed(str)
        Emitted with the ``alert_id`` when the user clicks dismiss.

    Parameters
    ----------
    alert_id : str
        Unique identifier for this alert.
    severity : str
        One of ``"healthy"``, ``"warning"``, ``"critical"``, ``"info"``.
    title : str
        Brief headline.
    description : str
        Longer trigger description.
    timestamp : str
        Human-readable time string.
    trend : str | None
        Optional trend badge text (e.g. ``"↑ 12%"``).
    parent : QWidget | None
        Optional parent widget.
    """

    dismissed = pyqtSignal(str)

    def __init__(
        self,
        alert_id: str,
        severity: str,
        title: str,
        description: str,
        timestamp: str = "",
        trend: Optional[str] = None,
        parent: Optional[QFrame] = None,
    ) -> None:
        super().__init__(parent)
        self._alert_id = alert_id

        border_color = _SEVERITY_COLORS.get(severity.lower(), S.ACCENT_PRIMARY)

        # Card styling — 3 px left border for severity coding
        self.setStyleSheet(
            f"AlertCard {{ background: {S.BG_SURFACE}; "
            f"border-radius: {S.RADIUS_MD}px; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-left: 3px solid {border_color}; }}"
        )
        self.setObjectName("AlertCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_MD, S.SPACE_SM, S.SPACE_MD, S.SPACE_SM)
        root.setSpacing(S.SPACE_XS)

        # ── Top row: severity badge + timestamp + dismiss ──
        top = QHBoxLayout()
        top.setSpacing(S.SPACE_SM)

        sev_badge = QLabel(severity.upper())
        sev_badge.setStyleSheet(
            f"color: {border_color}; background: transparent; "
            f"font-family: {S.FONT_SANS_STR}; font-size: 10px; "
            f"font-weight: 700; letter-spacing: 0.5px; border: none;"
        )
        top.addWidget(sev_badge)

        if timestamp:
            ts_lbl = QLabel(timestamp)
            ts_lbl.setStyleSheet(
                f"color: {S.TEXT_MUTED}; font-family: {S.FONT_MONO_STR}; "
                f"font-size: 10px; background: transparent; border: none;"
            )
            top.addWidget(ts_lbl)

        top.addStretch()

        if trend:
            trend_badge = QLabel(trend)
            trend_badge.setStyleSheet(
                f"color: {border_color}; background: transparent; "
                f"border: 1px solid {border_color}; border-radius: {S.RADIUS_SM}px; "
                f"padding: 1px 6px; font-family: {S.FONT_MONO_STR}; "
                f"font-size: 10px; font-weight: 600;"
            )
            top.addWidget(trend_badge)

        dismiss_btn = QPushButton("✕")
        dismiss_btn.setFixedSize(20, 20)
        dismiss_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        dismiss_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {S.TEXT_MUTED}; "
            f"border: none; font-size: 12px; font-weight: bold; }} "
            f"QPushButton:hover {{ color: {S.TEXT_PRIMARY}; }}"
        )
        dismiss_btn.clicked.connect(self._on_dismiss)
        top.addWidget(dismiss_btn)

        root.addLayout(top)

        # ── Title ──
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 14px; font-weight: 600; background: transparent; border: none;"
        )
        title_lbl.setWordWrap(True)
        root.addWidget(title_lbl)

        # ── Description ──
        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 12px; background: transparent; border: none;"
        )
        desc_lbl.setWordWrap(True)
        root.addWidget(desc_lbl)

    # ── Private ──

    def _on_dismiss(self) -> None:
        self.dismissed.emit(self._alert_id)
        self.hide()
        log.info("Alert dismissed: %s", self._alert_id)
