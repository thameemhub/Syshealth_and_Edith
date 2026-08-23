"""
SysHealth+ — StatusPill widget.

A compact pill-shaped indicator with five visual states:

  =========  ==========  ===========  ===========
  State      Background  Text/Border  Dot colour
  =========  ==========  ===========  ===========
  Healthy    #39D353/10  #39D353      #39D353
  Warning    #E3B341/10  #E3B341      #E3B341
  Critical   #F85149/10  #F85149      #F85149
  AI         #BC8CFF/10  #BC8CFF      #BC8CFF
  Idle       #484F58/10  #484F58      #484F58
  =========  ==========  ===========  ===========

The dot blinks (toggles visibility every 800 ms) to convey liveness.
"""

from __future__ import annotations

__all__ = ["StatusPill"]

import logging
from typing import Optional

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

import ui.styles as S

log = logging.getLogger(__name__)

# ── State table (colour, label) ────────────────────────────────────────────

_STATES: dict[str, tuple[str, str]] = {
    "healthy":  (S.HEALTHY,       "HEALTHY"),
    "warning":  (S.ACCENT_WARN,   "WARNING"),
    "critical": (S.CRITICAL,      "CRITICAL"),
    "ai":       (S.AI_PURPLE,     "AI ACTIVE"),
    "idle":     (S.TEXT_MUTED,    "IDLE"),
}


class StatusPill(QWidget):
    """Compact status indicator pill.

    Parameters
    ----------
    text : str
        Display text override.  If *None*, the state label is used.
    state : str
        One of ``"healthy"``, ``"warning"``, ``"critical"``, ``"ai"``,
        ``"idle"``.
    blink : bool
        Whether the indicator dot should blink.
    parent : QWidget | None
        Optional parent widget.
    """

    def __init__(
        self,
        text: Optional[str] = None,
        state: str = "healthy",
        blink: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedHeight(26)

        self._blink_enabled = blink
        self._blink_on = True

        lay = QHBoxLayout(self)
        lay.setContentsMargins(S.SPACE_SM, 2, S.SPACE_SM, 2)
        lay.setSpacing(6)

        self.dot = QWidget()
        self.dot.setFixedSize(8, 8)
        lay.addWidget(self.dot)

        self.label = QLabel("")
        lay.addWidget(self.label)

        # Apply initial state
        self.set_state(state, text)

        # Blink timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._blink_tick)
        if blink:
            self._timer.start(800)

    # ── Public API ──

    def set_state(self, state: str, text: Optional[str] = None) -> None:
        """Switch the pill to a new visual state.

        Parameters
        ----------
        state : str
            One of the five recognised states.
        text : str | None
            Override label.  Falls back to the state's default label.
        """
        state = state.lower()
        color, default_label = _STATES.get(state, _STATES["idle"])
        display = text or default_label

        # Dot
        self.dot.setStyleSheet(
            f"background-color: {color}; border-radius: 4px;"
        )

        # Label
        self.label.setText(display)
        self.label.setStyleSheet(
            f"color: {color}; font-size: 10px; font-weight: bold; "
            f"font-family: {S.FONT_SANS_STR}; background: transparent; border: none;"
        )

        # Pill container
        self.setStyleSheet(
            f"background-color: rgba({_hex_to_rgb(color)}, 0.10); "
            f"border: 1px solid {color}; border-radius: 13px;"
        )

    def set_blink(self, enabled: bool) -> None:
        """Enable or disable the dot blink."""
        self._blink_enabled = enabled
        if enabled and not self._timer.isActive():
            self._timer.start(800)
        elif not enabled:
            self._timer.stop()
            self.dot.setVisible(True)
            self._blink_on = True

    # ── Private ──

    def _blink_tick(self) -> None:
        self._blink_on = not self._blink_on
        self.dot.setVisible(self._blink_on)


# ── Utility ─────────────────────────────────────────────────────────────────

def _hex_to_rgb(hex_color: str) -> str:
    """Convert ``#RRGGBB`` to ``R, G, B`` string for CSS rgba()."""
    h = hex_color.lstrip("#")
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"
