"""
SysHealth+ v4.0 — Panel 7: Recovery Timeline
24h log of EDITH actions with filtering and export.
"""

import logging
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame
)
from PyQt6.QtCore import Qt, pyqtSlot
import ui.styles as S

__all__ = ["RecoveryPanel"]

logger = logging.getLogger("SysHealth.Recovery")


class ActionEntry(QFrame):
    """A single action entry in the recovery timeline."""

    def __init__(self, action_data: dict, parent=None):
        super().__init__(parent)
        self._setup_ui(action_data)

    def _setup_ui(self, data: dict):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(S.SPACE_MD, S.SPACE_SM, S.SPACE_MD, S.SPACE_SM)
        layout.setSpacing(S.SPACE_MD)

        # Timestamp
        ts = data.get("timestamp", time.time())
        if isinstance(ts, (int, float)):
            if ts > 1e12:
                ts = ts / 1000
            ts_str = time.strftime("%H:%M:%S", time.localtime(ts))
        else:
            ts_str = str(ts)

        time_lbl = QLabel(ts_str)
        time_lbl.setFixedWidth(70)
        time_lbl.setStyleSheet(
            f"font-size: 11px; color: {S.TEXT_MUTED}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        layout.addWidget(time_lbl)

        # Action type badge
        action_type = data.get("action", data.get("type", "action"))
        outcome = data.get("outcome", data.get("result", ""))
        outcome_color = S.HEALTHY if outcome in ("success", "completed") else S.WARNING
        badge = QLabel(str(action_type).replace("_", " ").upper()[:20])
        badge.setStyleSheet(S.scan_badge_style(outcome_color))
        badge.setFixedHeight(20)
        layout.addWidget(badge)

        # Target + description
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        target = data.get("target", data.get("process_name", ""))
        if target:
            target_lbl = QLabel(str(target))
            target_lbl.setStyleSheet(
                f"font-size: 12px; font-weight: 600; color: {S.TEXT_PRIMARY}; background: transparent;"
            )
            info_layout.addWidget(target_lbl)

        desc = data.get("description", data.get("reason", ""))
        if desc:
            desc_lbl = QLabel(str(desc))
            desc_lbl.setWordWrap(True)
            desc_lbl.setStyleSheet(
                f"font-size: 11px; color: {S.TEXT_SECONDARY}; background: transparent;"
            )
            info_layout.addWidget(desc_lbl)

        layout.addLayout(info_layout, 1)

        self.setStyleSheet(
            f"ActionEntry {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_MD}px; }}"
        )


class RecoveryPanel(QWidget):
    """Panel 7: Recovery Timeline.

    Shows 24h log of EDITH actions with type filtering and export.
    """

    def __init__(self, db=None, parent=None):
        super().__init__(parent)
        self.db = db
        self._actions = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # Header
        header = QHBoxLayout()
        title = QLabel("Recovery Timeline")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)

        self.count_lbl = QLabel("0 actions")
        self.count_lbl.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        header.addWidget(self.count_lbl)
        header.addStretch()

        export_btn = QPushButton("Export Log")
        export_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {S.TEXT_SECONDARY}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; border-radius: {S.RADIUS_SM}px; "
            f"padding: 4px 12px; font-size: 12px; }} "
            f"QPushButton:hover {{ color: {S.TEXT_PRIMARY}; border-color: {S.ACCENT_PRIMARY}; }}"
        )
        header.addWidget(export_btn)
        layout.addLayout(header)

        # Timeline
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.timeline_container = QWidget()
        self.timeline_layout = QVBoxLayout(self.timeline_container)
        self.timeline_layout.setContentsMargins(0, 0, 0, 0)
        self.timeline_layout.setSpacing(S.SPACE_XS)

        self.empty_lbl = QLabel("No recovery actions recorded yet.")
        self.empty_lbl.setStyleSheet(
            f"font-size: 14px; color: {S.TEXT_MUTED}; padding: 40px; background: transparent;"
        )
        self.empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timeline_layout.addWidget(self.empty_lbl)
        self.timeline_layout.addStretch()

        scroll.setWidget(self.timeline_container)
        layout.addWidget(scroll, 1)

    @pyqtSlot(dict)
    def on_action_taken(self, action_data: dict):
        """Connected to edith_agent.action_taken signal."""
        if "timestamp" not in action_data:
            action_data["timestamp"] = time.time()
        self._actions.insert(0, action_data)
        # Keep max 100
        self._actions = self._actions[:100]
        self._refresh()

    def _refresh(self):
        self.empty_lbl.setVisible(len(self._actions) == 0)
        # Clear existing entries (not the empty label and stretch)
        while self.timeline_layout.count() > 2:
            item = self.timeline_layout.takeAt(0)
            if item.widget() and item.widget() != self.empty_lbl:
                item.widget().deleteLater()

        for action in self._actions[:50]:
            entry = ActionEntry(action)
            self.timeline_layout.insertWidget(
                self.timeline_layout.count() - 1, entry
            )
        self.count_lbl.setText(f"{len(self._actions)} actions")
