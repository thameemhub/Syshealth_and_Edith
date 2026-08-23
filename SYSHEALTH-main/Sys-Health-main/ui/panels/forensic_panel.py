import time
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QProgressBar, QScrollArea, QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox
from PyQt6.QtCore import Qt, QThread, pyqtSignal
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

class ForensicPanel(QWidget):
    """
    Feature 3: Forensic Scan Report
    """
    def __init__(self, scan_engine=None, parent=None):
        super().__init__(parent)
        self.engine = scan_engine
        self.report = None
        self._setup_ui()

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        
        header = QHBoxLayout()
        title = QLabel("Forensic Deep Scan")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()
        
        self.export_btn = QPushButton("Export PDF")
        self.export_btn.setStyleSheet(S.segmented_control_style(False))
        self.export_btn.clicked.connect(self._export_pdf)
        self.export_btn.setVisible(False)
        header.addWidget(self.export_btn)
        lay.addLayout(header)
        
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setFixedHeight(4)
        lay.addWidget(self.progress)
        
        self.status_lbl = QLabel("Ready to start scan.")
        self.status_lbl.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 14px;")
        lay.addWidget(self.status_lbl)
        
        self.start_btn = QPushButton("BEGIN FORENSIC SCAN")
        self.start_btn.setFixedHeight(40)
        self.start_btn.setStyleSheet(f"background: {S.ACCENT_PRIMARY}; color: {S.BG_PRIMARY}; font-weight: bold; border-radius: {S.RADIUS_MD}px;")
        self.start_btn.clicked.connect(self._start_scan)
        lay.addWidget(self.start_btn)
        
        # Results area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.scroll.setVisible(False)
        
        self.results_container = QWidget()
        self.results_lay = QVBoxLayout(self.results_container)
        self.verdict_lbl = QLabel("")
        self.verdict_lbl.setWordWrap(True)
        self.verdict_lbl.setStyleSheet(f"font-size: 16px; font-weight: bold;")
        self.results_lay.addWidget(self.verdict_lbl)
        
        self.summary_lbl = QLabel("")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setStyleSheet(f"font-size: 14px; color: {S.TEXT_PRIMARY};")
        self.results_lay.addWidget(self.summary_lbl)
        
        self.results_lay.addStretch()
        self.scroll.setWidget(self.results_container)
        lay.addWidget(self.scroll, 1)

    def _start_scan(self):
        if not self.engine: return
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Scanning...")
        self.export_btn.setVisible(False)
        self.scroll.setVisible(False)
        self.progress.setValue(0)
        
        self.worker = ScanWorker(self.engine)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.status.connect(self.status_lbl.setText)
        self.worker.finished.connect(self._scan_complete)
        self.worker.start()

    def _scan_complete(self, report):
        self.report = report
        self.start_btn.setEnabled(True)
        self.start_btn.setText("RE-SCAN")
        self.export_btn.setVisible(True)
        self.scroll.setVisible(True)
        
        self.progress.setValue(100)
        self.status_lbl.setText("Scan Complete.")
        
        color = S.HEALTHY if report.sii_score >= 75 else (S.WARNING if report.sii_score >= 50 else S.CRITICAL)
        self.verdict_lbl.setText(f"Score: {report.sii_score:.1f}/100 - {report.verdict}")
        self.verdict_lbl.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {color};")
        
        self.summary_lbl.setText(report.buyer_recommendation)

    def _export_pdf(self):
        if not self.report: return
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Report", f"SysHealth_Forensic_Report_{time.strftime('%Y%m%d')}.pdf", "PDF Files (*.pdf)")
        if not file_path: return
        
        try:
            from engine.forensic_pdf import ForensicPDFReport
            gen = ForensicPDFReport()
            success = gen.generate(self.report, file_path)
            if success:
                QMessageBox.information(self, "Success", "PDF exported successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate PDF: {e}")
