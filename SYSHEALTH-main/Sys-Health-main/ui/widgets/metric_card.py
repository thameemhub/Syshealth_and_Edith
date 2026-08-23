"""
SysHealth+ — MetricCard widget.

A compact dashboard card displaying a single metric with:
  * Title (15 px / weight-500) + status badge (top-right)
  * Large 28 px metric value
  * Supporting subtitle text
  * Inline sparkline at the bottom

Visual spec: #161B22 background, 0.5 px solid #30363D border,
8 px radius, 16 px internal padding.
"""

from __future__ import annotations

__all__ = ["MetricCard"]

import logging
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

import ui.styles as S
from ui.widgets.sparkline import SparklineWidget

log = logging.getLogger(__name__)


class MetricCard(QFrame):
    """Dashboard metric card with sparkline.

    Parameters
    ----------
    title : str
        Metric name shown in the header.
    unit : str
        Suffix appended to the numeric value (e.g. ``"%"``).
    icon : str
        Single-character indicator prefixed to the title.
    parent : QWidget | None
        Optional parent widget.
    """

    _CARD_STYLE = (
        f"background: {S.BG_SURFACE}; "
        f"border-radius: {S.RADIUS_LG}px; "
        f"border: 1px solid {S.BORDER_DEFAULT};"
    )

    def __init__(
        self,
        title: str,
        unit: str = "%",
        icon: str = "●",
        parent: Optional["QFrame"] = None,
    ) -> None:
        super().__init__(parent)
        self.setStyleSheet(self._CARD_STYLE)
        self.setMinimumHeight(150)
        self.unit = unit

        root = QVBoxLayout(self)
        root.setContentsMargins(
            S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG
        )
        root.setSpacing(S.SPACE_XS)

        # ── Header row: icon + title + stretch + badge ──
        header = QHBoxLayout()
        header.setSpacing(S.SPACE_XS)

        dot = QLabel(icon)
        dot.setStyleSheet(
            f"color: {S.ACCENT_PRIMARY}; font-size: 10px; background: transparent; border: none;"
        )
        header.addWidget(dot)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 15px; font-weight: 500; background: transparent; border: none;"
        )
        header.addWidget(title_lbl)
        header.addStretch()

        self.badge = QLabel("Good")
        self._apply_badge_style(S.HEALTHY)
        header.addWidget(self.badge)

        root.addLayout(header)

        # ── Large metric value ──
        self.val_lbl = QLabel("0")
        self.val_lbl.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-family: {S.FONT_MONO_STR}; "
            f"font-size: 28px; font-weight: 700; background: transparent; border: none;"
        )
        root.addWidget(self.val_lbl)

        # ── Supporting subtitle ──
        self.sub_lbl = QLabel("Monitoring…")
        self.sub_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 12px; background: transparent; border: none;"
        )
        root.addWidget(self.sub_lbl)

        # ── Sparkline ──
        self.sparkline = SparklineWidget()
        self.sparkline.setFixedHeight(30)
        root.addWidget(self.sparkline)

    # ── Internal helpers ──

    def _apply_badge_style(self, color: str) -> None:
        self.badge.setStyleSheet(
            f"border: 1px solid {color}; color: {color}; "
            f"border-radius: {S.RADIUS_SM}px; padding: 2px 8px; "
            f"font-family: {S.FONT_SANS_STR}; font-size: 11px; "
            f"font-weight: 600; background: transparent;"
        )

    # ── Public API ──

    def update_value(
        self,
        val: object,
        subtitle: str = "Normal",
        status_color: str = S.HEALTHY,
    ) -> None:
        """Update displayed value, subtitle and badge colour.

        Parameters
        ----------
        val : int | float | str | None
            The metric value to display.
        subtitle : str
            Descriptive line below the metric.
        status_color : str
            Hex colour driving badge state — green for *Good*, anything else
            for *Watch*.
        """
        if val is not None:
            if isinstance(val, (int, float)):
                self.val_lbl.setText(f"{val}{self.unit}")
            else:
                self.val_lbl.setText(str(val))

        self.sub_lbl.setText(subtitle)

        if status_color == S.HEALTHY:
            self.badge.setText("Good")
            self._apply_badge_style(S.HEALTHY)
            self.setStyleSheet(self._CARD_STYLE)
        elif status_color == S.CRITICAL:
            self.badge.setText("Critical")
            self._apply_badge_style(S.CRITICAL)
            self.setStyleSheet(
                f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_LG}px; "
                f"border: 1px solid {S.CRITICAL};"
            )
        else:
            self.badge.setText("Watch")
            self._apply_badge_style(S.ACCENT_WARN)
            self.setStyleSheet(
                f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_LG}px; "
                f"border: 1px solid {S.ACCENT_WARN};"
            )
