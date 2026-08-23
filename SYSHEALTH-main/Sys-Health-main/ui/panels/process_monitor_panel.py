"""
SysHealth+ v4.0 — Panel 2: Live Process Monitor
Real-time process table sourced from EDITH, not direct psutil.
"""

import logging
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QColor
import ui.styles as S

__all__ = ["ProcessMonitorPanel"]

logger = logging.getLogger("SysHealth.ProcessMonitor")


class ProcessMonitorPanel(QWidget):
    """Panel 2: Live Process Monitor.

    Displays process data from edith_agent.processes_updated signal.
    No direct psutil calls. 2s update cycle preserving scroll position.
    """

    def __init__(self, edith_agent=None, buffer=None, parent=None):
        super().__init__(parent)
        self.edith_agent = edith_agent
        self.buffer = buffer
        self._processes = []
        self._filter_text = ""
        self._filter_severity = "all"
        self._sort_col = 2  # CPU% by default
        self._sort_order = Qt.SortOrder.DescendingOrder
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # ── Header ──
        header = QHBoxLayout()
        title = QLabel("Live Process Monitor")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)

        self.count_label = QLabel("0 processes")
        self.count_label.setStyleSheet(
            f"font-size: 12px; color: {S.TEXT_SECONDARY}; background: transparent;"
        )
        header.addWidget(self.count_label)
        header.addStretch()
        layout.addLayout(header)

        # ── Filter bar ──
        filter_row = QHBoxLayout()
        filter_row.setSpacing(S.SPACE_SM)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search processes...")
        self.search_input.setFixedHeight(32)
        self.search_input.textChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.search_input, 1)

        for label, key in [("All", "all"), ("Warning", "warning"), ("Critical", "critical")]:
            btn = QPushButton(label)
            btn.setFixedHeight(32)
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.setStyleSheet(S.segmented_control_style(key == "all"))
            btn.clicked.connect(lambda checked, k=key, b=btn: self._set_severity_filter(k, b))
            filter_row.addWidget(btn)
            if key == "all":
                self._all_btn = btn

        layout.addLayout(filter_row)

        # ── Process table ──
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Name", "PID", "CPU %", "RAM (MB)", "GPU %",
            "Threads", "Status", "Health"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 8):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(False)  # We sort manually to preserve position
        self.table.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.table.setStyleSheet(
            f"QTableWidget {{ background-color: {S.BG_SURFACE}; "
            f"alternate-background-color: {S.BG_BASE}; "
            f"gridline-color: {S.BORDER_DEFAULT}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; border-radius: {S.RADIUS_LG}px; }}"
        )
        layout.addWidget(self.table, 1)

    def _on_filter_changed(self, text: str):
        self._filter_text = text.lower()
        self._refresh_table()

    def _set_severity_filter(self, key: str, btn: QPushButton):
        self._filter_severity = key
        # Update button styles
        for child in self.findChildren(QPushButton):
            if child.isCheckable():
                child.setChecked(False)
                child.setStyleSheet(S.segmented_control_style(False))
        btn.setChecked(True)
        btn.setStyleSheet(S.segmented_control_style(True))
        self._refresh_table()

    def _on_header_clicked(self, col: int):
        if self._sort_col == col:
            self._sort_order = (Qt.SortOrder.AscendingOrder
                                if self._sort_order == Qt.SortOrder.DescendingOrder
                                else Qt.SortOrder.DescendingOrder)
        else:
            self._sort_col = col
            self._sort_order = Qt.SortOrder.DescendingOrder
        self._refresh_table()

    def on_processes_updated(self, processes):
        """Connected to edith_agent.processes_updated signal."""
        self._processes = processes if isinstance(processes, list) else []
        self._refresh_table()

    def _refresh_table(self):
        """Rebuild table from cached process data."""
        # Save scroll position
        scroll_val = self.table.verticalScrollBar().value()

        filtered = self._apply_filters(self._processes)
        sorted_procs = self._apply_sort(filtered)

        self.table.setRowCount(len(sorted_procs))

        for row, proc in enumerate(sorted_procs):
            if isinstance(proc, dict):
                name = proc.get("name", proc.get("process_name", ""))
                pid = proc.get("pid", 0)
                cpu = proc.get("cpu_percent", proc.get("cpu_pct", 0))
                ram = proc.get("memory_mb", proc.get("ram_mb", 0))
                gpu = proc.get("gpu_percent", proc.get("gpu_pct", 0))
                threads = proc.get("num_threads", proc.get("threads", 0))
                status = proc.get("status", "running")
                health = proc.get("health_score", 100)
            else:
                continue

            items = [
                self._make_item(name, align_left=True),
                self._make_item(str(pid)),
                self._make_item(f"{cpu:.1f}"),
                self._make_item(f"{ram:.0f}"),
                self._make_item(f"{gpu:.0f}"),
                self._make_item(str(threads)),
                self._make_item(status.title()),
                self._make_item(f"{health:.0f}"),
            ]

            # Color-code health
            if health < 30:
                items[-1].setForeground(QColor(S.CRITICAL))
            elif health < 60:
                items[-1].setForeground(QColor(S.WARNING))
            else:
                items[-1].setForeground(QColor(S.HEALTHY))

            # Color CPU if high
            if cpu > 80:
                items[2].setForeground(QColor(S.CRITICAL))
            elif cpu > 50:
                items[2].setForeground(QColor(S.WARNING))

            for col, item in enumerate(items):
                self.table.setItem(row, col, item)

        self.count_label.setText(f"{len(sorted_procs)} processes")
        # Restore scroll
        self.table.verticalScrollBar().setValue(scroll_val)

    def _apply_filters(self, procs: list) -> list:
        result = []
        for p in procs:
            if not isinstance(p, dict):
                continue
            name = p.get("name", p.get("process_name", "")).lower()
            if self._filter_text and self._filter_text not in name:
                continue
            if self._filter_severity == "critical":
                if p.get("health_score", 100) >= 30:
                    continue
            elif self._filter_severity == "warning":
                if p.get("health_score", 100) >= 60:
                    continue
            result.append(p)
        return result

    def _apply_sort(self, procs: list) -> list:
        sort_keys = {
            0: lambda p: p.get("name", p.get("process_name", "")).lower(),
            1: lambda p: p.get("pid", 0),
            2: lambda p: p.get("cpu_percent", p.get("cpu_pct", 0)),
            3: lambda p: p.get("memory_mb", p.get("ram_mb", 0)),
            4: lambda p: p.get("gpu_percent", p.get("gpu_pct", 0)),
            5: lambda p: p.get("num_threads", p.get("threads", 0)),
            6: lambda p: p.get("status", ""),
            7: lambda p: p.get("health_score", 100),
        }
        key_fn = sort_keys.get(self._sort_col, sort_keys[2])
        reverse = self._sort_order == Qt.SortOrder.DescendingOrder
        try:
            return sorted(procs, key=key_fn, reverse=reverse)
        except Exception:
            return procs

    @staticmethod
    def _make_item(text: str, align_left: bool = False) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        if not align_left:
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        return item
