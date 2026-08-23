"""
EDITH 3.0 — Live Runtime Monitor Widget
Real-time process table showing CPU, RAM, VRAM, GPU, threads, handles, and status.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

import ui.styles as S

# ── Column configuration ─────────────────────────────────────────────────
_COLUMNS = [
    ("PID",      70),
    ("Name",    180),
    ("CPU %",    75),
    ("RAM MB",   85),
    ("VRAM MB",  85),
    ("GPU %",    75),
    ("Threads",  70),
    ("Handles",  70),
    ("Status",   90),
]

_COL_PID, _COL_NAME, _COL_CPU, _COL_RAM, _COL_VRAM, _COL_GPU, \
    _COL_THREADS, _COL_HANDLES, _COL_STATUS = range(len(_COLUMNS))


class LiveRuntimeMonitorWidget(QWidget):
    """
    Displays a live, sortable process table with colour-coded rows.

    Feed data with ``update_processes(snapshots)`` where *snapshots* is
    ``{pid: {name, cpu, ram_mb, vram_mb, gpu, threads, handles, status}}``.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Header bar -------------------------------------------------------
        header = QHBoxLayout()
        header.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)

        title = QLabel("LIVE PROCESS MONITOR")
        title.setStyleSheet(S.overline_style())
        header.addWidget(title)

        header.addStretch()

        self._count_label = QLabel("0 processes")
        self._count_label.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_SMALL}px; "
            f"font-family: {S.FONT_MONO};"
        )
        header.addWidget(self._count_label)

        root.addLayout(header)

        # -- Table -------------------------------------------------------------
        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels([c[0] for c in _COLUMNS])

        for i, (_, w) in enumerate(_COLUMNS):
            self._table.setColumnWidth(i, w)

        hh = self._table.horizontalHeader()
        hh.setStretchLastSection(True)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hh.setHighlightSections(False)

        vh = self._table.verticalHeader()
        vh.setVisible(False)
        vh.setDefaultSectionSize(28)

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(False)  # we colour manually
        self._table.setSortingEnabled(True)
        self._table.sortByColumn(_COL_CPU, Qt.SortOrder.DescendingOrder)

        self._apply_table_style()
        root.addWidget(self._table)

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
                letter-spacing: 0.5px;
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
                color: {S.TEXT_PRIMARY};
            }}
        """)

    # ── Public Slot ────────────────────────────────────────────────────────
    def update_processes(self, snapshots: dict):
        """
        Replace all rows with fresh process data.

        Parameters
        ----------
        snapshots : dict[int, dict]
            ``{pid: {name, cpu, ram_mb, vram_mb, gpu, threads, handles, status}}``
        """
        self._table.setSortingEnabled(False)
        self._table.setRowCount(0)

        for pid, m in snapshots.items():
            row = self._table.rowCount()
            self._table.insertRow(row)

            cpu  = float(m.get("cpu", 0))
            ram  = float(m.get("ram_mb", 0))
            vram = float(m.get("vram_mb", 0))
            gpu  = float(m.get("gpu", 0))

            items = [
                self._num_item(pid),
                self._text_item(str(m.get("name", "—"))),
                self._num_item(cpu,  fmt="{:.1f}"),
                self._num_item(ram,  fmt="{:.0f}"),
                self._num_item(vram, fmt="{:.0f}"),
                self._num_item(gpu,  fmt="{:.1f}"),
                self._num_item(int(m.get("threads", 0))),
                self._num_item(int(m.get("handles", 0))),
                self._text_item(str(m.get("status", "OK"))),
            ]

            # -- Row colour based on thresholds --------------------------------
            row_bg = self._row_color(row, cpu, ram)
            for col, item in enumerate(items):
                item.setBackground(row_bg)
                self._table.setItem(row, col, item)

        self._table.setSortingEnabled(True)
        self._table.sortByColumn(_COL_CPU, Qt.SortOrder.DescendingOrder)
        self._count_label.setText(f"{self._table.rowCount()} processes")

    # ── Helpers ────────────────────────────────────────────────────────────
    @staticmethod
    def _text_item(text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        return item

    @staticmethod
    def _num_item(value, fmt: str = "{}") -> QTableWidgetItem:
        item = QTableWidgetItem()
        item.setData(Qt.ItemDataRole.DisplayRole, fmt.format(value))
        # Store raw value so sorting works numerically
        item.setData(Qt.ItemDataRole.UserRole, float(value))
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return item

    @staticmethod
    def _row_color(row: int, cpu: float, ram: float) -> QColor:
        if cpu > 95:
            return QColor(S.CRITICAL).darker(300)
        if cpu > 80 or ram > 2048:
            return QColor(S.WARNING).darker(350)
        # Alternating row colours
        base = S.BG_CARD if row % 2 == 0 else S.BG_ELEVATED
        return QColor(base)
