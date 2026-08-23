"""
SysHealth+ v2.0 — Alert Engine
Fires desktop notifications with 10-minute suppression per fault ID.
"""

import time
import threading
from engine.database import DatabaseManager
from config.constants import ALERT_SUPPRESS_SECONDS, SEVERITY_CRITICAL, SEVERITY_WARNING


class AlertEngine:
    """Manages alert firing, deduplication, and suppression."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._last_fired = {}  # fault_id -> timestamp
        self._lock = threading.Lock()
        self._active_alerts = []

    def process_verdicts(self, verdicts: list):
        """Evaluate validated verdicts and fire alerts."""
        new_alerts = []
        for v in verdicts:
            sev = v.get("severity", "")
            if sev in (SEVERITY_CRITICAL, SEVERITY_WARNING, "MONITOR"):
                fault_id = f"{v.get('component', '')}_{v.get('param', '')}_{v.get('pattern', '')}"
                if self._should_fire(fault_id):
                    alert = {
                        "fault_id": fault_id,
                        "severity": sev,
                        "component": v.get("component", ""),
                        "desc": v.get("desc", ""),
                        "mitigation": v.get("mitigation", ""),
                        "ts": int(time.time() * 1000),
                    }
                    new_alerts.append(alert)
                    # Always log to DuckDB
                    try:
                        self.db.log_alert(fault_id, sev, v.get("component", ""))
                    except Exception:
                        pass

        with self._lock:
            self._active_alerts = new_alerts

    def _should_fire(self, fault_id: str) -> bool:
        with self._lock:
            last = self._last_fired.get(fault_id, 0)
            now = time.time()
            if now - last > ALERT_SUPPRESS_SECONDS:
                self._last_fired[fault_id] = now
                return True
        return False

    def get_active_alerts(self) -> list:
        with self._lock:
            return list(self._active_alerts)
