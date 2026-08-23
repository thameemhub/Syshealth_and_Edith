# SysHealth+ v4.0 — Complete Tools, Technologies & Methodologies

---

## SECTION 1 — FULL TECHNOLOGY STACK

### Layer-by-Layer Breakdown

```
┌──────────────────────────────────────────────────────────────────┐
│  UI LAYER          PyQt6 + pyqtgraph                             │
├──────────────────────────────────────────────────────────────────┤
│  AI / NLP LAYER    LangChain + Groq (LLaMA) + Claude API        │
├──────────────────────────────────────────────────────────────────┤
│  AGENT LAYER       Google Calendar API + ReportLab + iCalendar   │
├──────────────────────────────────────────────────────────────────┤
│  INTELLIGENCE      NumPy + SciPy (regression, statistics)        │
├──────────────────────────────────────────────────────────────────┤
│  SENSOR LAYER      psutil + WMI + PowerShell + smartctl          │
├──────────────────────────────────────────────────────────────────┤
│  PERSISTENCE       DuckDB (3 files, columnar OLAP)               │
├──────────────────────────────────────────────────────────────────┤
│  PACKAGING         PyInstaller (.exe single-file)                │
└──────────────────────────────────────────────────────────────────┘
```

---

## SECTION 2 — EVERY TOOL AND LIBRARY (DETAILED)

### 2.1 Core UI Framework

| Tool | Version | Purpose | Used In |
|------|---------|---------|---------|
| **PyQt6** | latest | Desktop GUI framework | All UI windows, tabs, widgets |
| **pyqtgraph** | latest | Real-time hardware graph rendering | Sparkline trend strips |
| `QThread` | PyQt6 | Background thread with UI signals | ForensicAgent, EDITHAgent |
| `pyqtSignal` | PyQt6 | Cross-thread communication | fault_detected, action_taken signals |
| `QTimer` | PyQt6 | Periodic UI refresh (2s, 5s intervals) | Dashboard, EdithTab |
| `QSplitter` | PyQt6 | Resizable panel layout | EdithTab left/right panes |
| `QScrollArea` | PyQt6 | Scrollable fault/action log | EdithTab panels |

### 2.2 Hardware Sensor Collection

| Tool | Type | Purpose | Method |
|------|------|---------|--------|
| **psutil** | Python lib | CPU%, RAM, disk IO, battery, net, fans | `cpu_percent()`, `sensors_temperatures()`, `virtual_memory()`, `disk_io_counters()`, `sensors_fans()`, `net_io_counters()`, `sensors_battery()` |
| **WMI** | Windows COM | Deep Windows hardware queries | `Win32_Processor`, `Win32_Battery`, `Win32_BaseBoard`, `Win32_BIOS`, `Win32_VideoController` |
| **pywin32** | Windows ext | WMI bridge, Windows API calls | Used with `win32com.client` |
| **PowerShell** | OS shell | Robust fallback when WMI fails | `Get-CimInstance`, `powercfg` |
| **WMIC** | Windows CLI | Legacy hardware queries | `wmic cpu get name`, `wmic bios get releasedate` |
| **smartctl** | Bundled binary | Disk SMART data (NVMe + SATA) | `smartctl --scan -j`, `smartctl -A -H -j` |
| **wevtutil** | Windows CLI | Windows Event Log queries | `wevtutil qe System /q:...` (BSODs, kernel panics, USB events) |
| **driverquery** | Windows CLI | Signed driver listing with dates | `driverquery /v /fo csv` (parts replacement detection) |
| **pynvml** | NVIDIA lib | GPU metrics (NVIDIA cards) | `nvmlDeviceGetName()`, `nvmlDeviceGetTemperature()` |

### 2.3 Intelligence & Analytics

| Tool | Version | Purpose | Where Used |
|------|---------|---------|-----------|
| **NumPy** | ≥1.24.0 | Array math, polynomial regression | RUL linear regression (`np.polyfit`), SII calculation |
| **SciPy** | ≥1.11.0 | Statistical computations | Confidence band calculations, std deviation |
| `np.polyfit(deg=1)` | NumPy | Linear regression for SII/fan RUL | Slope = degradation rate, intercept = baseline |
| `np.std(residuals)` | NumPy | Residual standard deviation | Confidence band width calculation |
| Statistical Process Control | Methodology | 2.5σ baseline deviation detection | Rule Engine Layer 3 |

### 2.4 AI / NLP Layer

| Tool | Version | Purpose | Where Used |
|------|---------|---------|-----------|
| **LangChain** | ≥0.2.0 | ReAct agent framework | `syshealth_agent.py` |
| **langchain-groq** | ≥0.1.0 | Groq LLM provider connector | `ChatGroq(model="llama-3.3-70b-versatile")` |
| **langchain-core** | ≥0.2.0 | Tool/chain/prompt primitives | `@tool`, `PromptTemplate`, `AgentExecutor` |
| **Groq API** | Cloud | LLaMA 3.3 70B model inference | ReAct reasoning + tool calling |
| **Claude API** (Anthropic) | Cloud | Online chatbot assistant | `engine/chatbot.py` online mode |
| `create_react_agent` | LangChain | ReAct agent factory | Binds LLM + tools + prompt |
| `AgentExecutor` | LangChain | Runs ReAct loop (max 5 iterations) | Wraps agent with memory + error handling |
| `ConversationBufferWindowMemory` | LangChain | Last-10-turns conversation memory | Chatbot context retention |
| **python-dotenv** | ≥1.0.0 | Loads GROQ_API_KEY from `.env` | `load_dotenv()` at startup |
| `requests` | Python lib | HTTP calls to Claude API | `chatbot._call_claude_api()` |

### 2.5 Agent-Specific Tools

| Tool | Version | Purpose | Agent |
|------|---------|---------|-------|
| **google-api-python-client** | ≥2.100.0 | Google Calendar REST API | Agent 1 (Calendar) |
| **google-auth-httplib2** | ≥0.1.0 | HTTP transport for Google auth | Agent 1 |
| **google-auth-oauthlib** | ≥1.0.0 | OAuth2 browser flow | Agent 1 |
| **icalendar** | ≥5.0.0 | RFC-5545 `.ics` file generation | Agent 1 (offline fallback) |
| **reportlab** | ≥4.0.0 | Professional PDF generation | Agent 2 (Forensic) |
| `InstalledAppFlow` | google-auth | OAuth2 local server flow | `google_calendar.py` |
| `googleapiclient.discovery.build` | google-api | Build Calendar v3 service | `google_calendar.py` |
| `concurrent.futures.ThreadPoolExecutor` | stdlib | Parallel stage execution (8 threads) | Agent 2 Stage 01 |

### 2.6 Database & Persistence

| Tool | Version | Purpose | Files |
|------|---------|---------|-------|
| **DuckDB** | latest | Embedded columnar OLAP database | 3 `.duckdb` files |
| `sensor_stream.duckdb` | DuckDB | 90-day rolling telemetry | All sensor threads → FlushThread |
| `syshealth_records.duckdb` | DuckDB | SII snapshots, alerts, scans, EDITH | Intelligence engines |
| `device_meta.duckdb` | DuckDB | Baselines, device identity, thresholds | Rule Engine Layer 3 |
| `collections.deque` | stdlib | In-memory ring buffer (HotBuffer) | All sensor reads |
| `threading.Lock` | stdlib | Thread-safe buffer access | HotBuffer, all monitors |
| `uuid` | stdlib | Unique fault/ticket IDs | EDITH, maintenance_queue |

### 2.7 OS & System Integration

| Tool | Purpose | Platform |
|------|---------|---------|
| `subprocess` | Run external commands (smartctl, PowerShell, wmic, wevtutil, driverquery) | All |
| `platform` | OS detection, CPU info fallback | All |
| `os.path.getctime()` | Filesystem creation time for OS install date | All |
| `powercfg /setactive SCHEME_MAX` | Switch to Power Saver (ACT_T01) | Windows |
| `powercfg /setactive SCHEME_BALANCED` | Rollback Power Saver (T01 rollback) | Windows |
| `psutil.net_connections()` | Active network connections (cyber detector) | All |
| `psutil.process_iter()` | Process list for cryptomining detection | All |

### 2.8 Packaging & Distribution

| Tool | Purpose |
|------|---------|
| **PyInstaller** | Bundles Python app into single `.exe` |
| `SysHealth+.spec` | PyInstaller spec file (excludes UPX to avoid Defender) |
| `build.py` | Orchestrates PyInstaller with correct flags |
| `creationflags=0x08000000` | `CREATE_NO_WINDOW` flag — hides subprocess console windows |

---

## SECTION 3 — METHODOLOGIES

### 3.1 Multiplicative SII (Geometric Mean)
- **Type**: Custom domain health scoring
- **Formula**: `SII = (thermal × storage × operational)^(1/3)`
- **Rationale**: Geometric mean collapses if any domain collapses — unlike additive average which hides failures

### 3.2 Linear Regression for RUL (NumPy polyfit)
- **Type**: Deterministic trend extrapolation
- **Formula**: `slope, intercept = np.polyfit(days, scores, deg=1)`
- **Confidence**: Residual std dev → `confidence_days = (std/|slope|) * 1.5`

### 3.3 Statistical Process Control (SPC) — Layer 3 Rules
- **Type**: Baseline deviation detection
- **Formula**: Alert if `|current - mean| > 2.5σ`
- **Calibration period**: 14 days before Layer 3 activates

### 3.4 MTBF (Mean Time Between Failures) — Disk RUL
- **Type**: Reliability engineering standard
- **Formula**: `rul = (50000 - power_on_hours) / avg_daily_hours`

### 3.5 ReAct (Reasoning + Acting) — LangChain Agent
- **Type**: LLM agent architecture
- **Loop**: Thought → Action → Observation → (repeat) → Final Answer

### 3.6 Confidence-Gated Autonomy (EDITH)
- **Type**: Safety-first autonomous action
- **Rule**: Only act autonomously if `confidence >= 0.85`; else notify user

### 3.7 Offline-First Architecture
- **Type**: Privacy-by-design
- **Principle**: All telemetry stays local in DuckDB; no data transmitted externally

---

## SECTION 4 — CHATBOT: COMPLETE PIPELINE

SysHealth+ has **two distinct chatbot systems**:
1. **SysHealthAgent** — LangChain ReAct + Groq (primary intelligent agent)
2. **Chatbot** — Offline command parser + Claude API (secondary fallback assistant)

---

### 4A. SysHealthAgent (LangChain ReAct — Primary)

#### Architecture
```
User Input (EdithTab / ChatWidget)
        │
        ▼
SysHealthAgent.chat(user_message)
        │
        ├── online=False? → Offline fallback (keyword match only)
        │
        ├── Internet check: requests.get("https://8.8.8.8", timeout=2)
        │     ConnectionError → offline fallback
        │
        └── AgentExecutor.invoke({"input": user_message})
                │
                ▼
        LLM (ChatGroq → llama-3.3-70b-versatile)
                │
                ▼ ReAct Loop (max 5 iterations)
        ┌───────────────────────────────────────┐
        │  Thought: Do I need a tool? YES       │
        │  Action: get_current_sensor_status    │
        │  Action Input: ""                     │
        │  Observation: "CPU: 84C, Fan: 980..."│
        │  → Feed back to LLM                  │
        │  Thought: Need RUL too               │
        │  Action: get_rul_estimate             │
        │  Observation: "fan: 22 days..."      │
        │  Thought: Enough data. No tool needed│
        │  Final Answer: [natural language]    │
        └───────────────────────────────────────┘
                │
                ▼
        ConversationBufferWindowMemory.save_context()
        → Keeps last 10 turns for follow-up questions
                │
                ▼
        db.log_chat(session_id, "user", message)
        db.log_chat(session_id, "agent", response)
        → Stored in chat_history DuckDB table
```

#### The 6 LangChain Tools (what LLM can call)

```python
# TOOL 1: Live hardware snapshot
@tool get_current_sensor_status(query: str = "") -> str:
    INPUT:  any string (ignored, reads live data)
    READS:  buffer.get_all_latest()
    OUTPUT: "CPU Temp: 84.0C, Fan: 980 RPM, RAM: 62%, GPU Temp: 45.0C"
    WHEN:   LLM needs current hardware readings

# TOOL 2: System Integrity Index
@tool get_sii_score(query: str = "") -> str:
    INPUT:  any string
    READS:  sii_calc.get_sii()
    OUTPUT: "Current SII: 72.4 (Status: Monitor). Critical: Fan"
    WHEN:   User asks about overall system health

# TOOL 3: Alert history
@tool get_alert_history(query: str = "") -> str:
    INPUT:  any string
    READS:  db.get_recent_alerts(limit=5) from alerts_log DuckDB
    OUTPUT: "[CRITICAL] Fan_fan_rpm_ in Fan | [WARNING] CPU_cpu_load_ in CPU"
    WHEN:   User asks what alerts have been fired

# TOOL 4: Remaining Useful Life
@tool get_rul_estimate(query: str = "") -> str:
    INPUT:  any string
    READS:  rul_calc.get_latest() (cached 60s)
    OUTPUT: "fan: 22 days (worst case: 18 days); battery: 45 days (worst: 38)"
    WHEN:   User asks how long a component will last

# TOOL 5: Last forensic scan summary
@tool get_deep_scan_summary(query: str = "") -> str:
    INPUT:  any string
    READS:  deep_scan_reports DuckDB (latest entry)
    OUTPUT: "Found 2 issues. Recommendations: Replace fan, Backup disk..."
    WHEN:   User asks about last full diagnostic scan

# TOOL 6: Step-by-step repair guide
@tool get_repair_guidance(fault_type: str) -> str:
    INPUT:  fault type string e.g. "fan", "disk failure", "overheating"
    LOGIC:  Keyword match on input:
            "heat" or "fan"  → fan/thermal repair steps
            "disk" or "storage" → backup + chkdsk steps
            "mem" or "ram"  → memory diagnostic steps
    OUTPUT: "1. Check vents. 2. Monitor RPM. 3. Replace if < 1000 RPM."
    WHEN:   User asks what to do about a specific fault
```

#### Memory System
```
ConversationBufferWindowMemory(k=10, memory_key="chat_history")
    → Stores last 10 user+agent message pairs in RAM
    → Injected into prompt as {chat_history}
    → Enables: "What did you just say about the fan?" (reference history)
    → Resets when app restarts (use DuckDB chat_history for persistence)
```

#### Prompt Template (ReAct Format)
```
You are the SysHealth+ Advanced Diagnostic Agent.
You are an expert technician. Your goal is to guide the user step-by-step.
ONLY ask one question at a time.
Use tools to gather data before providing advice.

TOOLS: {tools}

Format:
  Thought: Do I need a tool? Yes/No
  Action: <tool_name>
  Action Input: <input>
  Observation: <result>
  Final Answer: <response>

{chat_history}
Question: {input}
Thought: {agent_scratchpad}
```

#### Proactive Alert Generation
```python
SysHealthAgent.proactive_alert_message(fault_id, component, severity)
    → llm.invoke(f"Generate a short 1-sentence urgent notification for
                   a {severity} fault ({fault_id}) on the {component}.")
    → Returns LLM-generated alert sentence
    → Used when EDITH detects fault below confidence threshold
```

---

### 4B. Chatbot Engine (Claude API — Secondary)

```
engine/chatbot.py  — Two-mode system:
  Mode 1: OFFLINE — structured command parser
  Mode 2: ONLINE  — Claude API with live sensor context injection
```

#### Offline Command Parser (Mode 1)

```
User types command → chatbot.process(text)
        │
        ├── "help"         → list all commands
        ├── "status"       → SII + CPU + RAM + GPU + Fan + Disk
        ├── "check cpu"    → temp + load + throttle status
        ├── "check disk"   → health + temp + reallocated + wear + POH
        ├── "check fan"    → RPM + status (Healthy/Low/CRITICAL)
        ├── "check battery"→ charge + health + status + RUL estimate
        ├── "alerts"       → last 10 alerts from alerts_log DuckDB
        ├── "history"      → 7-day SII trend (avg/min/max/current)
        ├── "export"       → formatted sensor export text
        ├── "support"      → service center lookup (LocationService)
        ├── "scan"         → returns "SCAN_TRIGGER" → UI triggers DeepScan
        └── "clear"        → returns "CLEAR" → UI clears chat
```

#### Online Claude API Mode (Mode 2)

```
User types free-form question → chatbot.process(text)
        │ (command not recognized + online=True)
        ▼
chatbot._call_claude_api(user_message)
        │
        ├── Load API key:
        │     1. self._api_key (set in Settings tab)
        │     2. os.environ["ANTHROPIC_API_KEY"]
        │     3. data/credentials/claude_api_key.txt
        │
        ├── Build system prompt with LIVE data injection:
        │     _build_system_prompt()
        │       → buffer.get_all_latest()       (current sensors)
        │       → sii_calc.get_sii()            (current SII)
        │       → db.get_device_identity()      (CPU, GPU, RAM, OS)
        │       → rul_calc.calculate_all()      (RUL estimates)
        │       → db.get_recent_alerts(5)       (recent alerts)
        │
        │     System prompt contains:
        │     "LIVE SENSOR DATA (captured at 2026-05-17 17:20:04):
        │      - SII: 72.4/100 [Monitor]
        │      - CPU Temperature: 84.0 C
        │      - Fan RPM: 980
        │      - Battery Health: 87%
        │      - Disk Reallocated Sectors: 0
        │      DEVICE INFO: Intel Core i7-1165G7, 16GB RAM
        │      RUL ESTIMATES: fan: 22 days, battery: 45 days
        │      RECENT ALERTS: [CRITICAL] Fan_fan_rpm_ in Fan"
        │
        ├── Build messages array (last 20 turns history)
        │
        ├── POST to Claude API:
        │     URL: https://api.anthropic.com/v1/messages
        │     Headers: x-api-key, anthropic-version: 2023-06-01
        │     Body: {model, max_tokens:1024, system, messages}
        │
        ├── Handle response codes:
        │     200 → extract text blocks → return assistant response
        │     401 → "Invalid API key"
        │     429 → "Rate limit — wait and retry"
        │     400 → parse error detail
        │     Timeout → "Service did not respond in time"
        │     ConnectionError → "Cannot reach AI service"
        │
        ├── Store in conversation history (in-memory)
        │
        └── Persist to DuckDB:
              db.log_chat(session_id, "user", message)
              db.log_chat(session_id, "assistant", response)
```

#### Live Context Injected into Claude Prompt
```
LIVE SENSOR DATA (real-time, every call):
  ├── cpu_temp      → from HotBuffer
  ├── cpu_load      → from HotBuffer
  ├── ram_usage     → from HotBuffer
  ├── fan_rpm       → from HotBuffer
  ├── gpu_temp      → from HotBuffer
  ├── gpu_load      → from HotBuffer
  ├── battery_health → from HotBuffer
  ├── battery_pct   → from HotBuffer
  ├── disk_health_pct → from HotBuffer
  ├── disk_temp     → from HotBuffer
  ├── disk_reallocated → from HotBuffer
  ├── disk_wear_level → from HotBuffer
  ├── SII score     → from SIICalculator
  ├── critical_component → from SIICalculator
  ├── cpu_model     → from device_meta.duckdb
  ├── gpu_model     → from device_meta.duckdb
  ├── ram_gb        → from device_meta.duckdb
  ├── os_version    → from device_meta.duckdb
  ├── install_days  → from device_meta.duckdb
  ├── RUL (4 components) → from RULCalculator
  └── last 5 alerts → from alerts_log DuckDB
```

---

## SECTION 5 — COMPLETE TOOLS MASTER TABLE

| Tool/Library | Category | Version | Key Function |
|---|---|---|---|
| PyQt6 | UI Framework | latest | Desktop GUI, windows, tabs |
| pyqtgraph | UI — Graphs | latest | Real-time sparklines |
| psutil | Sensors | latest | CPU/RAM/disk/battery/fan/net |
| WMI (pywin32) | Sensors | latest | Deep Windows hardware queries |
| smartctl | Sensors | bundled | Disk SMART NVMe+SATA |
| PowerShell | Sensors | OS | CimInstance queries, fallback |
| WMIC | Sensors | OS | Legacy hardware CLI |
| wevtutil | Events | OS | BSOD/kernel/USB event logs |
| driverquery | Parts | OS | Driver dates for part detection |
| pynvml | GPU | optional | NVIDIA GPU metrics |
| NumPy | Analytics | ≥1.24.0 | Regression, arrays |
| SciPy | Analytics | ≥1.11.0 | Statistics, confidence bands |
| DuckDB | Database | latest | 3-file embedded OLAP store |
| LangChain | AI/NLP | ≥0.2.0 | ReAct agent framework |
| langchain-groq | AI/NLP | ≥0.1.0 | Groq LLM connector |
| langchain-core | AI/NLP | ≥0.2.0 | Tools, prompts, chains |
| Groq API | AI Cloud | — | LLaMA 3.3 70B inference |
| Claude API | AI Cloud | — | Online chatbot (Anthropic) |
| python-dotenv | Config | ≥1.0.0 | API key loading from .env |
| requests | HTTP | latest | Claude API + internet check |
| reportlab | PDF | ≥4.0.0 | Forensic PDF report |
| google-api-python-client | Calendar | ≥2.100.0 | Google Calendar CRUD |
| google-auth-oauthlib | Calendar | ≥1.0.0 | OAuth2 browser flow |
| icalendar | Calendar | ≥5.0.0 | .ics file generation |
| pyinstaller | Packaging | latest | Single .exe bundling |
| uuid | stdlib | — | Fault/ticket unique IDs |
| threading | stdlib | — | Concurrent sensor threads |
| concurrent.futures | stdlib | — | Parallel stage execution |
| subprocess | stdlib | — | OS command execution |
| collections.deque | stdlib | — | HotBuffer ring buffer |
| platform | stdlib | — | OS/CPU detection |
| time | stdlib | — | Timestamps, sleep |
| json | stdlib | — | Report serialization |
| dataclasses | stdlib | — | DeepScanReport struct |
