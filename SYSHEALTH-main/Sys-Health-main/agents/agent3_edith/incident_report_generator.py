"""
EDITH 2.0 — Incident Report Generator
Auto-generates a structured incident report after every action cycle completes.
Stored in DuckDB table: edith_incident_reports
Exportable as: CSV, JSON
"""

import json
import uuid
import time
import os
from dataclasses import dataclass
from typing import List
from datetime import datetime


@dataclass
class IncidentReport:
    report_id: str
    generated_at: str           # ISO timestamp
    fault_code: str
    fault_component: str
    severity: str
    confidence: float
    operating_mode: str         # AUTONOMOUS / HYBRID

    # Root cause narrative (plain English)
    root_cause_summary: str

    # What EDITH did
    actions_taken: List[str]    # list of ACT_ codes
    action_details: List[str]   # list of friendly messages

    # Metrics
    metric_name: str            # e.g. "cpu_temp"
    metric_before: float
    metric_after: float
    metric_unit: str            # e.g. "°C"

    # Outcome
    outcome: str                # SUCCESS / PARTIAL / ROLLBACK
    resolution_seconds: int

    # Next step recommendation
    recommended_action: str

    # Raw context snapshot
    sensor_snapshot: dict


class IncidentReportGenerator:
    """Generates and persists structured incident reports after EDITH action cycles."""

    def __init__(self, db_manager):
        self.db = db_manager
        self._init_table()

    def _init_table(self):
        """Create the incident reports table if it doesn't exist."""
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            con.execute("""
                CREATE TABLE IF NOT EXISTS edith_incident_reports (
                    report_id        VARCHAR PRIMARY KEY,
                    generated_at     VARCHAR NOT NULL,
                    fault_code       VARCHAR NOT NULL,
                    fault_component  VARCHAR NOT NULL,
                    severity         VARCHAR NOT NULL,
                    confidence       DOUBLE,
                    operating_mode   VARCHAR,
                    root_cause_summary VARCHAR,
                    actions_taken    VARCHAR,
                    action_details   VARCHAR,
                    metric_name      VARCHAR,
                    metric_before    DOUBLE,
                    metric_after     DOUBLE,
                    metric_unit      VARCHAR,
                    outcome          VARCHAR,
                    resolution_seconds INTEGER,
                    recommended_action VARCHAR,
                    sensor_snapshot  VARCHAR
                )
            """)
            con.close()
        except Exception as e:
            print(f"[EDITH] Incident report table init error: {e}")

    def generate(self,
                 fault,
                 action_results: list,
                 verification_outcome: str,
                 metric_before: float,
                 metric_after: float,
                 sensor_snapshot: dict,
                 resolution_seconds: int = 10) -> IncidentReport:
        """Generate an incident report after every verification cycle."""
        report = IncidentReport(
            report_id=str(uuid.uuid4()),
            generated_at=datetime.now().isoformat(timespec="seconds"),
            fault_code=fault.fault_code,
            fault_component=fault.component,
            severity=fault.severity,
            confidence=fault.confidence,
            operating_mode="HYBRID" if fault.confidence < 0.85 else "AUTONOMOUS",
            root_cause_summary=self._build_root_cause(fault, sensor_snapshot),
            actions_taken=[r.action_id for r in action_results],
            action_details=[r.friendly_message for r in action_results if r.friendly_message],
            metric_name=self._metric_for_fault(fault.fault_code),
            metric_before=metric_before,
            metric_after=metric_after,
            metric_unit=self._unit_for_metric(self._metric_for_fault(fault.fault_code)),
            outcome=verification_outcome,
            resolution_seconds=resolution_seconds,
            recommended_action=self._recommend(fault, verification_outcome),
            sensor_snapshot=sensor_snapshot,
        )
        self._persist(report)
        return report

    def _build_root_cause(self, fault, snap: dict) -> str:
        """Build a plain-English root cause narrative from fault + snapshot context."""
        templates = {
            "T01": f"CPU reached {snap.get('cpu_temp', '?')}°C — 5° from thermal shutdown. "
                   f"System load was {snap.get('cpu_load', '?')}%. Likely cause: sustained workload "
                   f"with inadequate cooling.",
            "T02": f"Fan RPM was {snap.get('fan_rpm', '?')} while CPU was at {snap.get('cpu_temp', '?')}°C "
                   f"and load was only {snap.get('cpu_load', '?')}%. Fan not responding to thermal demand.",
            "T02_SUSTAINED": f"CPU sustained above 85°C for 30+ seconds at {snap.get('cpu_load', '?')}% load. "
                             f"Thermal accumulation — indicates cooling system is undersized for workload.",
            "T04_GPU": f"GPU temperature at {snap.get('gpu_temp', '?')}°C with {snap.get('gpu_load', '?')}% load. "
                       f"Thermal throttle zone reached.",
            "M01": f"RAM at {snap.get('ram_usage', '?')}% with CPU only at {snap.get('cpu_load', '?')}%. "
                   f"High memory with low CPU indicates background process bloat.",
            "M02_LEAK": f"A process grew unexpectedly in RAM with no CPU spike — classic memory leak signature.",
            "M03_ZOMBIE": f"System accumulated {snap.get('zombie_count', '?')} zombie processes and "
                          f"{snap.get('system_handle_count', '?')} handles.",
            "D01": f"Disk has {snap.get('disk_reallocated', '?')} reallocated sectors. "
                   f"Drives at this level fail within 60 days at 4× normal rate.",
            "D02_HEALTH": f"Disk health at {snap.get('disk_health_pct', '?')}%, wear level at "
                          f"{snap.get('disk_wear_level', '?')}%. End-of-life territory.",
            "D03_CAPACITY": f"Disk free space at {snap.get('disk_free_gb', '?')} GB. "
                            f"Linear projection shows full within days.",
            "N01_DNS": f"Adapter was UP but DNS failed {snap.get('dns_fail_streak', '?')} consecutive times. "
                       f"Resolver-level failure, not connectivity.",
            "N02_ADAPTER": f"Adapter reported UP state but {snap.get('adapter_bytes_per_sec', 0):.0f} bytes/s throughput. "
                           f"Ghost-connected state — common after sleep/wake cycles.",
            "N03_BANDWIDTH": f"Network utilization at {snap.get('net_utilisation_pct', '?')}%. Bandwidth saturated.",
            "B01_BATTERY": f"Battery health at {snap.get('battery_health', '?')}%. "
                           f"Below 40% indicates end-of-life degradation with sudden-death risk.",
            "B02_POWER": f"High Performance plan active on battery at {snap.get('battery_pct', '?')}%.",
            "C01_DRIFT": f"Configuration drift score: {snap.get('config_drift_score', '?')} keys changed.",
        }
        return templates.get(fault.fault_code, fault.explanation)

    def _metric_for_fault(self, code: str) -> str:
        """Map fault code to the primary metric being tracked."""
        mapping = {
            "T01": "cpu_temp", "T02": "fan_rpm", "T02_SUSTAINED": "cpu_temp",
            "T04_GPU": "gpu_temp", "M01": "ram_usage", "M02_LEAK": "ram_used_gb",
            "M03_ZOMBIE": "zombie_count", "N01_DNS": "dns_fail_streak",
            "N02_ADAPTER": "adapter_bytes_per_sec", "N03_BANDWIDTH": "net_utilisation_pct",
            "D01": "disk_reallocated", "D02_HEALTH": "disk_health_pct",
            "D03_CAPACITY": "disk_free_gb", "B01_BATTERY": "battery_health",
            "B02_POWER": "battery_pct", "C01_DRIFT": "config_drift_score",
        }
        return mapping.get(code, "metric")

    def _unit_for_metric(self, metric: str) -> str:
        """Map metric name to its unit of measurement."""
        units = {
            "cpu_temp": "°C", "gpu_temp": "°C", "fan_rpm": "RPM",
            "ram_usage": "%", "ram_used_gb": "GB", "net_utilisation_pct": "%",
            "battery_health": "%", "battery_pct": "%", "disk_health_pct": "%",
            "disk_reallocated": "sectors", "disk_free_gb": "GB",
            "adapter_bytes_per_sec": "B/s", "config_drift_score": "keys",
            "zombie_count": "processes", "dns_fail_streak": "failures",
        }
        return units.get(metric, "")

    def _recommend(self, fault, outcome: str) -> str:
        """Generate a next-step recommendation based on fault type and outcome."""
        if outcome == "SUCCESS":
            recs = {
                "T01": "Monitor for recurrence. Consider cleaning cooling vents or replacing thermal paste.",
                "T02": "Schedule fan replacement — hardware failure likely.",
                "T02_SUSTAINED": "If recurring, consider upgrading cooling solution or undervolting.",
                "T04_GPU": "Check GPU fan and thermal paste. Consider aftermarket cooler.",
                "M01": "Identify memory-heavy background apps and consider increasing RAM.",
                "M02_LEAK": "Report memory leak to software vendor. Update application if patch available.",
                "M03_ZOMBIE": "If recurring, investigate which parent process is orphaning children.",
                "D01": "Replace storage drive immediately. Back up all data today.",
                "D02_HEALTH": "Replace storage drive within 7 days. Full backup critical.",
                "D03_CAPACITY": "Archive old files or add additional storage.",
                "N01_DNS": "Check ISP DNS or configure a permanent backup resolver.",
                "N02_ADAPTER": "If recurring after sleep/wake, update network adapter driver.",
                "N03_BANDWIDTH": "Identify and schedule bandwidth-heavy tasks for off-hours.",
                "B01_BATTERY": "Schedule battery replacement within RUL window.",
                "B02_POWER": "Consider setting Balanced as default power plan.",
                "C01_DRIFT": "Review changed configurations and update baseline if intentional.",
            }
            return recs.get(fault.fault_code, "Monitor for recurrence.")
        elif outcome == "ROLLBACK":
            return "Autonomous fix did not resolve the issue. Manual intervention required. Check hardware."
        else:
            return "Partial resolution. Monitor closely. Consider escalating to IT support."

    def _persist(self, report: IncidentReport):
        """Save incident report to DuckDB."""
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            con.execute("""
                INSERT INTO edith_incident_reports VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, [
                report.report_id, report.generated_at, report.fault_code,
                report.fault_component, report.severity, report.confidence,
                report.operating_mode, report.root_cause_summary,
                json.dumps(report.actions_taken), json.dumps(report.action_details),
                report.metric_name, report.metric_before, report.metric_after,
                report.metric_unit, report.outcome, report.resolution_seconds,
                report.recommended_action, json.dumps(report.sensor_snapshot),
            ])
            con.close()
        except Exception as e:
            print(f"[EDITH] Report persist error: {e}")

    def get_recent(self, limit: int = 20) -> list:
        """Returns most recent reports for UI panel."""
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            rows = con.execute("""
                SELECT * FROM edith_incident_reports
                ORDER BY generated_at DESC LIMIT ?
            """, [limit]).fetchall()
            con.close()
            return rows
        except Exception:
            return []

    def export_json(self, report_id: str) -> str:
        """Export a single report as JSON."""
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            row = con.execute(
                "SELECT * FROM edith_incident_reports WHERE report_id = ?", [report_id]
            ).fetchone()
            con.close()
            if row:
                headers = [
                    "report_id", "generated_at", "fault_code", "fault_component", "severity",
                    "confidence", "operating_mode", "root_cause_summary", "actions_taken",
                    "action_details", "metric_name", "metric_before", "metric_after",
                    "metric_unit", "outcome", "resolution_seconds", "recommended_action",
                    "sensor_snapshot"
                ]
                return json.dumps(dict(zip(headers, row)), indent=2)
        except Exception:
            pass
        return "{}"

    def export_csv(self, path: str, limit: int = 100):
        """Export recent reports to a CSV file."""
        import csv
        rows = self.get_recent(limit)
        if not rows:
            return
        headers = [
            "report_id", "generated_at", "fault_code", "fault_component", "severity",
            "confidence", "operating_mode", "root_cause_summary", "actions_taken",
            "action_details", "metric_name", "metric_before", "metric_after",
            "metric_unit", "outcome", "resolution_seconds", "recommended_action"
        ]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for row in rows:
                writer.writerow(list(row)[:17])
