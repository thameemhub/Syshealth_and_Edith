# SysHealth+ v4.0 — All Agents: Complete Deep-Dive Pipeline

---

# AGENT 1 — CALENDAR AGENT

## Purpose
Convert numeric RUL (Remaining Useful Life) predictions into real-world calendar maintenance events. Keeps the user proactively aware of when hardware will need servicing.

## Files
```
agents/agent1_calendar/
  calendar_agent.py     ← Orchestrator
  google_calendar.py    ← Google Calendar API client
  ical_export.py        ← Offline .ics file generator
```

## Internal Components

### 1. CalendarAgent (Orchestrator)
- **Type**: Plain Python class (not a thread — called by `rule_loop` every 60s)
- **Constructor inputs**: `DatabaseManager`, `RULCalculator`
- **State**: `_events_cache`, `_last_rul`, `_last_sync_ts`, `_google_client`

### 2. GoogleCalendarClient (Tool 1 — Online)
- **Library**: `google-api-python-client`, `google-auth-oauthlib`
- **Auth flow**: OAuth2 via `InstalledAppFlow.run_local_server(port=0)`
- **Token storage**: `data/credentials/google_token.json`
- **API scope**: `calendar.events` (create/update/delete only)
- **Calendar**: Creates dedicated `"SysHealth+ Maintenance"` calendar on first use
- **Token refresh**: Auto-refreshes expired tokens via `google.auth.transport.requests.Request()`

### 3. ICalExporter (Tool 2 — Offline Fallback)
- **Library**: `icalendar>=5.0.0`
- **Standard**: RFC 5545 compliant `.ics` output
- **Features per event**: `VEVENT`, `DTSTART`, `DTEND`, `SUMMARY`, `DESCRIPTION`, two `VALARM` reminders (1-day and 3-day)
- **Output file**: `data/SysHealth_Maintenance.ics`

### 4. DuckDB — `calendar_events` table (Tool 3 — Persistence)
```sql
calendar_events (
  id, ts, component, rul_days, event_date,
  google_event_id, ical_uid, last_synced, sync_status
)
-- sync_status: 'synced_google' | 'ical_only' | 'failed'
```

## Full Processing Pipeline

```
rule_loop thread → calendar_agent.sync_all() [every 60s]
    │
    ├── Step 1: rul_calc.calculate_all()
    │     Returns: {battery:{rul,lower,upper}, disk:{...}, fan:{...}, sii:{...}}
    │
    ├── Step 2: For each component [battery, disk, fan, sii]:
    │     ├── if rul_days > 180 → SKIP (not urgent enough)
    │     ├── event_date = today + max(1, rul_days - BUFFER_DAYS[component])
    │     │     BUFFER_DAYS: battery=14, disk=21, fan=10, sii=14
    │     │
    │     ├── get_event_details(component, rul_days)
    │     │     → title: "SysHealth+ — Replace Battery · Intel Core i7-1165G7"
    │     │     → description: component + rul_days + action text
    │     │     → color_id: "11"=RED(rul<14d), "5"=YELLOW(rul<60d), "2"=GREEN
    │     │     → reminders: [1440 min (24hr), 4320 min (72hr)]
    │     │
    │     └── if |rul_days - last_synced_rul| > 3 days → _upsert_event()
    │               ├── Try Google Calendar API → events().insert() or events().update()
    │               └── Fallback → INSERT into calendar_events DuckDB
    │
    └── Step 3: Update _events_cache → UI Calendar Tab reads this
```

## Decision Logic: When to Fire

| RUL (days) | Action |
|---|---|
| > 180 | Skip — not urgent |
| 60–180 | Create event (green) |
| 14–60 | Create event (yellow) |
| < 14 | Create event (RED) |
| Changed > 3 days | Re-sync to calendar |

## Outputs
- Google Calendar event with colour + reminders
- `.ics` file for Outlook/Apple Calendar import
- Row in `calendar_events` DuckDB table
- `_events_cache` → displayed in UI Calendar Tab

---

# AGENT 2 — FORENSIC AGENT (14-Stage Deep Scan)

## Purpose
Perform a complete hardware forensic audit. Designed for second-hand device buyers and enterprise asset management. Produces a BUY/CAUTION/AVOID verdict with PDF report.

## Files
```
agents/agent2_forensic/
  forensic_agent.py         ← QThread orchestrator
  verdict_engine.py         ← Decision logic (BUY/CAUTION/AVOID)
  pdf_report.py             ← ReportLab PDF generator
  stages/
    stage01_identity.py     ← CPU, GPU, RAM, BIOS, Motherboard
    stage02_age.py          ← Device age vs OS install date
    stage03_battery.py      ← Battery health forensics
    stage04_smart.py        ← Disk SMART deep read
    stage05_thermal.py      ← CPU thermal history
    stage06_gpu.py          ← GPU audit
    stage07_ram.py          ← RAM integrity
    stage08_fan.py          ← Fan & cooling
    stage09_drivers.py      ← BSOD, event log scan
    stage10_network.py      ← Network & security
    stage11_peripheral.py   ← USB peripherals
    stage12_benchmark.py    ← Performance benchmark
    stage13_parts.py        ← Parts replacement detection
    stage14_report.py       ← Report finalization
```

## Internal Components

### 1. ForensicAgent (QThread Orchestrator)
- **Type**: `PyQt6.QThread` — runs in background, emits progress signals
- **Signals emitted**:
  - `stage_started(int, str)` → UI progress bar
  - `stage_completed(int, dict)` → UI result panel
  - `stage_failed(int, str)` → UI error display
  - `scan_completed(dict)` → UI final verdict
  - `progress_updated(int)` → UI percentage bar
- **Timeout protection**: Each stage runs inside `ThreadPoolExecutor` with `STAGE_TIMEOUT_SECONDS = 30`
- **Cancellation**: `_is_cancelled` flag checked before each stage

### 2. VerdictEngine (Decision Tool)
- **Input**: Complete `report_data["stages"]` dict
- **Output**: `{verdict, confidence_pct, headline, verdict_reasons, positives, negotiation_points, risk_summary, estimated_remaining_value_pct}`
- **Logic**: 3-tier cascade (AVOID → CAUTION → BUY)

### 3. ForensicPDFReport (Output Tool)
- **Library**: `reportlab>=4.0.0`
- **Layout**: Cover page (verdict box) → Executive Summary → Hardware Identity table → Lifecycle table → Component Health tables → Footer

## The 14 Stages — Input, Tool, Features, Output

---

### Stage 01 — System Identity
**Tool**: PowerShell (`Get-CimInstance`) + WMIC + `psutil` + `pynvml`  
**Runs 8 extractors in parallel** via `ThreadPoolExecutor(max_workers=8)`

| Extractor | Command/API | Output Feature |
|---|---|---|
| `extract_cpu()` | `Get-CimInstance Win32_Processor` → WMIC → `platform.processor()` | `cpu_model` |
| `extract_ram()` | `psutil.virtual_memory().total` | `ram_total_gb` |
| `extract_gpu()` | `pynvml` → `Get-CimInstance Win32_VideoController` → `lspci` | `gpu_model` |
| `extract_motherboard()` | `Get-CimInstance Win32_BaseBoard` → `dmidecode` | `motherboard_manufacturer` |
| `extract_bios_version()` | `Get-CimInstance Win32_BIOS.SMBIOSBIOSVersion` | `bios_version` |
| `extract_bios_date()` | `Win32_BIOS.ReleaseDate` → parsed to `datetime` | `bios_release_date`, `_bios_date_obj` |
| `extract_os_info()` | `Win32_OperatingSystem.Caption` | `os_name` |
| `extract_chassis()` | `Win32_SystemEnclosure.ChassisTypes` → mapped to string | `chassis_type` (Laptop/Desktop/Tablet) |

---

### Stage 02 — TRUE Activation Date
**Tool**: PowerShell + WMIC + filesystem `ctime`  
**Purpose**: Detect OS reinstallation (a potential data-wipe indicator)

```
BIOS ReleaseDate  → hardware manufacture date → device_age_days
OS InstallDate    → Win32_OperatingSystem.InstallDate → usage_age_days
                    Linux: /lost+found ctime
                    macOS: /private/var/db/.AppleSetupDone mtime

os_reinstalled = True if OS install much later than BIOS date
```

**Output**: `{bios_date, os_install_date, device_age_days, usage_age_days, os_reinstalled}`

---

### Stage 03 — Battery Forensics
**Tool**: WMI `Win32_Battery` + `powercfg /batteryreport`

```
design_capacity    = Win32_Battery.DesignCapacity
full_charge_cap    = Win32_Battery.FullChargeCapacity
health_pct         = (full_charge_cap / design_capacity) * 100
cycle_count        = powercfg /batteryreport XML parse
```

**Output**: `{design_capacity, full_charge_capacity, health_pct, cycle_count, rul_days}`

---

### Stage 04 — Disk SMART Deep Read
**Tool**: `smartctl` binary (bundled .exe)

```
Command 1: smartctl --scan -j         → detect all drives
Command 2: smartctl -A -H -j <device> → read all SMART attributes

NVMe parse:
  health_pct = available_spare - percentage_used
  wear_level = 100 - percentage_used
  reallocated = media_errors

SATA parse (attribute table):
  Attr ID 5   → reallocated_sectors
  Attr ID 9   → power_on_hours
  Attr ID 177/231 → wear_level (SSD)
  Attr ID 194/190 → disk_temp
  Attr ID 197 → pending_sectors
  Attr ID 241 → total_written_gb
```

**Output**: `{drives:[{model, health_passed, reallocated_sectors, pending_sectors, power_on_hours, wear_level, disk_temp}]}`

---

### Stage 05 — CPU Thermal History
**Tool**: Windows Event Log (`wevtutil`) + `HotBuffer`

```
wevtutil query: Event ID 37 (ThrottleStateChange)
→ throttle_event_count

HotBuffer: cumulative hours where cpu_temp > 80°C
→ stress_hours_above_80C
```

**Output**: `{throttle_event_count, stress_hours_above_80C, current_temp}`

---

### Stage 06 — GPU Audit
**Tool**: `pynvml` + `Get-CimInstance Win32_VideoController`

```
pynvml → gpu_name, vram_total, temperature, utilization
PowerShell → driver_version, driver_date
```

**Output**: `{gpu_name, vram_mb, gpu_temp, driver_version, driver_date}`

---

### Stage 07 — RAM Integrity Check
**Tool**: `psutil` + WMI `Win32_PhysicalMemory` + Event Log

```
psutil.virtual_memory() → total_gb, used_gb, percent
Win32_PhysicalMemory    → speed_mhz, slots used
Event Log ID 1201       → memory_hardware_errors count
```

**Output**: `{total_gb, used_gb, percent, memory_hardware_errors, speed_mhz}`

---

### Stage 08 — Fan & Cooling Audit
**Tool**: `HotBuffer` (live sensor readings)

```
fan_rpm   = buffer.get_latest("fan_rpm")
cpu_temp  = buffer.get_latest("cpu_temp")
cpu_load  = buffer.get_latest("cpu_load")

# Thermal paste heuristic
if cpu_temp > 80 AND fan_rpm > 2000 AND cpu_load < 60:
    thermal_paste_status = "DEGRADED"
    # Fan is working hard but temp is high at LOW load → paste dried

if cpu_temp > 80 AND fan_rpm < 1500 AND cpu_load < 60:
    fan_health_status = "WARNING - LOW RPM AT HIGH LOAD"
```

**Output**: `{fan_rpm, fan_health_status, thermal_paste_status, rpm_at_load}`

---

### Stage 09 — Driver & Hardware Event Scan
**Tool**: `wevtutil` queries (4 separate queries)

| Query | Event Source | Event ID | Feature |
|---|---|---|---|
| BSOD count | `WER-SystemErrorReporting` | 1001 | `bsod_count_90d` |
| USB anomalies | `DriverFrameworks-UserMode` | 20001/20003 | `usb_anomaly_count` |
| Display driver crash | `Display` | 4101 | `display_driver_restarts` |
| Unexpected shutdown | `Kernel-Power` | 41 | `unexpected_shutdowns` |

**Output**: `{bsod_count_90d, usb_anomaly_count, display_driver_restarts, unexpected_shutdowns, last_unexpected_shutdown}`

---

### Stage 10 — Network & Security Audit
**Tool**: `psutil.net_connections()` + WMI service query

```
active_connections = len(psutil.net_connections(kind="inet"))
defender_status    = Win32_Service WHERE Name='WinDefend' → State
net_io             = psutil.net_io_counters()
```

**Output**: `{active_connections, defender_status, bytes_sent_mb, bytes_recv_mb}`

---

### Stage 11 — Peripheral Health Check
**Tool**: WMI `Win32_USBControllerDevice`

```
devices = WMI.Win32_USBControllerDevice()
→ list of connected peripheral names
```

**Output**: `{peripheral_count, device_list}`

---

### Stage 12 — Performance Benchmark
**Tool**: Pure Python timed computation

```
# CPU benchmark
start = time.time()
total = sum(i*i for i in range(500_000))
cpu_bench_time = time.time() - start

# Disk
disk_used_pct = psutil.disk_usage("/").percent
```

**Output**: `{cpu_bench_time, disk_used_pct}`

---

### Stage 13 — Parts Replacement Detection
**Tool**: `driverquery /v /fo csv` + OS install date cross-reference

```
Algorithm:
  1. Get OS install date from Stage 02
  2. Run: driverquery /v /fo csv → all signed drivers with dates
  3. For each driver:
     diff_days = driver_install_date - os_install_date
     if diff_days > 90:
         categorize by keyword (battery/acpi, nvme/storahci, wifi/net/wlan)
         confidence = "CONFIRMED" if diff > 180 else "PROBABLE"
         → add to replacements_detected list
```

**Why it works**: If a battery/disk driver was installed 6 months AFTER the OS install, the component was very likely replaced post-purchase.

**Output**: `{replacements_detected:[{component, confidence, evidence, source}]}`

---

### Stage 14 — Forensic Report Generation

**Step 1 — VerdictEngine.generate_verdict(all_stages)**

```
AVOID triggers (any one → verdict = AVOID, confidence 90%):
  disk_reallocated >= 5      → imminent disk failure
  battery_health < 50%       → battery extremely poor
  bsod_count_90d > 10        → extreme instability
  memory_hardware_errors > 0 → hardware RAM failure
  throttle_events > 500      → massive thermal abuse

CAUTION triggers (any → verdict = CAUTION, confidence 85%):
  battery_health 50–75%      + negotiation: "Deduct $80-$150 for battery"
  0 < reallocated_sectors < 5 + negotiation: "Deduct cost of SSD"
  fan_health_status WARNING  + negotiation: "Deduct fan replacement cost"
  thermal_paste DEGRADED     + negotiation: "Ask for thermal paste discount"
  bsod_count 3-10            → instability warning
  parts replaced             → INFO flag

BUY (default if no triggers):
  confidence 95%, estimated_remaining_value_pct = 90
```

**Step 2 — _calculate_forensic_sii()**
```
sii = 100.0
if verdict == AVOID:   sii -= 70
if verdict == CAUTION: sii -= 30
if battery_health < 80: sii -= (80 - health) * 0.5
if throttle_events > 10: sii -= min(20, events * 0.5)
```

**Step 3 — ForensicPDFReport.generate()**
```
ReportLab layout:
Page 1: Cover — VERDICT BOX (colour-coded) + headline + SII score
Page 2: Executive Summary → findings bullet list
        Hardware Identity table (CPU, GPU, RAM, BIOS, OS, Chassis)
        Lifecycle table (BIOS date, OS install, device age, usage age)
Page 3: Component Health (Battery table, Disk SMART table)
Footer: "CONFIDENTIAL - Generated locally. No data transmitted externally."
```

**Step 4 — Save to DB**
```python
db.save_deep_scan_report(device_id, json.dumps(report_data))
# → deep_scan_reports table in syshealth_records.duckdb
```

---

# AGENT 3 — EDITH (Autonomous Remediation Agent)

## Purpose
An always-running autonomous AI agent that detects hardware faults, executes software-level remediation actions, verifies outcomes, and learns from success/failure history.

## Full Name
**EDITH** = Evolutionary Diagnostic Intelligence for Threat Handling

## Files
```
agents/agent3_edith/
  edith_agent.py          ← QThread main loop (3 sub-loops)
  fault_detector.py       ← Pattern-matching fault taxonomy
  action_executor.py      ← System remediation action runner
  verification_engine.py  ← Post-action metric verification
  learning_engine.py      ← Historical outcome calibration
```

## Internal Components

### 1. EDITHAgent (QThread Main)
- **Type**: `PyQt6.QThread` — always running alongside the UI
- **AUTONOMOUS_THRESHOLD**: `0.85` — confidence must exceed this for auto-action
- **Operating modes**: `MONITORING → ACTING → VERIFYING → MONITORING`
- **Signals**:
  - `fault_detected(dict)` → UI EDITH tab shows fault
  - `action_taken(dict)` → UI shows friendly message
  - `status_changed(str)` → UI status badge updates
  - `edith_notification(str, str)` → system popup to user

### 2. FaultDetector (Detection Tool)
Implements EDITH's fault taxonomy. Reads `buffer.get_all_latest()` every 10s.

| Fault Code | Trigger Condition | Component | Confidence | Action Sequence |
|---|---|---|---|---|
| `T01` | `cpu_temp > 95°C` | Processor | 0.99 | `[ACT_T01, ACT_T04]` |
| `T02` | `cpu_temp > 85` AND `fan_rpm < 1500` AND `load < 70` | Cooling Fan | 0.90 | `[ACT_T06, ACT_T07]` |
| `M01` | `ram_usage > 85%` AND `load < 70%` | Memory | 0.88 | `[ACT_M01]` |
| `D01` | `disk_reallocated >= 5` | Storage | 0.97 | `[ACT_D01, ACT_D06]` |

Each `Fault` object carries:
- `fault_id` (UUID) — prevents duplicate handling
- `fault_code`, `component`, `fault_type`, `severity`
- `confidence` (0.0–1.0)
- `context` dict — raw metric values at detection time
- `explanation` — human-language description for UI display

### 3. ActionExecutor (Remediation Tool)
Executes deterministic OS-level actions. Returns `ActionResult(success, output, friendly_message)`.

| Action ID | What It Does | OS Call |
|---|---|---|
| `ACT_T01` | Switch to Power Saver mode | `powercfg /setactive SCHEME_MAX` |
| `ACT_T04` | Boost fan speed to maximum | Fan control command |
| `ACT_M01` | Reduce background process memory pressure | Process management |
| `ACT_S02` | Save network diagnostic snapshot | File write |
| `ACT_D01` | Flag disk warning in maintenance_queue DB | DuckDB INSERT |
| `ACT_D06` | Emit backup reminder notification | `edith_notification` signal |

**Rollback support**:
```python
ACT_T01 rollback → powercfg /setactive SCHEME_BALANCED
```

**EDITH friendly language** (not technical jargon):
```
ACT_T01 success → "EDITH noticed your processor was running hot, 
                   so I switched to Power Saver mode to cool things down."
ACT_T01 failure → "EDITH tried to reduce heat by switching power modes, 
                   but Windows wouldn't let me. You may want to do this manually."
```

### 4. VerificationEngine (Quality Control Tool)
- Waits 10 seconds after action for system to react
- Re-reads `buffer.get_all_latest()` → `metric_after`
- Compares `metric_after` vs `metric_before` (from fault context)
- If T01 fault and `temp_after >= temp_before AND temp > 90°C` → `outcome = ROLLBACK`
- Calls `executor.rollback()` in reverse action order
- Logs everything to `edith_actions` DuckDB table:
```sql
edith_actions (
  fault_id, ts, fault_type, confidence, action_ids,
  outcome,          -- 'SUCCESS' | 'ROLLBACK'
  metric_before,    -- cpu_temp before
  metric_after,     -- cpu_temp after
  resolution_seconds, incident_summary, learned
)
```

### 5. LearningEngine (Calibration Tool)
- Runs every ~1 hour
- Queries `edith_actions WHERE learned = FALSE`
- Groups by `fault_type` → counts `SUCCESS` vs `ROLLBACK`
- Marks rows as `learned = TRUE`
- In production: adjusts `AUTONOMOUS_THRESHOLD` per fault type based on historical success rate

---

## EDITH's 3 Operating Loops — Complete Pipeline

### REACTIVE LOOP (every 10 seconds)
```
buffer.get_all_latest() → sensor snapshot
        │
        ▼
FaultDetector.scan_all_patterns(snap)
        │
        ├── No faults → sleep 10s
        │
        └── Faults detected:
              For each Fault:
                ├── Already in _active_faults? → SKIP
                ├── Add to _active_faults set
                ├── emit fault_detected(dict) → UI
                │
                ├── confidence >= 0.85? (AUTONOMOUS_THRESHOLD)
                │     YES → _execute_action_sequence(fault)
                │             ├── status → ACTING
                │             ├── for each action_id in sequence:
                │             │     result = ActionExecutor.execute(action_id, context)
                │             │     emit action_taken({friendly_message})
                │             │     if not result.success → BREAK
                │             ├── status → VERIFYING
                │             └── Thread: VerificationEngine.verify()
                │                   ├── sleep 10s
                │                   ├── read metric_after
                │                   ├── outcome = SUCCESS or ROLLBACK
                │                   ├── if ROLLBACK → executor.rollback()
                │                   ├── log to edith_actions DuckDB
                │                   └── _active_faults.discard(fault_id)
                │                       status → MONITORING
                │
                └── confidence < 0.85?
                      → emit edith_notification(
                          "EDITH Assistance Required",
                          f"Detected {fault_code} with {int(conf*100)}% confidence"
                        )
                      → User must approve manually
```

### PREDICTIVE LOOP (every 60 seconds)
```
rul_calc.calculate_all() → {battery:{rul,lower,upper}, disk, fan, sii}
        │
        ├── fan_rul < 30 days?
        │     → _create_maintenance_ticket("fan", WARNING)
        │       INSERT INTO maintenance_queue (TKT-XXXXXXXX)
        │
        ├── battery_rul < 30 days?
        │     → _create_maintenance_ticket("battery", CRITICAL)
        │
        ├── disk_rul < 21 days?
        │     → _create_maintenance_ticket("disk", CRITICAL)
        │       emit edith_notification: "Backup data immediately"
        │
        └── sii_rul < 14 days?
              → emit edith_notification: "System failure within 14 days"
```

Maintenance tickets stored in `maintenance_queue`:
```sql
maintenance_queue (
  id VARCHAR, ts, component, ticket_type,
  priority, due_date, description,
  status DEFAULT 'pending',
  acknowledged BOOLEAN DEFAULT FALSE
)
```

### LEARNING LOOP (every ~1 hour / 360 iterations)
```
LearningEngine.run_learning_cycle()
        │
        ├── SELECT fault_type,
        │          SUM(outcome='SUCCESS') as successes,
        │          SUM(outcome='ROLLBACK') as rollbacks
        │   FROM edith_actions WHERE learned = FALSE
        │
        ├── [Analysis: which faults succeed most reliably]
        │     Battery actions → high success rate → lower threshold
        │     Thermal actions → lower success rate → keep threshold high
        │
        └── UPDATE edith_actions SET learned = TRUE WHERE learned = FALSE
```

---

## Comparison: All 3 Agents

| Feature | Agent 1 (Calendar) | Agent 2 (Forensic) | Agent 3 (EDITH) |
|---|---|---|---|
| **Trigger** | Every 60s (rule_loop) | User-initiated | Always running |
| **Thread type** | Plain class | QThread | QThread |
| **Primary input** | RUL cache | All hardware sources | HotBuffer live |
| **Primary output** | Calendar event / .ics | PDF + Verdict | System action + notification |
| **Intelligence** | Rule-based scheduling | 14-stage + VerdictEngine | Fault taxonomy + confidence |
| **Storage** | `calendar_events` table | `deep_scan_reports` table | `edith_actions` + `maintenance_queue` |
| **External tools** | Google Calendar API, iCal | smartctl, WMI, wevtutil, driverquery, ReportLab | powercfg, psutil, DuckDB |
| **LLM / AI** | None | None (deterministic) | LangChain + Groq (explainability) |
| **Autonomous** | Yes | No (on-demand) | Yes (≥85% confidence) |
| **Learning** | No | No | Yes (LearningEngine, hourly) |
| **Rollback** | N/A | N/A | Yes (VerificationEngine) |

---

## LangChain/Groq Integration (Agent 3 Extension)

EDITH connects to a **LangChain ReAct Agent** powered by the **Groq API** (free-tier LLaMA model) for natural language explainability:

```
User asks: "Why is EDITH worried about my fan?"

LangChain ReAct:
  → Tool: get_current_sensors()    → {fan_rpm: 980, cpu_temp: 84}
  → Tool: get_rul_data()           → {fan: {rul: 22, reliability: "MEDIUM"}}
  → Tool: get_recent_alerts()      → [{fan_rpm, CRITICAL, "Fan RPM critically low"}]
  → Reasoning: "Fan RPM is 980 (below 1000 minimum), CPU at 84°C. RUL = 22 days."
  → Response: "Your cooling fan is spinning at only 980 RPM — below the safe minimum
               of 1,000 RPM — while your CPU is running at 84°C. EDITH predicts the
               fan bearing has approximately 22 days of life remaining. You should
               schedule a fan replacement or cleaning within the next two weeks."
```

**Library stack**:
- `langchain>=0.2.0` — ReAct agent framework
- `langchain-groq>=0.1.0` — Groq LLM provider
- `langchain-core>=0.2.0` — tool/chain primitives
- `python-dotenv>=1.0.0` — loads `GROQ_API_KEY` from `.env`

---

## Agent Database Tables Summary

```
syshealth_records.duckdb
  ├── calendar_events        [Agent 1]
  ├── deep_scan_reports      [Agent 2]
  ├── edith_actions          [Agent 3]
  ├── maintenance_queue      [Agent 3]
  └── playbook_promotions    [Agent 3 — Learning]
```
