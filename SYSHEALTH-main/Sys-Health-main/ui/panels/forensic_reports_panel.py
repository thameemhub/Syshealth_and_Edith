"""
SysHealth+ v4.0 — Panel 8: Forensic Reports Browser
Scan history list + full report viewer with "Run Full Scan" and PDF export.
"""

import logging
import json
import time
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSplitter, QListWidget, QListWidgetItem
)
from PyQt6.QtCore import Qt, pyqtSlot
import ui.styles as S

__all__ = ["ForensicReportsPanel"]

logger = logging.getLogger("SysHealth.ForensicReports")


class ForensicReportsPanel(QWidget):
    """Panel 8: Forensic Reports Browser.

    Left: scan history list from DuckDB forensic_scans.
    Right: full report viewer with scrollable stage cards.
    """

    def __init__(self, db=None, forensic_agent=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.forensic_agent = forensic_agent
        self._current_report = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        # Header
        header = QHBoxLayout()
        title = QLabel("Forensic Reports")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()

        self.scan_btn = QPushButton("▶ Run Full Scan")
        self.scan_btn.setProperty("primary", True)
        self.scan_btn.setFixedHeight(36)
        self.scan_btn.clicked.connect(self._start_scan)
        header.addWidget(self.scan_btn)

        self.export_btn = QPushButton("Export PDF")
        self.export_btn.setFixedHeight(36)
        self.export_btn.setEnabled(False)
        header.addWidget(self.export_btn)

        layout.addLayout(header)

        # Splitter: left list | right viewer
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: scan history
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(S.SPACE_SM)

        left_title = QLabel("SCAN HISTORY")
        left_title.setStyleSheet(S.overline_style())
        left_layout.addWidget(left_title)

        self.scan_list = QListWidget()
        self.scan_list.setStyleSheet(
            f"QListWidget {{ background: {S.BG_SURFACE}; border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-radius: {S.RADIUS_LG}px; }} "
            f"QListWidget::item {{ padding: 10px; border-bottom: 1px solid {S.BORDER_DEFAULT}; "
            f"color: {S.TEXT_PRIMARY}; }} "
            f"QListWidget::item:selected {{ background: rgba(56,139,253,0.1); }}"
        )
        self.scan_list.currentItemChanged.connect(self._on_scan_selected)
        left_layout.addWidget(self.scan_list, 1)

        splitter.addWidget(left)

        # Right: report viewer
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.report_scroll = QScrollArea()
        self.report_scroll.setWidgetResizable(True)
        self.report_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.report_scroll.setStyleSheet("background: transparent; border: none;")

        self.report_container = QWidget()
        self.report_layout = QVBoxLayout(self.report_container)
        self.report_layout.setContentsMargins(S.SPACE_MD, 0, 0, 0)
        self.report_layout.setSpacing(S.SPACE_SM)

        self.no_report_lbl = QLabel("Select a scan from the list to view its report,\nor run a new full scan.")
        self.no_report_lbl.setStyleSheet(
            f"font-size: 14px; color: {S.TEXT_MUTED}; padding: 60px; background: transparent;"
        )
        self.no_report_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.report_layout.addWidget(self.no_report_lbl)
        self.report_layout.addStretch()

        self.report_scroll.setWidget(self.report_container)
        right_layout.addWidget(self.report_scroll, 1)

        splitter.addWidget(right)
        splitter.setSizes([300, 600])

        layout.addWidget(splitter, 1)

        # Load history
        self._load_scan_history()

    def _load_scan_history(self):
        """Load scan history from DuckDB."""
        if not self.db:
            return
        try:
            from ui.workers.db_load_worker import DBLoadWorker
            self._db_worker = DBLoadWorker(self.db, {
                "scans": ("get_forensic_scans", [20], {})
            })
            self._db_worker.data_ready.connect(self._on_history_loaded)
            self._db_worker.start()
        except Exception as e:
            logger.warning(f"Failed to load scan history: {e}")

    @pyqtSlot(dict)
    def _on_history_loaded(self, results: dict):
        scans = results.get("scans", [])
        self.scan_list.clear()
        for scan in scans:
            # scan: (scan_id, timestamp, device_name, verdict, sii, auth, risk, path)
            scan_id = scan[0]
            ts = scan[1]
            verdict = scan[3] or "Unknown"
            sii = scan[4] or 0

            ts_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts / 1000 if ts > 1e12 else ts))
            item = QListWidgetItem(f"{ts_str}  •  {verdict}  •  SII: {sii:.0f}")
            item.setData(Qt.ItemDataRole.UserRole, scan_id)
            self.scan_list.addItem(item)

    def _on_scan_selected(self, current, previous):
        if not current:
            return
        scan_id = current.data(Qt.ItemDataRole.UserRole)
        if scan_id and self.db:
            try:
                scan = self.db.get_forensic_scan_by_id(scan_id)
                if scan:
                    self._display_report(scan)
            except Exception as e:
                logger.warning(f"Failed to load scan: {e}")

    def _display_report(self, scan_data):
        """Render a scan report in the viewer."""
        # Clear existing
        while self.report_layout.count() > 0:
            item = self.report_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.no_report_lbl = None

        # Parse raw JSON if available
        raw_json = scan_data[-1] if len(scan_data) > 8 else "{}"
        try:
            report = json.loads(raw_json) if raw_json else {}
        except Exception:
            report = {}

        # Verdict header
        verdict = scan_data[3] or "Unknown"
        verdict_color = S.forensic_verdict_color(verdict)

        header = QFrame()
        header.setStyleSheet(
            f"background: {S.BG_SURFACE}; border: 1px solid {verdict_color}; "
            f"border-radius: {S.RADIUS_LG}px; padding: {S.SPACE_XL}px;"
        )
        h_layout = QVBoxLayout(header)

        v_label = QLabel(verdict)
        v_label.setStyleSheet(
            f"font-size: 24px; font-weight: 700; color: {verdict_color}; background: transparent;"
        )
        h_layout.addWidget(v_label)

        sii = scan_data[4] or 0
        auth = scan_data[5] or 0
        risk = scan_data[6] or 0
        scores = QLabel(f"SII: {sii:.0f}  •  Authenticity: {auth:.0f}  •  Risk: {risk:.0f}")
        scores.setStyleSheet(
            f"font-size: 14px; color: {S.TEXT_SECONDARY}; "
            f"font-family: '{S.FONT_MONO}'; background: transparent;"
        )
        h_layout.addWidget(scores)

        self.report_layout.addWidget(header)

        # Stage cards from report
        stages = report.get("stages", {})
        for stage_name, stage_data in stages.items():
            card = QFrame()
            card.setStyleSheet(S.card_frame_style() + f" padding: {S.SPACE_MD}px;")
            card_layout = QVBoxLayout(card)

            name_lbl = QLabel(stage_name)
            name_lbl.setStyleSheet(
                f"font-size: 14px; font-weight: 600; color: {S.TEXT_PRIMARY}; background: transparent;"
            )
            card_layout.addWidget(name_lbl)

            if isinstance(stage_data, dict):
                for key, val in list(stage_data.items())[:10]:
                    if key.startswith("_"):
                        continue
                    row = QLabel(f"{key}: {val}")
                    row.setStyleSheet(
                        f"font-size: 12px; color: {S.TEXT_SECONDARY}; "
                        f"font-family: '{S.FONT_MONO}'; background: transparent;"
                    )
                    card_layout.addWidget(row)

            self.report_layout.addWidget(card)

        self.report_layout.addStretch()
        self.export_btn.setEnabled(True)

    def _start_scan(self):
        """Launch a new forensic scan."""
        if self.forensic_agent and hasattr(self.forensic_agent, 'start'):
            self.forensic_agent.start()
            self.scan_btn.setEnabled(False)
            self.scan_btn.setText("Scanning...")

    @pyqtSlot()
    def on_new_scan(self):
        """Called when a forensic scan completes."""
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("▶ Run Full Scan")
        self._load_scan_history()
