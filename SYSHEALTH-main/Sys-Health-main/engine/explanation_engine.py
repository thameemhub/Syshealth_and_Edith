"""
SysHealth+ v4.0 — Explanation Engine
Rule-based, sub-millisecond, no LLM dependency.
Generates human-readable explanations for process/system behavior.
"""

import logging
from typing import Optional

__all__ = ["ExplanationEngine"]

logger = logging.getLogger("SysHealth.ExplanationEngine")


class ExplanationEngine:
    """Produces human-readable explanations for process and system metrics.

    All rules are deterministic and execute in sub-millisecond time.
    No network calls, no LLM, no blocking I/O.
    """

    def explain_process(self, name: str, metrics: dict, trend: str = "stable") -> dict:
        """Generate explanation for a process.

        Args:
            name: Process display name (e.g. "chrome.exe")
            metrics: Dict with keys like cpu_pct, ram_mb, gpu_pct, disk_write_mbps, status
            trend: One of "rising", "falling", "stable", "spike"

        Returns:
            {"human": str, "technical": str, "risk_level": str}
        """
        cpu_pct = metrics.get("cpu_pct", 0)
        ram_mb = metrics.get("ram_mb", 0)
        gpu_pct = metrics.get("gpu_pct", 0)
        disk_write = metrics.get("disk_write_mbps", 0)
        status = metrics.get("status", "running")
        sustained = metrics.get("sustained_seconds", 0)

        risk = "low"
        human_parts = []
        tech_parts = []

        # Frozen/Not Responding
        if status in ("frozen", "not responding", "stopped"):
            risk = "high"
            human_parts.append(
                f"{name} is not responding. It may have crashed or stopped processing. "
                f"Force-quitting may be needed."
            )
            tech_parts.append(f"Process status: {status}")
            return self._build(human_parts, tech_parts, risk)

        # CPU saturation (sustained)
        if cpu_pct > 85 and sustained > 180:
            risk = "high" if cpu_pct > 95 else "moderate"
            mins = sustained // 60
            human_parts.append(
                f"{name} has been using heavy processor resources ({cpu_pct:.0f}%) "
                f"for {mins} minutes. Check if it's running a background task you didn't start."
            )
            tech_parts.append(f"CPU: {cpu_pct:.1f}% sustained for {sustained}s")
        elif cpu_pct > 50:
            risk = "moderate" if cpu_pct > 75 else "low"
            human_parts.append(
                f"{name} is actively using {cpu_pct:.0f}% of your processor. "
                f"This is {'elevated' if cpu_pct > 75 else 'moderate'} usage."
            )
            tech_parts.append(f"CPU: {cpu_pct:.1f}%")

        # Memory pressure
        if ram_mb > 2000 and trend == "rising":
            risk = max(risk, "moderate")
            human_parts.append(
                f"{name} is using {ram_mb:.0f} MB of memory and growing. "
                f"This is likely due to open tabs or documents accumulating. "
                f"Risk: moderate — watch for slowdowns."
            )
            tech_parts.append(f"RAM: {ram_mb:.0f} MB, trend: {trend}")
        elif ram_mb > 4000:
            risk = "high"
            human_parts.append(
                f"{name} is consuming {ram_mb / 1024:.1f} GB of memory. "
                f"This may cause system-wide slowdowns."
            )
            tech_parts.append(f"RAM: {ram_mb:.0f} MB")
        elif ram_mb > 500:
            tech_parts.append(f"RAM: {ram_mb:.0f} MB")

        # GPU activity
        if gpu_pct > 50:
            human_parts.append(
                f"{name} is using significant GPU resources ({gpu_pct:.0f}%), "
                f"likely from video calls, rendering, or hardware acceleration."
            )
            tech_parts.append(f"GPU: {gpu_pct:.0f}%")

        # Disk write
        if disk_write > 200:
            risk = max(risk, "moderate")
            human_parts.append(
                f"{name} is writing heavily to your disk ({disk_write:.0f} MB/s). "
                f"This can slow other apps that need storage access."
            )
            tech_parts.append(f"Disk write: {disk_write:.0f} MB/s")

        # Default
        if not human_parts:
            human_parts.append(f"{name} is running normally with low resource usage.")

        return self._build(human_parts, tech_parts, risk)

    def explain_metric(self, metric_name: str, value: float,
                       trend: str = "stable", threshold: float = None) -> dict:
        """Generate explanation for a system-level metric.

        Args:
            metric_name: e.g. "cpu_temp", "ram_usage", "fan_rpm"
            value: Current value
            trend: "rising", "falling", "stable"
            threshold: Optional warning threshold
        """
        rules = {
            "cpu_temp": self._explain_cpu_temp,
            "ram_usage": self._explain_ram_usage,
            "fan_rpm": self._explain_fan_rpm,
            "gpu_temp": self._explain_gpu_temp,
            "cpu_load": self._explain_cpu_load,
            "disk_used_pct": self._explain_disk_usage,
        }

        handler = rules.get(metric_name)
        if handler:
            return handler(value, trend, threshold)

        return {
            "human": f"{metric_name}: {value:.1f}",
            "technical": f"{metric_name}={value:.2f}, trend={trend}",
            "risk_level": "low"
        }

    def _explain_cpu_temp(self, value, trend, threshold) -> dict:
        if value > 90:
            return self._build(
                [f"CPU temperature is critically high at {value:.0f}°C. "
                 f"Thermal throttling is active, reducing performance."],
                [f"cpu_temp={value:.1f}°C, trend={trend}"], "critical"
            )
        elif value > 80:
            return self._build(
                [f"CPU temperature is elevated at {value:.0f}°C. "
                 f"Consider improving airflow or reducing workload."],
                [f"cpu_temp={value:.1f}°C, trend={trend}"], "moderate"
            )
        return self._build(
            [f"CPU temperature is {value:.0f}°C — within normal range."],
            [f"cpu_temp={value:.1f}°C"], "low"
        )

    def _explain_ram_usage(self, value, trend, threshold) -> dict:
        if value > 90:
            return self._build(
                [f"Memory is {value:.0f}% full. System will start using disk as overflow "
                 f"(swap/paging), causing significant slowdowns."],
                [f"ram_usage={value:.1f}%"], "critical"
            )
        elif value > 75:
            return self._build(
                [f"Memory usage is {value:.0f}%. Consider closing unused apps."],
                [f"ram_usage={value:.1f}%"], "moderate"
            )
        return self._build(
            [f"Memory usage is {value:.0f}% — plenty of headroom."],
            [f"ram_usage={value:.1f}%"], "low"
        )

    def _explain_fan_rpm(self, value, trend, threshold) -> dict:
        if value < 800 and value > 0:
            return self._build(
                [f"Cooling fan is running at only {value:.0f} RPM. This is unusually low "
                 f"and may indicate dust buildup or a failing fan bearing."],
                [f"fan_rpm={value:.0f}"], "high"
            )
        elif value > 4000:
            return self._build(
                [f"Fan is running at {value:.0f} RPM — working hard to cool the system."],
                [f"fan_rpm={value:.0f}"], "moderate"
            )
        return self._build(
            [f"Fan speed is {value:.0f} RPM — normal operation."],
            [f"fan_rpm={value:.0f}"], "low"
        )

    def _explain_gpu_temp(self, value, trend, threshold) -> dict:
        if value > 85:
            return self._build(
                [f"GPU is running at {value:.0f}°C — near thermal limits."],
                [f"gpu_temp={value:.1f}°C"], "high"
            )
        return self._build(
            [f"GPU temperature is {value:.0f}°C — within safe range."],
            [f"gpu_temp={value:.1f}°C"], "low"
        )

    def _explain_cpu_load(self, value, trend, threshold) -> dict:
        if value > 90:
            return self._build(
                [f"CPU is at {value:.0f}% — system is under heavy load."],
                [f"cpu_load={value:.1f}%"], "high"
            )
        elif value > 70:
            return self._build(
                [f"CPU usage is elevated at {value:.0f}%."],
                [f"cpu_load={value:.1f}%"], "moderate"
            )
        return self._build(
            [f"CPU usage is {value:.0f}% — normal."],
            [f"cpu_load={value:.1f}%"], "low"
        )

    def _explain_disk_usage(self, value, trend, threshold) -> dict:
        if value > 90:
            return self._build(
                [f"Storage is {value:.0f}% full. SSDs need 10–15% free space "
                 f"for optimal wear leveling and garbage collection."],
                [f"disk_used_pct={value:.1f}%"], "critical"
            )
        return self._build(
            [f"Storage usage is {value:.0f}%."],
            [f"disk_used_pct={value:.1f}%"], "low"
        )

    @staticmethod
    def _build(human_parts: list, tech_parts: list, risk: str) -> dict:
        return {
            "human": " ".join(human_parts),
            "technical": ", ".join(tech_parts) if tech_parts else "",
            "risk_level": risk,
        }
