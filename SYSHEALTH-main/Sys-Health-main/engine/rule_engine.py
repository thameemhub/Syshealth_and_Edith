"""
SysHealth+ v2.0 — 3-Layer Rule-Based AI Engine
Deterministic conditional logic. No ML. No training. Accurate from first execution.
"""

from engine.hot_buffer import HotBuffer
from engine.database import DatabaseManager
from config.thresholds import detect_cpu_profile, detect_gpu_profile, DISK_SMART_LIMITS, FAN_THRESHOLDS, BATTERY_THRESHOLDS, CPU_LOAD_THRESHOLDS, RAM_USAGE_THRESHOLDS
from config.constants import (BASELINE_SUPPRESS_DAYS, BASELINE_TIGHT_SIGMA,
                               BASELINE_NORMAL_SIGMA, BASELINE_FULL_DAYS,
                               SEVERITY_CRITICAL, SEVERITY_WARNING, SEVERITY_MONITOR)
import time


class RuleEngine:
    """3-Layer threshold intelligence engine."""

    def __init__(self, buffer: HotBuffer, db: DatabaseManager, cpu_model: str = "", gpu_model: str = ""):
        self.buffer = buffer
        self.db = db
        self.cpu_profile = detect_cpu_profile(cpu_model)
        self.gpu_profile = detect_gpu_profile(gpu_model)

    def evaluate_all(self) -> list:
        """Run all three layers. Returns list of verdict dicts."""
        latest = self.buffer.get_all_latest()
        verdicts = []

        # Layer 1 — Manufacturer hard limits
        verdicts.extend(self._layer1(latest))

        # Layer 2 — Industry failure rules
        verdicts.extend(self._layer2(latest))

        # Layer 3 — Personal baseline deviation
        verdicts.extend(self._layer3(latest))

        return verdicts

    def _layer1(self, m: dict) -> list:
        """Manufacturer hardware limits."""
        results = []
        cpu_temp = m.get("cpu_temp", 0)
        if cpu_temp > self.cpu_profile["critical"]:
            results.append({"component": "CPU", "param": "cpu_temp", "layer": 1,
                           "severity": SEVERITY_CRITICAL, "value": cpu_temp,
                           "threshold": self.cpu_profile["critical"],
                           "desc": f"CPU temp {cpu_temp:.0f}°C exceeds TjMax ({self.cpu_profile['critical']}°C)"})
        elif cpu_temp > self.cpu_profile["warning"]:
            results.append({"component": "CPU", "param": "cpu_temp", "layer": 1,
                           "severity": SEVERITY_WARNING, "value": cpu_temp,
                           "threshold": self.cpu_profile["warning"],
                           "desc": f"CPU temp {cpu_temp:.0f}°C in warning zone"})

        gpu_temp = m.get("gpu_temp", 0)
        if gpu_temp > self.gpu_profile["critical"]:
            results.append({"component": "GPU", "param": "gpu_temp", "layer": 1,
                           "severity": SEVERITY_CRITICAL, "value": gpu_temp,
                           "threshold": self.gpu_profile["critical"],
                           "desc": f"GPU temp {gpu_temp:.0f}°C exceeds limit"})
        elif gpu_temp > self.gpu_profile["warning"]:
            results.append({"component": "GPU", "param": "gpu_temp", "layer": 1,
                           "severity": SEVERITY_WARNING, "value": gpu_temp,
                           "threshold": self.gpu_profile["warning"],
                           "desc": f"GPU temp {gpu_temp:.0f}°C in warning zone"})

        fan_rpm = m.get("fan_rpm", 2000)
        if fan_rpm < FAN_THRESHOLDS["generic_laptop"]["critical_below"]:
            results.append({"component": "Fan", "param": "fan_rpm", "layer": 1,
                           "severity": SEVERITY_CRITICAL, "value": fan_rpm,
                           "threshold": 1000, "desc": f"Fan RPM {fan_rpm:.0f} — critically low or stuck"})

        realloc = m.get("disk_reallocated", 0)
        if realloc > DISK_SMART_LIMITS["reallocated_sectors"]["critical"]:
            results.append({"component": "Disk", "param": "disk_reallocated", "layer": 1,
                           "severity": SEVERITY_CRITICAL, "value": realloc,
                           "threshold": 5, "desc": f"Disk has {int(realloc)} reallocated sectors — imminent failure"})

        return results

    def _layer2(self, m: dict) -> list:
        """Industry failure rules — sustained conditions."""
        results = []
        cpu_load = m.get("cpu_load", 0)
        if cpu_load > CPU_LOAD_THRESHOLDS["critical"]:
            results.append({"component": "CPU", "param": "cpu_load", "layer": 2,
                           "severity": SEVERITY_WARNING, "value": cpu_load,
                           "threshold": 85, "desc": f"CPU sustained at {cpu_load:.0f}%"})

        ram = m.get("ram_usage", 0)
        if ram > RAM_USAGE_THRESHOLDS["critical"]:
            results.append({"component": "RAM", "param": "ram_usage", "layer": 2,
                           "severity": SEVERITY_WARNING, "value": ram,
                           "threshold": 90, "desc": f"RAM usage {ram:.0f}% — paging likely"})

        bat_health = m.get("battery_health", 100)
        if bat_health < BATTERY_THRESHOLDS["health_critical"]:
            results.append({"component": "Battery", "param": "battery_health", "layer": 2,
                           "severity": SEVERITY_WARNING, "value": bat_health,
                           "threshold": 60, "desc": f"Battery health {bat_health:.0f}% — replace soon"})

        wear = m.get("disk_wear_level", 100)
        if wear < DISK_SMART_LIMITS["ssd_wear_level"]["critical"]:
            results.append({"component": "Disk", "param": "disk_wear", "layer": 2,
                           "severity": SEVERITY_WARNING, "value": wear,
                           "threshold": 60, "desc": f"SSD wear level {wear:.0f}% — nearing end of life"})

        return results

    def _layer3(self, m: dict) -> list:
        """Personal baseline deviation."""
        results = []
        install_days = self.db.get_install_days()

        if install_days < BASELINE_SUPPRESS_DAYS:
            return results  # Suppress Layer 3 during calibration

        sigma = BASELINE_TIGHT_SIGMA if install_days < BASELINE_FULL_DAYS else BASELINE_NORMAL_SIGMA

        for param in ["cpu_temp", "fan_rpm", "gpu_temp", "ram_usage"]:
            baseline = self.db.get_baseline(param)
            if not baseline or baseline["sample_count"] < 100:
                continue
            current = m.get(param, 0)
            deviation = abs(current - baseline["mean"])
            if baseline["std_dev"] > 0 and deviation > sigma * baseline["std_dev"]:
                results.append({"component": param.split("_")[0].upper(), "param": param, "layer": 3,
                               "severity": SEVERITY_MONITOR, "value": current,
                               "threshold": baseline["mean"] + sigma * baseline["std_dev"],
                               "desc": f"{param} at {current:.1f} deviates {deviation/baseline['std_dev']:.1f}σ from baseline"})

        return results
