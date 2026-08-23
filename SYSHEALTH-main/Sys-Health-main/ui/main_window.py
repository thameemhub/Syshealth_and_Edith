"""
SysHealth+ v4.0 — Main Window
Enterprise Grade 10-Panel Dashboard.
All mock data eradicated. Full EDITH signal integration.
"""

import sys
import time
import logging
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QPushButton, QStackedWidget, QLabel, QScrollArea
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
import ui.styles as S

from ui.widgets.status_pill import StatusPill

logger = logging.getLogger("SysHealth.MainWindow")


class TopNavBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(56)
        self.setStyleSheet(
            f"QFrame#TopBar {{ background-color: {S.BG_SURFACE}; "
            f"border-bottom: 1px solid {S.BORDER_DEFAULT}; }}"
        )
        
        lay = QHBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, 0, S.SPACE_XL, 0)
        
        # Brand
        brand = QLabel("SYSHEALTH+ v4")
        brand.setStyleSheet(
            f"font-size: 16px; font-weight: 800; color: {S.TEXT_PRIMARY}; "
            f"font-family: '{S.FONT_FAMILY}'; letter-spacing: 1px; background: transparent;"
        )
        lay.addWidget(brand)
        
        lay.addStretch()
        
        # Status pills
        self.edith_pill = StatusPill("EDITH ACTIVE", S.AI_PURPLE)
        self.auto_pill = StatusPill("AUTONOMOUS", S.HEALTHY)
        lay.addWidget(self.edith_pill)
        lay.addWidget(self.auto_pill)
        
        # Health score
        self.health = QLabel("100")
        self.health.setStyleSheet(
            f"font-size: 24px; font-weight: 700; color: {S.HEALTHY}; "
            f"font-family: '{S.FONT_MONO}'; margin-left: {S.SPACE_XL}px; background: transparent;"
        )
        lay.addWidget(self.health)


class Sidebar(QFrame):
    tab_switched = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(240)
        self.setStyleSheet(
            f"QFrame#Sidebar {{ background-color: {S.BG_SURFACE}; "
            f"border-right: 1px solid {S.BORDER_DEFAULT}; }}"
        )
        
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(0, 0, 0, 0)
        
        # Scroll area for navigation
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")
        
        content = QWidget()
        self.lay = QVBoxLayout(content)
        self.lay.setContentsMargins(0, S.SPACE_LG, 0, S.SPACE_LG)
        self.lay.setSpacing(4)
        
        self.btns = []
        
        # 10 Panels categorized
        categories = {
            "RUNTIME INTELLIGENCE": [
                (0, "Command Overview"),
                (1, "Live Process Monitor"),
                (2, "OS Runtime Metrics"),
                (3, "App Intelligence")
            ],
            "EDITH NEURAL ENGINE": [
                (4, "EDITH Console"),
                (5, "Prediction Center"),
                (6, "Recovery Timeline")
            ],
            "INDUSTRIAL FORENSICS": [
                (7, "Forensic Reports"),
            ],
            "COMMUNICATIONS": [
                (8, "AI Chat Assistant"),
                (9, "Alert Center")
            ]
        }
        
        for category, items in categories.items():
            cat_lbl = QLabel(category)
            cat_lbl.setStyleSheet(
                f"font-size: 10px; font-weight: 700; color: {S.TEXT_MUTED}; "
                f"letter-spacing: 1px; padding: 12px 16px 4px 16px; background: transparent;"
            )
            self.lay.addWidget(cat_lbl)
            
            for idx, lbl in items:
                btn = QPushButton(lbl)
                btn.setObjectName("NavBtn")
                btn.setFixedHeight(40)
                btn.setProperty("active", str(idx == 0).lower())
                
                # Active state styling is handled via QSS + dynamic properties
                btn.setStyleSheet(
                    f"QPushButton#NavBtn {{ text-align: left; padding: 0 16px; "
                    f"border: none; border-left: 3px solid transparent; "
                    f"font-size: 13px; font-weight: 500; color: {S.TEXT_SECONDARY}; "
                    f"background: transparent; border-radius: 0px; margin: 0; }} "
                    f"QPushButton#NavBtn:hover {{ color: {S.TEXT_PRIMARY}; "
                    f"background: {S.BG_ELEVATED}; }} "
                    f"QPushButton#NavBtn[active=\"true\"] {{ color: {S.ACCENT_PRIMARY}; "
                    f"border-left: 3px solid {S.ACCENT_PRIMARY}; "
                    f"background: rgba(56, 139, 253, 0.08); font-weight: 600; }}"
                )
                
                btn.clicked.connect(lambda checked, i=idx: self._on_btn_clicked(i))
                self.lay.addWidget(btn)
                self.btns.append((idx, btn))
                
        self.lay.addStretch()
        scroll.setWidget(content)
        main_lay.addWidget(scroll)
        
    def _on_btn_clicked(self, idx):
        for btn_idx, btn in self.btns:
            btn.setProperty("active", str(btn_idx == idx).lower())
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.tab_switched.emit(idx)


class MainWindow(QMainWindow):
    def __init__(self, db, buffer, rule_engine, corr_engine,
                 alert_engine, sii_calc, rul_calc, deep_scan,
                 chatbot, edith_agent, forensic_agent, calendar_agent,
                 peripheral, rec_engine, os_intel):
        super().__init__()
        self.setWindowTitle("SysHealth+ Industrial Forensics Engine v4.0")
        self.setMinimumSize(1400, 850)
        self.setStyleSheet(f"QMainWindow {{ background-color: {S.BG_BASE}; }}")
        
        self.db = db
        self.buffer = buffer
        self.rule_engine = rule_engine
        self.corr_engine = corr_engine
        self.alert_engine = alert_engine
        self.sii_calc = sii_calc
        self.rul_calc = rul_calc
        self.deep_scan = deep_scan
        
        self.syshealth_agent = chatbot
        self.edith_agent = edith_agent
        self.forensic_agent = forensic_agent
        self.calendar_agent = calendar_agent
        self.peripheral_monitor = peripheral
        self.rec_engine = rec_engine
        self.os_intel = os_intel
        
        self._setup_ui()
        self._connect_signals()
        
        # Master UI Timer for top bar (panels handle their own updates)
        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self._update_topbar)
        self.ui_timer.start(1000)
        
    def _setup_ui(self):
        cw = QWidget()
        cw.setObjectName("CentralWidget")
        cw.setStyleSheet(f"QWidget#CentralWidget {{ background: {S.BG_BASE}; }}")
        self.setCentralWidget(cw)
        
        root = QVBoxLayout(cw)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        
        self.topbar = TopNavBar()
        root.addWidget(self.topbar)
        
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        
        self.sidebar = Sidebar()
        self.sidebar.tab_switched.connect(self.switch_tab)
        body.addWidget(self.sidebar)
        
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: transparent;")
        self._init_pages()
        body.addWidget(self.stack, 1)
        
        root.addLayout(body)
        
    def _init_pages(self):
        # Import all 10 panels
        from ui.panels.live_metrics_panel import LiveMetricsPanel
        from ui.panels.process_monitor_panel import ProcessMonitorPanel
        from ui.panels.os_runtime_panel import OSRuntimePanel
        from ui.panels.edith_panel import AppIntelligencePanel
        from ui.panels.edith_console_panel import EdithConsolePanel
        from ui.panels.prediction_panel import PredictionPanel
        from ui.panels.recovery_panel import RecoveryPanel
        from ui.panels.forensic_reports_panel import ForensicReportsPanel
        from ui.panels.chat_panel import ChatPanel
        from ui.panels.alert_panel import AlertPanel
        
        # Initialize instances
        self.p_overview = LiveMetricsPanel(
            self.db, self.buffer, self.sii_calc, self.rul_calc,
            self.edith_agent, self.alert_engine, self.syshealth_agent
        )
        self.p_processes = ProcessMonitorPanel(self.edith_agent, self.buffer)
        self.p_os_runtime = OSRuntimePanel(self.buffer)
        self.p_app_intel = AppIntelligencePanel(self.edith_agent, self.buffer)
        self.p_edith_console = EdithConsolePanel(self.edith_agent)
        self.p_predictions = PredictionPanel(self.rul_calc, self.buffer)
        self.p_recovery = RecoveryPanel(self.db)
        self.p_forensic = ForensicReportsPanel(self.db, self.forensic_agent)
        self.p_chat = ChatPanel(self.syshealth_agent, self.buffer, self.edith_agent, self.alert_engine)
        self.p_alerts = AlertPanel(self.alert_engine, self.db)
        
        # Order must match the index numbers in Sidebar
        self.pages = {
            0: self.p_overview,
            1: self.p_processes,
            2: self.p_os_runtime,
            3: self.p_app_intel,
            4: self.p_edith_console,
            5: self.p_predictions,
            6: self.p_recovery,
            7: self.p_forensic,
            8: self.p_chat,
            9: self.p_alerts
        }
        
        for i in range(10):
            self.stack.addWidget(self.pages[i])
            
    def switch_tab(self, idx):
        self.stack.setCurrentIndex(idx)
        
    def _connect_signals(self):
        """Wire all cross-panel signals from background engines.
        
        Uses lambda wrappers to avoid PyQt6 @pyqtSlot signature
        compatibility errors in frozen/compiled mode.
        """
        def _safe_connect(signal, slot):
            """Connect a signal to a slot using a lambda wrapper to bypass
            pyqtSlot decorator signature checks."""
            try:
                signal.connect(lambda *args: slot(*args))
            except Exception as e:
                logger.warning(f"Signal connect failed: {e}")
        
        # 1. EDITH Signals
        if hasattr(self.edith_agent, 'processes_updated'):
            _safe_connect(self.edith_agent.processes_updated, self.p_processes.on_processes_updated)
            _safe_connect(self.edith_agent.processes_updated, self.p_app_intel.on_processes_updated)
            
        if hasattr(self.edith_agent, 'anomaly_detected'):
            _safe_connect(self.edith_agent.anomaly_detected, self.p_overview.on_anomaly_detected)
            _safe_connect(self.edith_agent.anomaly_detected, self.p_edith_console.on_anomaly_detected)
            _safe_connect(self.edith_agent.anomaly_detected, self.p_alerts.on_anomaly)
            _safe_connect(self.edith_agent.anomaly_detected, self.p_chat.on_anomaly_detected)
            
        if hasattr(self.edith_agent, 'root_cause_ready'):
            _safe_connect(self.edith_agent.root_cause_ready, self.p_edith_console.on_root_cause)
            
        if hasattr(self.edith_agent, 'approval_requested'):
            _safe_connect(self.edith_agent.approval_requested, self.p_edith_console.on_approval_request)
            
        if hasattr(self.edith_agent, 'action_taken'):
            _safe_connect(self.edith_agent.action_taken, self.p_edith_console.on_action_taken)
            _safe_connect(self.edith_agent.action_taken, self.p_recovery.on_action_taken)
            _safe_connect(self.edith_agent.action_taken, self.p_chat.on_action_taken)
            
        if hasattr(self.edith_agent, 'edith_notification'):
            _safe_connect(self.edith_agent.edith_notification, self.p_edith_console.on_notification)
            
        if hasattr(self.edith_agent, 'status_changed'):
            _safe_connect(self.edith_agent.status_changed, self.p_overview.on_edith_status)
            _safe_connect(self.edith_agent.status_changed, self.p_edith_console.on_status_changed)
            
        if hasattr(self.edith_agent, 'crash_predicted'):
            _safe_connect(self.edith_agent.crash_predicted, self.p_predictions.on_crash_predicted)
            
        # 2. Forensic Signals
        if hasattr(self.forensic_agent, 'report_generated'):
            _safe_connect(self.forensic_agent.report_generated, self.p_forensic.on_new_scan)
        if hasattr(self.forensic_agent, 'scan_completed'):
            _safe_connect(self.forensic_agent.scan_completed, self.p_chat.inject_forensic_context)
            
    def _update_topbar(self):
        """Update the TopNavBar from HotBuffer."""
        if not self.buffer:
            return
        try:
            latest = self.buffer.get_all_latest()
            if not latest:
                return
                
            sii = latest.get("sii", 0)
            if self.sii_calc:
                sii = getattr(self.sii_calc, '_sii', sii) or sii
                
            self.topbar.health.setText(f"{sii:.0f}")
            color = S.status_color(sii)
            self.topbar.health.setStyleSheet(
                f"font-size: 24px; font-weight: 700; color: {color}; "
                f"font-family: '{S.FONT_MONO}'; margin-left: {S.SPACE_XL}px; background: transparent;"
            )
            
        except Exception as e:
            logger.debug(f"Topbar update failed: {e}")
