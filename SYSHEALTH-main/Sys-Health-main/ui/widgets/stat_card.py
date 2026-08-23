"""
SysHealth+ v4.0 — StatCard Widget
Large overview stat card: 28px metric, label, trend arrow.
"""

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt
import ui.styles as S

__all__ = ["StatCard"]


class StatCard(QFrame):
    """Large stat card for Command Overview panel.

    Shows: overline label, 28px primary metric, optional trend indicator.
    """

    def __init__(self, label: str, value: str = "--", trend: str = "",
                 color: str = S.TEXT_PRIMARY, parent=None):
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.setStyleSheet(
            f"QFrame#StatCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; padding: {S.SPACE_LG}px; }}"
        )
        self.setMinimumHeight(100)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_LG, S.SPACE_LG, S.SPACE_LG, S.SPACE_LG)
        layout.setSpacing(S.SPACE_XS)

        # Overline label
        self.label_widget = QLabel(label.upper())
        self.label_widget.setStyleSheet(S.overline_style())
        layout.addWidget(self.label_widget)

        # Value row
        val_row = QHBoxLayout()
        val_row.setSpacing(S.SPACE_SM)

        self.value_widget = QLabel(value)
        self.value_widget.setStyleSheet(
            f"font-size: {S.FONT_SIZE_H1}px; font-weight: 700; color: {color}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        val_row.addWidget(self.value_widget)

        self.trend_widget = QLabel(trend)
        self.trend_widget.setStyleSheet(
            f"font-size: 16px; color: {S.TEXT_MUTED}; background: transparent;"
        )
        val_row.addWidget(self.trend_widget, alignment=Qt.AlignmentFlag.AlignBottom)
        val_row.addStretch()

        layout.addLayout(val_row)
        layout.addStretch()

    def set_value(self, value: str, color: str = None, trend: str = None):
        """Update the displayed value and optionally color/trend."""
        self.value_widget.setText(value)
        if color:
            self.value_widget.setStyleSheet(
                f"font-size: {S.FONT_SIZE_H1}px; font-weight: 700; color: {color}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
        if trend is not None:
            self.trend_widget.setText(trend)
            trend_color = S.HEALTHY if "↑" in trend else (S.CRITICAL if "↓" in trend else S.TEXT_MUTED)
            self.trend_widget.setStyleSheet(
                f"font-size: 16px; color: {trend_color}; background: transparent;"
            )
