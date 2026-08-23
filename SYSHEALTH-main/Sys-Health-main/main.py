"""
SysHealth+ v4.0 — Entry Point
GPU detection → DB init → Thread orchestration → UI launch
"""

import sys
import os
import platform
import time

# Fix PyInstaller frozen path
if getattr(sys, 'frozen', False):
    base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    # Writable directory next to the executable for databases
    app_dir = os.path.dirname(sys.executable)
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(base, "PyQt6", "Qt6", "plugins", "platforms")
else:
    base = os.path.dirname(os.path.abspath(__file__))
    app_dir = base

# Global exception handlers for debugging frozen crashes
def global_except_hook(exctype, value, traceback):
    import traceback as tb
    log_path = os.path.join(app_dir, "crash_log.txt")
    try:
        with open(log_path, "w") as f:
            f.write("=== MAIN THREAD CRASH ===\n")
            tb.print_exception(exctype, value, traceback, file=f)
    except Exception:
        pass
    sys.__excepthook__(exctype, value, traceback)

sys.excepthook = global_except_hook

import threading
def global_thread_except_hook(args):
    import traceback as tb
    log_path = os.path.join(app_dir, "crash_log.txt")
    try:
        with open(log_path, "a") as f:
            f.write("=== THREAD CRASH ===\n")
            tb.print_exception(args.exc_type, args.exc_value, args.exc_traceback, file=f)
    except Exception:
        pass

threading.excepthook = global_thread_except_hook


# Load .env (Groq API key, etc.)
try:
    from dotenv import load_dotenv
    env_path = os.path.join(base, ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
    # Also check next to exe
    env_path2 = os.path.join(app_dir, ".env")
    if os.path.exists(env_path2):
        load_dotenv(env_path2, override=True)
except Exception:
    pass

# Ensure data directory exists (writable location)
DATA_DIR = os.path.join(app_dir, "data")
os.makedirs(DATA_DIR, exist_ok=True)


def main():
    from PyQt6.QtWidgets import QApplication, QMessageBox
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    from ui.themes.theme_loader import ThemeLoader
    from ui.styles import TOKENS
    ThemeLoader.load_theme(app, TOKENS)
    
    # Run startup validation
    from utils.runtime_paths import validate_resources
    errors = validate_resources()
    if errors:
        msg = QMessageBox()
        msg.setWindowTitle("SysHealth+ — Startup Error")
        msg.setIcon(QMessageBox.Icon.Critical)
        msg.setText("<b>EDITH cannot initialize — resources missing.</b>")
        msg.setInformativeText("\n".join(errors))
        msg.exec()
        sys.exit(1)

    # ── Phase 1: Core infrastructure ──────────────────────────────────────────
    from engine.database import DatabaseManager
    from engine.hot_buffer import HotBuffer, FlushThread
    from engine.gpu_detector import GPUInfo

    print("[INIT] Initializing DuckDB databases...")
    db = DatabaseManager(DATA_DIR)
    buffer = HotBuffer()

    print("[INIT] Detecting GPU configuration...")
    gpu_info = GPUInfo()
    print(f"  -> GPU: {gpu_info.gpu_name}")

    # Manage device identity and branding
    from engine.system_info import get_system_brand, get_cpu_model, get_os_info
    import psutil
    
    current_ident = db.get_device_identity()
    detected_brand = get_system_brand()
    cpu_model = get_cpu_model()
    os_name, os_ver = get_os_info()
    
    # If no identity OR brand is just the default 'Generic', perform a deep refresh
    if not current_ident or current_ident.get('brand', 'Generic') == 'Generic':
        print(f"[INIT] Updating device identity with detected brand: {detected_brand}")
        ram_gb = round(psutil.virtual_memory().total / (1024**3), 1)
        install_date = current_ident.get('install_date', int(time.time() * 1000)) if current_ident else int(time.time() * 1000)
        db.save_device_identity(cpu_model, gpu_info.gpu_name, f"{os_name} {os_ver}", ram_gb, install_date, detected_brand)

    # ── Phase 2: Start sensor threads ─────────────────────────────────────────
    from engine.hardware_monitor import HardwareMonitorFast, HardwareMonitorMedium, HardwareMonitorSlow
    from engine.smart_monitor import SmartMonitor
    from engine.battery_monitor import BatteryMonitor
    from engine.peripheral_monitor import PeripheralMonitor
    from engine.cyber_detector import CyberDetector
    from engine.edith_sensor_monitor import EdithSensorMonitor

    print("[INIT] Starting sensor threads...")
    hw_fast = HardwareMonitorFast(buffer)
    hw_medium = HardwareMonitorMedium(buffer, gpu_info)
    hw_slow = HardwareMonitorSlow(buffer)
    smart = SmartMonitor(buffer)
    battery = BatteryMonitor(buffer)
    peripheral = PeripheralMonitor(buffer)
    cyber = CyberDetector(buffer)
    edith_sensor = EdithSensorMonitor(buffer)

    hw_fast.start()
    hw_medium.start()
    hw_slow.start()
    smart.start()
    battery.start()
    peripheral.start()
    cyber.start()
    edith_sensor.start()
    print("  -> All sensor threads running")

    # ── Phase 3: Start intelligence threads ───────────────────────────────────
    from engine.sii_calculator import SIICalculator
    from engine.rul_calculator import RULCalculator
    from engine.rule_engine import RuleEngine
    from engine.correlation_engine import CorrelationEngine
    from engine.alert_engine import AlertEngine
    from agents.syshealth_agent import SysHealthAgent
    from engine.deep_scan import DeepScanEngine
    
    from agents.agent1_calendar.calendar_agent import CalendarAgent
    from agents.agent2_forensic.forensic_agent import ForensicAgent
    from agents.agent3_edith.edith_agent import EDITHAgent

    print("[INIT] Starting intelligence engines...")
    flush_thread = FlushThread(buffer, db)
    flush_thread.start()

    sii_calc = SIICalculator(buffer, db, cpu_model)
    sii_calc.start()

    rul_calc = RULCalculator(db, buffer)
    rule_engine = RuleEngine(buffer, db, cpu_model, gpu_info.gpu_name)
    corr_engine = CorrelationEngine(buffer)
    alert_engine = AlertEngine(db)
    deep_scan = DeepScanEngine(buffer, smart, battery, gpu_info, db)
    chatbot = SysHealthAgent(buffer, db, sii_calc, rul_calc, deep_scan)
    print("  -> Intelligence engines ready")

    # V3.0 Agents
    print("[INIT] Starting v3.0 Agents...")
    calendar_agent = CalendarAgent(db, rul_calc)
    forensic_agent = ForensicAgent(buffer, db)
    edith_agent = EDITHAgent(buffer, db, rul_calc)
    edith_agent.start()
    print("  -> v3.0 Agents running")

    # Start a periodic rule evaluation loop
    import threading
    def rule_loop():
        tick = 0
        while True:
            time.sleep(5)
            try:
                verdicts = rule_engine.evaluate_all()
                validated = corr_engine.validate(verdicts)
                alert_engine.process_verdicts(validated)
                
                tick += 1
                if tick % 12 == 0:  # Every 60 seconds
                    calendar_agent.sync_all()
            except Exception as e:
                pass
    threading.Thread(target=rule_loop, daemon=True).start()

    # ── Phase 4: Launch UI ────────────────────────────────────────────────────
    from ui.main_window import MainWindow
    
    from engine.recommendation_engine import RecommendationEngine
    from engine.os_intelligence import OSIntelligence
    
    rec_engine = RecommendationEngine(buffer, rule_engine)
    os_intel = OSIntelligence(buffer)
    
    window = MainWindow(db, buffer, rule_engine, corr_engine,
                        alert_engine, sii_calc, rul_calc, deep_scan,
                        chatbot, edith_agent, forensic_agent, calendar_agent,
                        peripheral, rec_engine, os_intel)
    
    window.show()
    print("[INIT] SysHealth+ v4.0 is running!")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
