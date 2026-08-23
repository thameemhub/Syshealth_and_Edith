"""
SysHealth+ v3.0 -- Settings Tab
API key management, GPS service center discovery, preferences.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QFrame, QPushButton, QLineEdit, QScrollArea,
                              QComboBox, QCheckBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
import ui.styles as S
import os
import webbrowser


class LocationWorker(QThread):
    """Background worker for GPS-based service center lookup."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def run(self):
        try:
            from engine.location_service import LocationService
            ls = LocationService()
            info = ls.get_support_info()
            self.finished.emit(info)
        except Exception as e:
            self.error.emit(str(e))


class SettingsTab(QWidget):
    """Settings page with API key, GPS service, and preferences."""

    def __init__(self, db, chatbot=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.chatbot = chatbot
        self._worker = None
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_LG)
        root.setSpacing(S.SPACE_LG)

        title = QLabel("Settings")
        title.setStyleSheet(S.section_title_style())
        root.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        lay = QVBoxLayout(scroll_widget)
        lay.setSpacing(S.SPACE_LG)
        lay.setContentsMargins(0, 0, 0, 0)

        # Section: AI API Key
        lay.addWidget(self._build_api_section())

        # Section: Service Center Discovery
        lay.addWidget(self._build_gps_section())

        # Section: Device Info
        lay.addWidget(self._build_device_section())

        # Section: About
        lay.addWidget(self._build_about_section())

        lay.addStretch()
        scroll.setWidget(scroll_widget)
        root.addWidget(scroll, 1)

    def _build_section_frame(self, title_text: str) -> tuple:
        frame = QFrame()
        frame.setStyleSheet(S.card_frame_style())
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)
        lay.setSpacing(S.SPACE_MD)

        title = QLabel(title_text)
        title.setStyleSheet(S.overline_style())
        lay.addWidget(title)
        return frame, lay

    def _build_api_section(self):
        frame, lay = self._build_section_frame("AI ASSISTANT API KEY")

        desc = QLabel("Enter your Claude API key to enable online AI mode in the chatbot.\nGet a key from console.anthropic.com")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        lay.addWidget(desc)

        key_row = QHBoxLayout()
        self._api_key_input = QLineEdit()
        self._api_key_input.setPlaceholderText("sk-ant-api03-...")
        self._api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_input.setFixedHeight(36)

        # Try to load existing key
        try:
            key_path = os.path.join(self.db.data_dir, "credentials", "claude_api_key.txt")
            if os.path.exists(key_path):
                with open(key_path) as f:
                    key = f.read().strip()
                    if key:
                        self._api_key_input.setText(key)
        except Exception:
            pass

        key_row.addWidget(self._api_key_input, 1)

        save_btn = QPushButton("Save Key")
        save_btn.setFixedWidth(100)
        save_btn.setFixedHeight(36)
        save_btn.clicked.connect(self._save_api_key)
        key_row.addWidget(save_btn)

        lay.addLayout(key_row)

        self._api_status = QLabel("")
        self._api_status.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_MUTED};")
        lay.addWidget(self._api_status)

        return frame

    def _save_api_key(self):
        key = self._api_key_input.text().strip()
        if not key:
            self._api_status.setText("No key entered.")
            self._api_status.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.CRITICAL};")
            return

        try:
            cred_dir = os.path.join(self.db.data_dir, "credentials")
            os.makedirs(cred_dir, exist_ok=True)
            key_path = os.path.join(cred_dir, "claude_api_key.txt")
            with open(key_path, "w") as f:
                f.write(key)

            if self.chatbot:
                self.chatbot.set_api_key(key)

            self._api_status.setText("API key saved successfully.")
            self._api_status.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.HEALTHY};")
        except Exception as e:
            self._api_status.setText(f"Error saving key: {e}")
            self._api_status.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.CRITICAL};")

    def _build_gps_section(self):
        frame, lay = self._build_section_frame("SERVICE CENTER DISCOVERY")

        desc = QLabel("Find official service centers near you based on your device brand and location.\nUses IP-based geolocation (no GPS hardware required).")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        lay.addWidget(desc)

        # Brand override
        brand_row = QHBoxLayout()
        brand_lbl = QLabel("Device Brand:")
        brand_lbl.setFixedWidth(100)
        brand_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
        brand_row.addWidget(brand_lbl)

        self._brand_combo = QComboBox()
        self._brand_combo.addItems(["Auto-Detect", "Dell", "Lenovo", "HP", "ASUS", "Acer", "Apple", "MSI", "Other"])
        self._brand_combo.setFixedHeight(32)
        brand_row.addWidget(self._brand_combo, 1)
        lay.addLayout(brand_row)

        # Manual city
        city_row = QHBoxLayout()
        city_lbl = QLabel("City Override:")
        city_lbl.setFixedWidth(100)
        city_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
        city_row.addWidget(city_lbl)

        self._city_input = QLineEdit()
        self._city_input.setPlaceholderText("Leave blank for auto-detect via IP")
        self._city_input.setFixedHeight(32)
        city_row.addWidget(self._city_input, 1)
        lay.addLayout(city_row)

        # Search button
        btn_row = QHBoxLayout()
        self._search_btn = QPushButton("Find Service Centers")
        self._search_btn.setFixedHeight(36)
        self._search_btn.clicked.connect(self._search_service_centers)
        btn_row.addWidget(self._search_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        # Result area
        self._gps_result = QLabel("")
        self._gps_result.setWordWrap(True)
        self._gps_result.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_SECONDARY};")
        self._gps_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self._gps_result.setOpenExternalLinks(True)
        lay.addWidget(self._gps_result)

        return frame

    def _search_service_centers(self):
        self._search_btn.setEnabled(False)
        self._search_btn.setText("Searching...")
        self._gps_result.setText("Detecting location...")

        self._worker = LocationWorker()
        self._worker.finished.connect(self._on_gps_result)
        self._worker.error.connect(self._on_gps_error)
        self._worker.start()

    def _on_gps_result(self, info):
        self._search_btn.setEnabled(True)
        self._search_btn.setText("Find Service Centers")

        brand = self._brand_combo.currentText()
        if brand == "Auto-Detect":
            brand = info.get("brand", "Unknown")

        city = self._city_input.text().strip()
        if not city:
            city = info.get("city", "Unknown")

        url = info.get("maps_url", "")

        self._gps_result.setText(
            f"<b>Brand:</b> {brand}<br>"
            f"<b>Location:</b> {city}<br>"
            f"<b>Status:</b> {info.get('location_status', 'Unknown')}<br><br>"
            f"<a href='{url}' style='color: {S.ACCENT_PRIMARY};'>Open in Google Maps</a>"
        )
        self._gps_result.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")

    def _on_gps_error(self, error):
        self._search_btn.setEnabled(True)
        self._search_btn.setText("Find Service Centers")
        self._gps_result.setText(f"Error: {error}")
        self._gps_result.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.CRITICAL};")

    def _build_device_section(self):
        frame, lay = self._build_section_frame("DEVICE INFORMATION")

        identity = self.db.get_device_identity()
        if identity:
            for key, label in [("cpu_model", "CPU"), ("gpu_model", "GPU"),
                               ("os_version", "OS"), ("ram_gb", "RAM")]:
                row = QHBoxLayout()
                k_lbl = QLabel(label)
                k_lbl.setFixedWidth(60)
                k_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_SECONDARY};")
                row.addWidget(k_lbl)
                v_lbl = QLabel(str(identity.get(key, "Unknown")))
                v_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY};")
                row.addWidget(v_lbl, 1)
                lay.addLayout(row)
        else:
            no_lbl = QLabel("Device identity not yet detected. Run the application for a few minutes.")
            no_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_MUTED};")
            lay.addWidget(no_lbl)

        return frame

    def _build_about_section(self):
        frame, lay = self._build_section_frame("ABOUT")

        info_text = QLabel(
            "SysHealth+ v3.0\n"
            "Predictive Maintenance Edge AI Platform\n\n"
            "Offline-first hardware diagnostics with real-time monitoring,\n"
            "14-stage forensic deep scan, and autonomous remediation.\n\n"
            "Built with Python, PyQt6, and DuckDB."
        )
        info_text.setWordWrap(True)
        info_text.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_SECONDARY}; line-height: 1.6;")
        lay.addWidget(info_text)

        return frame
