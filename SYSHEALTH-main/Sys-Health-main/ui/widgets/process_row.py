"""
SysHealth+ — ProcessRow widget.

Expandable table-style row for the process/app list.  Shows a compact
summary (name, CPU %, RAM %, sparkline) and expands on click to reveal
an explanation text block produced by the explanation engine.
"""

from __future__ import annotations

__all__ = ["ProcessRow"]

import logging
from collections import deque
from typing import Optional, Sequence

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

import ui.styles as S
from ui.widgets.sparkline import SparklineWidget

log = logging.getLogger(__name__)

_SPARKLINE_MAXLEN = 30


class ProcessRow(QFrame):
    """Expandable process information row.

    Signals
    -------
    expanded(str)
        Emitted with the process name when the row is expanded.

    Parameters
    ----------
    process_name : str
        Display name of the process.
    parent : QWidget | None
        Optional parent widget.
    """

    expanded = pyqtSignal(str)

    def __init__(
        self,
        process_name: str,
        parent: Optional[QFrame] = None,
    ) -> None:
        super().__init__(parent)
        self._name = process_name
        self._is_expanded = False

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._base_style = (
            f"background: {S.BG_SURFACE}; "
            f"border-radius: {S.RADIUS_MD}px; "
            f"border: 1px solid {S.BORDER_DEFAULT};"
        )
        self.setStyleSheet(self._base_style)

        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_MD, S.SPACE_SM, S.SPACE_MD, S.SPACE_SM)
        root.setSpacing(0)

        # ── Summary row ──
        summary = QHBoxLayout()
        summary.setSpacing(S.SPACE_MD)

        name_lbl = QLabel(process_name)
        name_lbl.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 13px; font-weight: 600; background: transparent; border: none;"
        )
        name_lbl.setMinimumWidth(140)
        summary.addWidget(name_lbl)

        self.cpu_lbl = QLabel("0%")
        self.cpu_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_MONO_STR}; "
            f"font-size: 12px; background: transparent; border: none;"
        )
        self.cpu_lbl.setFixedWidth(50)
        summary.addWidget(self.cpu_lbl)

        self.ram_lbl = QLabel("0 MB")
        self.ram_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_MONO_STR}; "
            f"font-size: 12px; background: transparent; border: none;"
        )
        self.ram_lbl.setFixedWidth(70)
        summary.addWidget(self.ram_lbl)

        self.sparkline = SparklineWidget(color=S.ACCENT_PRIMARY)
        self.sparkline.setFixedSize(60, 24)
        summary.addWidget(self.sparkline)

        self.chevron = QLabel("▸")
        self.chevron.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-size: 14px; background: transparent; border: none;"
        )
        summary.addWidget(self.chevron)

        root.addLayout(summary)

        # ── Detail panel (hidden by default) ──
        self._detail_frame = QFrame()
        self._detail_frame.setVisible(False)
        self._detail_frame.setStyleSheet(
            f"background: transparent; border: none;"
        )
        detail_lay = QVBoxLayout(self._detail_frame)
        detail_lay.setContentsMargins(0, S.SPACE_SM, 0, 0)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {S.BORDER_DEFAULT};")
        detail_lay.addWidget(sep)

        self.explain_lbl = QLabel("Collecting data…")
        self.explain_lbl.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_SANS_STR}; "
            f"font-size: 12px; padding: {S.SPACE_XS}px 0; background: transparent; border: none;"
        )
        self.explain_lbl.setWordWrap(True)
        detail_lay.addWidget(self.explain_lbl)

        self.tech_lbl = QLabel("")
        self.tech_lbl.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-family: {S.FONT_MONO_STR}; "
            f"font-size: 11px; background: transparent; border: none;"
        )
        self.tech_lbl.setWordWrap(True)
        detail_lay.addWidget(self.tech_lbl)

        root.addWidget(self._detail_frame)

        # Internal sparkline buffer
        self._cpu_history: deque[float] = deque(maxlen=_SPARKLINE_MAXLEN)

    # ── Event ──

    def mousePressEvent(self, event: object) -> None:  # type: ignore[override]
        self.toggle_expand()

    # ── Public API ──

    def toggle_expand(self) -> None:
        """Toggle the detail panel visibility."""
        self._is_expanded = not self._is_expanded
        self._detail_frame.setVisible(self._is_expanded)
        self.chevron.setText("▾" if self._is_expanded else "▸")
        if self._is_expanded:
            self.expanded.emit(self._name)

    def update_metrics(
        self,
        cpu: float,
        ram_mb: float,
        explanation: str = "",
        technical: str = "",
    ) -> None:
        """Update the row's displayed metrics and optional explanation.

        Parameters
        ----------
        cpu : float
            Current CPU usage percentage.
        ram_mb : float
            Current RAM usage in megabytes.
        explanation : str
            Human-readable explanation text for the detail panel.
        technical : str
            Technical detail text for advanced users.
        """
        self.cpu_lbl.setText(f"{cpu:.0f}%")
        self.ram_lbl.setText(f"{ram_mb:.0f} MB")

        self._cpu_history.append(cpu)
        self.sparkline.set_data(list(self._cpu_history))

        if explanation:
            self.explain_lbl.setText(explanation)
        if technical:
            self.tech_lbl.setText(technical)

    def set_sparkline_data(self, data: Sequence[float]) -> None:
        """Set sparkline data directly."""
        self._cpu_history.clear()
        self._cpu_history.extend(data)
        self.sparkline.set_data(list(self._cpu_history))
