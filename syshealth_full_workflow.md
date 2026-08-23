# SysHealth+ v4.0 — Complete End-to-End Workflow

---

## STAGE 0 — APPLICATION STARTUP (`main.py`)

```
python main.py
     │
     ├─ [Phase 1] Infrastructure Init
     │     ├── DatabaseManager(DATA_DIR)   → creates 3 DuckDB files
     │     ├── HotBuffer()                 → creates in-memory deque
     │     └── GPUInfo()                   → detects GPU via subprocess/WMI
     │
     ├─ [Phase 2] Device Identity
     │     ├── get_system_brand()          → PowerShell: Get-WmiObject Win32_ComputerSystem
     │     ├── get_cpu_model()             → psutil / WMI
     │     ├── get_os_info()               → platform module
     │     └── db.save_device_identity()   → writes to device_meta.duckdb
     │
     ├─ [Phase 3] Sensor Threads START (7 threads)
     ├─ [Phase 4] Intelligence Engines START
     └─ [Phase 5] PyQt6 UI launches → MainWindow
```

---

## STAGE 1 — RAW INPUTS (What Goes In)

### 1A. Hardware Monitor Fast Thread (every 2 seconds)
| Input Source | Method | Feature Written to Buffer |
|---|---|---|
| CPU usage % | `psutil.cpu_percent()` | `cpu_load` |
| Per-core CPU % | `psutil.cpu_percent(percpu=True)` | `cpu_core_0` … `cpu_core_7` |
| RAM used / total | `psutil.virtual_memory()` | `ram_usage`, `ram_used_gb`, `ram_total_gb` |
| CPU Temperature | `psutil.sensors_temperatures()` → WMI fallback → PowerShell fallback → simulation | `cpu_temp` |

**Simulation fallback** (when no sensor available):
```python
cpu_temp = 42.0 + (cpu_percent * 0.35)
```

### 1B. Hardware Monitor Medium Thread (every 10 seconds)
| Input Source | Method | Feature Written |
|---|---|---|
| Fan RPM | `psutil.sensors_fans()` → WMI OpenHardwareMonitor → simulation | `fan_rpm` |
| GPU temperature | `GPUInfo.get_gpu_metrics()` via nvidia-smi/subprocess | `gpu_temp` |
| GPU load % | subprocess | `gpu_load` |
| GPU VRAM | subprocess | `gpu_vram_used_mb` |
| Network bytes | `psutil.net_io_counters()` | `net_bytes_sent`, `net_bytes_recv` |

**Fan simulation fallback**:
```python
fan_rpm = 1200 + (cpu_percent * 14)
```

### 1C. Hardware Monitor Slow Thread (every 60 seconds)
| Input Source | Method | Feature Written |
|---|---|---|
| Disk read/write bytes | `psutil.disk_io_counters()` | `disk_read_bytes`, `disk_write_bytes` |
| Disk used % | `psutil.disk_usage("/")` | `disk_used_pct`, `disk_total_gb` |

### 1D. SMART Monitor Thread (every 60 seconds)
| Input Source | Method | Feature Written |
|---|---|---|
| NVMe health | `smartctl --scan -j` → `smartctl -A -H -j` | `disk_health_pct` |
| Disk temperature | smartctl JSON parse | `disk_temp` |
| Reallocated sectors | SATA attr ID 5 | `disk_reallocated` |
| Pending sectors | SATA attr ID 197 | `disk_pending` |
| Power-on hours | SATA attr ID 9 | `disk_power_on_hours` |
| SSD wear level | SATA attr ID 231/177 or NVMe percentage_used | `disk_wear_level` |

**NVMe parse**:
```python
health = max(0, available_spare - percentage_used)
wear_level = 100 - percentage_used
```
**SATA parse**:
```python
health = 100 - (reallocated_sectors * 5)
health = min(health, wear_level)  # bounded by both
```

### 1E. Battery Monitor Thread (every 30 seconds)
| Input Source | Method | Feature Written |
|---|---|---|
| Battery % | `psutil.sensors_battery()` | `battery_pct` |
| Health % | WMI `Win32_Battery`: `FullChargeCapacity / DesignCapacity * 100` | `battery_health` |
| Charging state | `bat.power_plugged` | `battery_charging` |

### 1F. Cyber Detector Thread (every 30 seconds)
| Pattern | How Detected | Alert Type |
|---|---|---|
| Cryptomining | CPU > HIGH_THRESHOLD for > 5 min, top process not in whitelist | CRITICAL |
| Data exfiltration | > N unique external IPs in 1-hour window via `psutil.net_connections()` | WARNING |

### 1G. Peripheral Monitor Thread
| Input Source | Method | Feature Written |
|---|---|---|
| USB devices | WMI / psutil | `peripheral_count` |

---

## STAGE 2 — THE HOT BUFFER (Central Memory Store)

All 7 threads write ONLY to the `HotBuffer`. Never directly to disk.

```
HotBuffer (thread-safe deque, maxlen = 60min of readings)
    │
    ├── _buffer: deque[SensorReading(ts, param, value)]
    └── _latest: dict { "cpu_temp": 67.2, "fan_rpm": 2100, ... }
```

**Write path** (any sensor thread):
```python
buffer.push("cpu_temp", 67.2)
# or
buffer.push_many({"cpu_load": 45.0, "ram_usage": 62.3})
```

**Read paths**:
- `get_all_latest()` → dict of all current values → used by ALL engines every cycle
- `get_history(param, count)` → list of recent readings → used by graphs
- `get_param_values(param, seconds)` → values in last N seconds → used by cyber detector
- `drain_for_flush()` → all rows → used by FlushThread to persist

---

## STAGE 3 — PERSISTENCE (DuckDB Write Path)

`FlushThread` runs every 60 seconds. It is the **ONLY** writer to DuckDB.

```
FlushThread._flush()
    │
    ├── buffer.drain_for_flush() → [(ts, param, value), ...]
    ├── filter: only rows newer than last_flush_ts
    ├── db.bulk_insert_sensors(new_rows) → sensor_stream.duckdb
    └── db.prune_old_sensor_data() → DELETE WHERE ts < (now - 90 days)
```

### Three DuckDB Files and Their Tables

**`sensor_stream.duckdb`**
```sql
sensor_stream (ts BIGINT, param VARCHAR, value DOUBLE)
-- Index on (param, ts) for fast time-range queries
-- 90-day rolling window, pruned automatically
```

**`syshealth_records.duckdb`**
```sql
sii_snapshots      (ts, sii_score, critical_component, rul_days, domain_thermal, domain_storage, domain_operational)
alerts_log         (ts, fault_id, severity, component, dismissed)
deep_scan_reports  (ts, device_id, report_json)
chat_history       (ts, session_id, role, content)
edith_actions      (id, ts, fault_id, fault_type, confidence, outcome, metric_before, metric_after, ...)
maintenance_queue  (id, ts, component, ticket_type, priority, due_date, description, status)
calendar_events    (id, ts, component, rul_days, event_date, google_event_id, sync_status)
playbook_promotions(id, fault_type, action_sequence, confidence, success_count)
```

**`device_meta.duckdb`**
```sql
device_identity    (cpu_model, gpu_model, os_version, ram_gb, install_date, brand)
baselines          (param PRIMARY KEY, mean, std_dev, sample_count, computed_at)
threshold_config   (component, brand_model, safe_max, warning_threshold, critical_threshold)
```

---

## STAGE 4 — INTELLIGENCE ENGINE PROCESSING

### 4A. SII Calculator (every 60 seconds)

**Input**: `buffer.get_all_latest()` → raw sensor dict

**Feature Extraction**:
```
cpu_temp     → cpu_health     = 100 - ((cpu_temp - safe) / (critical - safe)) * 100
fan_rpm      → fan_health     = (fan_rpm - 1000) / 20   [0→1000RPM, 100→3000RPM]
disk_health  → disk_health    = disk_health_pct (direct from SMART)
cpu_load     → cpu_usage_health = 100 - ((cpu_load - 70) / 15) * 100  [only if >70%]
battery      → bat_health     = battery_health (direct)
```

**Domain Aggregation**:
```python
thermal_domain     = (cpu_health + fan_health) / 2
storage_domain     = disk_health
operational_domain = (bat_health + cpu_usage_health) / 2

# Geometric mean — any collapsed domain collapses score
sii_raw = (thermal * storage * operational) ** (1/3)

# Critical floor clamp
if min(thermal, storage, operational) < 40:
    sii_final = min(sii_raw, lowest_domain * 2)

# Age penalty: 0pts (<1yr) → 11pts (5+yrs) from device_meta.duckdb
sii_final -= age_penalty
```

**Output → Stored**:
- `sii_snapshots` in `syshealth_records.duckdb`
- In-memory `_sii`, `_status`, `_domains`, `_component_health`

---

### 4B. Rule Engine (every 5 seconds via rule_loop thread)

**Input**: `buffer.get_all_latest()`

**Layer 1 — Manufacturer Hard Limits**:
```
cpu_temp > TjMax (CPU-profile-aware)  → CRITICAL verdict
gpu_temp > GPU limit                  → CRITICAL verdict
fan_rpm  < 1000                       → CRITICAL verdict
disk_reallocated > 5                  → CRITICAL verdict
```

**Layer 2 — Industry Statistical Patterns**:
```
cpu_load > 85%       → WARNING
ram_usage > 90%      → WARNING
battery_health < 60% → WARNING
disk_wear < 60%      → WARNING
```

**Layer 3 — Personal Baseline Deviation (σ-based)**:
```
Suppressed: first 14 days
Active: reads baselines table for mean, std_dev of each param
For each of [cpu_temp, fan_rpm, gpu_temp, ram_usage]:
  if |current - mean| > 2.5σ  → MONITOR alert
```

**Output**: List of verdict dicts `[{component, param, layer, severity, value, threshold, desc}]`

---

### 4C. Correlation Engine (immediately after Rule Engine)

**Input**: verdicts list + `buffer.get_all_latest()`

**Cross-Parameter Pattern Detection**:
| Pattern | Condition | What It Means |
|---|---|---|
| `FAN_MECHANICAL_FAILURE` | cpu_temp>80 AND fan_rpm<1500 AND cpu_load<60 | Fan bearing seized |
| `THERMAL_PASTE_FAILURE` | cpu_temp>80 AND fan_rpm>2000 AND cpu_load<60 | Thermal interface dried out |
| `NORMAL_WORKLOAD` | cpu_load>70 AND cpu_temp>75 | High temp justified by load — SUPPRESS alert |
| `RAM_PRESSURE` | ram_usage>85 | Paging to disk likely |

**Why This Matters**: Without correlation, a high CPU temp during heavy rendering would falsely fire a CRITICAL alert. Correlation suppresses it when `cpu_load` justifies it.

**Output**: Validated alert list (false positives removed, correlated patterns added)

---

### 4D. Alert Engine (immediately after Correlation)

**Input**: Validated verdicts

**Logic**:
```python
fault_id = f"{component}_{param}_{pattern}"
if (now - last_fired[fault_id]) > ALERT_SUPPRESS_SECONDS:  # 10 min
    fire_alert()
    db.log_alert(fault_id, severity, component)  # → alerts_log
```

**Output**:
- `_active_alerts` list → displayed in UI
- Row in `alerts_log` table

---

### 4E. RUL Calculator (on-demand, cached 60 seconds)

**Input**: DuckDB history + buffer latest values

**5 Formulas**:

**F1 — SII Trajectory** (needs ≥5 days history):
```python
history = db.get_sii_history(days=30)   # from sii_snapshots
slope, intercept = np.polyfit(days, scores, deg=1)
rul = (current_sii - 25) / abs(slope)  # days to failure threshold
residuals = scores - predicted
confidence_days = (std(residuals) / abs(slope)) * 1.5
```

**F2 — Battery**:
```python
daily_loss = (1 - health/100) / install_days
rul = (health/100 - 0.20) / daily_loss
```

**F3 — SSD Wear**:
```python
daily_wear = (100 - wear_level) / install_days
rul = wear_level / daily_wear
```

**F4 — HDD MTBF** (for clean disks):
```python
remaining_hours = 50000 - power_on_hours
avg_daily_hours = power_on_hours / install_days
rul = remaining_hours / avg_daily_hours
```

**F5 — Fan Bearing**:
```python
# 30-day RPM trend from sensor_stream.duckdb
slope, intercept = np.polyfit(days, rpms, deg=1)
rul = (current_rpm - 800) / abs(slope)  # days to minimum RPM
```

**System RUL**:
```python
system_rul = min(rul_sii, rul_battery, rul_disk, rul_fan)
band_width = upper_bound - lower_bound
reliability = "HIGH" if band_width < 14 else "MEDIUM" if < 30 else "LOW"
```

---

## STAGE 5 — AGENT REACTIONS

### Agent 1: Calendar Agent (every 60 seconds)

```
CalendarAgent.sync_all()
    │
    ├── rul_calc.calculate_all()          → get RUL for all components
    ├── For each component [battery, disk, fan, sii]:
    │     ├── if rul_days > 180 → SKIP (not urgent)
    │     ├── event_date = today + (rul_days - BUFFER_DAYS[component])
    │     ├── if rul changed > 3 days since last sync:
    │     │     ├── try Google Calendar API → upsert_event()
    │     │     └── fallback: write to calendar_events table (DuckDB)
    │     └── colour: RED if <14d, YELLOW if <60d, GREEN otherwise
    └── cache events → UI Calendar Tab reads this cache
```

**Outputs**:
- Google Calendar event (if OAuth2 authenticated)
- `.ics` file export (offline mode)
- `calendar_events` row in `syshealth_records.duckdb`

---

### Agent 2: Forensic Agent (on-demand, 14 stages)

**Triggered by**: User clicks "Run Deep Scan" in UI

```
ForensicAgent / DeepScanEngine.run_scan()
    │
    Stage 01 — System Identity
    │   Input: WMI Win32_ComputerSystem, Win32_Processor, Win32_BIOS
    │   Feature: manufacturer, cpu_name, bios_version, serial_number
    │
    Stage 02 — TRUE Activation Date
    │   Input: WMI Win32_OperatingSystem.InstallDate vs BIOS ReleaseDate
    │   Feature: os_install_date, device_age_days, os_reinstalled (bool)
    │
    Stage 03 — Battery Forensics
    │   Input: WMI Win32_Battery, powercfg /batteryreport
    │   Feature: design_cap, full_cap, health_pct, cycle_count, rul_days
    │
    Stage 04 — Disk SMART Deep Read
    │   Input: smartctl --scan -j → smartctl -A -H -j
    │   Feature: reallocated_sectors, pending, power_on_hours, wear, health_passed
    │
    Stage 05 — CPU Thermal History
    │   Input: Windows Event Log (Event ID 37 throttle events)
    │   Feature: throttle_event_count, stress_hours_above_80C
    │
    Stage 06 — GPU Audit
    │   Input: nvidia-smi / subprocess, GPUInfo class
    │   Feature: gpu_name, vram_mb, driver_version, gpu_temp
    │
    Stage 07 — RAM Integrity
    │   Input: psutil + WMI Win32_PhysicalMemory, Event Log 1201
    │   Feature: total_gb, used_gb, memory_hardware_errors
    │
    Stage 08 — Fan & Cooling Audit
    │   Input: buffer.get_latest("fan_rpm"), cpu_temp/cpu_load ratio
    │   Feature: fan_rpm, fan_health_status, thermal_paste_status
    │   Logic: if temp>80 AND rpm>2000 AND load<60 → "THERMAL_PASTE: DEGRADED"
    │
    Stage 09 — Driver & Event Scan
    │   Input: wevtutil qe System (last 90 days), Event ID 41 (BSOD)
    │   Feature: bsod_count_90d, critical_driver_events
    │
    Stage 10 — Network & Security Audit
    │   Input: psutil.net_connections(), WMI Win32_Service (Defender)
    │   Feature: active_connections, defender_status, open_ports
    │
    Stage 11 — Peripheral Health
    │   Input: WMI Win32_USBControllerDevice
    │   Feature: connected_devices list
    │
    Stage 12 — Performance Benchmark
    │   Input: timed sum(i*i for i in range(500000))
    │   Feature: cpu_bench_time, disk_used_pct
    │
    Stage 13 — Parts Replacement Detection
    │   Input: WMI Win32_PnPSignedDriver.DriverDate cross-referenced with install_date
    │   Feature: replacements_detected [{component, install_date, discrepancy}]
    │
    Stage 14 — Report Generation
        ├── VerdictEngine.generate_verdict(all_stages)
        │     ├── AVOID if: reallocated≥5, battery<50%, >10 BSODs, mem errors, >500 throttles
        │     ├── CAUTION if: battery 50-75%, 1-4 sectors, fan warn, thermal paste degraded
        │     └── BUY if: all clean → confidence 95%, value 90%
        ├── db.save_deep_scan_report(device_id, report_json)
        └── PDF via ReportLab → SysHealth_Forensic_Report.pdf
```

---

### Agent 3: EDITH (Always Running, 3 Loops)

#### EDITH Loop 1 — Reactive (every 10 seconds)

```
_run_reactive_loop()
    │
    ├── snap = buffer.get_all_latest()
    │
    ├── FaultDetector.scan_all_patterns(snap)
    │     ├── cpu_temp > 95  → Fault(T01, CRITICAL, confidence=0.99)
    │     ├── cpu_temp>85 AND fan_rpm<1500 AND load<70 → Fault(T02, CRITICAL, 0.90)
    │     ├── ram_usage>85 AND load<70 → Fault(M01, WARNING, 0.88)
    │     └── disk_reallocated >= 5 → Fault(D01, CRITICAL, 0.97)
    │
    ├── For each detected Fault:
    │     ├── if fault_id already in _active_faults → SKIP (prevent loop)
    │     ├── emit fault_detected signal → UI EDITH Tab
    │     └── if confidence >= 0.85:
    │           │  AUTONOMOUS MODE
    │           └── _execute_action_sequence(fault)
    │                 ├── fault.get_action_sequence() → [action_ids]
    │                 │     T01 → [ACT_T01, ACT_T04]
    │                 │     T02 → [ACT_T06, ACT_T07]
    │                 │     M01 → [ACT_M01]
    │                 │     D01 → [ACT_D01, ACT_D06]
    │                 │
    │                 ├── ActionExecutor.execute(action_id, context)
    │                 │     ACT_T01 → powercfg /setactive SCHEME_MAX  (power saver)
    │                 │     ACT_T04 → fan speed boost command
    │                 │     ACT_M01 → background process reduction
    │                 │     ACT_D01 → flag disk warning in maintenance_queue
    │                 │
    │                 ├── emit action_taken signal → UI shows EDITH message
    │                 │     (friendly human language, not technical jargon)
    │                 │
    │                 └── VerificationEngine.verify(fault, results, executor)
    │                       ├── wait 10 seconds
    │                       ├── re-read buffer → metric_after
    │                       ├── if T01 and temp still > 90 → outcome = ROLLBACK
    │                       │     → executor.rollback(ACT_T01) → powercfg SCHEME_BALANCED
    │                       └── log to edith_actions table (DuckDB)
    │
    └── else (confidence < 0.85):
          emit edith_notification("EDITH Assistance Required", description)
          → User prompted to approve action manually
```

#### EDITH Loop 2 — Predictive (every 60 seconds)

```
_run_predictive_loop()
    │
    ├── rul_data = rul_calc.calculate_all()
    │
    ├── if fan_rul < 30 days:
    │     _create_maintenance_ticket("fan", "predictive_replace", "WARNING")
    │
    ├── if battery_rul < 30 days:
    │     _create_maintenance_ticket("battery", "predictive_replace", "CRITICAL")
    │
    ├── if disk_rul < 21 days:
    │     _create_maintenance_ticket("disk", "predictive_replace", "CRITICAL")
    │     + edith_notification: "Backup data immediately"
    │
    └── if sii_rul < 14 days:
          edith_notification("System Critical", "Failure within 14 days")
```

#### EDITH Loop 3 — Learning (every ~1 hour)

```
LearningEngine.run_learning_cycle()
    │
    ├── query edith_actions WHERE outcome='SUCCESS'
    ├── group by fault_type → count successes
    └── if success_count > threshold:
          INSERT into playbook_promotions
          (fault_type, action_sequence, confidence, success_count)
```

---

## STAGE 6 — UI DATA FLOW (What the User Sees)

```
MainWindow (PyQt6, refreshes every 2 seconds via QTimer)
    │
    ├── SII Panel
    │     └── sii_calc.get_sii() → {sii, status, domains, component_health}
    │
    ├── 10-Parameter Grid Cards
    │     └── buffer.get_all_latest() → live values for each card
    │
    ├── Live Trend Strip (sparklines)
    │     └── buffer.get_history(param, count=60) → last 60 readings
    │
    ├── Alert Bar
    │     └── alert_engine.get_active_alerts() → list of active alerts
    │
    ├── EDITH Tab
    │     ├── edith_agent signals: fault_detected, action_taken, status_changed
    │     └── Shows real-time EDITH activity log with human-language messages
    │
    ├── Calendar Tab
    │     └── calendar_agent.get_events() → maintenance schedule
    │
    ├── Forensic Tab
    │     ├── forensic_agent.run_scan() → triggers 14-stage pipeline
    │     └── Shows verdict + PDF download button
    │
    └── History / Timeline Tab
          └── db.get_sii_history() + db.get_recent_alerts() → charts
```

---

## COMPLETE DATA FLOW SUMMARY

```
HARDWARE (physical sensors)
        │
        ▼ [7 threads, 2s/10s/30s/60s intervals]
RAW INPUTS: cpu_temp, cpu_load, ram_usage, fan_rpm, gpu_temp,
            disk_* (SMART), battery_*, net_*, cyber_alerts
        │
        ▼ [push() / push_many()]
HOT BUFFER (in-memory deque, thread-safe, 60-min window)
    ├──────────────────────────────────────────────────────────┐
    │                                                          │
    ▼ [FlushThread, every 60s]                                 │
sensor_stream.duckdb                                           │
(90-day rolling, indexed)                                      │
                                                               ▼ [get_all_latest()]
                                              ┌──────────────────────────────────┐
                                              │    Intelligence Engines          │
                                              │  SII Calc (60s) → sii_snapshots  │
                                              │  Rule Engine (5s) → verdicts     │
                                              │  Corr Engine (5s) → validated    │
                                              │  Alert Engine (5s) → alerts_log  │
                                              │  RUL Calc (60s, cached)          │
                                              └──────────────────────────────────┘
                                                               │
                                              ┌────────────────┴──────────────────┐
                                              ▼                                   ▼
                                    Agent 1: Calendar          Agent 3: EDITH
                                    RUL → event_date           Reactive: fault → action → verify
                                    → Google/iCal/DB           Predictive: RUL → ticket
                                    (every 60s)                Learning: promote playbooks
                                              │
                                              ▼
                                    Agent 2: Forensic (on-demand)
                                    14 stages → VerdictEngine
                                    → PDF + BUY/CAUTION/AVOID
                                              │
                                              ▼
                                    ┌─────────────────────┐
                                    │   PyQt6 UI           │
                                    │   (refreshes 2s)     │
                                    │   SII | Grid | Alerts│
                                    │   EDITH | Calendar   │
                                    │   Forensic | History │
                                    └─────────────────────┘
```

---

## KEY TIMING SUMMARY

| Component | Frequency | Reads From | Writes To |
|---|---|---|---|
| HardwareMonitorFast | 2 seconds | OS / psutil | HotBuffer |
| HardwareMonitorMedium | 10 seconds | OS / GPU subprocess | HotBuffer |
| HardwareMonitorSlow | 60 seconds | psutil disk | HotBuffer |
| SmartMonitor | 60 seconds | smartctl binary | HotBuffer |
| BatteryMonitor | 30 seconds | psutil / WMI | HotBuffer |
| CyberDetector | 30 seconds | psutil processes/net | HotBuffer |
| FlushThread | 60 seconds | HotBuffer.drain() | sensor_stream.duckdb |
| SII Calculator | 60 seconds | HotBuffer + DuckDB | sii_snapshots |
| Rule Engine | 5 seconds | HotBuffer | → Correlation → Alert |
| Alert Engine | 5 seconds | Validated verdicts | alerts_log |
| RUL Calculator | 60s (cached) | DuckDB + HotBuffer | (in-memory cache) |
| Calendar Agent | 60 seconds | RUL cache | calendar_events / Google |
| EDITH Reactive | 10 seconds | HotBuffer | edith_actions, maintenance_queue |
| EDITH Predictive | 60 seconds | RUL cache | maintenance_queue |
| EDITH Learning | ~1 hour | edith_actions | playbook_promotions |
| Forensic Scan | On-demand | All sources | deep_scan_reports, PDF |
| UI Refresh | 2 seconds | HotBuffer + engines | Screen |
