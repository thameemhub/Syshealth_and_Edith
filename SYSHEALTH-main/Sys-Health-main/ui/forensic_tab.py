"""
SysHealth+ v4.0 -- Forensic Scan Tab
14-stage deep scan with animated progress, verdict display, and PDF export.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QFrame, QPushButton, QProgressBar, QScrollArea,
                              QFileDialog, QMessageBox)
from PyQt6.QtCore import Qt
import ui.styles as S
import time
import os


class ForensicTab(QWidget):
    """Forensic deep scan interface."""

    def __init__(self, forensic_agent=None, parent=None):
        super().__init__(parent)
        self.agent = forensic_agent
        self._is_scanning = False
        self._last_report = None
        self._setup_ui()

        if self.agent:
            self.agent.stage_started.connect(self._on_stage_started)
            self.agent.stage_completed.connect(self._on_stage_completed)
            self.agent.stage_failed.connect(self._on_stage_failed)
            self.agent.scan_completed.connect(self._on_scan_completed)
            self.agent.progress_updated.connect(self._on_progress)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_LG)
        root.setSpacing(S.SPACE_LG)

        # Header
        header = QHBoxLayout()
        title = QLabel("14-Stage Forensic Deep Scan")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()

        # Download PDF button (hidden until scan completes)
        self._pdf_btn = QPushButton("Download PDF Report")
        self._pdf_btn.setFixedHeight(36)
        self._pdf_btn.setFixedWidth(180)
        self._pdf_btn.setVisible(False)
        self._pdf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pdf_btn.setStyleSheet(f"""
            QPushButton {{
                background: {S.ACCENT_PRIMARY};
                color: #FFFFFF;
                border: none;
                border-radius: {S.RADIUS_SM}px;
                font-size: {S.FONT_SIZE_BODY}px;
                font-weight: 600;
                padding: 0 16px;
                letter-spacing: 0.5px;
            }}
            QPushButton:hover {{
                background: {S.ACCENT_SECONDARY};
            }}
            QPushButton:pressed {{
                background: {S.ACCENT_PRIMARY};
                opacity: 0.8;
            }}
        """)
        self._pdf_btn.clicked.connect(self._download_pdf)
        header.addWidget(self._pdf_btn)

        self._scan_btn = QPushButton("Start Scan")
        self._scan_btn.setFixedHeight(36)
        self._scan_btn.setFixedWidth(120)
        self._scan_btn.clicked.connect(self._toggle_scan)
        header.addWidget(self._scan_btn)
        root.addLayout(header)

        desc = QLabel("Full hardware forensics: identity, age verification, battery, SMART, thermal history, GPU, RAM, fan, drivers, network, peripherals, benchmark, parts replacement, and final verdict.")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        root.addWidget(desc)

        # Progress
        self._progress = QProgressBar()
        self._progress.setFixedHeight(10)
        self._progress.setValue(0)
        root.addWidget(self._progress)

        self._status_lbl = QLabel("Ready to scan.")
        self._status_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_SECONDARY};")
        root.addWidget(self._status_lbl)

        # Stage list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        self._stage_layout = QVBoxLayout(scroll_widget)
        self._stage_layout.setSpacing(4)
        self._stage_layout.setContentsMargins(0, 0, 0, 0)

        self._stage_rows = []
        stage_names = [
            "System Identity", "TRUE Activation Date", "Battery Forensics",
            "Disk SMART Deep Read", "CPU Thermal History", "GPU Audit",
            "RAM Integrity Check", "Fan & Cooling Audit", "Driver & Hardware Event Scan",
            "Network & Security Audit", "Peripheral Health Check", "Performance Benchmark",
            "Parts Replacement Detection", "Forensic Report Generation"
        ]
        for i, name in enumerate(stage_names):
            row = self._create_stage_row(i + 1, name)
            self._stage_layout.addWidget(row)

        # Verdict area
        self._verdict_frame = QFrame()
        self._verdict_frame.setStyleSheet(S.card_frame_style())
        self._verdict_frame.setVisible(False)
        vl = QVBoxLayout(self._verdict_frame)
        vl.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)

        vh = QLabel("VERDICT")
        vh.setStyleSheet(S.overline_style())
        vl.addWidget(vh)

        self._verdict_text = QLabel("")
        self._verdict_text.setWordWrap(True)
        self._verdict_text.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
        vl.addWidget(self._verdict_text)

        self._stage_layout.addWidget(self._verdict_frame)
        self._stage_layout.addStretch()

        scroll.setWidget(scroll_widget)
        root.addWidget(scroll, 1)

    def _create_stage_row(self, num, name):
        frame = QFrame()
        frame.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_SM}px; border: 1px solid {S.BORDER_SUBTLE};")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(S.SPACE_MD, S.SPACE_SM, S.SPACE_MD, S.SPACE_SM)

        num_lbl = QLabel(f"{num:02d}")
        num_lbl.setFixedWidth(30)
        num_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; font-weight: 600; color: {S.TEXT_MUTED};")
        lay.addWidget(num_lbl)

        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
        lay.addWidget(name_lbl, 1)

        status = QLabel("Pending")
        status.setFixedWidth(80)
        status.setAlignment(Qt.AlignmentFlag.AlignRight)
        status.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_MUTED};")
        lay.addWidget(status)

        self._stage_rows.append({"frame": frame, "num": num_lbl, "name": name_lbl, "status": status})
        return frame

    def _toggle_scan(self):
        if self._is_scanning:
            if self.agent:
                self.agent.cancel()
            self._scan_btn.setText("Start Scan")
            self._is_scanning = False
            self._status_lbl.setText("Scan cancelled.")
        else:
            self._start_scan()

    def _start_scan(self):
        if not self.agent:
            self._status_lbl.setText("Forensic agent not initialized.")
            return

        self._is_scanning = True
        self._scan_btn.setText("Cancel")
        self._verdict_frame.setVisible(False)
        self._pdf_btn.setVisible(False)
        self._last_report = None
        self._progress.setValue(0)

        # Reset rows
        for row in self._stage_rows:
            row["status"].setText("Pending")
            row["status"].setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_MUTED};")
            row["frame"].setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_SM}px; border: 1px solid {S.BORDER_SUBTLE};")

        self.agent.start()

    def _on_stage_started(self, num, name):
        if 1 <= num <= 14:
            row = self._stage_rows[num - 1]
            row["status"].setText("Running...")
            row["status"].setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.ACCENT_PRIMARY}; font-weight: 600;")
            row["frame"].setStyleSheet(f"background: {S.BG_ELEVATED}; border-radius: {S.RADIUS_SM}px; border: 1px solid {S.ACCENT_PRIMARY};")
        self._status_lbl.setText(f"Stage {num}: {name}...")

    def _on_stage_completed(self, num, result):
        if 1 <= num <= 14:
            row = self._stage_rows[num - 1]
            duration = result.get("_duration_s", "")
            dur_str = f" {duration}s" if duration else ""
            row["status"].setText(f"Pass{dur_str}")
            row["status"].setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.HEALTHY}; font-weight: 600;")
            row["frame"].setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_SM}px; border: 1px solid {S.HEALTHY};")

    def _on_stage_failed(self, num, error):
        if 1 <= num <= 14:
            row = self._stage_rows[num - 1]
            row["status"].setText("Failed")
            row["status"].setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.CRITICAL}; font-weight: 600;")
            row["frame"].setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_SM}px; border: 1px solid {S.CRITICAL};")

    def _on_progress(self, val):
        self._progress.setValue(val)

    def _on_scan_completed(self, report):
        self._is_scanning = False
        self._scan_btn.setText("Start Scan")
        self._progress.setValue(100)
        self._status_lbl.setText("Scan complete.")
        self._last_report = report

        # Show the PDF download button
        self._pdf_btn.setVisible(True)

        # Show verdict
        verdict = report.get("verdict", {})
        v = verdict.get("verdict", "BUY")
        headline = verdict.get("headline", "")
        summary = verdict.get("risk_summary", "")
        reasons = verdict.get("verdict_reasons", [])
        positives = verdict.get("positives", [])
        negotiations = verdict.get("negotiation_points", [])
        sii = report.get("sii_score", 0)

        color_map = {"BUY": S.HEALTHY, "CAUTION": S.WARNING, "AVOID": S.CRITICAL}
        v_color = color_map.get(v, S.TEXT_SECONDARY)

        lines = [f"<h2 style='color: {v_color};'>{v} -- {headline}</h2>"]
        lines.append(f"<p style='color: {S.TEXT_SECONDARY};'>{summary}</p>")
        lines.append(f"<p><b>Forensic SII:</b> {sii:.1f}/100</p>")

        if reasons:
            lines.append(f"<p style='color: {S.TEXT_SECONDARY};'><b>Issues Found:</b></p><ul>")
            for r in reasons:
                lines.append(f"<li style='color: {S.TEXT_PRIMARY};'>{r}</li>")
            lines.append("</ul>")

        if positives:
            lines.append(f"<p style='color: {S.HEALTHY};'><b>Positive Findings:</b></p><ul>")
            for p in positives:
                lines.append(f"<li style='color: {S.TEXT_PRIMARY};'>{p}</li>")
            lines.append("</ul>")

        if negotiations:
            lines.append(f"<p style='color: {S.MONITOR};'><b>Negotiation Points:</b></p><ul>")
            for n in negotiations:
                lines.append(f"<li style='color: {S.TEXT_PRIMARY};'>{n}</li>")
            lines.append("</ul>")

        self._verdict_text.setText("\n".join(lines))
        self._verdict_frame.setVisible(True)

    def _download_pdf(self):
        """Generate and save the forensic PDF report."""
        if not self._last_report:
            self._status_lbl.setText("No scan report available. Run a scan first.")
            return

        # Default filename with timestamp
        default_name = f"SysHealth_Forensic_Report_{time.strftime('%Y%m%d_%H%M%S')}.pdf"
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        default_path = os.path.join(desktop, default_name)

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Forensic Report as PDF",
            default_path,
            "PDF Files (*.pdf);;All Files (*)"
        )

        if not file_path:
            return  # User cancelled

        try:
            from agents.agent2_forensic.pdf_report import ForensicPDFReport
            generator = ForensicPDFReport()
            success = generator.generate(self._last_report, file_path)

            if success:
                self._status_lbl.setText(f"PDF saved successfully: {os.path.basename(file_path)}")
                QMessageBox.information(
                    self,
                    "Report Saved",
                    f"Forensic PDF report has been saved to:\n{file_path}",
                    QMessageBox.StandardButton.Ok
                )
            else:
                self._status_lbl.setText("PDF generation failed. Check if reportlab is installed.")
                QMessageBox.warning(
                    self,
                    "PDF Generation Failed",
                    "Could not generate the PDF report.\nPlease ensure the 'reportlab' package is installed.",
                    QMessageBox.StandardButton.Ok
                )
        except Exception as e:
            self._status_lbl.setText(f"PDF export error: {str(e)}")
            QMessageBox.critical(
                self,
                "Export Error",
                f"An error occurred while generating the report:\n{str(e)}",
                QMessageBox.StandardButton.Ok
            )
