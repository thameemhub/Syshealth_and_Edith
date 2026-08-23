"""
SysHealth+ v4.0 — EDITH 3.0 Autonomy Tab
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QFrame, QPushButton, QScrollArea, QSplitter,
                              QTabWidget, QFileDialog)
from PyQt6.QtCore import Qt, QTimer
import ui.styles as S
import time

# Import new EDITH 3.0 widgets
try:
    from engine.edith.ui.live_monitor import LiveRuntimeMonitorWidget
    from engine.edith.ui.anomaly_dashboard import AnomalyDashboardWidget
    from engine.edith.ui.crash_prediction_panel import CrashPredictionPanel
    from engine.edith.ui.root_cause_viewer import RootCauseViewer
    from engine.edith.ui.recovery_history import RecoveryHistoryWidget
    from engine.edith.ui.confidence_gauge import ConfidenceGauge
    from engine.edith.ui.telemetry_graph import TelemetryGraphWidget
except ImportError as e:
    print(f"Error importing EDITH 3.0 UI modules: {e}")

class EdithTab(QWidget):
    """EDITH 3.0 tab with 8 panels."""

    def __init__(self, edith_agent=None, parent=None):
        super().__init__(parent)
        self.edith = edith_agent
        self._action_log = []
        self._fault_log = []
        self._setup_ui()

        if self.edith:
            # Legacy signals
            self.edith.action_taken.connect(self._on_action)
            self.edith.fault_detected.connect(self._on_fault)
            self.edith.status_changed.connect(self._on_status_changed)
            self.edith.report_generated.connect(self._on_report_generated)
            
            # EDITH 3.0 signals
            if hasattr(self.edith, 'processes_updated'):
                self.edith.processes_updated.connect(self._live_monitor.update_processes)
            if hasattr(self.edith, 'anomaly_detected'):
                self.edith.anomaly_detected.connect(self._anomaly_dashboard.update_anomalies)
            if hasattr(self.edith, 'crash_predicted'):
                self.edith.crash_predicted.connect(self._on_crash_predicted)
            if hasattr(self.edith, 'root_cause_ready'):
                self.edith.root_cause_ready.connect(self._root_cause_viewer.update_report)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._refresh)
        self._refresh_timer.start(5000)

    def _on_crash_predicted(self, predictions):
        if predictions:
            # Just show highest risk prediction
            highest = max(predictions, key=lambda x: x.get('probability', 0))
            self._crash_prediction.update_prediction(highest)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_LG)
        root.setSpacing(S.SPACE_LG)

        # Header
        header = QHBoxLayout()
        title = QLabel("EDITH 3.0 Behavioral Runtime Resilience Engine")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()

        self._status_badge = QLabel("MONITORING")
        self._status_badge.setStyleSheet(S.badge_style(S.HEALTHY))
        header.addWidget(self._status_badge)

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setFixedHeight(32)
        self._pause_btn.setFixedWidth(80)
        self._pause_btn.clicked.connect(self._toggle_pause)
        header.addWidget(self._pause_btn)
        root.addLayout(header)

        tab_widget = QTabWidget()

        # Tab 1: Legacy Faults & Actions
        fa_widget = self._build_legacy_faults_panel()
        tab_widget.addTab(fa_widget, "Legacy Faults")

        # Tab 2: Legacy Incident Reports
        report_widget = self._build_report_panel()
        tab_widget.addTab(report_widget, "Incident Reports")

        # Tab 3: Live Monitor
        try:
            self._live_monitor = LiveRuntimeMonitorWidget()
            tab_widget.addTab(self._live_monitor, "Live Monitor")
        except:
            self._live_monitor = QWidget()
            
        # Tab 4: Anomaly Dashboard
        try:
            self._anomaly_dashboard = AnomalyDashboardWidget()
            tab_widget.addTab(self._anomaly_dashboard, "Anomaly Dashboard")
        except:
            self._anomaly_dashboard = QWidget()

        # Tab 5 & 8: Crash Prediction & Confidence
        try:
            pred_widget = QWidget()
            pred_layout = QHBoxLayout(pred_widget)
            self._crash_prediction = CrashPredictionPanel()
            self._confidence_gauge = ConfidenceGauge()
            pred_layout.addWidget(self._crash_prediction, 2)
            pred_layout.addWidget(self._confidence_gauge, 1)
            tab_widget.addTab(pred_widget, "Prediction & Confidence")
        except:
            self._crash_prediction = QWidget()

        # Tab 6: Root Cause Viewer
        try:
            self._root_cause_viewer = RootCauseViewer()
            tab_widget.addTab(self._root_cause_viewer, "Root Cause Analysis")
        except:
            self._root_cause_viewer = QWidget()
            
        # Tab 7: Recovery History
        try:
            self._recovery_history = RecoveryHistoryWidget()
            tab_widget.addTab(self._recovery_history, "Recovery History")
        except:
            self._recovery_history = QWidget()

        root.addWidget(tab_widget, 1)

    def _build_legacy_faults_panel(self):
        faults_actions_widget = QWidget()
        fa_layout = QVBoxLayout(faults_actions_widget)
        fa_layout.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        fault_frame = QFrame()
        fault_frame.setStyleSheet(S.card_frame_style())
        fault_lay = QVBoxLayout(fault_frame)
        fh = QLabel("DETECTED FAULTS")
        fh.setStyleSheet(S.overline_style())
        fault_lay.addWidget(fh)
        self._fault_scroll = QScrollArea()
        self._fault_scroll.setWidgetResizable(True)
        self._fault_scroll.setStyleSheet("background: transparent; border: none;")
        fault_container = QWidget()
        self._fault_list = QVBoxLayout(fault_container)
        self._fault_list.setSpacing(S.SPACE_SM)
        self._no_fault_lbl = QLabel("No active faults detected.")
        self._no_fault_lbl.setStyleSheet(f"color: {S.HEALTHY}; font-size: {S.FONT_SIZE_BODY}px;")
        self._fault_list.addWidget(self._no_fault_lbl)
        self._fault_list.addStretch()
        self._fault_scroll.setWidget(fault_container)
        fault_lay.addWidget(self._fault_scroll, 1)
        splitter.addWidget(fault_frame)

        action_frame = QFrame()
        action_frame.setStyleSheet(S.card_frame_style())
        action_lay = QVBoxLayout(action_frame)
        ah = QLabel("ACTION LOG")
        ah.setStyleSheet(S.overline_style())
        action_lay.addWidget(ah)
        self._action_scroll = QScrollArea()
        self._action_scroll.setWidgetResizable(True)
        self._action_scroll.setStyleSheet("background: transparent; border: none;")
        action_container = QWidget()
        self._action_list = QVBoxLayout(action_container)
        self._no_action_lbl = QLabel("No autonomous actions taken yet.")
        self._action_list.addWidget(self._no_action_lbl)
        self._action_list.addStretch()
        self._action_scroll.setWidget(action_container)
        action_lay.addWidget(self._action_scroll, 1)
        splitter.addWidget(action_frame)
        splitter.setSizes([400, 600])
        fa_layout.addWidget(splitter, 1)
        return faults_actions_widget

    def _build_report_panel(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        header = QHBoxLayout()
        title = QLabel("INCIDENT REPORTS")
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._report_list_widget = QWidget()
        self._report_list_layout = QVBoxLayout(self._report_list_widget)
        self._no_report_lbl = QLabel("No incident reports generated yet.")
        self._report_list_layout.addWidget(self._no_report_lbl)
        self._report_list_layout.addStretch()
        scroll.setWidget(self._report_list_widget)
        layout.addWidget(scroll, 1)
        return container

    def _on_report_generated(self, report_data: dict):
        self._no_report_lbl.setVisible(False)
        card = QFrame()
        card_layout = QVBoxLayout(card)
        code_label = QLabel(f"{report_data.get('fault_code', 'Unknown')}")
        card_layout.addWidget(code_label)
        self._report_list_layout.insertWidget(0, card)

    def _toggle_pause(self):
        if not self.edith: return
        if self.edith._is_paused:
            self.edith.resume()
            self._pause_btn.setText("Pause")
        else:
            self.edith.pause()
            self._pause_btn.setText("Resume")

    def _on_status_changed(self, status):
        self._status_badge.setText(status)

    def _on_fault(self, fault_dict):
        self._no_fault_lbl.setVisible(False)
        card = QFrame()
        card_lay = QVBoxLayout(card)
        code = QLabel(fault_dict.get("fault_code", "Unknown"))
        card_lay.addWidget(code)
        self._fault_list.insertWidget(0, card)

    def _on_action(self, action_dict):
        self._no_action_lbl.setVisible(False)
        card = QFrame()
        lay = QHBoxLayout(card)
        act_lbl = QLabel(action_dict.get("action_id", "Unknown"))
        lay.addWidget(act_lbl)
        self._action_list.insertWidget(0, card)
        
        # Also add to new Recovery History
        if hasattr(self, '_recovery_history') and hasattr(self._recovery_history, 'add_action'):
            self._recovery_history.add_action(action_dict)

    def _refresh(self):
        if self.edith:
            self._on_status_changed(getattr(self.edith, 'operating_mode', 'MONITORING'))
