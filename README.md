# SysHealth+ — Predictive Hardware Intelligence Suite

> **Professional-grade, offline-first hardware diagnostics, predictive failure modelling, and autonomous remediation for Windows desktops and laptops.**

---

## Table of Contents

1. [What is SysHealth+?](#what-is-syshealth)
2. [Key Features](#key-features)
3. [Tech Stack](#tech-stack)
4. [Project Structure](#project-structure)
5. [Prerequisites](#prerequisites)
6. [Getting Started — Clone & Run](#getting-started--clone--run)
7. [Environment Variables](#environment-variables)
8. [Architecture & Full Workflow](#architecture--full-workflow)
   - [Stage 0 — Application Startup](#stage-0--application-startup)
   - [Stage 1 — Raw Sensor Inputs](#stage-1--raw-sensor-inputs)
   - [Stage 2 — Hot Buffer](#stage-2--hot-buffer-central-memory-store)
   - [Stage 3 — Persistence Layer (DuckDB)](#stage-3--persistence-layer-duckdb)
   - [Stage 4 — Intelligence Engines](#stage-4--intelligence-engines)
   - [Stage 5 — Agents](#stage-5--agents)
   - [Stage 6 — UI Data Flow](#stage-6--ui-data-flow)
9. [Agent 1 — Calendar Agent](#agent-1--calendar-agent)
10. [Agent 2 — Forensic Agent (14-Stage Deep Scan)](#agent-2--forensic-agent-14-stage-deep-scan)
11. [Agent 3 — EDITH](#agent-3--edith-autonomous-remediation-agent)
12. [Chat Commands (AI Assistant Terminal)](#chat-commands-ai-assistant-terminal)
13. [Building a Standalone Executable](#building-a-standalone-executable)
14. [Timing Reference](#timing-reference)
15. [Database Schema Reference](#database-schema-reference)
16. [License](#license)

---

## What is SysHealth+?

Modern operating systems expose **zero predictive intelligence** about hardware degradation. Users only discover problems when a battery suddenly dies, a drive fails and data is lost, or a fan seizes and the CPU throttles to near-zero speed.

**SysHealth+** closes this gap. It is a Python/PyQt6 desktop application that:

- Continuously monitors every hardware component (CPU, GPU, RAM, storage, battery, fans, peripherals, network)
- Computes a unified **System Integrity Index (SII)** — a single geometric-mean score across all health domains
- Predicts **Remaining Useful Life (RUL)** for each component with statistical confidence bands
- Autonomously remediates detectable software-level faults via **EDITH**, an always-running AI agent
- Runs a **14-stage forensic deep scan** producing a professional PDF report with a BUY / CAUTION / AVOID verdict for second-hand device buyers
- Schedules maintenance events in **Google Calendar** (or exports `.ics` files) based on predicted failure dates
- Detects **cryptomining malware and data exfiltration** patterns via hardware telemetry — with no signature database required
- Operates **entirely offline** — zero telemetry, no data leaves your machine

---

## Key Features

| Feature | Description |
|---|---|
| **System Integrity Index (SII)** | Single health score using geometric mean across Thermal, Storage, and Operational domains |
| **5-Formula RUL Engine** | Predicts days-to-failure for battery, SSD, HDD, fan, and overall system with confidence bands |
| **3-Layer Rule Engine** | Manufacturer hard limits → Industry patterns → Personalised 2.5σ baseline deviation |
| **14-Stage Forensic Scan** | Complete hardware audit: identity, battery, SMART, thermal history, GPU, RAM, drivers, security, and more |
| **BUY / CAUTION / AVOID Verdict** | Purchase decision engine with negotiation points for second-hand buyers |
| **EDITH Autonomous Agent** | Detects faults, executes OS-level remediation, verifies outcomes, and learns from history |
| **Calendar Agent** | Converts RUL predictions into colour-coded Google Calendar / iCal maintenance events |
| **Cyber Detector** | Detects cryptomining and data exfiltration patterns using hardware load signatures |
| **Obsidian Pulse Dashboard** | Real-time 10-parameter grid, 60-minute sparklines, and live alert bar |
| **Offline PDF Reports** | Professional forensic reports generated locally via ReportLab |
| **LangChain + Groq Integration** | Natural language explainability — ask EDITH "Why are you worried about my fan?" |
| **Offline-First** | All data stays on-device. Three embedded DuckDB databases handle all persistence |

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Desktop UI | PyQt6 + pyqtgraph | Native windowed application, real-time charts |
| Database | DuckDB (3 files) | Embedded columnar OLAP for time-series telemetry |
| Sensor APIs | psutil + PowerShell + WMI | Multi-level fallback for reliability across hardware |
| SMART Data | `smartctl` (bundled `.exe`) | Industry-standard disk diagnostics |
| PDF Reports | ReportLab | Production-quality PDF generation |
| Calendar Sync | Google Calendar API + iCalendar | Dual-mode online/offline event management |
| AI Explainability | LangChain + Groq LLaMA | Free-tier LLM for plain-English fault explanation |
| Numerical Analysis | NumPy + SciPy + scikit-learn | Regression, statistical baselines, anomaly detection |
| Desktop Notifications | plyer | Native Windows 10/11 toast notifications |
| Packaging | PyInstaller | Single-file portable `.exe` for enterprise deployment |

---

## Project Structure

```
Sys-Health-main/
│
├── main.py                        # App entry point — initialises all layers
├── launcher.py                    # Alternate launcher with splash screen
├── requirements.txt               # All Python dependencies
├── build.py                       # PyInstaller build orchestrator
├── setup.py                       # setuptools package definition
├── .env                           # API keys (Groq, Google OAuth) — NOT committed
│
├── config/                        # Thresholds, constants, hardware MSRs
│
├── engine/                        # Core Intelligence Layer
│   ├── database.py                # DuckDB multi-file manager
│   ├── hot_buffer.py              # Thread-safe in-memory deque
│   ├── rule_engine.py             # 3-Layer deterministic rule engine
│   ├── sii_calculator.py          # System Integrity Index (geometric mean)
│   ├── rul_calculator.py          # 5-formula RUL with confidence bands
│   ├── correlation_engine.py      # Cross-parameter pattern detection
│   ├── alert_engine.py            # Alert suppression and de-duplication
│   ├── hardware_monitor.py        # Fast/Medium/Slow sensor threads
│   ├── smart_monitor.py           # SMART disk telemetry via smartctl
│   ├── battery_monitor.py         # WMI battery capacity and health
│   ├── gpu_detector.py            # nvidia-smi + WMI GPU metrics
│   ├── cyber_detector.py          # Cryptomining and exfiltration detection
│   ├── peripheral_monitor.py      # USB peripheral enumeration
│   ├── edith_sensor_monitor.py    # Network/process/power metrics for EDITH
│   ├── deep_scan.py               # 14-stage forensic pipeline orchestrator
│   ├── forensic_pdf.py            # ReportLab PDF generator
│   ├── chatbot.py                 # Offline command parser (AI terminal)
│   ├── explanation_engine.py      # LangChain ReAct explainability wrapper
│   ├── system_info.py             # Device identity helpers
│   └── forensics/                 # Per-stage forensic modules (01–14)
│
├── agents/                        # Autonomous Agent Layer
│   ├── agent1_calendar/
│   │   ├── calendar_agent.py      # Orchestrator — RUL → calendar events
│   │   ├── google_calendar.py     # Google Calendar API client (OAuth2)
│   │   └── ical_export.py         # Offline .ics file generator
│   ├── agent2_forensic/
│   │   ├── forensic_agent.py      # QThread orchestrator (14 stages)
│   │   ├── verdict_engine.py      # BUY / CAUTION / AVOID decision logic
│   │   ├── pdf_report.py          # ReportLab PDF cover + body
│   │   └── stages/                # Stage 01–14 modules
│   └── agent3_edith/
│       ├── edith_agent.py         # QThread — 3 concurrent loops
│       ├── fault_detector.py      # Fault taxonomy + pattern matching
│       ├── action_executor.py     # OS-level remediation actions
│       ├── verification_engine.py # Post-action metric verification
│       └── learning_engine.py     # Historical outcome calibration
│
├── ui/                            # PyQt6 Obsidian Pulse Dashboard
│   ├── main_window.py             # 5-zone layout orchestrator
│   ├── styles.py                  # Design system palette and CSS
│   ├── onboarding.py              # First-launch experience
│   ├── deep_scan_ui.py            # Forensic report viewer + PDF export
│   ├── edith_tab.py               # EDITH autonomy console
│   ├── calendar_tab.py            # Maintenance calendar viewer
│   ├── forensic_tab.py            # Deep scan launcher and results
│   ├── timeline_tab.py            # SII history + alert timeline
│   ├── history_view.py            # Historical sensor charts
│   ├── graphs.py                  # Sparkline and trend components
│   ├── chat_widget.py             # AI assistant terminal widget
│   └── settings_tab.py            # Notification and threshold config
│
├── data/                          # Runtime data (auto-created on first run)
│   ├── sensor_stream.duckdb       # 90-day rolling telemetry
│   ├── syshealth_records.duckdb   # SII snapshots, alerts, EDITH actions
│   └── device_meta.duckdb         # Baselines, thresholds, device identity
│
├── assets/                        # Icons, fonts, static resources
├── knowledge_base/                # Reference data and thresholds
├── output/                        # Generated PDF reports
└── tests/                         # Unit and integration tests
```

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| **Python** | 3.10 or higher | 3.11 recommended |
| **OS** | Windows 10 / 11 | Primary support. Linux/macOS work with reduced features |
| **smartmontools** | Latest | Bundled in binary build; required for SMART disk analysis |
| **Groq API Key** | Free tier | Required only for EDITH's LangChain natural language explainability |
| **Google OAuth Credentials** | Optional | Required only for Google Calendar sync |

---

## Getting Started — Clone & Run

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/SysHealth-Plus.git
cd SysHealth-Plus/Sys-Health-main
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/macOS
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `WMI` and `pywin32` are Windows-only packages. On Linux/macOS they are skipped gracefully — some features (battery WMI query, fan RPM via OpenHardwareMonitor) will fall back to simulation values automatically.

### 4. Configure Environment Variables

Create your `.env` file from the example:

```bash
copy .env.example .env      # Windows
# cp .env.example .env      # Linux/macOS
```

Then edit `.env` (see [Environment Variables](#environment-variables) below).

### 5. Run the Application

```bash
python main.py
```

The app will:
1. Create the three DuckDB database files automatically under `data/`
2. Detect your GPU, CPU, and OS identity
3. Start all 7 sensor threads in the background
4. Open the **Obsidian Pulse Dashboard**

On first launch, an onboarding wizard guides you through optional Google Calendar authentication and notification preferences.

---

## Environment Variables

Edit your `.env` file in the project root (`Sys-Health-main/`) with the following keys:

```env
# ── EDITH LangChain Explainability ──────────────────────────────────────────
# Get a free key at: https://console.groq.com
GROQ_API_KEY=your_groq_api_key_here

# ── Google Calendar Integration (optional) ───────────────────────────────────
# Download credentials JSON from Google Cloud Console:
# APIs & Services → Credentials → OAuth 2.0 Client IDs (Desktop App)
GOOGLE_CLIENT_ID=your_client_id_here
GOOGLE_CLIENT_SECRET=your_client_secret_here

# ── Email Notifications (optional, EDITH hybrid mode) ───────────────────────
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your@email.com
SMTP_PASSWORD=your_app_password_here
NOTIFY_EMAIL=admin@yourorg.com

# ── Slack Webhook (optional, enterprise EDITH alerts) ────────────────────────
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/your/webhook/url
```

> **Security:** `.env` is already listed in `.gitignore`. Never commit it to version control.

### Google Calendar Setup (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project → Enable the **Google Calendar API**
3. Create **OAuth 2.0 credentials** (Desktop App type)
4. Download the credentials JSON → save as `data/credentials/google_credentials.json`
5. On first calendar sync, a browser window opens for OAuth authorisation
6. The access token is saved to `data/credentials/google_token.json` and auto-refreshes

---

## Architecture & Full Workflow

SysHealth+ is structured into six sequential stages. Data flows strictly **downward** — hardware → buffer → engines → agents → UI.

```
HARDWARE (physical sensors)
        │
        ▼  [7 threads: 2s / 10s / 30s / 60s intervals]
STAGE 1 — RAW INPUTS
  cpu_temp, cpu_load, ram_usage, fan_rpm, gpu_temp,
  disk_* (SMART), battery_*, net_*, cyber_alerts
        │
        ▼  [push() / push_many()]
STAGE 2 — HOT BUFFER (in-memory deque, thread-safe, 60-min window)
        │                           │
        ▼  [FlushThread, 60s]       ▼  [get_all_latest()]
STAGE 3 — sensor_stream.duckdb     STAGE 4 — INTELLIGENCE ENGINES
          (90-day rolling)            SII Calc (60s) → sii_snapshots
                                      Rule Engine (5s) → verdicts
                                      Corr Engine (5s) → validated
                                      Alert Engine (5s) → alerts_log
                                      RUL Calc (60s, cached)
                                          │
                                ┌─────────┴──────────┐
                                ▼                    ▼
                      STAGE 5 — AGENTS          STAGE 6 — UI
                      Agent 1: Calendar         Obsidian Pulse Dashboard
                      Agent 2: Forensic         Refreshes every 2 seconds
                      Agent 3: EDITH            SII | Grid | Alerts
                                                EDITH | Calendar | History
```

---

### Stage 0 — Application Startup

`main.py` bootstraps the system in 5 strict phases:

| Phase | What Happens |
|---|---|
| **Phase 1 — Infrastructure** | `DatabaseManager` creates the 3 DuckDB files; `HotBuffer` initialises; `GPUInfo` detects GPU via subprocess/WMI |
| **Phase 2 — Device Identity** | PowerShell queries return system brand, CPU model, OS info → saved to `device_meta.duckdb` |
| **Phase 3 — Sensor Threads** | 7 background threads start (Fast/Medium/Slow hardware monitors, SMART, Battery, Cyber, Peripheral) |
| **Phase 4 — Intelligence Engines** | SII, RUL, Rule Engine, Correlation Engine, Alert Engine, and all 3 agents initialise. A `rule_loop` thread fires every 5 seconds |
| **Phase 5 — UI Launch** | PyQt6 `MainWindow` opens with all engine references injected |

---

### Stage 1 — Raw Sensor Inputs

Seven concurrent threads push sensor readings to the Hot Buffer at different intervals:

#### Fast Thread — every 2 seconds

| Sensor | API | Buffer Key |
|---|---|---|
| CPU usage % | `psutil.cpu_percent()` | `cpu_load` |
| Per-core CPU % | `psutil.cpu_percent(percpu=True)` | `cpu_core_0 … cpu_core_7` |
| RAM used / total | `psutil.virtual_memory()` | `ram_usage`, `ram_used_gb` |
| CPU Temperature | `psutil.sensors_temperatures()` → WMI → PowerShell → simulation fallback | `cpu_temp` |

> **Simulation fallback** (when no thermal sensor is accessible): `cpu_temp = 42.0 + (cpu_percent × 0.35)`

#### Medium Thread — every 10 seconds

| Sensor | API | Buffer Key |
|---|---|---|
| Fan RPM | `psutil.sensors_fans()` → WMI OpenHardwareMonitor → simulation | `fan_rpm` |
| GPU temperature | nvidia-smi via subprocess | `gpu_temp` |
| GPU load % | nvidia-smi | `gpu_load` |
| GPU VRAM | nvidia-smi | `gpu_vram_used_mb` |
| Network bytes | `psutil.net_io_counters()` | `net_bytes_sent`, `net_bytes_recv` |

#### Slow Thread — every 60 seconds

| Sensor | API | Buffer Key |
|---|---|---|
| Disk I/O | `psutil.disk_io_counters()` | `disk_read_bytes`, `disk_write_bytes` |
| Disk usage | `psutil.disk_usage("/")` | `disk_used_pct`, `disk_total_gb` |

#### SMART Monitor Thread — every 60 seconds

Calls `smartctl --scan -j` to find all drives, then `smartctl -A -H -j <device>` per drive.

| Attribute | Source | Buffer Key |
|---|---|---|
| Drive health % | `available_spare - percentage_used` (NVMe) | `disk_health_pct` |
| Reallocated sectors | SATA Attribute ID 5 | `disk_reallocated` |
| Pending sectors | SATA Attribute ID 197 | `disk_pending` |
| Power-on hours | SATA Attribute ID 9 | `disk_power_on_hours` |
| SSD wear level | SATA 231/177 or NVMe `percentage_used` | `disk_wear_level` |

#### Battery Monitor Thread — every 30 seconds

| Data | Source | Buffer Key |
|---|---|---|
| Charge % | `psutil.sensors_battery()` | `battery_pct` |
| Health % | WMI `FullChargeCapacity / DesignCapacity × 100` | `battery_health` |
| Charging state | `bat.power_plugged` | `battery_charging` |

#### Cyber Detector Thread — every 30 seconds

| Pattern | Detection Method | Alert Type |
|---|---|---|
| Cryptomining | CPU > HIGH_THRESHOLD for > 5 min, top process not in whitelist | CRITICAL |
| Data exfiltration | > N unique external IPs in 1-hour sliding window | WARNING |

#### EDITH Sensor Monitor Thread (continuous)

Pushes network adapter status, DNS failure streaks, ping timeouts, zombie process counts, system handle counts, active power plan, and granular `disk_free_gb` values used by EDITH's capacity forecasting.

---

### Stage 2 — Hot Buffer (Central Memory Store)

All sensor threads write **only** to the `HotBuffer`. No thread touches DuckDB directly.

```python
# Write (any sensor thread)
buffer.push("cpu_temp", 67.2)
buffer.push_many({"cpu_load": 45.0, "ram_usage": 62.3})

# Read (engines and UI)
buffer.get_all_latest()         # dict of current values  → used by all engines
buffer.get_history(param, 60)   # last N readings          → used by sparklines
buffer.drain_for_flush()        # all rows                 → used by FlushThread
```

The buffer is a `deque` with `maxlen` sized to 60 minutes of readings, keeping memory bounded regardless of how long the app runs.

---

### Stage 3 — Persistence Layer (DuckDB)

A dedicated `FlushThread` is the **only writer** to DuckDB. It fires every 60 seconds.

| File | Tables | Retention |
|---|---|---|
| `sensor_stream.duckdb` | `sensor_stream (ts, param, value)` | 90-day rolling, auto-pruned |
| `syshealth_records.duckdb` | `sii_snapshots`, `alerts_log`, `deep_scan_reports`, `chat_history`, `edith_actions`, `maintenance_queue`, `calendar_events`, `playbook_promotions` | Permanent |
| `device_meta.duckdb` | `device_identity`, `baselines`, `threshold_config` | Permanent |

The `sensor_stream` table is indexed on `(param, ts)` for fast time-range queries used by the RUL calculator and trend sparklines.

---

### Stage 4 — Intelligence Engines

#### 4A. SII Calculator — every 60 seconds

Reads `buffer.get_all_latest()` and applies the **geometric mean** health model:

```python
# Per-component health scores (0–100)
cpu_health    = 100 - ((cpu_temp - safe) / (critical - safe)) × 100
fan_health    = (fan_rpm - 1000) / 20           # 0 at 1000 RPM, 100 at 3000 RPM
disk_health   = disk_health_pct                 # direct from SMART
bat_health    = battery_health                  # direct from WMI
cpu_usage_hlt = 100 - ((cpu_load - 70) / 15) × 100   # only applied if load > 70%

# Domain aggregation
thermal_domain     = (cpu_health + fan_health) / 2
storage_domain     = disk_health
operational_domain = (bat_health + cpu_usage_hlt) / 2

# Geometric mean — a single failing domain collapses the whole score
sii_raw = (thermal_domain × storage_domain × operational_domain) ** (1/3)

# Critical floor clamp
if min(thermal, storage, operational) < 40:
    sii_final = min(sii_raw, lowest_domain × 2)

# Age penalty: 0 pts (<1 yr) → 11 pts (5+ yrs)
sii_final -= age_penalty
```

| SII Score | Status |
|---|---|
| ≥ 80 | **Healthy** 🟢 |
| ≥ 60 | **Monitor** 🟡 |
| ≥ 40 | **Degraded** 🟠 |
| ≥ 20 | **Critical** 🔴 |
| < 20 | **Emergency** 🚨 |

#### 4B. Rule Engine — every 5 seconds

Three-layer cascade of fault detection:

**Layer 1 — Manufacturer Hard Limits:**
- `cpu_temp > TjMax` → CRITICAL
- `gpu_temp > GPU limit` → CRITICAL
- `fan_rpm < 1000` → CRITICAL (bearing seized)
- `disk_reallocated > 5` → CRITICAL (imminent failure)

**Layer 2 — Industry Statistical Patterns:**
- `cpu_load > 85%` → WARNING
- `ram_usage > 90%` → WARNING
- `battery_health < 60%` → WARNING
- `disk_wear < 60%` → WARNING

**Layer 3 — Personal Baseline Deviation (2.5σ):**
- Suppressed for the first 14 days (calibration period)
- Reads `mean` and `std_dev` from the `baselines` table for `cpu_temp`, `fan_rpm`, `gpu_temp`, `ram_usage`
- Alert if `|current - mean| > 2.5σ` — catches subtle degradation invisible to fixed thresholds

#### 4C. Correlation Engine — every 5 seconds

Validates verdicts against cross-parameter context, eliminating false positives:

| Pattern | Condition | Outcome |
|---|---|---|
| `FAN_MECHANICAL_FAILURE` | `cpu_temp > 80` AND `fan_rpm < 1500` AND `cpu_load < 60` | Fan bearing suspected |
| `THERMAL_PASTE_FAILURE` | `cpu_temp > 80` AND `fan_rpm > 2000` AND `cpu_load < 60` | Thermal interface degraded |
| `NORMAL_WORKLOAD` | `cpu_load > 70` AND `cpu_temp > 75` | High temp justified → **suppress alert** |
| `RAM_PRESSURE` | `ram_usage > 85%` | Paging to disk likely |

#### 4D. Alert Engine — every 5 seconds

De-duplicates and suppresses repeated alerts with a 10-minute cooldown per `fault_id`. Writes fired alerts to `alerts_log` in DuckDB.

#### 4E. RUL Calculator — every 60 seconds (cached)

Five independent formulas aggregated to a system-level minimum:

| Formula | Method | Target Component |
|---|---|---|
| F1 — SII Trajectory | `np.polyfit` on 30 days of SII history | Overall system |
| F2 — Battery | Daily health-loss rate from install date | Battery |
| F3 — SSD Wear | Wear-level endpoint extrapolation | SSD |
| F4 — HDD MTBF | `50,000 hrs − power_on_hours` | HDD |
| F5 — Fan Bearing | 30-day RPM trend regression | Cooling fan |

```
System RUL = min(RUL_sii, RUL_battery, RUL_disk, RUL_fan)
Reliability: "HIGH" if band_width < 14 days  |  "MEDIUM" < 30  |  "LOW" >= 30
```

---

### Stage 5 — Agents

See the detailed sections below for each agent.

---

### Stage 6 — UI Data Flow

`MainWindow` uses a `QTimer` (2-second interval) to refresh all panels:

| Panel | Data Source |
|---|---|
| SII Panel | `sii_calc.get_sii()` → score, status, domains |
| 10-Parameter Grid | `buffer.get_all_latest()` → live values per card |
| Live Trend Strip | `buffer.get_history(param, 60)` → 60-min sparklines |
| Alert Bar | `alert_engine.get_active_alerts()` |
| EDITH Tab | EDITH Qt signals: `fault_detected`, `action_taken`, `status_changed` |
| Calendar Tab | `calendar_agent.get_events()` → maintenance schedule |
| Forensic Tab | `forensic_agent.run_scan()` → 14-stage pipeline on demand |
| History / Timeline Tab | `db.get_sii_history()` + `db.get_recent_alerts()` → charts |

---

## Agent 1 — Calendar Agent

**Purpose:** Convert numeric RUL predictions into real-world calendar maintenance events so users are proactively reminded when hardware needs servicing.

**Files:** `agents/agent1_calendar/`

**Trigger:** Called by the `rule_loop` thread every 60 seconds.

### How It Works

```
calendar_agent.sync_all()
    │
    ├── Step 1: rul_calc.calculate_all()
    │     Returns: { battery:{rul, lower, upper}, disk:{...}, fan:{...}, sii:{...} }
    │
    ├── Step 2: For each component [battery, disk, fan, sii]:
    │     ├── if rul_days > 180 → SKIP (not urgent)
    │     ├── event_date = today + max(1, rul_days − BUFFER_DAYS[component])
    │     │      BUFFER_DAYS: battery=14, disk=21, fan=10, sii=14
    │     ├── colour: RED if <14d, YELLOW if <60d, GREEN otherwise
    │     ├── reminders: 24hr + 72hr before event
    │     └── if RUL changed > 3 days since last sync → _upsert_event()
    │              ├── Try Google Calendar API → insert or update event
    │              └── Fallback: write to calendar_events DuckDB table
    │
    └── Step 3: Update _events_cache → UI Calendar Tab reads this
```

### Decision Logic

| RUL (days) | Action |
|---|---|
| > 180 | Skip — not urgent |
| 60–180 | Create event (green) |
| 14–60 | Create event (yellow) |
| < 14 | Create event (RED) |
| Changed > 3 days | Re-sync to calendar |

### Outputs
- Google Calendar event with colour coding + reminders (if OAuth configured)
- `.ics` file at `data/SysHealth_Maintenance.ics` for Outlook/Apple Calendar
- Row in `calendar_events` DuckDB table — always written regardless of Google auth

---

## Agent 2 — Forensic Agent (14-Stage Deep Scan)

**Purpose:** Perform a complete hardware forensic audit. Designed for second-hand device buyers and enterprise asset management. Produces a BUY / CAUTION / AVOID verdict with a professional PDF report.

**Files:** `agents/agent2_forensic/`

**Trigger:** User clicks **"Run Deep Scan"** in the Forensic tab.

**Architecture:** `ForensicAgent` runs as a `QThread`, emitting progress signals to the UI (`stage_started`, `stage_completed`, `scan_completed`). Each stage has a 30-second timeout. Cancellation is supported via `_is_cancelled` flag.

### The 14 Stages

| Stage | What It Examines | Tools Used |
|---|---|---|
| **01 — System Identity** | CPU, GPU, RAM, Motherboard, BIOS, Chassis type | PowerShell `Get-CimInstance`, pynvml, psutil — 8 parallel threads |
| **02 — TRUE Activation Date** | OS install date vs BIOS manufacture date. Detects OS reinstallation (data-wipe indicator) | PowerShell, WMI `Win32_OperatingSystem` |
| **03 — Battery Forensics** | Design capacity, full charge capacity, health %, cycle count, RUL estimate | WMI `Win32_Battery`, `powercfg /batteryreport` |
| **04 — Disk SMART Deep Read** | Reallocated sectors, pending sectors, power-on hours, SSD wear level, disk temperature | `smartctl` binary (NVMe + SATA) |
| **05 — CPU Thermal History** | Windows throttle event count (Event ID 37), cumulative hours above 80°C | `wevtutil`, HotBuffer history |
| **06 — GPU Audit** | GPU model, VRAM, driver version, driver date, current temperature | pynvml, PowerShell `Win32_VideoController` |
| **07 — RAM Integrity** | Total/used GB, hardware memory error events, speed MHz | psutil, WMI `Win32_PhysicalMemory`, Event Log ID 1201 |
| **08 — Fan & Cooling Audit** | Fan RPM, thermal paste status (RPM/load/temp ratio heuristic) | HotBuffer live readings |
| **09 — Driver & Event Scan** | BSOD count (90 days), USB anomalies, display driver crashes, unexpected shutdowns | `wevtutil` Event Log queries (4 separate queries) |
| **10 — Network & Security** | Active connections, Windows Defender status, network I/O | psutil, WMI `Win32_Service` |
| **11 — Peripheral Health** | Connected USB device inventory and peripheral map | WMI `Win32_USBControllerDevice` |
| **12 — Performance Benchmark** | CPU compute time (sum of 500k squares), disk usage % | Pure Python timed loop, psutil |
| **13 — Parts Replacement Detection** | Detects post-purchase component swaps by cross-referencing driver install dates vs OS install date | `driverquery /v /fo csv` |
| **14 — Report Generation** | VerdictEngine decision → SII calculation → PDF export → save to DuckDB | ReportLab, VerdictEngine |

### Verdict Engine Logic

```
AVOID (confidence 90%) — if ANY of:
  ├── disk_reallocated >= 5         → imminent disk failure
  ├── battery_health < 50%          → battery severely degraded
  ├── bsod_count_90d > 10           → extreme system instability
  ├── memory_hardware_errors > 0    → hardware RAM failure
  └── throttle_events > 500         → severe thermal abuse history

CAUTION (confidence 85%) — if ANY of:
  ├── battery_health 50–75%         → "Deduct $80–$150 for battery replacement"
  ├── 0 < reallocated_sectors < 5   → "Deduct cost of SSD replacement"
  ├── fan_health WARNING             → "Deduct fan replacement cost"
  ├── thermal_paste DEGRADED         → "Ask for thermal paste discount"
  └── bsod_count 3–10               → instability warning

BUY (default if no triggers):
  └── confidence: 95%, estimated remaining value: 90%
```

The PDF report is saved to `output/SysHealth_Forensic_Report.pdf` and to `deep_scan_reports` in DuckDB.

---

## Agent 3 — EDITH (Autonomous Remediation Agent)

**EDITH** = *Evolutionary Diagnostic Intelligence for Threat Handling*

**Purpose:** An always-running autonomous agent that detects hardware faults, executes OS-level software remediation, verifies the outcome, and learns from its action history.

**Files:** `agents/agent3_edith/`

**Architecture:** `EDITHAgent` is a `PyQt6.QThread` running three concurrent intelligence loops simultaneously.

**Autonomous Threshold:** EDITH acts autonomously when confidence ≥ 85%. Below this, it emits a notification requesting user approval ("Hybrid" mode).

### Loop 1 — Reactive (every 10 seconds)

Reads a sensor snapshot and checks it against the fault taxonomy:

| Fault Code | Trigger | Component | Confidence | Actions |
|---|---|---|---|---|
| `T01` | `cpu_temp > 95°C` | Processor | 0.99 | Switch to Power Saver (`powercfg /setactive SCHEME_MAX`) |
| `T02` | `cpu_temp > 85` AND `fan_rpm < 1500` AND `load < 70` | Cooling Fan | 0.90 | Set Balanced plan, lower top process priority |
| `T04_GPU` | `gpu_temp > 90` AND `gpu_load > 50` | GPU | — | Force GPU idle state |
| `M01` | `ram_usage > 85%` AND `load < 70%` | Memory | 0.88 | Reduce background process memory pressure |
| `M02_LEAK` | Process RSS grows 500 MB with no CPU spike | Memory | — | **Hybrid only** — requires user approval to restart app |
| `M03_ZOMBIE` | > 10 zombie processes | System | — | Reap/kill orphaned processes |
| `N01_DNS` | Adapter UP, DNS fails 3× | Network | — | `ipconfig /flushdns`, set 8.8.8.8 resolver |
| `N02_ADAPTER` | Adapter UP, 0 bps, ping fails | Network | — | `netsh interface set disabled/enabled` |
| `D01` | `disk_reallocated >= 5` | Storage | 0.97 | Flag in `maintenance_queue`, emit backup reminder |
| `D02_HEALTH` | `disk_health_pct < 40%` | Storage | — | Disable last-access timestamps (reduce write wear) |
| `B02_POWER` | High Performance plan while on battery | Battery | — | Switch to Balanced plan |

**After every action:**

```
VerificationEngine waits 10 seconds → re-reads buffer
  ├── metric improved? → outcome = SUCCESS → log to edith_actions
  └── metric worse?   → outcome = ROLLBACK → executor.rollback() → restore state
```

EDITH communicates in **plain English**, not technical jargon:
> *"EDITH noticed your processor was running hot, so I switched to Power Saver mode to cool things down."*

### Loop 2 — Predictive (every 60 seconds)

Reads RUL data and creates maintenance tickets:

| Condition | Action |
|---|---|
| `fan_rul < 30 days` | Create WARNING maintenance ticket |
| `battery_rul < 30 days` | Create CRITICAL maintenance ticket |
| `disk_rul < 21 days` | Create CRITICAL ticket + "Backup data immediately" alert |
| `sii_rul < 14 days` | System notification: "Failure within 14 days" |
| Disk full in < 9 days | Capacity forecast alert (NumPy linear regression on `disk_free_gb` history) |

### Loop 3 — Learning (every ~1 hour)

```
LearningEngine.run_learning_cycle()
  ├── Query edith_actions WHERE learned = FALSE
  ├── Group by fault_type → count SUCCESS vs ROLLBACK
  ├── If success_count > threshold → promote to playbook_promotions
  └── Mark rows as learned = TRUE
```

Over time, EDITH autonomously lowers its confidence threshold for faults that consistently succeed (e.g., DNS flush) and raises it for faults where remediation is uncertain (e.g., memory leaks requiring process restart).

### Multi-Channel Notifications (Hybrid Mode)

When confidence falls below 85%, EDITH uses 4 simultaneous alert channels:

1. **In-App Qt Alert** — UI overlay in the EDITH autonomy console
2. **Windows Toast** (`plyer`) — native notification to OS Action Center (visible even when minimised to system tray)
3. **Email (SMTP)** — background thread fires an email to the configured IT admin
4. **Slack Webhook** — formatted markdown payload to a configured Slack channel

### LangChain + Groq Explainability

EDITH connects to a **LangChain ReAct agent** powered by Groq's free-tier LLaMA API so users can ask plain-English questions:

```
User: "Why is EDITH worried about my fan?"

ReAct agent:
  → Tool: get_current_sensors()  → { fan_rpm: 980, cpu_temp: 84 }
  → Tool: get_rul_data()         → { fan: { rul: 22, reliability: "MEDIUM" } }
  → Tool: get_recent_alerts()    → [{ fan_rpm, CRITICAL, "Fan RPM critically low" }]

  Response: "Your cooling fan is spinning at only 980 RPM — below the safe minimum
             of 1,000 RPM — while your CPU is running at 84°C. EDITH predicts the
             fan bearing has approximately 22 days of life remaining. You should
             schedule a fan replacement or cleaning within the next two weeks."
```

---

## Chat Commands (AI Assistant Terminal)

The built-in AI terminal in the Obsidian Pulse dashboard accepts natural language queries and shortcut commands:

| Command | Action |
|---|---|
| `scan` | Trigger the 14-stage Forensic Deep Scan |
| `status` | Get a summary of current SII score and major components |
| `check battery` | Battery health, charge %, and RUL |
| `check fan` | Fan RPM, health status, and RUL |
| `check cpu` | CPU temperature, load, and thermal history |
| `check disk` | SMART health, wear level, and RUL |
| `check gpu` | GPU temperature, VRAM, and driver info |
| `alerts` | List all currently active alerts |
| `help` | List all available commands |

---

## Building a Standalone Executable

To create a single-file portable Windows `.exe` (no Python installation required on the target machine):

```bash
python build.py
```

The output will be at: `dist/SysHealth+/SysHealth+.exe`

The build script uses PyInstaller and bundles:
- All Python dependencies
- The `smartctl.exe` binary for SMART disk access
- All UI assets, fonts, and icons
- The `config/` knowledge base and thresholds

> **Note:** The `.exe` requires Windows 10/11. On first run it will prompt for Google OAuth if not previously authenticated, and auto-create the `data/` directory.

---

## Timing Reference

| Component | Frequency | Reads From | Writes To |
|---|---|---|---|
| HardwareMonitorFast | 2 seconds | OS / psutil | HotBuffer |
| HardwareMonitorMedium | 10 seconds | OS / GPU subprocess | HotBuffer |
| HardwareMonitorSlow | 60 seconds | psutil disk | HotBuffer |
| SmartMonitor | 60 seconds | smartctl binary | HotBuffer |
| BatteryMonitor | 30 seconds | psutil / WMI | HotBuffer |
| CyberDetector | 30 seconds | psutil processes/net | HotBuffer |
| EdithSensorMonitor | Continuous | OS / psutil | HotBuffer |
| FlushThread | 60 seconds | HotBuffer.drain() | sensor_stream.duckdb |
| SII Calculator | 60 seconds | HotBuffer + DuckDB | sii_snapshots |
| Rule Engine | 5 seconds | HotBuffer | → Correlation → Alert |
| Alert Engine | 5 seconds | Validated verdicts | alerts_log |
| RUL Calculator | 60s (cached) | DuckDB + HotBuffer | In-memory cache |
| Calendar Agent | 60 seconds | RUL cache | calendar_events / Google |
| EDITH Reactive | 10 seconds | HotBuffer | edith_actions, maintenance_queue |
| EDITH Predictive | 60 seconds | RUL cache | maintenance_queue |
| EDITH Learning | ~1 hour | edith_actions | playbook_promotions |
| Forensic Scan | On-demand | All sources | deep_scan_reports, PDF |
| UI Refresh | 2 seconds | HotBuffer + engines | Screen |

---

## Database Schema Reference

### `sensor_stream.duckdb`
```sql
sensor_stream (ts BIGINT, param VARCHAR, value DOUBLE)
-- Index on (param, ts)
-- AUTO-PRUNED: rows older than 90 days deleted on every flush cycle
```

### `syshealth_records.duckdb`
```sql
sii_snapshots      (ts, sii_score, critical_component, rul_days,
                    domain_thermal, domain_storage, domain_operational)

alerts_log         (ts, fault_id, severity, component, dismissed)

deep_scan_reports  (ts, device_id, report_json)

chat_history       (ts, session_id, role, content)

edith_actions      (id, ts, fault_id, fault_type, confidence, outcome,
                    metric_before, metric_after, resolution_seconds,
                    incident_summary, learned)

maintenance_queue  (id, ts, component, ticket_type, priority, due_date,
                    description, status DEFAULT 'pending', acknowledged BOOLEAN)

calendar_events    (id, ts, component, rul_days, event_date,
                    google_event_id, sync_status)

playbook_promotions(id, fault_type, action_sequence, confidence, success_count)
```

### `device_meta.duckdb`
```sql
device_identity    (cpu_model, gpu_model, os_version, ram_gb,
                    install_date, brand)

baselines          (param PRIMARY KEY, mean, std_dev, sample_count,
                    computed_at)

threshold_config   (component, brand_model, safe_max,
                    warning_threshold, critical_threshold)
```

---

## License

Proprietary / Internal Use.

**SysHealth+** — *Precision Hardware Diagnostics. Zero Telemetry. Entirely Offline.*
