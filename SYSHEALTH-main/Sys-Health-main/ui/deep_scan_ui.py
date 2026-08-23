"""
SysHealth+ v2.0 -- Deep Scan Results (full-window overlay)
Plain English forensic report with component breakdown.
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QProgressBar, QScrollArea,
                              QWidget, QFrame, QGridLayout, QFileDialog)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QTextDocument
from PyQt6.QtPrintSupport import QPrinter
import ui.styles as S


class ScanWorker(QThread):
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    finished = pyqtSignal(object)

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine

    def run(self):
        self.engine.set_callbacks(self.progress.emit, self.status.emit, lambda r: None)
        report = self.engine.run_scan()
        self.finished.emit(report)


class DeepScanDialog(QDialog):
    """14-stage forensic scan: progress then plain-English report."""

    def __init__(self, scan_engine, parent=None):
        super().__init__(parent)
        self.engine = scan_engine
        self._report = None
        self.setWindowTitle("SysHealth+ Full Diagnostic")
        self.setMinimumSize(720, 600)
        self.setStyleSheet(f"background: {S.BG_BASE};")
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(16)

        # Top bar
        top = QHBoxLayout()
        back = QPushButton("<  Back")
        back.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 13px; padding: 4px 12px;")
        back.clicked.connect(self.close)
        top.addWidget(back)
        top.addStretch()
        title = QLabel("FULL DIAGNOSTIC REPORT")
        title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        top.addWidget(title)
        top.addStretch()

        self.export_btn = QPushButton("Export PDF")
        self.export_btn.setStyleSheet(f"""
            QPushButton {{ background: {S.BG_ELEVATED}; color: {S.TEXT_PRIMARY};
                          border: 1px solid {S.BORDER}; border-radius: 6px;
                          padding: 4px 12px; font-size: 11px; }}
            QPushButton:hover {{ background: {S.BG_HOVER}; }}
        """)
        self.export_btn.clicked.connect(self._export_pdf)
        self.export_btn.setVisible(False)
        top.addWidget(self.export_btn)
        
        root.addLayout(top)

        # Progress
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)
        self.progress.setStyleSheet(f"""
            QProgressBar {{ background: {S.BORDER}; border: none; border-radius: 1px; }}
            QProgressBar::chunk {{ background: {S.HEALTHY}; border-radius: 1px; }}
        """)
        root.addWidget(self.progress)

        self.status_lbl = QLabel("Tap Start to begin...")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 13px;")
        root.addWidget(self.status_lbl)

        # Report scroll (hidden until scan done)
        self.report_scroll = QScrollArea()
        self.report_scroll.setWidgetResizable(True)
        self.report_scroll.setVisible(False)
        root.addWidget(self.report_scroll, 1)

        # Start button
        self.start_btn = QPushButton("START DIAGNOSTIC")
        self.start_btn.setFixedHeight(42)
        self.start_btn.setStyleSheet(f"""
            QPushButton {{ background: {S.HEALTHY}; color: {S.TEXT_ON_ACCENT};
                          border-radius: 10px; font-size: 12px; font-weight: 700;
                          letter-spacing: 1.5px; }}
            QPushButton:hover {{ background: #00cc8e; }}
        """)
        self.start_btn.clicked.connect(self._start)
        root.addWidget(self.start_btn)

    def _start(self):
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Scanning...")
        self.worker = ScanWorker(self.engine)
        self.worker.progress.connect(self._prog)
        self.worker.status.connect(self._stat)
        self.worker.finished.connect(self._done)
        self.worker.start()

    def _prog(self, pct):
        self.progress.setValue(pct)

    def _stat(self, text):
        self.status_lbl.setText(text)

    def _done(self, report):
        self._report = report
        self.start_btn.setText("Complete")
        self.start_btn.setVisible(False)
        self.export_btn.setVisible(True)
        self.report_scroll.setVisible(True)
        self._render(report)

    def _render(self, r):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(16)
        lay.setContentsMargins(0, 8, 0, 8)

        # Verdict banner
        verdict_frame = self._card()
        vl = QVBoxLayout(verdict_frame)
        vl.setSpacing(8)
        score_row = QHBoxLayout()
        sc = QLabel(f"{r.sii_score:.0f}")
        sc.setStyleSheet(f"font-size: 48px; font-weight: 300; color: {S.status_color(r.sii_score)};")
        score_row.addWidget(sc)
        score_row.addSpacing(12)
        st = QLabel(f"{S.status_label(r.sii_score)}\n{S.status_sentence(r.sii_score)}")
        st.setWordWrap(True)
        st.setStyleSheet(f"font-size: 14px; color: {S.TEXT_PRIMARY};")
        score_row.addWidget(st, 1)
        vl.addLayout(score_row)
        lay.addWidget(verdict_frame)

        # Component grid
        grid_title = QLabel("COMPONENT BREAKDOWN")
        grid_title.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        lay.addWidget(grid_title)

        grid = QGridLayout()
        grid.setSpacing(10)
        components = [
            ("Processor", r.thermal_summary.get("current_temp", 0), "C", 80),
            ("Memory", r.ram_check.get("percent", 0), "%", 75),
            ("Storage", r.disk_health.get("health_pct", 100) if isinstance(r.disk_health, dict) else 100, "%", None),
            ("Graphics", r.gpu_audit.get("gpu_temp", 0) if isinstance(r.gpu_audit, dict) else 0, "C", 83),
        ]
        for i, (name, val, unit, threshold) in enumerate(components):
            card = self._comp_card(name, val, unit, threshold)
            grid.addWidget(card, i // 2, i % 2)
        lay.addLayout(grid)

        # Usage history
        usage = self._card()
        ul = QVBoxLayout(usage)
        ut = QLabel("HISTORY & USAGE")
        ut.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        ul.addWidget(ut)
        age = r.usage_history.get("install_days", 0)
        daily_h = round(r.usage_history.get("uptime_hours", 0) / max(1, age), 1)
        ul.addWidget(self._txt(f"This computer has been used for {age} days."))
        ul.addWidget(self._txt(f"Average daily use: about {daily_h} hours."))
        lay.addWidget(usage)

        # What to do
        actions_frame = self._card()
        al = QVBoxLayout(actions_frame)
        at = QLabel("WHAT TO DO")
        at.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        al.addWidget(at)
        recs = self._recommendations(r)
        for i, rec in enumerate(recs, 1):
            al.addWidget(self._txt(f"{i}.  {rec}"))
        lay.addWidget(actions_frame)

        # Buyer recommendation
        buyer = self._card()
        bl = QVBoxLayout(buyer)
        bt = QLabel("SHOULD YOU BUY THIS DEVICE?")
        bt.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        bl.addWidget(bt)
        br = QLabel(r.buyer_recommendation)
        br.setWordWrap(True)
        color = S.HEALTHY if "BUY" in r.buyer_recommendation and "CAUTION" not in r.buyer_recommendation else (
            S.MONITOR if "CAUTION" in r.buyer_recommendation else S.CRITICAL)
        br.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {color};")
        bl.addWidget(br)
        lay.addWidget(buyer)

        # Service Centers
        service = self._card()
        sl = QVBoxLayout(service)
        mfg = r.device_identity.get("manufacturer", "Unknown").lower()
        st = QLabel(f"AUTHORIZED SERVICE CENTERS")
        st.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        sl.addWidget(st)
        
        brand = "General"
        if "lenovo" in mfg: brand = "Lenovo"
        elif "dell" in mfg: brand = "Dell"
        elif "hp" in mfg or "hewlett" in mfg: brand = "HP"
        elif "asus" in mfg: brand = "ASUS"
        elif "acer" in mfg: brand = "Acer"
        elif "apple" in mfg: brand = "Apple"

        sl.addWidget(self._txt(f"Based on your device brand ({brand}), here is how to find support:"))
        if brand == "Lenovo":
            sl.addWidget(self._txt("• Visit pcsupport.lenovo.com/serviceprovider\n• Call Lenovo Support (check local number on lenovo.com)"))
        elif brand == "Dell":
            sl.addWidget(self._txt("• Visit dell.com/support/home\n• Use the Dell SupportAssist app installed on this PC"))
        elif brand == "HP":
            sl.addWidget(self._txt("• Visit support.hp.com/service-center\n• Use the HP Support Assistant app"))
        elif brand == "Apple":
            sl.addWidget(self._txt("• Visit locate.apple.com\n• Contact Apple Support directly"))
        else:
            sl.addWidget(self._txt("• Check the manufacturer's official support website for authorized repair centers near you."))
        lay.addWidget(service)

        dur = QLabel(f"Scan completed in {r.scan_duration}s")
        dur.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 10px;")
        lay.addWidget(dur)
        lay.addStretch()
        self.report_scroll.setWidget(w)

    def _export_pdf(self):
        if not self._report: return
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Report", "SysHealth_Diagnostic_Report.pdf", "PDF Files (*.pdf)")
        if not file_path: return
        
        r = self._report
        html = f"""
        <h1>SysHealth+ Diagnostic Report</h1>
        <h3>System Integrity Index: {r.sii_score:.0f} - {S.status_label(r.sii_score)}</h3>
        <p><b>Verdict:</b> {r.verdict}</p>
        <hr>
        <h3>Component Breakdown</h3>
        <ul>
            <li>Processor Temp: {r.thermal_summary.get('current_temp', 'N/A')}C</li>
            <li>RAM Usage: {r.ram_check.get('percent', 'N/A')}%</li>
            <li>Storage Health: {r.disk_health.get('health_pct', 100) if isinstance(r.disk_health, dict) else 100}%</li>
            <li>GPU Temp: {r.gpu_audit.get('gpu_temp', 'N/A') if isinstance(r.gpu_audit, dict) else 'N/A'}C</li>
        </ul>
        <hr>
        <h3>Recommendations</h3>
        <ul>
        """
        for rec in self._recommendations(r):
            html += f"<li>{rec}</li>"
        html += f"""
        </ul>
        <hr>
        <p><i>Generated by SysHealth+ v2.0 on {r.device_identity.get('os', 'Unknown')}</i></p>
        """

        doc = QTextDocument()
        doc.setHtml(html)
        printer = QPrinter()
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(file_path)
        doc.print(printer)
        self.status_lbl.setText(f"Report saved to {file_path}")

    def _card(self):
        f = QFrame()
        f.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 12px; border: 1px solid {S.BORDER};")
        return f

    def _txt(self, text):
        l = QLabel(text)
        l.setWordWrap(True)
        l.setStyleSheet(f"font-size: 13px; color: {S.TEXT_PRIMARY}; padding: 2px 0;")
        return l

    def _comp_card(self, name, val, unit, threshold):
        f = QFrame()
        ok = (threshold is None) or (unit == "%" and val > 60) or (unit == "C" and val < threshold)
        icon = "OK" if ok else "!!"
        color = S.HEALTHY if ok else S.MONITOR
        f.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 10px; border: 1px solid {S.BORDER};")
        l = QVBoxLayout(f)
        l.setContentsMargins(14, 10, 14, 10)
        header = QLabel(f"{icon}  {name}")
        header.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {color};")
        l.addWidget(header)
        v = QLabel(f"{val:.0f}{unit}" if val else "N/A")
        v.setStyleSheet(f"font-size: 11px; color: {S.TEXT_SECONDARY};")
        l.addWidget(v)
        return f

    def _recommendations(self, r):
        recs = []
        temp = r.thermal_summary.get("current_temp", 0)
        if temp > 80:
            recs.append("Clean the laptop vents with compressed air")
        bat = r.battery_report
        if isinstance(bat, dict) and bat.get("available"):
            h = bat.get("health_pct", 100)
            if h < 60:
                recs.append("Battery is degraded -- consider replacing")
            else:
                recs.append(f"Battery is at {h:.0f}% health -- no action yet")
        disk = r.disk_health
        if isinstance(disk, dict):
            dh = disk.get("health_pct", 100)
            if dh < 60:
                recs.append("Storage is wearing out -- back up your data")
            else:
                recs.append("Storage is in great shape -- nothing to do")
        if not recs:
            recs.append("Everything looks good -- keep monitoring")
        return recs
