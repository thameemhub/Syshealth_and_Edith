"""
EDITH 3.0 — Schema Manager
Creates and manages the 8 EDITH-specific tables inside syshealth_records.duckdb.
All operations open a fresh DuckDB connection and close it immediately.
"""

import logging
import os
import time
import uuid
from typing import Any, Dict, List, Optional

import duckdb

from config.constants import DB_RECORDS

logger = logging.getLogger("edith.database")

# ── SQL constants ──────────────────────────────────────────────────────────────

_TABLE_DEFINITIONS: List[str] = [
    # 1. Per-process application telemetry
    """
    CREATE TABLE IF NOT EXISTS app_telemetry (
        id               VARCHAR,
        ts               BIGINT,
        pid              INTEGER,
        name             VARCHAR,
        cpu_pct          DOUBLE,
        ram_mb           DOUBLE,
        vram_mb          DOUBLE,
        gpu_pct          DOUBLE,
        thread_count     INTEGER,
        handle_count     INTEGER,
        response_ms      DOUBLE,
        renderer_active  BOOLEAN,
        crash_count      INTEGER,
        exit_code        INTEGER,
        freeze_state     VARCHAR,
        created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version   INTEGER  DEFAULT 1
    )
    """,
    # 2. OS-level telemetry
    """
    CREATE TABLE IF NOT EXISTS os_telemetry (
        id                  VARCHAR,
        ts                  BIGINT,
        event_log_errors    INTEGER,
        kernel_warnings     INTEGER,
        bsod_indicators     INTEGER,
        driver_timeouts     INTEGER,
        mem_pressure_pct    DOUBLE,
        disk_latency_ms     DOUBLE,
        thermal_state       VARCHAR,
        service_status      VARCHAR,
        created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version      INTEGER  DEFAULT 1
    )
    """,
    # 3. Detected anomalies
    """
    CREATE TABLE IF NOT EXISTS anomaly_events (
        id              VARCHAR,
        ts              BIGINT,
        process_name    VARCHAR,
        metric          VARCHAR,
        severity        VARCHAR,
        category        VARCHAR,
        confidence      DOUBLE,
        details         VARCHAR,
        created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version  INTEGER  DEFAULT 1
    )
    """,
    # 4. Crash history
    """
    CREATE TABLE IF NOT EXISTS crash_history (
        id               VARCHAR,
        ts               BIGINT,
        pid              INTEGER,
        name             VARCHAR,
        crash_type       VARCHAR,
        faulting_module   VARCHAR,
        signature        VARCHAR,
        details          VARCHAR,
        created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version   INTEGER  DEFAULT 1
    )
    """,
    # 5. Remediation actions taken
    """
    CREATE TABLE IF NOT EXISTS remediation_history (
        id                  VARCHAR,
        ts                  BIGINT,
        action_id           VARCHAR,
        fault_type          VARCHAR,
        process_name        VARCHAR,
        success             BOOLEAN,
        metric_before       DOUBLE,
        metric_after        DOUBLE,
        confidence          DOUBLE,
        mode                VARCHAR,
        duration_seconds    DOUBLE,
        rollback_performed  BOOLEAN DEFAULT FALSE,
        created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version      INTEGER  DEFAULT 1
    )
    """,
    # 6. Crash predictions
    """
    CREATE TABLE IF NOT EXISTS prediction_history (
        id                    VARCHAR,
        ts                    BIGINT,
        process_name          VARCHAR,
        probability           DOUBLE,
        risk_level            VARCHAR,
        estimated_tta_seconds DOUBLE,
        similar_crash_id      VARCHAR,
        created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version        INTEGER  DEFAULT 1
    )
    """,
    # 7. Baseline profiles per process/metric
    """
    CREATE TABLE IF NOT EXISTS baseline_profiles (
        id                      VARCHAR,
        process_name            VARCHAR,
        metric                  VARCHAR,
        mean                    DOUBLE,
        std_dev                 DOUBLE,
        sample_count            INTEGER,
        isolation_forest_params VARCHAR,
        updated_at              BIGINT,
        created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version          INTEGER  DEFAULT 1
    )
    """,
    # 8. User approval / denial of proposed actions
    """
    CREATE TABLE IF NOT EXISTS user_approvals (
        id              VARCHAR,
        ts              BIGINT,
        action_id       VARCHAR,
        fault_type      VARCHAR,
        approved        BOOLEAN,
        user_comment    VARCHAR,
        created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        schema_version  INTEGER  DEFAULT 1
    )
    """,
]


def _new_id() -> str:
    """Generate a compact unique row identifier."""
    return uuid.uuid4().hex


def _ts_now() -> int:
    """Current Unix timestamp in milliseconds."""
    return int(time.time() * 1000)


class SchemaManager:
    """Manages the EDITH 3.0 schema inside ``syshealth_records.duckdb``.

    Parameters
    ----------
    data_dir : str
        Absolute path to the data directory (same value that
        :class:`DatabaseManager` receives).
    """

    def __init__(self, data_dir: str) -> None:
        self._data_dir = data_dir
        self._db_path = os.path.join(data_dir, DB_RECORDS)

    # ── connection helper ───────────────────────────────────────────────────

    def _conn(self) -> duckdb.DuckDBPyConnection:
        """Create a fresh connection — mirrors ``DatabaseManager._conn``."""
        return duckdb.connect(self._db_path)

    # ── schema bootstrap ────────────────────────────────────────────────────

    def init_schema(self) -> None:
        """Create all 8 EDITH tables (idempotent).

        Safe to call on every startup — uses ``CREATE TABLE IF NOT EXISTS``.
        """
        con = self._conn()
        try:
            for ddl in _TABLE_DEFINITIONS:
                con.execute(ddl)
            logger.info("EDITH schema initialised (%d tables) in %s", len(_TABLE_DEFINITIONS), self._db_path)
        finally:
            con.close()

    # ── insert helpers ──────────────────────────────────────────────────────

    def insert_app_telemetry(
        self,
        pid: int,
        name: str,
        cpu_pct: float = 0.0,
        ram_mb: float = 0.0,
        vram_mb: float = 0.0,
        gpu_pct: float = 0.0,
        thread_count: int = 0,
        handle_count: int = 0,
        response_ms: float = 0.0,
        renderer_active: bool = False,
        crash_count: int = 0,
        exit_code: int = 0,
        freeze_state: str = "NONE",
    ) -> str:
        """Insert a single app-telemetry row. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO app_telemetry
                    (id, ts, pid, name, cpu_pct, ram_mb, vram_mb, gpu_pct,
                     thread_count, handle_count, response_ms, renderer_active,
                     crash_count, exit_code, freeze_state)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    row_id, _ts_now(), pid, name, cpu_pct, ram_mb, vram_mb,
                    gpu_pct, thread_count, handle_count, response_ms,
                    renderer_active, crash_count, exit_code, freeze_state,
                ],
            )
        finally:
            con.close()
        return row_id

    def insert_os_telemetry(
        self,
        event_log_errors: int = 0,
        kernel_warnings: int = 0,
        bsod_indicators: int = 0,
        driver_timeouts: int = 0,
        mem_pressure_pct: float = 0.0,
        disk_latency_ms: float = 0.0,
        thermal_state: str = "NORMAL",
        service_status: str = "OK",
    ) -> str:
        """Insert a single OS-telemetry row. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO os_telemetry
                    (id, ts, event_log_errors, kernel_warnings, bsod_indicators,
                     driver_timeouts, mem_pressure_pct, disk_latency_ms,
                     thermal_state, service_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    row_id, _ts_now(), event_log_errors, kernel_warnings,
                    bsod_indicators, driver_timeouts, mem_pressure_pct,
                    disk_latency_ms, thermal_state, service_status,
                ],
            )
        finally:
            con.close()
        return row_id

    def insert_anomaly_event(
        self,
        process_name: str,
        metric: str,
        severity: str,
        category: str,
        confidence: float,
        details: str = "",
    ) -> str:
        """Record an anomaly detection event. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO anomaly_events
                    (id, ts, process_name, metric, severity, category, confidence, details)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [row_id, _ts_now(), process_name, metric, severity, category, confidence, details],
            )
        finally:
            con.close()
        return row_id

    def insert_crash_event(
        self,
        pid: int,
        name: str,
        crash_type: str,
        faulting_module: str = "",
        signature: str = "",
        details: str = "",
    ) -> str:
        """Record a crash event. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO crash_history
                    (id, ts, pid, name, crash_type, faulting_module, signature, details)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [row_id, _ts_now(), pid, name, crash_type, faulting_module, signature, details],
            )
        finally:
            con.close()
        return row_id

    def insert_remediation(
        self,
        action_id: str,
        fault_type: str,
        process_name: str,
        success: bool,
        metric_before: float = 0.0,
        metric_after: float = 0.0,
        confidence: float = 0.0,
        mode: str = "MONITORING_ONLY",
        duration_seconds: float = 0.0,
        rollback_performed: bool = False,
    ) -> str:
        """Record a remediation action. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO remediation_history
                    (id, ts, action_id, fault_type, process_name, success,
                     metric_before, metric_after, confidence, mode,
                     duration_seconds, rollback_performed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    row_id, _ts_now(), action_id, fault_type, process_name,
                    success, metric_before, metric_after, confidence, mode,
                    duration_seconds, rollback_performed,
                ],
            )
        finally:
            con.close()
        return row_id

    def insert_prediction(
        self,
        process_name: str,
        probability: float,
        risk_level: str,
        estimated_tta_seconds: float = 0.0,
        similar_crash_id: str = "",
    ) -> str:
        """Record a crash prediction. Returns the generated id."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO prediction_history
                    (id, ts, process_name, probability, risk_level,
                     estimated_tta_seconds, similar_crash_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [row_id, _ts_now(), process_name, probability, risk_level, estimated_tta_seconds, similar_crash_id],
            )
        finally:
            con.close()
        return row_id

    def upsert_baseline(
        self,
        process_name: str,
        metric: str,
        mean: float,
        std_dev: float,
        sample_count: int,
        isolation_forest_params: str = "",
    ) -> str:
        """Insert or update a baseline profile for a process/metric pair.

        Deletes any previous row with the same (process_name, metric) then
        inserts a fresh one.  Returns the generated id.
        """
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                "DELETE FROM baseline_profiles WHERE process_name = ? AND metric = ?",
                [process_name, metric],
            )
            con.execute(
                """
                INSERT INTO baseline_profiles
                    (id, process_name, metric, mean, std_dev, sample_count,
                     isolation_forest_params, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [row_id, process_name, metric, mean, std_dev, sample_count, isolation_forest_params, _ts_now()],
            )
        finally:
            con.close()
        return row_id

    def insert_approval(
        self,
        action_id: str,
        fault_type: str,
        approved: bool,
        user_comment: str = "",
    ) -> str:
        """Record a user's approval or denial of a proposed action."""
        row_id = _new_id()
        con = self._conn()
        try:
            con.execute(
                """
                INSERT INTO user_approvals
                    (id, ts, action_id, fault_type, approved, user_comment)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [row_id, _ts_now(), action_id, fault_type, approved, user_comment],
            )
        finally:
            con.close()
        return row_id

    # ── query helpers ───────────────────────────────────────────────────────

    def get_crash_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Return the most recent crash events, newest first."""
        con = self._conn()
        try:
            rows = con.execute(
                "SELECT id, ts, pid, name, crash_type, faulting_module, signature, details "
                "FROM crash_history ORDER BY ts DESC LIMIT ?",
                [limit],
            ).fetchall()
        finally:
            con.close()
        return [
            {
                "id": r[0],
                "ts": r[1],
                "pid": r[2],
                "name": r[3],
                "crash_type": r[4],
                "faulting_module": r[5],
                "signature": r[6],
                "details": r[7],
            }
            for r in rows
        ]

    def get_remediation_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Return the most recent remediation records, newest first."""
        con = self._conn()
        try:
            rows = con.execute(
                "SELECT id, ts, action_id, fault_type, process_name, success, "
                "metric_before, metric_after, confidence, mode, duration_seconds, "
                "rollback_performed FROM remediation_history ORDER BY ts DESC LIMIT ?",
                [limit],
            ).fetchall()
        finally:
            con.close()
        return [
            {
                "id": r[0],
                "ts": r[1],
                "action_id": r[2],
                "fault_type": r[3],
                "process_name": r[4],
                "success": r[5],
                "metric_before": r[6],
                "metric_after": r[7],
                "confidence": r[8],
                "mode": r[9],
                "duration_seconds": r[10],
                "rollback_performed": r[11],
            }
            for r in rows
        ]

    def get_baselines_for_process(self, name: str) -> List[Dict[str, Any]]:
        """Return all baseline profiles for a given process name."""
        con = self._conn()
        try:
            rows = con.execute(
                "SELECT id, process_name, metric, mean, std_dev, sample_count, "
                "isolation_forest_params, updated_at "
                "FROM baseline_profiles WHERE process_name = ? ORDER BY metric",
                [name],
            ).fetchall()
        finally:
            con.close()
        return [
            {
                "id": r[0],
                "process_name": r[1],
                "metric": r[2],
                "mean": r[3],
                "std_dev": r[4],
                "sample_count": r[5],
                "isolation_forest_params": r[6],
                "updated_at": r[7],
            }
            for r in rows
        ]

    def get_prediction_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Return the most recent predictions, newest first."""
        con = self._conn()
        try:
            rows = con.execute(
                "SELECT id, ts, process_name, probability, risk_level, "
                "estimated_tta_seconds, similar_crash_id "
                "FROM prediction_history ORDER BY ts DESC LIMIT ?",
                [limit],
            ).fetchall()
        finally:
            con.close()
        return [
            {
                "id": r[0],
                "ts": r[1],
                "process_name": r[2],
                "probability": r[3],
                "risk_level": r[4],
                "estimated_tta_seconds": r[5],
                "similar_crash_id": r[6],
            }
            for r in rows
        ]

    def get_anomaly_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Return the most recent anomaly events, newest first."""
        con = self._conn()
        try:
            rows = con.execute(
                "SELECT id, ts, process_name, metric, severity, category, confidence, details "
                "FROM anomaly_events ORDER BY ts DESC LIMIT ?",
                [limit],
            ).fetchall()
        finally:
            con.close()
        return [
            {
                "id": r[0],
                "ts": r[1],
                "process_name": r[2],
                "metric": r[3],
                "severity": r[4],
                "category": r[5],
                "confidence": r[6],
                "details": r[7],
            }
            for r in rows
        ]

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return f"SchemaManager(db_path={self._db_path!r})"
