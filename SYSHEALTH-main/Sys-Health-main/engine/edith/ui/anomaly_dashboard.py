"""
EDITH 3.0 — Anomaly Dashboard Widget
Scrollable card list of active anomaly flags with severity badges,
confidence bars, and automatic stale-event pruning (5 min TTL).
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

import time
from typing import List, Dict

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy,
)
from PyQt6.QtCore import Qt, QTimer

import ui.styles as S

# ── TTL for anomaly events (seconds) ──────────────────────────────────────
_STALE_TTL = 300  # 5 minutes

# ── Severity → colour mapping ────────────────────────────────────────────
_SEV_COLORS = {
    "INFO":     S.MONITOR,
    "WARNING":  S.WARNING,
    "CRITICAL": S.CRITICAL,
}


def _relative_time(ts: float) -> str:
    """Return a human-readable relative timestamp string."""
    delta = time.time() - ts
    if delta < 10:
        return "just now"
    if delta < 60:
        return f"{int(delta)}s ago"
    if delta < 3600:
        return f"{int(delta // 60)}m {int(delta % 60)}s ago"
    return f"{int(delta // 3600)}h ago"


# ══════════════════════════════════════════════════════════════════════════
class _AnomalyCard(QFrame):
    """Single anomaly event card with coloured left border."""

    def __init__(self, event: dict, parent=None):
        super().__init__(parent)
        self.timestamp = float(event.get("timestamp", time.time()))
        severity = str(event.get("severity", "INFO")).upper()
        colour = _SEV_COLORS.get(severity, S.MONITOR)

        self.setStyleSheet(
            f"background: {S.BG_CARD}; "
            f"border-left: 3px solid {colour}; "
            f"border-radius: {S.RADIUS_MD}px; "
            f"border-top: 1px solid {S.BORDER_SUBTLE}; "
            f"border-right: 1px solid {S.BORDER_SUBTLE}; "
            f"border-bottom: 1px solid {S.BORDER_SUBTLE};"
        )
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)
        lay.setSpacing(S.SPACE_XS)

        # -- Top row: severity badge + process name + relative time ----------
        top = QHBoxLayout()
        top.setSpacing(S.SPACE_SM)

        sev_badge = QLabel(severity)
        sev_badge.setStyleSheet(S.badge_style(colour))
        sev_badge.setFixedHeight(20)
        top.addWidget(sev_badge)

        proc = QLabel(str(event.get("process", "unknown")))
        proc.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-weight: 600; "
            f"font-family: {S.FONT_MONO}; font-size: {S.FONT_SIZE_BODY}px;"
        )
        top.addWidget(proc)

        top.addStretch()

        ts_label = QLabel(_relative_time(self.timestamp))
        ts_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px; "
            f"font-family: {S.FONT_MONO};"
        )
        self._ts_label = ts_label
        top.addWidget(ts_label)

        lay.addLayout(top)

        # -- Bottom row: metric, category, confidence -----------------------
        bot = QHBoxLayout()
        bot.setSpacing(S.SPACE_SM)

        metric_label = QLabel(f"Metric: {event.get('metric', '—')}")
        metric_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px;"
        )
        bot.addWidget(metric_label)

        cat = str(event.get("category", ""))
        if cat:
            cat_badge = QLabel(cat.upper())
            cat_badge.setStyleSheet(
                f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_OVERLINE}px; "
                f"font-weight: 700; letter-spacing: 1px; "
                f"border: 1px solid {S.BORDER_SUBTLE}; border-radius: 4px; "
                f"padding: 1px 6px;"
            )
            bot.addWidget(cat_badge)

        bot.addStretch()

        conf = event.get("confidence", 0)
        conf_label = QLabel(f"{float(conf):.0f}% conf")
        conf_label.setStyleSheet(
            f"color: {colour}; font-weight: 600; font-family: {S.FONT_MONO}; "
            f"font-size: {S.FONT_SIZE_SMALL}px;"
        )
        bot.addWidget(conf_label)

        lay.addLayout(bot)

    def refresh_timestamp(self):
        """Update the relative-time label."""
        self._ts_label.setText(_relative_time(self.timestamp))

    def is_stale(self) -> bool:
        return (time.time() - self.timestamp) > _STALE_TTL


# ══════════════════════════════════════════════════════════════════════════
class AnomalyDashboardWidget(QWidget):
    """
    Scrollable list of active anomaly cards.

    Feed data with ``update_anomalies(events)`` where each event dict has:
    ``{process, metric, severity, category, confidence, timestamp}``.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cards: List[_AnomalyCard] = []
        self._build_ui()

        # Prune timer — runs every 30 s
        self._prune_timer = QTimer(self)
        self._prune_timer.timeout.connect(self._prune_stale)
        self._prune_timer.start(30_000)

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Header --------------------------------------------------------
        header = QHBoxLayout()
        header.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)

        title = QLabel("ANOMALY FLAGS")
        title.setStyleSheet(S.overline_style())
        header.addWidget(title)

        header.addStretch()

        self._count_label = QLabel("0 active")
        self._count_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px; "
            f"font-family: {S.FONT_MONO};"
        )
        header.addWidget(self._count_label)

        root.addLayout(header)

        # -- Scroll area ---------------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent;")

        self._card_container = QWidget()
        self._card_layout = QVBoxLayout(self._card_container)
        self._card_layout.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)
        self._card_layout.setSpacing(S.SPACE_SM)
        self._card_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # -- Placeholder ---------------------------------------------------
        self._placeholder = QLabel("No anomalies detected — system nominal")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_SANS}; padding: {S.SPACE_XL}px;"
        )
        self._card_layout.addWidget(self._placeholder)

        scroll.setWidget(self._card_container)
        root.addWidget(scroll)

    # ── Public Slot ───────────────────────────────────────────────────────
    def update_anomalies(self, events: List[Dict]):
        """
        Replace all cards with a fresh batch of anomaly events.

        Parameters
        ----------
        events : list[dict]
            Each dict: ``{process, metric, severity, category, confidence, timestamp}``
        """
        # Clear old cards
        for card in self._cards:
            self._card_layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        now = time.time()
        fresh = [e for e in events if (now - float(e.get("timestamp", now))) <= _STALE_TTL]

        if not fresh:
            self._placeholder.setVisible(True)
            self._count_label.setText("0 active")
            return

        self._placeholder.setVisible(False)

        # Sort by severity weight then timestamp descending
        sev_order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
        fresh.sort(key=lambda e: (
            sev_order.get(str(e.get("severity", "INFO")).upper(), 3),
            -float(e.get("timestamp", 0)),
        ))

        for ev in fresh:
            card = _AnomalyCard(ev)
            self._card_layout.addWidget(card)
            self._cards.append(card)

        self._count_label.setText(f"{len(self._cards)} active")

    # ── Internal ──────────────────────────────────────────────────────────
    def _prune_stale(self):
        """Remove cards older than 5 minutes and refresh timestamps."""
        changed = False
        for card in list(self._cards):
            if card.is_stale():
                self._card_layout.removeWidget(card)
                card.deleteLater()
                self._cards.remove(card)
                changed = True
            else:
                card.refresh_timestamp()

        if changed or not self._cards:
            self._placeholder.setVisible(len(self._cards) == 0)
            self._count_label.setText(f"{len(self._cards)} active")
