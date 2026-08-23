# SysHealth+ v2.0 — Predictive Hardware Intelligence Suite

**SysHealth+** is a professional-grade, offline-first hardware diagnostic and predictive maintenance suite. Built for high-performance and reliability, it transitions away from heavy ML dependencies to a deterministic, rule-based architecture powered by **DuckDB** and **PyQt6**.

---

## 🚀 Key Features

### 🔍 14-Stage Forensic Deep Scan
A comprehensive system audit covering:
- **Hardware Identity & Lifecycle:** CPU, GPU, RAM, and motherboard manufacturing data.
- **Storage Integrity:** Multi-disk SMART analysis using `smartctl`.
- **Battery Forensics:** Capacity degradation, cycle counts, and RUL estimation.
- **Thermal & Cooling Audit:** Thermal stress history and fan bearing health.
- **Cyber Anomaly Detection:** Real-time monitoring for cryptomining and data exfiltration patterns.
- **Service Center Integration:** Automatically suggests authorized repair locations based on detected laptop brand (Lenovo, Dell, HP, ASUS, Apple, Acer).
- **Report Export:** Generate professional PDF diagnostic reports directly from the app.

### 📊 Real-Time Dashboard ("Obsidian Pulse")
- **SII (System Integrity Index):** A single, weighted score representing overall system health.
- **10 Parameter Grid:** Real-time cards for Processor Heat, Memory Usage, Storage Health, Cooling Fan, GPU, Battery, Network, Peripherals, Display, and Overall Load.
- **Live Trend Strip:** 60-minute multi-parameter sparklines for visual correlation.
- **AI Assistant Terminal:** An offline command parser for natural language queries (e.g., "check battery", "run scan").

### 🛡️ Core Design Principles
- **Deterministic AI:** Uses statistical process control (SPC) and industry-standard failure rules instead of "black-box" ML.
- **Offline-First:** Zero telemetry. No data ever leaves your machine.
- **High Performance:** Decoupled polling threads and an asynchronous DuckDB flush pipeline ensure a lag-free UI.

---

## 🏗️ Architecture & Data Pipeline

### The 3-Layer Rule Engine
1. **Layer 1 (Hard Limits):** Manufacturer MSR-based limits (e.g., TjMax).
2. **Layer 2 (Industry Rules):** Statistical failure patterns (e.g., sustained high thermal stress).
3. **Layer 3 (Personal Baseline):** Learns your device's "normal" over 14 days and detects subtle deviations (2.5σ).

### Persistence Layer: DuckDB
SysHealth+ uses three dedicated DuckDB files for optimal performance:
- `sensor_stream.duckdb`: Rolling 90-day telemetry.
- `syshealth_records.duckdb`: SII snapshots, alert logs, and scan reports.
- `device_meta.duckdb`: Baselines and hardware thresholds.

---

## 🛠️ Installation & Setup

### Requirements
- **OS:** Windows 10/11 (Primary Support), Linux, macOS.
- **Python:** 3.10 or higher.
- **External Dependencies:** `smartmontools` (bundled in binary version).

### Run from Source
1. Clone the repository.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```

### Building the Executable
To create a portable, standalone Windows `.exe`:
```bash
python build.py
```
*The output will be located in `dist/SysHealth+/SysHealth+.exe`.*

---

## ⌨️ Chat Commands
Interact with the internal assistant using these commands:
- `scan`: Trigger the 14-stage Deep Scan.
- `status`: Get a quick summary of the current SII and major components.
- `check [component]`: e.g., `check battery`, `check fan`, `check cpu`.
- `help`: List all available commands.

---

## 📂 Project Structure
```
├── config/                 # Thresholds, constants, and hardware MSRs
├── engine/                 # Core Intelligence
│   ├── database.py         # DuckDB Multi-file Manager
│   ├── hot_buffer.py       # Thread-safe deque & FlushThread
│   ├── rule_engine.py      # 3-Layer Deterministic Engine
│   ├── deep_scan.py        # 14-Stage Forensic Pipeline
│   └── ...                 # Specialized monitors (SMART, Battery, Cyber)
├── ui/                     # PyQt6 Obsidian Pulse Dashboard
│   ├── main_window.py      # 5-Zone Layout
│   ├── styles.py           # Design System & Palette
│   ├── onboarding.py       # First-launch Experience
│   └── deep_scan_ui.py     # Forensic Report & PDF Export
├── main.py                 # App Entry Point
└── build.py                # PyInstaller Orchestrator
```

---

## 📝 License
Proprietary / Internal Use. 

**SysHealth+ v2.0** — *Precision Hardware Diagnostics.*
