"""
EDITH 3.0 — Recovery History Widget
Table of past recovery actions with rollback buttons and outcome badges.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

import time
from typing import Dict

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QAbstractItemView,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor

import ui.styles as S

# ── Column configuration ─────────────────────────────────────────────────
_COLUMNS = [
    ("Time",       140),
    ("Action",     200),
    ("Process",    140),
    ("Outcome",     95),
    ("Confidence",  85),
    ("Duration",    85),
    ("Rollback",    80),
]
_COL_TIME, _COL_ACTION, _COL_PROC, _COL_OUTCOME, _COL_CONF, \
    _COL_DUR, _COL_ROLL = range(len(_COLUMNS))

_MAX_ROWS = 100

# ── Outcome → colour ─────────────────────────────────────────────────────
_OUTCOME_COLORS = {
    "SUCCESS":  S.ACCENT_SUCCESS,
    "ROLLBACK": S.CRITICAL,
    "PARTIAL":  S.WARNING,
}

# ── Rollback eligibility window (seconds) ─────────────────────────────────
_ROLLBACK_WINDOW = 600  # 10 minutes


class RecoveryHistoryWidget(QWidget):
    """
    Displays a table of past recovery actions with per-row rollback buttons.

    Append rows with ``add_action(action)`` where *action* is
    ``{action_id, timestamp, action, process, outcome, confidence,
      duration_ms}``.

    Emits ``rollback_requested(action_id)`` when a rollback button is clicked.
    """

    rollback_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._action_timestamps: Dict[int, float] = {}  # row → timestamp
        self._build_ui()

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Header --------------------------------------------------------
        header = QHBoxLayout()
        header.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)

        title = QLabel("RECOVERY HISTORY")
        title.setStyleSheet(S.overline_style())
        header.addWidget(title)

        header.addStretch()

        self._count_label = QLabel("0 actions")
        self._count_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px; "
            f"font-family: {S.FONT_MONO};"
        )
        header.addWidget(self._count_label)

        root.addLayout(header)

        # -- Table ---------------------------------------------------------
        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels([c[0] for c in _COLUMNS])

        for i, (_, w) in enumerate(_COLUMNS):
            self._table.setColumnWidth(i, w)

        hh = self._table.horizontalHeader()
        hh.setStretchLastSection(False)
        hh.setSectionResizeMode(_COL_ACTION, QHeaderView.ResizeMode.Stretch)
        hh.setHighlightSections(False)

        vh = self._table.verticalHeader()
        vh.setVisible(False)
        vh.setDefaultSectionSize(32)

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setShowGrid(False)

        self._apply_table_style()
        root.addWidget(self._table)

        # -- Placeholder ---------------------------------------------------
        self._placeholder = QLabel("No recovery actions recorded")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_SANS}; padding: {S.SPACE_XL}px;"
        )
        root.addWidget(self._placeholder)

    def _apply_table_style(self):
        self._table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {S.BG_PANEL};
                border: none;
                font-family: {S.FONT_MONO};
                font-size: {S.FONT_SIZE_BODY}px;
                color: {S.TEXT_PRIMARY};
                gridline-color: transparent;
            }}
            QHeaderView::section {{
                background-color: {S.BG_ELEVATED};
                color: {S.TEXT_SECONDARY};
                font-family: {S.FONT_MONO};
                font-size: {S.FONT_SIZE_SMALL}px;
                font-weight: 600;
                padding: 6px 8px;
                border: none;
                border-bottom: 1px solid {S.BORDER_SUBTLE};
                border-right: 1px solid {S.BORDER_SUBTLE};
            }}
            QHeaderView::section:last {{
                border-right: none;
            }}
            QTableWidget::item {{
                padding: 4px 8px;
                border-bottom: 1px solid {S.BORDER_SUBTLE};
            }}
            QTableWidget::item:selected {{
                background-color: {S.BG_HOVER};
            }}
        """)

    # ── Public Slot ───────────────────────────────────────────────────────
    def add_action(self, action: dict):
        """
        Insert a new recovery action at the top of the table.

        Parameters
        ----------
        action : dict
            ``{action_id, timestamp, action, process, outcome,
              confidence, duration_ms}``
        """
        self._placeholder.setVisible(False)

        # Enforce max rows (FIFO — remove bottom row)
        while self._table.rowCount() >= _MAX_ROWS:
            last = self._table.rowCount() - 1
            self._action_timestamps.pop(last, None)
            self._table.removeRow(last)

        self._table.insertRow(0)
        row = 0

        ts = float(action.get("timestamp", time.time()))
        self._action_timestamps[0] = ts

        # Shift existing timestamp keys
        shifted = {}
        for k, v in self._action_timestamps.items():
            shifted[k + 1 if k > 0 else k] = v
        shifted[0] = ts
        self._action_timestamps = shifted

        time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
        self._set_item(row, _COL_TIME, time_str)
        self._set_item(row, _COL_ACTION, str(action.get("action", "—")))
        self._set_item(row, _COL_PROC, str(action.get("process", "—")))

        # Outcome badge
        outcome = str(action.get("outcome", "—")).upper()
        outcome_item = QTableWidgetItem(outcome)
        outcome_color = _OUTCOME_COLORS.get(outcome, S.TEXT_MUTED)
        outcome_item.setForeground(QColor(outcome_color))
        outcome_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self._table.setItem(row, _COL_OUTCOME, outcome_item)

        conf = action.get("confidence", 0)
        self._set_item(row, _COL_CONF, f"{float(conf):.0f}%")

        dur = action.get("duration_ms", 0)
        if dur >= 1000:
            dur_str = f"{dur / 1000:.1f}s"
        else:
            dur_str = f"{int(dur)}ms"
        self._set_item(row, _COL_DUR, dur_str)

        # Row background
        bg = QColor(S.BG_CARD if row % 2 == 0 else S.BG_ELEVATED)
        for col in range(_COL_ROLL):
            item = self._table.item(row, col)
            if item:
                item.setBackground(bg)

        # -- Rollback button -----------------------------------------------
        action_id = str(action.get("action_id", ""))
        eligible = (
            outcome == "SUCCESS"
            and action_id
            and (time.time() - ts) < _ROLLBACK_WINDOW
        )

        btn = QPushButton("Undo")
        btn.setEnabled(eligible)
        btn.setFixedHeight(24)
        btn.setStyleSheet(self._rollback_btn_style(eligible))
        if eligible:
            btn.clicked.connect(lambda checked, aid=action_id: self.rollback_requested.emit(aid))
        self._table.setCellWidget(row, _COL_ROLL, btn)

        self._count_label.setText(f"{self._table.rowCount()} actions")

    # ── Helpers ────────────────────────────────────────────────────────────
    def _set_item(self, row: int, col: int, text: str):
        item = QTableWidgetItem(text)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self._table.setItem(row, col, item)

    @staticmethod
    def _rollback_btn_style(enabled: bool) -> str:
        if enabled:
            return f"""
                QPushButton {{
                    background: transparent;
                    color: {S.ACCENT_COOL};
                    border: 1px solid {S.ACCENT_COOL};
                    border-radius: {S.RADIUS_SM}px;
                    font-family: {S.FONT_MONO};
                    font-size: {S.FONT_SIZE_SMALL}px;
                    font-weight: 600;
                    padding: 2px 8px;
                }}
                QPushButton:hover {{
                    background: rgba(56, 189, 248, 0.12);
                    color: {S.TEXT_PRIMARY};
                }}
                QPushButton:pressed {{
                    background: rgba(56, 189, 248, 0.20);
                }}
            """
        return f"""
            QPushButton {{
                background: transparent;
                color: {S.TEXT_DIM};
                border: 1px solid {S.BORDER_SUBTLE};
                border-radius: {S.RADIUS_SM}px;
                font-family: {S.FONT_MONO};
                font-size: {S.FONT_SIZE_SMALL}px;
                padding: 2px 8px;
            }}
        """
