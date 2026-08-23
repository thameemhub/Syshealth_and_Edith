"""
SysHealth+ v4.0 — Panel 5: EDITH Console
Real-time view of EDITH's reasoning, action queue, and mode control.
Connects ALL previously-dead EDITH signals (approval_requested, edith_notification).
"""

import logging
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSplitter, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSlot
import ui.styles as S

__all__ = ["EdithConsolePanel"]

logger = logging.getLogger("SysHealth.EdithConsole")


class ReasoningEntry(QFrame):
    """A single entry in the EDITH reasoning feed."""

    def __init__(self, entry_type: str, data: dict, parent=None):
        super().__init__(parent)
        self.entry_type = entry_type
        self._setup_ui(data)

    def _setup_ui(self, data: dict):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        # Type + timestamp header
        header = QHBoxLayout()
        type_colors = {
            "anomaly": S.WARNING,
            "root_cause": S.AI_PURPLE,
            "status": S.ACCENT_PRIMARY,
            "notification": S.ACCENT_PRIMARY,
        }
        color = type_colors.get(self.entry_type, S.TEXT_SECONDARY)

        type_label = QLabel(self.entry_type.upper().replace("_", " "))
        type_label.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {color}; "
            f"letter-spacing: 1px; background: transparent;"
        )
        header.addWidget(type_label)
        header.addStretch()

        ts = time.strftime("%H:%M:%S")
        time_lbl = QLabel(ts)
        time_lbl.setStyleSheet(
            f"font-size: 10px; color: {S.TEXT_MUTED}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        header.addWidget(time_lbl)
        layout.addLayout(header)

        # Content
        content = self._format_content(data)
        content_lbl = QLabel(content)
        content_lbl.setWordWrap(True)
        content_lbl.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_PRIMARY}; "
            f"line-height: 1.4; background: transparent;"
        )
        layout.addWidget(content_lbl)

        self.setStyleSheet(
            f"ReasoningEntry {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-left: 2px solid {color}; "
            f"border-radius: {S.RADIUS_MD}px; }}"
        )

    def _format_content(self, data: dict) -> str:
        if self.entry_type == "anomaly":
            if isinstance(data, list):
                parts = []
                for a in data[:5]:
                    if isinstance(a, dict):
                        name = a.get("process_name", "Unknown")
                        cat = a.get("category", "")
                        conf = a.get("confidence", 0)
                        parts.append(f"• {name}: {cat} (confidence: {conf:.0%})")
                return "\n".join(parts) if parts else "Anomalies detected"
            return str(data)
        elif self.entry_type == "root_cause":
            if isinstance(data, dict):
                hypothesis = data.get("hypothesis", data.get("root_cause", ""))
                recs = data.get("recommendations", [])
                text = f"Hypothesis: {hypothesis}"
                if recs:
                    text += "\nRecommendations: " + "; ".join(str(r) for r in recs[:3])
                return text
            return str(data)
        elif self.entry_type == "status":
            return f"EDITH status changed to: {data}" if isinstance(data, str) else str(data)
        elif self.entry_type == "notification":
            if isinstance(data, tuple) and len(data) == 2:
                return f"{data[0]}: {data[1]}"
            return str(data)
        return str(data)


class ActionCard(QFrame):
    """An action in the action queue (pending/completed)."""

    def __init__(self, action_data: dict, is_pending: bool = False,
                 approve_callback=None, deny_callback=None, parent=None):
        super().__init__(parent)
        self.action_data = action_data
        self._setup_ui(is_pending, approve_callback, deny_callback)

    def _setup_ui(self, is_pending: bool, approve_cb, deny_cb):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        # Header
        header = QHBoxLayout()
        action_type = self.action_data.get("action", self.action_data.get("type", "action"))
        status = "PENDING" if is_pending else "COMPLETED"
        status_color = S.WARNING if is_pending else S.HEALTHY

        status_lbl = QLabel(status)
        status_lbl.setStyleSheet(S.scan_badge_style(status_color))
        status_lbl.setFixedHeight(20)
        header.addWidget(status_lbl)

        type_lbl = QLabel(str(action_type).replace("_", " ").title())
        type_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {S.TEXT_PRIMARY}; background: transparent;"
        )
        header.addWidget(type_lbl)
        header.addStretch()

        ts = self.action_data.get("timestamp", "")
        if ts:
            try:
                if isinstance(ts, (int, float)):
                    ts_str = time.strftime("%H:%M:%S", time.localtime(ts))
                else:
                    ts_str = str(ts)
                time_lbl = QLabel(ts_str)
                time_lbl.setStyleSheet(
                    f"font-size: 10px; color: {S.TEXT_MUTED}; "
                    f"font-family: '{S.FONT_MONO}'; background: transparent;"
                )
                header.addWidget(time_lbl)
            except Exception:
                pass

        layout.addLayout(header)

        # Description
        desc = self.action_data.get("description", self.action_data.get("reason", ""))
        if desc:
            desc_lbl = QLabel(str(desc))
            desc_lbl.setWordWrap(True)
            desc_lbl.setStyleSheet(
                f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
            )
            layout.addWidget(desc_lbl)

        # Target process
        target = self.action_data.get("target", self.action_data.get("process_name", ""))
        if target:
            target_lbl = QLabel(f"Target: {target}")
            target_lbl.setStyleSheet(
                f"font-size: 11px; color: {S.TEXT_MUTED}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
            layout.addWidget(target_lbl)

        # Approve/Deny buttons for pending actions
        if is_pending and (approve_cb or deny_cb):
            btn_row = QHBoxLayout()
            btn_row.addStretch()
            if approve_cb:
                approve_btn = QPushButton("Approve")
                approve_btn.setStyleSheet(
                    f"QPushButton {{ background: {S.HEALTHY}; color: {S.BG_BASE}; "
                    f"border: none; border-radius: {S.RADIUS_SM}px; "
                    f"padding: 4px 16px; font-weight: 600; font-size: 12px; }}"
                )
                approve_btn.clicked.connect(approve_cb)
                btn_row.addWidget(approve_btn)
            if deny_cb:
                deny_btn = QPushButton("Deny")
                deny_btn.setStyleSheet(
                    f"QPushButton {{ background: transparent; color: {S.CRITICAL}; "
                    f"border: 1px solid {S.CRITICAL}; border-radius: {S.RADIUS_SM}px; "
                    f"padding: 4px 16px; font-weight: 600; font-size: 12px; }}"
                )
                deny_btn.clicked.connect(deny_cb)
                btn_row.addWidget(deny_btn)
            layout.addLayout(btn_row)

        border_color = S.WARNING if is_pending else S.BORDER_DEFAULT
        self.setStyleSheet(
            f"ActionCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {border_color}; "
            f"border-radius: {S.RADIUS_MD}px; }}"
        )


class EdithConsolePanel(QWidget):
    """Panel 5: EDITH Console.

    Left pane: active reasoning feed (anomalies, root causes, status changes)
    Right pane: action queue (pending approvals, completed actions)
    Bottom: mode toggle (Autonomous / Approval)

    This panel connects ALL previously-dead EDITH signals:
    - approval_requested (was never connected)
    - edith_notification (was never connected)
    """

    def __init__(self, edith_agent=None, parent=None):
        super().__init__(parent)
        self.edith_agent = edith_agent
        self._reasoning_entries = []
        self._pending_actions = []
        self._completed_actions = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # ── Header ──
        header = QHBoxLayout()
        title = QLabel("EDITH Console")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)

        self.mode_pill = QLabel("AUTONOMOUS")
        self.mode_pill.setStyleSheet(S.scan_badge_style(S.AI_PURPLE))
        header.addWidget(self.mode_pill)

        self.status_pill = QLabel("Active")
        self.status_pill.setStyleSheet(S.badge_style(S.HEALTHY))
        header.addWidget(self.status_pill)

        header.addStretch()
        layout.addLayout(header)

        # ── Splitter: Left (reasoning) | Right (actions) ──
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(
            f"QSplitter::handle {{ background: {S.BORDER_DEFAULT}; width: 1px; }}"
        )

        # ── Left pane: Reasoning Feed ──
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, S.SPACE_SM, 0)
        left_layout.setSpacing(S.SPACE_SM)

        left_title = QLabel("ACTIVE REASONING")
        left_title.setStyleSheet(S.overline_style())
        left_layout.addWidget(left_title)

        self.reasoning_scroll = QScrollArea()
        self.reasoning_scroll.setWidgetResizable(True)
        self.reasoning_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.reasoning_scroll.setStyleSheet("background: transparent; border: none;")

        self.reasoning_container = QWidget()
        self.reasoning_layout = QVBoxLayout(self.reasoning_container)
        self.reasoning_layout.setContentsMargins(0, 0, 0, 0)
        self.reasoning_layout.setSpacing(S.SPACE_XS)

        # Empty state
        self.reasoning_empty = QLabel("Waiting for EDITH activity...")
        self.reasoning_empty.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_MUTED}; padding: 20px; background: transparent;"
        )
        self.reasoning_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.reasoning_layout.addWidget(self.reasoning_empty)
        self.reasoning_layout.addStretch()
        self.reasoning_scroll.setWidget(self.reasoning_container)
        left_layout.addWidget(self.reasoning_scroll, 1)

        splitter.addWidget(left_widget)

        # ── Right pane: Action Queue ──
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(S.SPACE_SM, 0, 0, 0)
        right_layout.setSpacing(S.SPACE_SM)

        right_title = QLabel("ACTION QUEUE")
        right_title.setStyleSheet(S.overline_style())
        right_layout.addWidget(right_title)

        self.actions_scroll = QScrollArea()
        self.actions_scroll.setWidgetResizable(True)
        self.actions_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.actions_scroll.setStyleSheet("background: transparent; border: none;")

        self.actions_container = QWidget()
        self.actions_layout = QVBoxLayout(self.actions_container)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(S.SPACE_XS)

        self.actions_empty = QLabel("No actions in queue.")
        self.actions_empty.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_MUTED}; padding: 20px; background: transparent;"
        )
        self.actions_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.actions_layout.addWidget(self.actions_empty)
        self.actions_layout.addStretch()
        self.actions_scroll.setWidget(self.actions_container)
        right_layout.addWidget(self.actions_scroll, 1)

        splitter.addWidget(right_widget)
        splitter.setSizes([500, 400])

        layout.addWidget(splitter, 1)

        # ── Bottom: Mode Toggle ──
        mode_bar = QHBoxLayout()
        mode_bar.addStretch()

        mode_label = QLabel("EDITH Mode:")
        mode_label.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        mode_bar.addWidget(mode_label)

        self.auto_btn = QPushButton("Autonomous")
        self.auto_btn.setProperty("active", True)
        self.auto_btn.setStyleSheet(S.segmented_control_style(True))
        self.auto_btn.setFixedHeight(32)
        self.auto_btn.clicked.connect(lambda: self._set_mode("autonomous"))
        mode_bar.addWidget(self.auto_btn)

        self.approval_btn = QPushButton("Approval Required")
        self.approval_btn.setStyleSheet(S.segmented_control_style(False))
        self.approval_btn.setFixedHeight(32)
        self.approval_btn.clicked.connect(lambda: self._set_mode("hybrid"))
        mode_bar.addWidget(self.approval_btn)

        mode_bar.addStretch()
        layout.addLayout(mode_bar)

    def _set_mode(self, mode: str):
        """Toggle EDITH operating mode."""
        is_auto = mode == "autonomous"
        self.auto_btn.setStyleSheet(S.segmented_control_style(is_auto))
        self.approval_btn.setStyleSheet(S.segmented_control_style(not is_auto))
        self.mode_pill.setText("AUTONOMOUS" if is_auto else "APPROVAL MODE")

        if self.edith_agent and hasattr(self.edith_agent, "set_mode"):
            try:
                self.edith_agent.set_mode(mode)
            except Exception as e:
                logger.warning(f"Failed to set EDITH mode: {e}")

    def _add_reasoning_entry(self, entry_type: str, data):
        """Add an entry to the reasoning feed."""
        self.reasoning_empty.setVisible(False)
        entry = ReasoningEntry(entry_type, data)
        # Insert at top (most recent first)
        self.reasoning_layout.insertWidget(0, entry)
        self._reasoning_entries.append(entry)
        # Keep max 50 entries
        if len(self._reasoning_entries) > 50:
            old = self._reasoning_entries.pop(0)
            self.reasoning_layout.removeWidget(old)
            old.deleteLater()

    def _refresh_actions(self):
        """Rebuild the action queue display."""
        # Clear existing
        while self.actions_layout.count() > 1:  # Keep stretch
            item = self.actions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        has_items = bool(self._pending_actions) or bool(self._completed_actions)
        self.actions_empty.setVisible(not has_items)

        # Pending first
        for action_data in self._pending_actions:
            card = ActionCard(action_data, is_pending=True)
            self.actions_layout.insertWidget(self.actions_layout.count() - 1, card)

        # Then completed (most recent first, max 20)
        for action_data in reversed(self._completed_actions[-20:]):
            card = ActionCard(action_data, is_pending=False)
            self.actions_layout.insertWidget(self.actions_layout.count() - 1, card)

    # ══════════════════════════════════════════════════════════════════
    # SIGNAL SLOTS — these fix the dead signal wiring
    # ══════════════════════════════════════════════════════════════════

    def on_anomaly_detected(self, anomalies):
        """Connected to edith_agent.anomaly_detected signal."""
        self._add_reasoning_entry("anomaly", anomalies)

    @pyqtSlot(dict)
    def on_root_cause(self, root_cause_data: dict):
        """Connected to edith_agent.root_cause_ready signal."""
        self._add_reasoning_entry("root_cause", root_cause_data)

    @pyqtSlot(dict)
    def on_approval_request(self, request_data: dict):
        """Connected to edith_agent.approval_requested signal.
        THIS WAS PREVIOUSLY A DEAD SIGNAL — now connected.
        """
        self._pending_actions.append(request_data)
        self._add_reasoning_entry("notification", {
            "type": "approval_needed",
            "message": f"EDITH requests approval: {request_data.get('action', 'unknown action')}"
        })
        self._refresh_actions()

    @pyqtSlot(dict)
    def on_action_taken(self, action_data: dict):
        """Connected to edith_agent.action_taken signal."""
        self._completed_actions.append(action_data)
        # Remove from pending if it was there
        target = action_data.get("target", "")
        self._pending_actions = [
            p for p in self._pending_actions
            if p.get("target", "") != target
        ]
        self._refresh_actions()

    @pyqtSlot(str, str)
    def on_notification(self, title: str, message: str):
        """Connected to edith_agent.edith_notification signal.
        THIS WAS PREVIOUSLY A DEAD SIGNAL — now connected.
        """
        self._add_reasoning_entry("notification", (title, message))

    @pyqtSlot(str)
    def on_status_changed(self, status: str):
        """Connected to edith_agent.status_changed signal."""
        self.status_pill.setText(status.title())
        if status.lower() in ("active", "running", "monitoring"):
            self.status_pill.setStyleSheet(S.badge_style(S.HEALTHY))
        elif status.lower() in ("paused", "idle"):
            self.status_pill.setStyleSheet(S.badge_style(S.TEXT_MUTED))
        else:
            self.status_pill.setStyleSheet(S.badge_style(S.WARNING))
        self._add_reasoning_entry("status", status)
