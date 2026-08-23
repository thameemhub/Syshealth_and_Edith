"""
EDITH 3.0 — Anomaly Detector
Compares live per-process metrics against baselines to flag anomalies.

Algorithm:
  1. Pull all current process snapshots from ExtendedBuffer.
  2. For each process, compare current metrics vs baseline (BaselineBuilder).
  3. Z-score check → map anomaly to category + severity.
  4. If IsolationForest is available → secondary confirmation.
  5. Write detected anomalies to ExtendedBuffer + SchemaManager.

Severity mapping:
  z > 4  → CRITICAL
  z > 3  → WARNING
  z > 2  → INFO

Categories: memory_leak, renderer_instability, thread_explosion, vram_spike,
            freeze, gpu_overload, driver_timeout, kernel_instability,
            memory_exhaustion, bsod_pattern, cpu_thermal, disk_pressure
"""

import logging
import time
import threading
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("edith.anomaly.anomaly_detector")


# ── Data class ───────────────────────────────────────────────────────────────

@dataclass
class AnomalyEvent:
    """Represents a detected anomaly for a specific process and metric."""

    process: str
    metric: str
    severity: str  # "INFO" | "WARNING" | "CRITICAL"
    category: str
    confidence: float  # 0.0–1.0
    timestamp: int  # Unix epoch seconds
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ── Severity thresholds ──────────────────────────────────────────────────────

_SEV_CRITICAL_Z: float = 4.0
_SEV_WARNING_Z: float = 3.0
_SEV_INFO_Z: float = 2.0


def _severity_from_zscore(z: float) -> Optional[str]:
    """Map absolute z-score to severity label. Returns None if below threshold."""
    az = abs(z)
    if az >= _SEV_CRITICAL_Z:
        return "CRITICAL"
    if az >= _SEV_WARNING_Z:
        return "WARNING"
    if az >= _SEV_INFO_Z:
        return "INFO"
    return None


def _confidence_from_zscore(z: float) -> float:
    """Convert z-score to a 0-1 confidence score (sigmoid-like mapping)."""
    az = abs(z)
    if az <= _SEV_INFO_Z:
        return 0.0
    # Linear ramp from 0.5 at z=2 to 1.0 at z>=5
    return min(1.0, 0.5 + (az - 2.0) * (0.5 / 3.0))


# ── Category mapping ────────────────────────────────────────────────────────

def _categorise_anomaly(
    metric: str,
    snapshot: dict,
    os_metrics: Optional[dict] = None,
) -> str:
    """Map a metric anomaly to a semantic category.

    Uses both the metric name and auxiliary fields in the snapshot to
    determine the most accurate category.
    """
    if metric == "cpu_pct":
        return "cpu_thermal"
    if metric == "ram_mb":
        # If RAM is growing monotonically it's a leak; otherwise just a spike
        return "memory_leak"
    if metric == "thread_count":
        return "thread_explosion"
    if metric == "vram_mb":
        return "vram_spike"
    if metric == "gpu_pct":
        return "gpu_overload"

    # Composite checks from snapshot fields
    freeze_state = snapshot.get("freeze_state", "normal")
    if freeze_state != "normal":
        return "freeze"

    renderer = snapshot.get("renderer_active", False)
    if renderer:
        return "renderer_instability"

    # Fallback
    return "cpu_thermal"


def _categorise_os_anomaly(
    metric: str,
    value: float,
) -> Optional[Tuple[str, str, float]]:
    """Detect OS-level anomalies from HotBuffer/os_collector metrics.

    Returns (category, severity, confidence) or None.
    """
    if metric == "edith:driver_timeouts" and value > 0:
        return ("driver_timeout", "WARNING", 0.8)
    if metric == "edith:kernel_warnings" and value > 5:
        return ("kernel_instability", "WARNING", 0.7)
    if metric == "edith:mem_pressure_pct" and value > 95.0:
        return ("memory_exhaustion", "CRITICAL", 0.95)
    if metric == "edith:bsod_indicators" and value > 0:
        return ("bsod_pattern", "CRITICAL", 0.9)
    if metric == "edith:disk_latency_ms" and value > 500.0:
        return ("disk_pressure", "WARNING", 0.75)
    if metric == "edith:thermal_state" and value >= 3.0:
        return ("cpu_thermal", "CRITICAL", 0.9)
    if metric == "edith:thermal_state" and value >= 2.0:
        return ("cpu_thermal", "WARNING", 0.7)
    return None


class AnomalyDetector:
    """Detects anomalous process behaviour by comparing live snapshots
    against baselines from BaselineBuilder.

    Injected dependencies:
        extended_buffer  – ExtendedBuffer instance
        baseline_builder – BaselineBuilder instance
        schema_manager   – SchemaManager instance
    """

    def __init__(
        self,
        extended_buffer,
        baseline_builder,
        schema_manager,
    ):
        self._ext_buffer = extended_buffer
        self._baseline = baseline_builder
        self._schema = schema_manager
        self._lock = threading.RLock()

        # Deduplication: (process, category) → last_ts  — suppress repeats within 60s
        self._recent_alerts: Dict[Tuple[str, str], float] = {}
        self._dedup_window_sec: float = 60.0

    # ── Public API ───────────────────────────────────────────────────────────

    def detect(self, snapshot: Optional[dict] = None) -> List[AnomalyEvent]:
        """Run anomaly detection across all processes (or a single snapshot).

        Args:
            snapshot: If provided, only analyse this single snapshot.
                      Otherwise, pull all snapshots from ExtendedBuffer.

        Returns:
            List of newly detected AnomalyEvent objects.
        """
        events: List[AnomalyEvent] = []

        if snapshot is not None:
            events.extend(self._analyse_process(snapshot))
        else:
            try:
                all_snaps = self._ext_buffer.get_all_process_snapshots()
            except Exception as exc:
                logger.warning("Failed to get snapshots: %s", exc)
                return events

            for _pid, snap in all_snaps.items():
                events.extend(self._analyse_process(snap))

            # Also check OS-level metrics from ExtendedBuffer anomaly flags
            events.extend(self._check_os_anomalies())

        # Deduplicate and store
        final_events = self._deduplicate(events)
        self._store_events(final_events)

        if final_events:
            logger.info("Detected %d anomalies", len(final_events))

        return final_events

    # ── Internal analysis ────────────────────────────────────────────────────

    def _analyse_process(self, snap: dict) -> List[AnomalyEvent]:
        """Analyse a single process snapshot against its baseline."""
        events: List[AnomalyEvent] = []
        proc_name = snap.get("name", "")
        if not proc_name:
            return events

        now_ts = int(time.time())

        # 1. Z-score check via BaselineBuilder
        try:
            anomaly_results = self._baseline.is_anomalous(proc_name, snap)
        except Exception as exc:
            logger.debug("Baseline check failed for '%s': %s", proc_name, exc)
            anomaly_results = []

        for metric, z_score, is_anomaly in anomaly_results:
            if not is_anomaly:
                continue

            # Strip :iforest suffix for category mapping
            raw_metric = metric.split(":")[0] if ":" in metric else metric
            severity = _severity_from_zscore(z_score)
            if severity is None:
                continue

            category = _categorise_anomaly(raw_metric, snap)
            confidence = _confidence_from_zscore(z_score)

            events.append(AnomalyEvent(
                process=proc_name,
                metric=raw_metric,
                severity=severity,
                category=category,
                confidence=round(confidence, 3),
                timestamp=now_ts,
                details={
                    "z_score": round(z_score, 3),
                    "current_value": snap.get(raw_metric),
                    "pid": snap.get("pid"),
                    "detection_source": "iforest" if ":" in metric else "zscore",
                },
            ))

        # 2. Heuristic: freeze_state
        freeze_state = snap.get("freeze_state", "normal")
        if freeze_state != "normal":
            severity = "WARNING" if freeze_state == "suspected" else "CRITICAL"
            events.append(AnomalyEvent(
                process=proc_name,
                metric="freeze_state",
                severity=severity,
                category="freeze",
                confidence=0.85 if freeze_state == "frozen" else 0.6,
                timestamp=now_ts,
                details={
                    "freeze_state": freeze_state,
                    "cpu_pct": snap.get("cpu_pct", 0.0),
                    "thread_count": snap.get("thread_count", 0),
                    "pid": snap.get("pid"),
                },
            ))

        # 3. Heuristic: renderer crash
        if snap.get("renderer_active") and snap.get("cpu_pct", 0.0) == 0.0:
            events.append(AnomalyEvent(
                process=proc_name,
                metric="renderer_active",
                severity="WARNING",
                category="renderer_instability",
                confidence=0.7,
                timestamp=now_ts,
                details={
                    "renderer_active": True,
                    "cpu_pct": 0.0,
                    "pid": snap.get("pid"),
                },
            ))

        # 4. Heuristic: GPU overload
        gpu_pct = snap.get("gpu_pct", 0.0)
        if gpu_pct > 95.0:
            events.append(AnomalyEvent(
                process=proc_name,
                metric="gpu_pct",
                severity="WARNING" if gpu_pct < 99.0 else "CRITICAL",
                category="gpu_overload",
                confidence=min(1.0, gpu_pct / 100.0),
                timestamp=now_ts,
                details={"gpu_pct": gpu_pct, "pid": snap.get("pid")},
            ))

        # 5. Heuristic: VRAM spike (> 4 GB for a single process)
        vram_mb = snap.get("vram_mb", 0.0)
        if vram_mb > 4096.0:
            events.append(AnomalyEvent(
                process=proc_name,
                metric="vram_mb",
                severity="WARNING" if vram_mb < 8192.0 else "CRITICAL",
                category="vram_spike",
                confidence=min(1.0, vram_mb / 8192.0),
                timestamp=now_ts,
                details={"vram_mb": vram_mb, "pid": snap.get("pid")},
            ))

        return events

    def _check_os_anomalies(self) -> List[AnomalyEvent]:
        """Check OS-level metrics from anomaly flags in ExtendedBuffer."""
        events: List[AnomalyEvent] = []
        now_ts = int(time.time())

        # Read flat OS metrics from ExtendedBuffer anomaly flags
        try:
            flags = self._ext_buffer.get_anomaly_flags()
        except Exception:
            flags = []

        # Also check direct OS metric keys from the hot buffer values
        # that OSCollector already pushed
        os_metric_keys = [
            "edith:driver_timeouts",
            "edith:kernel_warnings",
            "edith:mem_pressure_pct",
            "edith:bsod_indicators",
            "edith:disk_latency_ms",
            "edith:thermal_state",
        ]

        for flag in flags:
            if not isinstance(flag, dict):
                continue
            key = flag.get("key", "")
            value = flag.get("value", 0.0)
            result = _categorise_os_anomaly(key, float(value))
            if result is not None:
                category, severity, confidence = result
                events.append(AnomalyEvent(
                    process="SYSTEM",
                    metric=key,
                    severity=severity,
                    category=category,
                    confidence=confidence,
                    timestamp=now_ts,
                    details=flag,
                ))

        return events

    # ── Deduplication ────────────────────────────────────────────────────────

    def _deduplicate(self, events: List[AnomalyEvent]) -> List[AnomalyEvent]:
        """Suppress repeated alerts for the same (process, category) within
        _dedup_window_sec seconds."""
        now = time.time()
        filtered: List[AnomalyEvent] = []

        with self._lock:
            # Prune stale entries
            self._recent_alerts = {
                k: ts
                for k, ts in self._recent_alerts.items()
                if (now - ts) < self._dedup_window_sec
            }

            for ev in events:
                key = (ev.process, ev.category)
                last_ts = self._recent_alerts.get(key, 0.0)
                if (now - last_ts) >= self._dedup_window_sec:
                    self._recent_alerts[key] = now
                    filtered.append(ev)

        return filtered

    # ── Storage ──────────────────────────────────────────────────────────────

    def _store_events(self, events: List[AnomalyEvent]) -> None:
        """Persist events to ExtendedBuffer and DuckDB."""
        for ev in events:
            # ExtendedBuffer
            try:
                self._ext_buffer.put_anomaly_flag(
                    key=f"{ev.process}:{ev.category}",
                    event=ev.to_dict(),
                )
            except Exception as exc:
                logger.debug("ExtendedBuffer put_anomaly_flag failed: %s", exc)

            # DuckDB
            try:
                self._schema.insert_anomaly_event(ev.to_dict())
            except Exception as exc:
                logger.debug("SchemaManager insert_anomaly_event failed: %s", exc)
