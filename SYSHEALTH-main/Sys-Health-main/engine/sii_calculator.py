"""
SysHealth+ v2.0 — System Integrity Index Calculator
Weighted SII 0-100. Recalculated every 60 seconds.
"""

import threading
import time
from engine.hot_buffer import HotBuffer
from engine.database import DatabaseManager
from config.constants import (SII_WEIGHT_CPU, SII_WEIGHT_FAN, SII_WEIGHT_DISK,
                               SII_WEIGHT_CPU_USAGE, SII_WEIGHT_BATTERY,
                               SII_CALC_INTERVAL, SII_HEALTHY, SII_MONITOR,
                               SII_DEGRADED, SII_CRITICAL)
from config.thresholds import detect_cpu_profile


class SIICalculator(threading.Thread):
    """Calculates the System Integrity Index every 60 seconds."""

    def __init__(self, buffer: HotBuffer, db: DatabaseManager, cpu_model: str = ""):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.db = db
        self.cpu_profile = detect_cpu_profile(cpu_model)
        self.running = True
        self._lock = threading.Lock()
        self._sii = 100.0
        self._component_health = {}
        self._status = "Healthy"
        self._critical_component = "none"
        self._domains = {"thermal": 100.0, "storage": 100.0, "operational": 100.0}
        self._legacy_sii = 100.0

    def run(self):
        while self.running:
            self._calculate()
            time.sleep(SII_CALC_INTERVAL)

    def _calculate(self):
        m = self.buffer.get_all_latest()

        # CPU Health: safe=100, warning_mid=50, critical=0
        cpu_temp = m.get("cpu_temp", 40)
        safe = self.cpu_profile["safe"]
        crit = self.cpu_profile["critical"]
        cpu_health = max(0, min(100, 100 - ((cpu_temp - safe) / max(1, crit - safe)) * 100))

        # Fan Health: normal=100, 2000=50, <1000=0
        fan_rpm = m.get("fan_rpm", 2000)
        fan_health = min(100, max(0, (fan_rpm - 1000) / 20))  # 1000→0, 3000→100

        # Disk Health
        disk_health = m.get("disk_health_pct", 100)

        # CPU Usage Health: <70=100, 77=50, >85=0
        cpu_load = m.get("cpu_load", 0)
        cpu_usage_health = max(0, min(100, 100 - ((cpu_load - 70) / 15) * 100)) if cpu_load > 70 else 100

        # Battery Health
        bat_health = m.get("battery_health", 100)

        self._component_health = {
            "CPU": round(cpu_health, 1),
            "Fan": round(fan_health, 1),
            "Disk": round(disk_health, 1),
            "CPU Usage": round(cpu_usage_health, 1),
            "Battery": round(bat_health, 1),
        }

        # Legacy SII v1 — preserved
        sii_legacy = (cpu_health * SII_WEIGHT_CPU +
               fan_health * SII_WEIGHT_FAN +
               disk_health * SII_WEIGHT_DISK +
               cpu_usage_health * SII_WEIGHT_CPU_USAGE +
               bat_health * SII_WEIGHT_BATTERY)
        sii_legacy = round(max(0, min(100, sii_legacy)), 1)

        # New Multiplicative Domain Model
        thermal_domain = (cpu_health + fan_health) / 2.0
        storage_domain = disk_health
        operational_domain = (bat_health + cpu_usage_health) / 2.0

        sii_raw = (thermal_domain * storage_domain * operational_domain) ** (1/3)

        lowest_domain = min(thermal_domain, storage_domain, operational_domain)
        if lowest_domain < 40:
            sii_final = min(sii_raw, lowest_domain * 2)
        else:
            sii_final = sii_raw

        # Age penalty
        try:
            # We fetch system_age_days directly from meta if possible
            con = self.db._conn(self.db._meta_path)
            res = con.execute("SELECT value FROM device_meta WHERE key='system_age_days'").fetchone()
            con.close()
            system_age_days = float(res[0]) if res else 0.0
        except Exception:
            system_age_days = 0.0
            
        device_age_years = system_age_days / 365.0
        if device_age_years < 1: age_penalty = 0
        elif device_age_years < 2: age_penalty = 2
        elif device_age_years < 3: age_penalty = 4
        elif device_age_years < 4: age_penalty = 7
        elif device_age_years < 5: age_penalty = 9
        else: age_penalty = 11

        sii_final = max(0, sii_final - age_penalty)
        sii = round(max(0, min(100, sii_final)), 1)

        # Determine status
        if sii >= SII_HEALTHY:
            status = "Healthy"
        elif sii >= SII_MONITOR:
            status = "Monitor"
        elif sii >= SII_DEGRADED:
            status = "Degraded"
        elif sii >= SII_CRITICAL:
            status = "Critical"
        else:
            status = "Emergency"

        # Critical component = lowest health
        crit_comp = min(self._component_health, key=self._component_health.get)

        with self._lock:
            self._sii = sii
            self._legacy_sii = sii_legacy
            self._status = status
            self._critical_component = crit_comp
            self._domains = {
                "thermal": round(thermal_domain, 1),
                "storage": round(storage_domain, 1),
                "operational": round(operational_domain, 1)
            }

        # Push SII to HotBuffer so UI can read it
        self.buffer.push("sii", sii)

        # Log to DuckDB
        try:
            self.db.log_sii(sii, crit_comp, 0, thermal=self._domains["thermal"], storage=self._domains["storage"], operational=self._domains["operational"])
        except Exception:
            pass

    def get_sii(self) -> dict:
        with self._lock:
            return {
                "sii": self._sii,
                "sii_legacy": getattr(self, "_legacy_sii", self._sii),
                "status": self._status,
                "critical_component": self._critical_component,
                "component_health": dict(self._component_health),
                "domains": dict(getattr(self, "_domains", {"thermal": 100.0, "storage": 100.0, "operational": 100.0}))
            }

    def stop(self):
        self.running = False
