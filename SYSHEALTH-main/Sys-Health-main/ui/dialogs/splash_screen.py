from PyQt6.QtWidgets import QSplashScreen
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont
import time
import ui.styles as S

class EDITHSplashScreen(QSplashScreen):
    def __init__(self):
        pixmap = QPixmap(600, 300)
        pixmap.fill(QColor(S.BG_PRIMARY))
        super().__init__(pixmap, Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)
        self.messages = [
            "Initializing EDITH Core...",
            "Loading System Intelligence...",
            "Connecting Telemetry...",
            "Validating Cyber Models...",
            "EDITH Online."
        ]
        self.step = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self.timer.start(300)

    def drawContents(self, painter):
        w, h = self.width(), self.height()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw frame
        painter.setPen(QColor(S.BORDER_DEFAULT))
        painter.drawRect(0, 0, w - 1, h - 1)
        
        # Draw title
        painter.setFont(S.get_font_brand())
        painter.setPen(QColor(S.TEXT_PRIMARY))
        painter.drawText(20, 40, "SYSHEALTH+ EDITH")
        
        # Draw message
        if self.step < len(self.messages):
            painter.setFont(S.get_font_mono())
            painter.setPen(QColor(S.TEXT_SECONDARY))
            painter.drawText(20, h - 40, self.messages[self.step])
            
        # Draw progress bar
        p_w = w - 40
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(S.BG_SURFACE))
        painter.drawRect(20, h - 20, p_w, 4)
        
        progress = min(1.0, (self.step + 1) / len(self.messages))
        painter.setBrush(QColor(S.ACCENT_CYAN))
        painter.drawRect(20, h - 20, int(p_w * progress), 4)

    def _advance(self):
        self.step += 1
        self.repaint()
        if self.step >= len(self.messages):
            self.timer.stop()
