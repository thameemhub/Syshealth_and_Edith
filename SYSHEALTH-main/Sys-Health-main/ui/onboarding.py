"""
SysHealth+ v2.0 -- Onboarding Overlay
First launch experience with plain-English animated steps.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QGraphicsOpacityEffect, QFrame)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, pyqtSignal
import ui.styles as S


class OnboardingOverlay(QWidget):
    """Full-screen overlay for first launch."""
    finished = pyqtSignal()

    STEPS = [
        "Checking processor...",
        "Checking storage and disk health...",
        "Reading battery history...",
        "Checking cooling fans...",
        "Looking at your graphics card...",
        "Reading past computer activity...",
        "Setting up your personal baseline..."
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background: rgba(13, 14, 18, 0.95);")
        
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity")
        self.anim.setDuration(400)
        
        self._current_step = 0
        self._labels = []
        self._build()
        
    def _build(self):
        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        container = QFrame()
        container.setFixedWidth(400)
        container.setStyleSheet("background: transparent; border: none;")
        lay = QVBoxLayout(container)
        lay.setSpacing(16)
        
        # Icon
        icon = QLabel("\u25C9")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {S.HEALTHY}; font-size: 48px;")
        lay.addWidget(icon)
        
        # Intro
        intro = QLabel("Hi, I'm SysHealth+.\nI keep an eye on your computer so\nyou don't have to.")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setStyleSheet(f"font-size: 16px; font-weight: 500; color: {S.TEXT_PRIMARY}; line-height: 1.4;")
        lay.addWidget(intro)
        lay.addSpacing(8)
        
        sub = QLabel("First, I'll do a quick check of\neverything — takes about 2 minutes.")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"font-size: 14px; color: {S.TEXT_SECONDARY};")
        lay.addWidget(sub)
        lay.addSpacing(16)
        
        # Steps box
        steps_box = QFrame()
        steps_box.setStyleSheet(f"background: {S.BG_SURFACE}; border: 1px solid {S.BORDER}; border-radius: 12px;")
        sl = QVBoxLayout(steps_box)
        sl.setContentsMargins(20, 20, 20, 20)
        sl.setSpacing(10)
        
        for text in self.STEPS:
            row = QHBoxLayout()
            icon_lbl = QLabel("\u25CB") # empty circle
            icon_lbl.setFixedWidth(20)
            icon_lbl.setStyleSheet(f"font-size: 12px; color: {S.TEXT_SECONDARY};")
            text_lbl = QLabel(text)
            text_lbl.setStyleSheet(f"font-size: 13px; color: {S.TEXT_SECONDARY};")
            row.addWidget(icon_lbl)
            row.addWidget(text_lbl, 1)
            sl.addLayout(row)
            self._labels.append((icon_lbl, text_lbl))
            
        lay.addWidget(steps_box)
        lay.addSpacing(16)
        
        outro = QLabel("You can keep using your computer.\nThis runs quietly in the background.")
        outro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outro.setStyleSheet(f"font-size: 13px; color: {S.TEXT_SECONDARY};")
        lay.addWidget(outro)
        
        root.addWidget(container, alignment=Qt.AlignmentFlag.AlignCenter)

    def start(self):
        self._next_step()
        
    def _next_step(self):
        if self._current_step > 0:
            # Mark previous as done
            prev_icon, prev_text = self._labels[self._current_step - 1]
            prev_icon.setText("\u2713") # Check
            prev_icon.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {S.HEALTHY};")
            prev_text.setStyleSheet(f"font-size: 13px; color: {S.TEXT_PRIMARY};")
            
        if self._current_step < len(self.STEPS):
            # Mark current as active
            curr_icon, curr_text = self._labels[self._current_step]
            curr_icon.setText("\u25CF") # Filled circle
            curr_icon.setStyleSheet(f"font-size: 12px; color: {S.MONITOR};")
            curr_text.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {S.TEXT_PRIMARY};")
            
            self._current_step += 1
            # Next step in 1-2 seconds (simulated)
            QTimer.singleShot(1500, self._next_step)
        else:
            # All done, fade out
            QTimer.singleShot(1000, self._fade_out)
            
    def _fade_out(self):
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.finished.connect(self._on_faded)
        self.anim.start()
        
    def _on_faded(self):
        self.hide()
        self.finished.emit()
