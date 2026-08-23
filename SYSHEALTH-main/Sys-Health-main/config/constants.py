"""
SysHealth+ v2.0 — Global Constants
All magic numbers, intervals, and limits in one place.
"""

# ── Polling Intervals (seconds) ──────────────────────────────────────────────
FAST_POLL_INTERVAL = 2        # CPU %, RAM %, CPU temp
MEDIUM_POLL_INTERVAL = 10     # Fan RPM, Battery, GPU, Network
SLOW_POLL_INTERVAL = 60       # SMART, event logs, driver status
UI_REFRESH_INTERVAL_MS = 100  # Main UI QTimer
SII_CALC_INTERVAL = 60        # SII recalculation
ALERT_SUPPRESS_SECONDS = 600  # 10-minute alert suppression
FLUSH_INTERVAL = 60           # Deque → DuckDB flush
CYBER_POLL_INTERVAL = 5       # Cyber detector
BATTERY_POLL_INTERVAL = 30    # Battery monitor
BASELINE_RECALC_DAYS = 7      # Weekly baseline recalc

# ── Hot Buffer ────────────────────────────────────────────────────────────────
DEQUE_MAXLEN = 720  # 60 minutes at 5-second effective intervals

# ── Preprocessing ─────────────────────────────────────────────────────────────
SMOOTHING_N_FAST = 5          # Moving average window for fast-tier
SMOOTHING_N_MEDIUM = 3        # Moving average window for medium-tier
SPIKE_STDDEV_THRESHOLD = 3.0  # Reject readings > 3σ from rolling mean
SPIKE_ESCALATION_COUNT = 3    # Spikes in 60s → sensor failure alert
DRIFT_SHORT_DAYS = 30         # Short rolling mean window
DRIFT_LONG_DAYS = 90          # Long rolling mean window
DRIFT_SIGMA_THRESHOLD = 1.0   # Drift alert when means diverge > 1σ

# ── Baseline Calibration ─────────────────────────────────────────────────────
BASELINE_SUPPRESS_DAYS = 14    # Suppress Layer 3 alerts for first 14 days
BASELINE_TIGHT_SIGMA = 3.5    # First 14 days: wider tolerance
BASELINE_NORMAL_SIGMA = 2.5   # After 30 days: standard tolerance
BASELINE_FULL_DAYS = 30       # Days before switching to normal sigma

# ── SII Weights ───────────────────────────────────────────────────────────────
SII_WEIGHT_CPU = 0.30
SII_WEIGHT_FAN = 0.20
SII_WEIGHT_DISK = 0.20
SII_WEIGHT_CPU_USAGE = 0.15
SII_WEIGHT_BATTERY = 0.15

# ── SII Status Ranges ────────────────────────────────────────────────────────
SII_HEALTHY = 75
SII_MONITOR = 50
SII_DEGRADED = 30
SII_CRITICAL = 10

# ── RUL ───────────────────────────────────────────────────────────────────────
RUL_SII_FAILURE_THRESHOLD = 30
RUL_BATTERY_HEALTH_FAILURE = 0.60
RUL_HDD_REALLOC_CRITICAL = 5
RUL_HDD_REALLOC_SAFE = 50
RUL_HDD_MTBF_HOURS = 1_500_000
RUL_FAN_RPM_MINIMUM = 1000
RUL_MIN_DAYS_FOR_SII = 14

# ── Alert Severity ────────────────────────────────────────────────────────────
SEVERITY_CRITICAL = "CRITICAL"
SEVERITY_WARNING = "WARNING"
SEVERITY_MONITOR = "MONITOR"
SEVERITY_INFO = "INFO"

# ── Deep Scan ─────────────────────────────────────────────────────────────────
DEEP_SCAN_STAGES = 18

# ── Database Paths ────────────────────────────────────────────────────────────
DB_SENSOR_STREAM = "sensor_stream.duckdb"
DB_RECORDS = "syshealth_records.duckdb"
DB_DEVICE_META = "device_meta.duckdb"
SENSOR_RETENTION_DAYS = 90

# ── Stress Threshold ─────────────────────────────────────────────────────────
CPU_STRESS_TEMP_THRESHOLD = 80.0  # °C for thermal stress accumulation

# ── Network ───────────────────────────────────────────────────────────────────
WHITELISTED_IP_PREFIXES = [
    "127.", "192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.",
    "172.20.", "172.21.", "172.22.", "172.23.", "172.24.", "172.25.",
    "172.26.", "172.27.", "172.28.", "172.29.", "172.30.", "172.31.",
    "::1", "fe80:",
]
UNIQUE_IP_LIMIT_HOURLY = 10
HIGH_CPU_THRESHOLD = 80.0
HIGH_CPU_DURATION_SEC = 300

# ── Claude API ────────────────────────────────────────────────────────────────
CLAUDE_MODEL = "claude-sonnet-4-20250514"
CLAUDE_API_URL = "https://api.anthropic.com/v1/messages"
