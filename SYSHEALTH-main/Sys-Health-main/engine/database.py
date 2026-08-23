"""
SysHealth+ v2.0 — DuckDB Database Manager
Three separate .duckdb files. Thread-safe via single-writer FlushThread pattern.
"""

import os
import time
import duckdb
from config.constants import DB_SENSOR_STREAM, DB_RECORDS, DB_DEVICE_META, SENSOR_RETENTION_DAYS


class DatabaseManager:
    """Manages three DuckDB database files for SysHealth+."""

    def __init__(self, data_dir: str = "."):
        self.data_dir = data_dir
        self._sensor_path = os.path.join(data_dir, DB_SENSOR_STREAM)
        self._records_path = os.path.join(data_dir, DB_RECORDS)
        self._meta_path = os.path.join(data_dir, DB_DEVICE_META)
        self._init_all()

    def _conn(self, path: str):
        """Create a fresh connection (DuckDB connections are not thread-safe)."""
        return duckdb.connect(path)

    def _init_all(self):
        self._init_sensor_stream()
        self._init_records()
        self._init_meta()

    # ── sensor_stream.duckdb ──────────────────────────────────────────────────

    def _init_sensor_stream(self):
        con = self._conn(self._sensor_path)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sensor_stream (
                ts BIGINT NOT NULL,
                param VARCHAR NOT NULL,
                value DOUBLE NOT NULL
            )
        """)
        try:
            con.execute("CREATE INDEX IF NOT EXISTS idx_param_ts ON sensor_stream(param, ts)")
        except Exception:
            pass
        con.close()

    def bulk_insert_sensors(self, rows: list):
        """Insert batch of (ts, param, value) tuples. Called by FlushThread only."""
        if not rows:
            return
        con = self._conn(self._sensor_path)
        con.executemany("INSERT INTO sensor_stream (ts, param, value) VALUES (?, ?, ?)", rows)
        con.close()

    def prune_old_sensor_data(self):
        """Delete rows older than retention period."""
        cutoff = int((time.time() - SENSOR_RETENTION_DAYS * 86400) * 1000)
        con = self._conn(self._sensor_path)
        con.execute("DELETE FROM sensor_stream WHERE ts < ?", [cutoff])
        con.close()

    def query_sensor(self, param: str, since_ts: int = 0, limit: int = 5000):
        """Read sensor history for a parameter."""
        con = self._conn(self._sensor_path)
        result = con.execute(
            "SELECT ts, value FROM sensor_stream WHERE param = ? AND ts > ? ORDER BY ts DESC LIMIT ?",
            [param, since_ts, limit]
        ).fetchall()
        con.close()
        return result

    def query_sensor_stats(self, param: str, since_ts: int = 0):
        """Get mean, std_dev for a parameter since timestamp."""
        con = self._conn(self._sensor_path)
        result = con.execute(
            "SELECT AVG(value), STDDEV(value), COUNT(*) FROM sensor_stream WHERE param = ? AND ts > ?",
            [param, since_ts]
        ).fetchone()
        con.close()
        return {"mean": result[0] or 0, "std_dev": result[1] or 0, "count": result[2] or 0}

    def query_thermal_stress_hours(self, threshold: float = 80.0):
        """Cumulative hours where cpu_temp > threshold."""
        con = self._conn(self._sensor_path)
        result = con.execute(
            "SELECT COUNT(*) FROM sensor_stream WHERE param = 'cpu_temp' AND value > ?",
            [threshold]
        ).fetchone()
        con.close()
        count = result[0] if result else 0
        # Each reading ≈ 5 seconds apart (flush interval / poll interval approximation)
        return round(count * 5.0 / 3600.0, 2)

    # ── syshealth_records.duckdb ──────────────────────────────────────────────

    def _init_records(self):
        con = self._conn(self._records_path)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sii_snapshots (
                ts BIGINT, sii_score DOUBLE, critical_component VARCHAR, rul_days INTEGER
            )
        """)
        try:
            con.execute("ALTER TABLE sii_snapshots ADD COLUMN IF NOT EXISTS domain_thermal DOUBLE")
            con.execute("ALTER TABLE sii_snapshots ADD COLUMN IF NOT EXISTS domain_storage DOUBLE")
            con.execute("ALTER TABLE sii_snapshots ADD COLUMN IF NOT EXISTS domain_operational DOUBLE")
        except Exception:
            pass
        con.execute("""
            CREATE TABLE IF NOT EXISTS alerts_log (
                ts BIGINT, fault_id VARCHAR, severity VARCHAR, component VARCHAR, dismissed BOOLEAN DEFAULT FALSE
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS deep_scan_reports (
                ts BIGINT, device_id VARCHAR, report_json VARCHAR
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                ts BIGINT, session_id VARCHAR, role VARCHAR, content VARCHAR
            )
        """)
        # ── Forensic Intelligence Engine v4.0 tables ──
        con.execute("""
            CREATE TABLE IF NOT EXISTS forensic_scans (
                scan_id    VARCHAR PRIMARY KEY,
                timestamp  BIGINT NOT NULL,
                device_name VARCHAR,
                verdict    VARCHAR,
                sii_score  DOUBLE,
                auth_score DOUBLE,
                risk_score DOUBLE,
                report_path VARCHAR,
                raw_json   VARCHAR
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS forensic_findings (
                finding_id  VARCHAR PRIMARY KEY,
                scan_id     VARCHAR,
                component   VARCHAR,
                severity    VARCHAR,
                title       VARCHAR,
                technical_msg VARCHAR,
                human_msg   VARCHAR,
                timestamp   BIGINT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                pred_id     VARCHAR PRIMARY KEY,
                scan_id     VARCHAR,
                component   VARCHAR,
                rul_days    DOUBLE,
                fail_prob   DOUBLE,
                confidence  DOUBLE,
                model       VARCHAR
            )
        """)
        con.close()

    def log_sii(self, sii: float, critical_comp: str, rul_days: int, thermal: float = 0.0, storage: float = 0.0, operational: float = 0.0):
        con = self._conn(self._records_path)
        try:
            con.execute("INSERT INTO sii_snapshots (ts, sii_score, critical_component, rul_days, domain_thermal, domain_storage, domain_operational) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         [int(time.time() * 1000), sii, critical_comp, rul_days, thermal, storage, operational])
        except Exception:
            con.execute("INSERT INTO sii_snapshots (ts, sii_score, critical_component, rul_days) VALUES (?, ?, ?, ?)",
                         [int(time.time() * 1000), sii, critical_comp, rul_days])
        con.close()

    def get_sii_history(self, days: int = 30):
        since = int((time.time() - days * 86400) * 1000)
        con = self._conn(self._records_path)
        result = con.execute(
            "SELECT ts, sii_score, critical_component, rul_days FROM sii_snapshots WHERE ts > ? ORDER BY ts",
            [since]
        ).fetchall()
        con.close()
        return result

    def log_alert(self, fault_id: str, severity: str, component: str):
        con = self._conn(self._records_path)
        con.execute("INSERT INTO alerts_log VALUES (?, ?, ?, ?, FALSE)",
                     [int(time.time() * 1000), fault_id, severity, component])
        con.close()

    def get_recent_alerts(self, limit: int = 10):
        con = self._conn(self._records_path)
        result = con.execute(
            "SELECT ts, fault_id, severity, component, dismissed FROM alerts_log ORDER BY ts DESC LIMIT ?",
            [limit]
        ).fetchall()
        con.close()
        return result

    def save_deep_scan_report(self, device_id: str, report_json: str):
        con = self._conn(self._records_path)
        con.execute("INSERT INTO deep_scan_reports VALUES (?, ?, ?)",
                     [int(time.time() * 1000), device_id, report_json])
        con.close()

    def log_chat(self, session_id: str, role: str, content: str):
        con = self._conn(self._records_path)
        con.execute("INSERT INTO chat_history VALUES (?, ?, ?, ?)",
                     [int(time.time() * 1000), session_id, role, content])
        con.close()

    # ── Forensic Intelligence Engine v4.0 accessors ───────────────────────

    def save_forensic_scan(self, scan_id: str, device_name: str, verdict: str,
                           sii_score: float, auth_score: float, risk_score: float,
                           report_path: str = "", raw_json: str = ""):
        """Save a forensic scan result."""
        con = self._conn(self._records_path)
        con.execute(
            "INSERT INTO forensic_scans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [scan_id, int(time.time() * 1000), device_name, verdict,
             sii_score, auth_score, risk_score, report_path, raw_json]
        )
        con.close()

    def get_forensic_scans(self, limit: int = 50):
        """Get recent forensic scan summaries."""
        con = self._conn(self._records_path)
        result = con.execute(
            """SELECT scan_id, timestamp, device_name, verdict, sii_score,
                      auth_score, risk_score, report_path
               FROM forensic_scans ORDER BY timestamp DESC LIMIT ?""",
            [limit]
        ).fetchall()
        con.close()
        return result

    def get_forensic_scan_by_id(self, scan_id: str):
        """Get a full forensic scan including raw JSON."""
        con = self._conn(self._records_path)
        result = con.execute(
            "SELECT * FROM forensic_scans WHERE scan_id = ?",
            [scan_id]
        ).fetchone()
        con.close()
        return result

    def save_forensic_findings(self, findings: list):
        """Bulk insert forensic findings. Each item: (finding_id, scan_id, component, severity, title, technical_msg, human_msg)."""
        if not findings:
            return
        con = self._conn(self._records_path)
        ts = int(time.time() * 1000)
        rows = [(f[0], f[1], f[2], f[3], f[4], f[5], f[6], ts) for f in findings]
        con.executemany(
            "INSERT INTO forensic_findings VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            rows
        )
        con.close()

    def save_predictions(self, predictions: list):
        """Bulk insert predictions. Each item: (pred_id, scan_id, component, rul_days, fail_prob, confidence, model)."""
        if not predictions:
            return
        con = self._conn(self._records_path)
        con.executemany(
            "INSERT INTO predictions VALUES (?, ?, ?, ?, ?, ?, ?)",
            predictions
        )
        con.close()

    def get_findings_for_scan(self, scan_id: str):
        """Get all findings for a specific scan."""
        con = self._conn(self._records_path)
        result = con.execute(
            "SELECT * FROM forensic_findings WHERE scan_id = ? ORDER BY timestamp",
            [scan_id]
        ).fetchall()
        con.close()
        return result

    def get_predictions_for_scan(self, scan_id: str):
        """Get all predictions for a specific scan."""
        con = self._conn(self._records_path)
        result = con.execute(
            "SELECT * FROM predictions WHERE scan_id = ?",
            [scan_id]
        ).fetchall()
        con.close()
        return result

    # ── device_meta.duckdb ────────────────────────────────────────────────────

    def _init_meta(self):
        con = self._conn(self._meta_path)
        con.execute("""
            CREATE TABLE IF NOT EXISTS device_identity (
                cpu_model VARCHAR, gpu_model VARCHAR, os_version VARCHAR,
                ram_gb DOUBLE, install_date BIGINT, srum_bootstrapped BOOLEAN DEFAULT FALSE,
                brand VARCHAR DEFAULT 'Generic'
            )
        """)
        # Ensure v4.0 columns exist
        try:
            cols = con.execute("PRAGMA table_info('device_identity')").fetchall()
            col_names = [c[1] for c in cols]
            if 'brand' not in col_names:
                con.execute("ALTER TABLE device_identity ADD COLUMN brand VARCHAR DEFAULT 'Generic'")
        except Exception:
            pass
        con.execute("""
            CREATE TABLE IF NOT EXISTS baselines (
                param VARCHAR PRIMARY KEY, mean DOUBLE, std_dev DOUBLE,
                sample_count INTEGER, computed_at BIGINT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS threshold_config (
                component VARCHAR, brand_model VARCHAR,
                safe_max DOUBLE, warning_threshold DOUBLE, critical_threshold DOUBLE
            )
        """)
        con.close()

    def get_device_identity(self):
        con = self._conn(self._meta_path)
        result = con.execute("SELECT * FROM device_identity LIMIT 1").fetchone()
        con.close()
        if result:
            return {"cpu_model": result[0], "gpu_model": result[1], "os_version": result[2],
                    "ram_gb": result[3], "install_date": result[4], "srum_bootstrapped": result[5],
                    "brand": result[6] if len(result) > 6 else "Generic"}
        return None

    def save_device_identity(self, cpu_model, gpu_model, os_version, ram_gb, install_date, brand="Generic"):
        con = self._conn(self._meta_path)
        con.execute("DELETE FROM device_identity")
        con.execute("INSERT INTO device_identity VALUES (?, ?, ?, ?, ?, FALSE, ?)",
                     [cpu_model, gpu_model, os_version, ram_gb, install_date, brand])
        con.close()

    def get_baseline(self, param: str):
        con = self._conn(self._meta_path)
        result = con.execute("SELECT mean, std_dev, sample_count, computed_at FROM baselines WHERE param = ?",
                              [param]).fetchone()
        con.close()
        if result:
            return {"mean": result[0], "std_dev": result[1], "sample_count": result[2], "computed_at": result[3]}
        return None

    def save_baseline(self, param: str, mean: float, std_dev: float, sample_count: int):
        con = self._conn(self._meta_path)
        con.execute("""
            INSERT OR REPLACE INTO baselines VALUES (?, ?, ?, ?, ?)
        """, [param, mean, std_dev, sample_count, int(time.time() * 1000)])
        con.close()

    def get_all_baselines(self):
        con = self._conn(self._meta_path)
        result = con.execute("SELECT param, mean, std_dev, sample_count, computed_at FROM baselines").fetchall()
        con.close()
        return {r[0]: {"mean": r[1], "std_dev": r[2], "sample_count": r[3], "computed_at": r[4]} for r in result}

    def get_install_days(self):
        """Days since OS install date."""
        identity = self.get_device_identity()
        if identity and identity.get("install_date"):
            elapsed = time.time() - identity["install_date"] / 1000
            return max(1, int(elapsed / 86400))
        return 1
