from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QFormLayout, QComboBox, QCheckBox, QFrame, QHBoxLayout
import ui.styles as S

class SettingsPanel(QWidget):
    """
    Feature 5: Industrial Settings Panel
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        
        title = QLabel("Industrial Configuration")
        title.setStyleSheet(S.section_title_style())
        lay.addWidget(title)
        
        form_frame = QFrame()
        form_frame.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: {S.RADIUS_MD}px; border: 1px solid {S.BORDER_DEFAULT};")
        form_lay = QVBoxLayout(form_frame)
        form_lay.setContentsMargins(20, 20, 20, 20)
        
        form = QFormLayout()
        form.setSpacing(20)
        
        # 1. Telemetry Polling Rate
        self.polling_combo = QComboBox()
        self.polling_combo.addItems(["100ms (High-Frequency Industrial)", "500ms (Standard Desktop)", "1000ms (Eco Mode)", "5000ms (Background Logging)"])
        self.polling_combo.setStyleSheet(f"padding: 5px; border-radius: 4px; background: {S.BG_INPUT}; color: {S.TEXT_PRIMARY}; border: 1px solid {S.BORDER_DEFAULT};")
        form.addRow(QLabel("Telemetry Polling Rate:"), self.polling_combo)
        
        # 2. Strict Anomaly Enforcement Mode
        self.strict_mode_chk = QCheckBox("Enable Strict Anomaly Enforcement Mode (EDITH will auto-terminate anomalous processes)")
        self.strict_mode_chk.setStyleSheet(f"color: {S.ACCENT_WARN}; font-weight: bold;")
        form.addRow("", self.strict_mode_chk)
        
        # 3. DB Export
        self.export_btn = QPushButton("Export All System Logs (.duckdb)")
        self.export_btn.setStyleSheet(f"background: {S.BG_CARD}; color: {S.TEXT_PRIMARY}; border: 1px solid {S.BORDER_DEFAULT}; border-radius: 4px; padding: 6px 12px;")
        form.addRow(QLabel("Data Governance:"), self.export_btn)
        
        # 4. LLM API Key
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("sk-api-key...")
        self.api_key_input.setStyleSheet(f"padding: 5px; border-radius: 4px; background: {S.BG_INPUT}; color: {S.TEXT_PRIMARY}; border: 1px solid {S.BORDER_DEFAULT};")
        form.addRow(QLabel("AI Engine API Key:"), self.api_key_input)
        
        form_lay.addLayout(form)
        lay.addWidget(form_frame)
        
        # Save Button
        save_lay = QHBoxLayout()
        save_lay.addStretch()
        self.save_btn = QPushButton("APPLY CONFIGURATION")
        self.save_btn.setStyleSheet(f"background: {S.ACCENT_PRIMARY}; color: {S.BG_PRIMARY}; font-weight: bold; font-family: 'Garamond'; border-radius: {S.RADIUS_SM}px; padding: 10px 24px;")
        save_lay.addWidget(self.save_btn)
        
        lay.addLayout(save_lay)
        lay.addStretch()
