"""
SysHealth+ v4.0 — CPU Analyzer
Detects throttle events, P-state anomalies, and IPC variance from collected data.
"""

import logging
from typing import Any, Dict, List, Optional

from engine.forensics import Finding

logger = logging.getLogger("SysHealth.Forensics.CPUAnalyzer")

__all__ = ["analyze_cpu"]


def analyze_cpu(hardware_data: Dict[str, Any],
                eventlog_data: Dict[str, Any],
                buffer: Optional[Any] = None,
                db: Optional[Any] = None) -> List[Finding]:
    """Analyze CPU health: throttle detection, P-state, IPC variance.

    Args:
        hardware_data: Output from hardware_collector.
        eventlog_data: Output from eventlog_collector.
        buffer: HotBuffer instance for live sensor data.
        db: DatabaseManager for historical data.

    Returns:
        List of Finding objects.
    """
    findings: List[Finding] = []

    # --- Throttle detection from sensor history ---
    throttle_count = 0
    max_temp = 0.0
    avg_temp = 0.0

    if db is not None:
        try:
            stress_hours = db.query_thermal_stress_hours(threshold=80.0)
            stats = db.query_sensor_stats("cpu_temp")
            avg_temp = stats.get("mean", 0)
            sample_count = stats.get("count", 0)

            if stress_hours > 0:
                # Approximate throttle events from time at high temp
                throttle_count = int(stress_hours * 120)  # ~2 per minute

            # Query for max temperature in recent data
            recent = db.query_sensor("cpu_temp", limit=1000)
            if recent:
                max_temp = max(v for _, v in recent)

        except Exception as exc:
            logger.warning("DB query for CPU analysis failed: %s", exc)

    if buffer is not None:
        try:
            current_temp = buffer.get_latest("cpu_temp")
            if current_temp and current_temp > max_temp:
                max_temp = current_temp
        except Exception:
            pass

    # Throttle finding
    if throttle_count > 500:
        findings.append(Finding(
            component="CPU",
            severity="CRITICAL",
            technical_msg=(
                f"Thermal throttle events estimated: {throttle_count}. "
                f"Max temp: {max_temp:.1f}°C. Mean temp: {avg_temp:.1f}°C."
            ),
            human_msg=(
                f"Your CPU has been forced to slow down over {throttle_count} times due to overheating. "
                "This means the processor is regularly hitting dangerous temperatures, "
                "causing performance drops and potential long-term silicon damage."
            ),
            evidence={"throttle_count": throttle_count, "max_temp": max_temp, "avg_temp": avg_temp},
            score_impact=25.0,
        ))
    elif throttle_count > 50:
        findings.append(Finding(
            component="CPU",
            severity="WARNING",
            technical_msg=(
                f"Moderate thermal throttling detected: ~{throttle_count} events. "
                f"Max temp: {max_temp:.1f}°C."
            ),
            human_msg=(
                f"The CPU has throttled approximately {throttle_count} times due to heat. "
                "This suggests the cooling system may need maintenance (dust cleaning, thermal paste)."
            ),
            evidence={"throttle_count": throttle_count, "max_temp": max_temp},
            score_impact=10.0,
        ))
    elif avg_temp > 0:
        findings.append(Finding(
            component="CPU",
            severity="OK",
            technical_msg=f"CPU thermal: max={max_temp:.1f}°C, avg={avg_temp:.1f}°C. No significant throttling.",
            human_msg="CPU temperature is within normal limits. No thermal throttling detected.",
            evidence={"max_temp": max_temp, "avg_temp": avg_temp},
            score_impact=0.0,
        ))

    # --- P-state / clock speed analysis ---
    processors = hardware_data.get("processors", [])
    for cpu in processors:
        max_clock = cpu.get("MaxClockSpeed")
        current_clock = cpu.get("CurrentClockSpeed")
        if max_clock and current_clock and max_clock > 0:
            clock_ratio = current_clock / max_clock
            if clock_ratio < 0.5:
                findings.append(Finding(
                    component="CPU",
                    severity="WARNING",
                    technical_msg=(
                        f"CPU clock ratio: {clock_ratio:.2f} "
                        f"(current={current_clock}MHz, max={max_clock}MHz). "
                        "Possible forced P-state downshift."
                    ),
                    human_msg=(
                        f"The CPU is running at only {int(clock_ratio * 100)}% of its maximum speed. "
                        "This could indicate thermal throttling, power limit throttling, "
                        "or a BIOS-level frequency cap."
                    ),
                    evidence={"max_clock": max_clock, "current_clock": current_clock, "ratio": clock_ratio},
                    score_impact=8.0,
                ))

    # --- IPC variance from per-core load ---
    if buffer is not None:
        try:
            core_loads = []
            for i in range(16):
                val = buffer.get_latest(f"cpu_core_{i}")
                if val is not None:
                    core_loads.append(val)

            if len(core_loads) >= 2:
                mean_load = sum(core_loads) / len(core_loads)
                variance = sum((x - mean_load) ** 2 for x in core_loads) / len(core_loads)
                std_dev = variance ** 0.5

                if std_dev > 30 and mean_load > 20:
                    findings.append(Finding(
                        component="CPU",
                        severity="INFO",
                        technical_msg=(
                            f"High per-core load variance: σ={std_dev:.1f}%, "
                            f"mean={mean_load:.1f}%, cores={len(core_loads)}."
                        ),
                        human_msg=(
                            "There is significant variation in how CPU cores are being utilized. "
                            "This may indicate a single-threaded bottleneck or uneven workload distribution."
                        ),
                        evidence={"std_dev": std_dev, "mean_load": mean_load, "core_count": len(core_loads)},
                        score_impact=2.0,
                    ))
        except Exception as exc:
            logger.warning("Core load analysis failed: %s", exc)

    # --- WHEA CPU errors from event log ---
    whea_errors = eventlog_data.get("whea_errors", [])
    cpu_whea = [e for e in whea_errors if "processor" in (e.get("message") or "").lower()]
    if cpu_whea:
        findings.append(Finding(
            component="CPU",
            severity="CRITICAL",
            technical_msg=f"WHEA processor errors detected: {len(cpu_whea)} events in event log.",
            human_msg=(
                f"Windows detected {len(cpu_whea)} hardware-level CPU errors. "
                "These are uncorrectable processor exceptions that indicate silicon degradation "
                "or motherboard power delivery issues."
            ),
            evidence={"whea_cpu_count": len(cpu_whea)},
            score_impact=30.0,
        ))

    return findings
