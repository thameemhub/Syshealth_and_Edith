"""
SysHealth+ v4.0 — Panel 9: AI Chat Assistant
Context-aware conversational interface with EDITH integration.
All LLM calls run in ChatWorker(QThread) — never blocks the UI.
"""

import logging
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QScrollArea, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QFont
import ui.styles as S

__all__ = ["ChatPanel"]

logger = logging.getLogger("SysHealth.ChatPanel")


class ChatBubble(QFrame):
    """A single message bubble in the chat interface."""

    def __init__(self, text: str, role: str = "user", parent=None):
        super().__init__(parent)
        self.role = role
        self._setup_ui(text)

    def _setup_ui(self, text: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)

        # Role label
        role_label = QLabel("You" if self.role == "user" else "EDITH")
        role_label.setStyleSheet(
            f"font-size: 11px; font-weight: 700; "
            f"color: {S.TEXT_SECONDARY if self.role == 'user' else S.AI_PURPLE}; "
            f"letter-spacing: 0.5px; text-transform: uppercase; background: transparent;"
        )
        layout.addWidget(role_label)

        # Message text
        msg_label = QLabel(text)
        msg_label.setWordWrap(True)
        msg_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        font = S.FONT_FAMILY if self.role == "user" else S.FONT_FAMILY
        msg_label.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_PRIMARY}; "
            f"font-family: '{font}'; line-height: 1.5; background: transparent;"
        )
        layout.addWidget(msg_label)

        # Bubble styling
        if self.role == "user":
            bg = S.BG_ELEVATED
            border = S.BORDER_DEFAULT
        else:
            bg = S.BG_SURFACE
            border = S.AI_PURPLE + "40"  # 25% opacity purple border
        self.setStyleSheet(
            f"ChatBubble {{ background: {bg}; border: 1px solid {border}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )


class ThinkingIndicator(QFrame):
    """Animated 'Thinking...' indicator shown while EDITH is processing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dots = 0
        self._setup_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(400)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        self._label = QLabel("⬤ EDITH is thinking")
        self._label.setStyleSheet(
            f"font-size: 12px; color: {S.AI_PURPLE}; font-weight: 500; background: transparent;"
        )
        layout.addWidget(self._label)
        layout.addStretch()
        self.setStyleSheet(
            f"ThinkingIndicator {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.AI_PURPLE}40; border-radius: {S.RADIUS_MD}px; }}"
        )

    def _animate(self):
        self._dots = (self._dots + 1) % 4
        dots = "." * self._dots
        self._label.setText(f"⬤ EDITH is thinking{dots}")


class ChatPanel(QWidget):
    """Panel 9: AI Chat Assistant.

    Uses ChatWorker (QThread) for non-blocking LLM calls.
    Context is injected from HotBuffer before every query.
    """

    def __init__(self, chatbot=None, buffer=None, edith_agent=None,
                 alert_engine=None, parent=None):
        super().__init__(parent)
        self.chatbot = chatbot
        self.buffer = buffer
        self.edith_agent = edith_agent
        self.alert_engine = alert_engine
        self._chat_history = []
        self._worker = None
        self._thinking_widget = None
        self._forensic_context = None  # Injected after scan
        self._recent_anomalies = []
        self._recent_actions = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(0)

        # ── Header ──
        header = QHBoxLayout()
        title = QLabel("AI Chat Assistant")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)

        # EDITH badge
        edith_badge = QLabel("EDITH-Powered")
        edith_badge.setStyleSheet(S.scan_badge_style(S.AI_PURPLE))
        header.addWidget(edith_badge)

        header.addStretch()

        self.clear_btn = QPushButton("Clear Chat")
        self.clear_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {S.TEXT_SECONDARY}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; border-radius: {S.RADIUS_SM}px; "
            f"padding: 4px 12px; font-size: 12px; }} "
            f"QPushButton:hover {{ color: {S.TEXT_PRIMARY}; border-color: {S.ACCENT_PRIMARY}; }}"
        )
        self.clear_btn.clicked.connect(self._clear_chat)
        header.addWidget(self.clear_btn)

        layout.addLayout(header)
        layout.addSpacing(S.SPACE_MD)

        # ── Chat scroll area ──
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        self.chat_container = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(0, 0, 0, 0)
        self.chat_layout.setSpacing(S.SPACE_SM)
        self.chat_layout.addStretch()
        self.scroll.setWidget(self.chat_container)

        layout.addWidget(self.scroll, 1)
        layout.addSpacing(S.SPACE_MD)

        # ── Input area ──
        input_frame = QFrame()
        input_frame.setStyleSheet(
            f"QFrame {{ background: {S.BG_SURFACE}; border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        input_layout = QHBoxLayout(input_frame)
        input_layout.setContentsMargins(12, 8, 8, 8)
        input_layout.setSpacing(8)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Ask EDITH anything about your system...")
        self.input_field.setStyleSheet(
            f"QLineEdit {{ background: transparent; border: none; color: {S.TEXT_PRIMARY}; "
            f"font-size: 14px; font-family: '{S.FONT_FAMILY}'; padding: 4px 0; }}"
        )
        self.input_field.returnPressed.connect(self._on_submit)
        input_layout.addWidget(self.input_field, 1)

        self.send_btn = QPushButton("Send")
        self.send_btn.setStyleSheet(
            f"QPushButton {{ background: {S.ACCENT_PRIMARY}; color: {S.BG_BASE}; "
            f"border: none; border-radius: {S.RADIUS_MD}px; padding: 8px 20px; "
            f"font-weight: 600; font-size: 13px; }} "
            f"QPushButton:hover {{ background: #58a6ff; }}"
        )
        self.send_btn.clicked.connect(self._on_submit)
        input_layout.addWidget(self.send_btn)

        layout.addWidget(input_frame)

        # ── Add welcome message ──
        self._add_assistant_message(
            "I'm EDITH, your system intelligence assistant. I have real-time access "
            "to your system's telemetry, process data, and health metrics. Ask me "
            "anything about your system's performance, health, or recommendations."
        )

    def _on_submit(self):
        """Handle user message submission."""
        text = self.input_field.text().strip()
        if not text:
            return
        if self._worker is not None:
            return  # Already processing

        self.input_field.clear()
        self._add_user_message(text)
        self._show_thinking()

        # Build context from live data
        context = self._build_context()

        # Launch worker thread
        try:
            from ui.workers.chat_worker import ChatWorker
            self._worker = ChatWorker(self.chatbot, text, context)
            self._worker.response_ready.connect(self._on_response)
            self._worker.error_occurred.connect(self._on_error)
            self._worker.finished.connect(self._on_worker_done)
            self._worker.start()
        except ImportError:
            # Fallback: if ChatWorker not yet available, show error
            self._hide_thinking()
            self._add_assistant_message(
                "Chat worker is not available yet. This will be fixed shortly."
            )
            self._worker = None

    def _build_context(self) -> dict:
        """Build context dict from live system data for EDITH."""
        context = {}
        if self.buffer:
            latest = self.buffer.get_all_latest()
            context["os_snapshot"] = {
                "cpu_percent": latest.get("cpu_load", 0),
                "ram_used_gb": latest.get("ram_used_gb", 0),
                "ram_total_gb": latest.get("ram_total_gb", 0),
                "gpu_percent": latest.get("gpu_load", 0),
                "cpu_temp": latest.get("cpu_temp"),
                "sii_score": latest.get("sii", 0),
            }
        if self._recent_anomalies:
            context["edith_detections"] = self._recent_anomalies[-3:]
        if self._recent_actions:
            context["recent_events"] = self._recent_actions[-3:]
        if self._forensic_context:
            context["forensic_report"] = self._forensic_context
        return context

    @pyqtSlot(str)
    def _on_response(self, response: str):
        """Handle LLM response from worker."""
        self._hide_thinking()
        self._add_assistant_message(response)

    @pyqtSlot(str)
    def _on_error(self, error_msg: str):
        """Handle worker error."""
        self._hide_thinking()
        self._add_assistant_message(
            f"I encountered an issue: {error_msg}. "
            "Please check your API key in Settings or try again."
        )

    def _on_worker_done(self):
        """Clean up worker reference."""
        self._worker = None

    def _add_user_message(self, text: str):
        """Add a user message bubble to the chat."""
        bubble = ChatBubble(text, role="user")
        # Insert before the stretch at the end
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, bubble)
        self._chat_history.append({"role": "user", "content": text})
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _add_assistant_message(self, text: str):
        """Add an assistant message bubble to the chat."""
        bubble = ChatBubble(text, role="assistant")
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, bubble)
        self._chat_history.append({"role": "assistant", "content": text})
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _show_thinking(self):
        """Show the thinking indicator."""
        self._thinking_widget = ThinkingIndicator()
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, self._thinking_widget)
        self.send_btn.setEnabled(False)
        self.send_btn.setText("...")
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _hide_thinking(self):
        """Remove the thinking indicator."""
        if self._thinking_widget:
            self.chat_layout.removeWidget(self._thinking_widget)
            self._thinking_widget.deleteLater()
            self._thinking_widget = None
        self.send_btn.setEnabled(True)
        self.send_btn.setText("Send")

    def _clear_chat(self):
        """Clear all messages from the chat."""
        while self.chat_layout.count() > 1:  # Keep the stretch
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._chat_history.clear()
        self._add_assistant_message(
            "Chat cleared. I still have access to your live system data — ask me anything."
        )

    def _scroll_to_bottom(self):
        """Scroll chat to the most recent message."""
        sb = self.scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ── Signal slots for EDITH integration ──

    def on_anomaly_detected(self, anomalies):
        """Receive anomaly data to include in chat context."""
        self._recent_anomalies = anomalies

    def on_action_taken(self, action: dict):
        """Receive action data to include in chat context."""
        self._recent_actions.append(action)
        if len(self._recent_actions) > 10:
            self._recent_actions = self._recent_actions[-10:]

    def inject_forensic_context(self, report: dict):
        """Inject forensic report data for report-aware chat."""
        self._forensic_context = {
            "verdict": report.get("verdict", {}).get("verdict", ""),
            "sii_score": report.get("sii_score", 0),
            "findings_count": len(report.get("stages", {})),
        }
