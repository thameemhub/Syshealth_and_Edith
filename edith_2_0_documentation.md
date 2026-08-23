# SysHealth+ EDITH 2.0: Complete Architecture & Pipeline Documentation

**EDITH (Engine for Diagnostics, Intervention, and Technical Healing)** is a background, always-running autonomous agent inside SysHealth+ v4.0. With the EDITH 2.0 upgrade, the agent transitions from simple hardware intervention into a holistic system remediation engine capable of fixing network states, terminating memory leaks, generating PDF incident reports, and forecasting hardware failure.

---

## 1. What EDITH 2.0 Does (Overview)
EDITH continuously observes real-time system metrics without requiring user prompts. It detects complex, multi-variable fault signatures across 16 different categories (Thermal, Network, Memory, Storage, Battery, etc.), calculates a statistical confidence score for the fault, and autonomously executes OS-level remediation commands (via PowerShell, `netsh`, `powercfg`, etc.) to heal the system.

If EDITH is highly confident (≥85%), it acts autonomously. If confidence is lower, it enters "Hybrid" mode, sending the user a multi-channel alert for approval before acting.

---

## 2. Input Pipeline: What It Takes

EDITH does not directly query the OS. Instead, it reads 100% of its data from the **HotBuffer**—a thread-safe, in-memory deque that holds the last 60 minutes of sensor data. 

**Sensors Feeding the HotBuffer:**
1. **Hardware Monitors (Fast/Medium/Slow)**: Pushes CPU load, GPU temperatures, RAM usage, fan speeds, disk I/O, and disk usage.
2. **SMART & Battery Monitors**: Pushes drive sector reallocation counts, battery degradation %, and wear levels.
3. **EdithSensorMonitor (New in v2.0)**: Specifically designed for EDITH, this thread pushes:
   * **Network Metrics**: Adapter status (`UP`/`DOWN`), bandwidth saturation, DNS failure streaks, and ping timeout flags.
   * **Process Health**: Counts of orphaned "zombie" processes and total system handles.
   * **Power Metrics**: Active power plan (`BALANCED`, `POWER_SAVER`, `HIGH_PERFORMANCE`) and AC status.
   * **Capacity Logs**: Granular tracking of `disk_free_gb` for linear regression forecasting.

---

## 3. Workflow Process (The 3 Loops)

EDITH operates via a robust `QThread` running three distinct operational loops asynchronously:

### A. The Reactive Loop (Runs Every 10 Seconds)
1. **Snapshot**: Pulls the absolute latest dictionary of metrics from the `HotBuffer`.
2. **Scan**: Feeds the snapshot into the `FaultDetector` which evaluates metrics against 16 predefined fault pattern heuristics (e.g., *Is CPU temp > 85°C AND fan speed < 1500 RPM AND CPU load < 70%?*).
3. **Decision**: Assigns a `confidence` score. If above the 85% threshold, EDITH immediately fires the remediation action.
4. **Verification**: After firing an action, EDITH waits 10 seconds, checks the `HotBuffer` again, and verifies if the metric improved.

### B. The Predictive Loop (Runs Every 60 Seconds)
1. **RUL Evaluation**: Queries the `RULCalculator` for the Remaining Useful Life (RUL) of the Fan, Battery, Disk, and overall System Health (SII).
2. **Capacity Forecasting (v2.0)**: Performs NumPy linear regression over the `disk_free_gb` history to calculate the exact number of days until the drive is 100% full.
3. **Ticketing**: If RUL or capacity drops below critical thresholds (e.g., Disk Full in < 9 days), EDITH does not try to "fix" it via shell commands. Instead, it generates a **Maintenance Ticket** directly into the DuckDB database and alerts the user to schedule hardware replacement.

### C. The Learning Loop (Runs Every 1 Hour)
1. **Calibration**: Scans the `edith_actions` table for past autonomous interventions.
2. **Weight Adjustment**: If a specific action sequence historically fails to improve the metric, EDITH lowers its confidence score for that fault in the future, effectively shifting that specific fault from "Autonomous" to "Hybrid" (asking for user permission) until the playbook is updated.

---

## 4. Decision Logic & Action Executor

When a fault is detected, EDITH cross-references the `fault_code` against a hardcoded playbook in the `ActionExecutor`.

### EDITH 2.0 Fault Taxonomy & Action Sequences:
| Fault Code | Component | Detection Trigger | Autonomous Actions Taken |
| :--- | :--- | :--- | :--- |
| **T01** | Processor | CPU Temp > 95°C (Critical) | Force Power Saver Plan (`ACT_T01`) |
| **T02_SUSTAINED** | Processor | CPU > 85°C for 30+ seconds | Set Balanced Plan, Lower top process priority (`ACT_T02_PROC`) |
| **T04_GPU** | GPU | Temp > 90°C & Load > 50% | Force GPU Idle State (`ACT_T04_IDLE`) |
| **M01** | Memory | RAM > 85% & low CPU | Terminate lowest priority background apps (`ACT_M01`) |
| **M02_LEAK** | Memory | Process RSS grows by 500MB with no CPU spike | *Hybrid Only* (Requires user approval to restart app) |
| **M03_ZOMBIE** | System | >10 Zombie Processes detected | Reap/Kill orphaned processes (`ACT_M03_REAP`) |
| **N01_DNS** | Network | Adapter UP, but DNS fails 3x | Flush DNS (`ipconfig /flushdns`), Set 8.8.8.8 Resolver |
| **N02_ADAPTER** | Network | Adapter UP, 0 bps, Ping fails | Reset Adapter (`netsh interface set disabled/enabled`) |
| **N03_BANDWIDTH**| Network | Network Util > 90% | Throttle I/O priority of top bandwidth consumer |
| **D02_HEALTH** | Storage | Disk Health < 40% | Disable Last-Access Timestamps (Reduce write wear) |
| **B02_POWER** | Battery | High Performance Plan on Battery | Switch to Balanced Plan (`ACT_B02_PLAN`) |

---

## 5. Output & Advanced Features

### Verification & Rollbacks
EDITH does not blindly trust its actions. After executing a remediation (e.g., switching to Balanced power plan), it monitors the metric (e.g., `cpu_temp`). If the metric does not return to normal within the resolution window, EDITH executes a **Rollback** (restoring the previous power plan) and flags the incident as `FAILED`.

### Incident Report Generator (New in v2.0)
Every time EDITH finishes an action cycle (Success, Partial, or Rollback), it generates a highly detailed **Incident Report**.
* **Root Cause Summary**: Translates the raw metrics into a plain-English explanation (e.g., *"Adapter reported UP state but 0 bytes/s throughput. Ghost-connected state — common after sleep/wake cycles."*)
* **Delta Tracking**: Logs exactly what the metric was before and after EDITH intervened.
* **Recommendations**: Provides the user with a human-actionable next step (e.g., *"Update network adapter driver"*).
* **Storage**: Pushed directly to `syshealth_records.duckdb` under the `edith_incident_reports` table.

---

## 6. The Multi-Channel Notification System

EDITH 2.0 introduces a 4-Channel "Hybrid" notification system for critical faults that fall below the 85% autonomous confidence threshold, or for urgent predictive warnings.

1. **In-App Qt Alert**: Emits a PyQt6 signal triggering a UI overlay inside the SysHealth+ dashboard.
2. **Windows Toast (plyer)**: Pushes a native Windows 10/11 notification to the OS Action Center so the user is alerted even if SysHealth is minimized to the system tray.
3. **Email (SMTP)**: Runs a background thread to fire off an email to the IT administrator. Credentials and toggles are managed in `config/notifications.json`.
4. **Slack Webhook**: Sends a formatted markdown payload to a configured Slack channel for immediate enterprise visibility.

---

## 7. App Integration (The EDITH UI Tab)

The EDITH engine is fully integrated into the SysHealth+ GUI under a dedicated "Autonomy" tab with two primary views:

1. **Faults & Actions (Explainability)**:
   * **Left Panel**: Displays real-time detected faults, their confidence percentages, and a plain-English explanation of why EDITH is concerned.
   * **Right Panel**: A running ledger of actions taken, exactly what time they occurred, whether they succeeded, and EDITH's friendly status message.
2. **Incident Reports (v2.0)**:
   * A scrolling timeline of comprehensive Incident Report cards.
   * Features **Export to JSON** buttons on every individual card for easy sharing with IT.
   * Features a global **Export to CSV** button to dump all historical autonomous interventions into a spreadsheet for compliance auditing.
