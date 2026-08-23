"""
SysHealth+ v2.0 — Cross-Parameter Correlation Engine
No single-parameter alert fires without cross-param validation.
"""

from engine.hot_buffer import HotBuffer
from config.constants import SEVERITY_CRITICAL, SEVERITY_WARNING


class CorrelationEngine:
    """Validates alerts through multi-parameter correlation patterns."""

    def __init__(self, buffer: HotBuffer):
        self.buffer = buffer

    def validate(self, verdicts: list) -> list:
        """Filter verdicts through correlation rules. Returns validated alerts."""
        latest = self.buffer.get_all_latest()
        validated = []
        patterns = self._detect_patterns(latest)
        validated.extend(patterns)

        # Pass through CRITICAL Layer 1 verdicts always
        for v in verdicts:
            if v["layer"] == 1 and v["severity"] == SEVERITY_CRITICAL:
                validated.append(v)
            elif v["layer"] == 1 and v["severity"] == SEVERITY_WARNING:
                # Check if correlated pattern explains it
                if not any(p.get("subsumes", "") == v["param"] for p in patterns):
                    validated.append(v)
            elif v["layer"] == 2:
                validated.append(v)
            elif v["layer"] == 3:
                validated.append(v)

        return validated

    def _detect_patterns(self, m: dict) -> list:
        """Detect cross-parameter correlation patterns."""
        patterns = []
        cpu_temp = m.get("cpu_temp", 0)
        fan_rpm = m.get("fan_rpm", 2000)
        cpu_load = m.get("cpu_load", 0)
        gpu_temp = m.get("gpu_temp", 0)
        ram_usage = m.get("ram_usage", 0)

        # Pattern: Fan Mechanical Failure
        if cpu_temp > 80 and fan_rpm < 1500 and cpu_load < 60:
            patterns.append({
                "pattern": "FAN_MECHANICAL_FAILURE",
                "severity": SEVERITY_WARNING,
                "component": "Fan",
                "desc": f"CPU {cpu_temp:.0f}°C with fan at {fan_rpm:.0f} RPM under {cpu_load:.0f}% load — cooling failure suspected",
                "subsumes": "cpu_temp", "layer": 0,
                "param": "fan_rpm", "value": fan_rpm, "threshold": 1500,
                "mitigation": "Clean vents. If fan RPM continues dropping, replace fan motor.",
            })

        # Pattern: Thermal Paste Degradation
        elif cpu_temp > 80 and fan_rpm > 2000 and cpu_load < 60:
            patterns.append({
                "pattern": "THERMAL_PASTE_FAILURE",
                "severity": SEVERITY_WARNING,
                "component": "CPU",
                "desc": f"CPU {cpu_temp:.0f}°C despite fan working ({fan_rpm:.0f} RPM) and low load ({cpu_load:.0f}%) — thermal interface degrading",
                "subsumes": "cpu_temp", "layer": 0,
                "param": "cpu_temp", "value": cpu_temp, "threshold": 80,
                "mitigation": "Clean heatsink and replace thermal paste.",
            })

        # Pattern: Normal Workload — Suppress
        if cpu_load > 70 and cpu_temp > 75:
            # Context-aware: high temp is justified by high load
            patterns.append({
                "pattern": "NORMAL_WORKLOAD",
                "severity": "SUPPRESSED",
                "component": "CPU",
                "desc": f"CPU temp {cpu_temp:.0f}°C justified by {cpu_load:.0f}% load — no action needed",
                "subsumes": "cpu_temp", "layer": 0,
                "param": "cpu_temp", "value": cpu_temp, "threshold": 0,
            })

        # Pattern: RAM Pressure
        if ram_usage > 85:
            disk_writes = m.get("disk_write_bytes", 0)
            patterns.append({
                "pattern": "RAM_PRESSURE",
                "severity": SEVERITY_WARNING,
                "component": "RAM",
                "desc": f"RAM at {ram_usage:.0f}% — system may be paging to disk",
                "subsumes": "ram_usage", "layer": 0,
                "param": "ram_usage", "value": ram_usage, "threshold": 85,
                "mitigation": "Close unused applications or upgrade RAM.",
            })

        return patterns
