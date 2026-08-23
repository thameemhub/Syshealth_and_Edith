"""
SysHealth+ v4.0 -- Chat Widget
EDITH AI Mission Control Aesthetics
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QLineEdit, QScrollArea, QFrame)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QPointF
from PyQt6.QtGui import QFont, QColor, QPainter, QBrush, QPen
import ui.styles as S
from ui.icons import ICON_SEND
from ui.animations import AnimationHelper

class PulsingDot(QWidget):
    """Animated pulsing dot for AI status."""
    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self._color = QColor(color)
        self._radius = 3.0
        self._alpha = 255
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pulse)
        self._pulse_up = False

    def start(self):
        self._timer.start(50)

    def stop(self):
        self._timer.stop()
        self._radius = 3.0
        self._alpha = 255
        self.update()

    def _pulse(self):
        if self._pulse_up:
            self._radius += 0.2
            self._alpha -= 10
            if self._radius >= 6.0: self._pulse_up = False
        else:
            self._radius -= 0.2
            self._alpha += 10
            if self._radius <= 3.0: self._pulse_up = True
        self._alpha = max(0, min(255, self._alpha))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(self._color)
        c.setAlpha(self._alpha)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(c))
        p.drawEllipse(QPointF(8, 8), self._radius, self._radius)
        p.end()

class ChatWidget(QFrame):
    command_submitted = pyqtSignal(str)
    mode_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._online = False
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {S.BG_PANEL};
                border-radius: 8px;
            }}
        """)
        self._setup_ui()

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        # Header
        header = QHBoxLayout()
        header.setSpacing(8)
        self._dot = PulsingDot(S.ACCENT_SUCCESS)
        header.addWidget(self._dot)
        
        title = QLabel("EDITH AI")
        font_title = QFont("IBM Plex Sans", 11)
        font_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        title.setFont(font_title)
        title.setStyleSheet(f"color: {S.TEXT_PRIMARY}; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()

        self._mode_btn = QPushButton("OFFLINE")
        self._mode_btn.setCheckable(True)
        self._mode_btn.setFixedSize(80, 24)
        self._mode_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {S.BORDER_SUBTLE};
                color: {S.TEXT_SECONDARY};
                font-family: {S.FONT_SANS_STR};
                font-size: 10px;
                border-radius: 4px;
            }}
            QPushButton:checked {{
                border-color: {S.ACCENT_SUCCESS};
                color: {S.ACCENT_SUCCESS};
            }}
        """)
        self._mode_btn.clicked.connect(self._toggle_mode)
        header.addWidget(self._mode_btn)
        lay.addLayout(header)

        # Message Area
        self._msg_scroll = QScrollArea()
        self._msg_scroll.setWidgetResizable(True)
        self._msg_scroll.setStyleSheet("background: transparent; border: none;")
        self._msg_container = QWidget()
        self._msg_layout = QVBoxLayout(self._msg_container)
        self._msg_layout.setContentsMargins(0, 0, 0, 0)
        self._msg_layout.setSpacing(8)
        self._msg_layout.addStretch()
        self._msg_scroll.setWidget(self._msg_container)
        lay.addWidget(self._msg_scroll, 1)

        # Input Area
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        
        self._input = QLineEdit()
        self._input.setPlaceholderText("Command EDITH...")
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {S.BG_BASE};
                border: none;
                border-bottom: 1px solid {S.BORDER_SUBTLE};
                color: {S.TEXT_PRIMARY};
                font-family: {S.FONT_SANS_STR};
                font-size: 13px;
                padding: 8px 12px;
                border-radius: 4px;
            }}
            QLineEdit:focus {{
                border-bottom: 2px solid {S.ACCENT_PRIMARY};
            }}
        """)
        self._input.returnPressed.connect(self._send)
        input_row.addWidget(self._input, 1)

        send_btn = QPushButton(ICON_SEND)
        send_btn.setFixedSize(36, 36)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {S.ACCENT_PRIMARY};
                color: {S.BG_BASE};
                border: none;
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #FCD34D;
            }}
        """)
        send_btn.clicked.connect(self._send)
        input_row.addWidget(send_btn)
        lay.addLayout(input_row)

    def _toggle_mode(self):
        self._online = self._mode_btn.isChecked()
        if self._online:
            self._mode_btn.setText("ONLINE")
            self._dot.start()
        else:
            self._mode_btn.setText("OFFLINE")
            self._dot.stop()
        self.mode_toggled.emit(self._online)

    def _send(self):
        text = self._input.text().strip()
        if not text: return
        self._input.clear()
        self._add_bubble(text, is_user=True)
        self.command_submitted.emit(text)

    def add_system_message(self, text: str):
        self._add_bubble(text, is_user=False)

    def _add_bubble(self, text: str, is_user: bool):
        bubble_row = QHBoxLayout()
        bubble_row.setContentsMargins(0, 0, 0, 0)
        
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        font_msg = QFont("IBM Plex Sans", 12)
        lbl.setFont(font_msg)

        if is_user:
            lbl.setStyleSheet(f"""
                background-color: {S.ACCENT_PRIMARY};
                color: {S.BG_BASE};
                padding: 10px 14px;
                border-radius: 8px;
            """)
            bubble_row.addStretch()
            bubble_row.addWidget(lbl)
        else:
            lbl.setStyleSheet(f"""
                background-color: {S.BG_HOVER};
                color: {S.TEXT_PRIMARY};
                padding: 10px 14px;
                border-radius: 8px;
            """)
            bubble_row.addWidget(lbl)
            bubble_row.addStretch()

        widget = QWidget()
        widget.setLayout(bubble_row)
        
        count = self._msg_layout.count()
        self._msg_layout.insertWidget(count - 1, widget)

        # Auto-scroll
        QTimer.singleShot(50, lambda: self._msg_scroll.verticalScrollBar().setValue(
            self._msg_scroll.verticalScrollBar().maximum()
        ))
