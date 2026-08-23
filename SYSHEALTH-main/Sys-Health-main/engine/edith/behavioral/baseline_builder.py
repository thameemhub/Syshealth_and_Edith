"""
EDITH 3.0 — Baseline Builder
Builds per-application behavioral baselines from rolling windows of
process snapshots stored in ExtendedBuffer.

Updates every 5 minutes from the EDITH main loop.
If sklearn is available, fits an IsolationForest for advanced anomaly scoring.
Falls back to z-score–only detection (> 3σ = anomaly) when sklearn is absent.
"""

import logging
import math
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# ── Optional: sklearn IsolationForest ────────────────────────────────────────
_HAS_SKLEARN = False
try:
    from sklearn.ensemble import IsolationForest
    import numpy as np

    _HAS_SKLEARN = True
except ImportError:
    IsolationForest = None  # type: ignore[misc,assignment]
    np = None  # type: ignore[assignment]

logger = logging.getLogger("edith.behavioral.baseline_builder")

# Metrics for which baselines are built
BASELINE_METRICS: Tuple[str, ...] = (
    "cpu_pct",
    "ram_mb",
    "thread_count",
    "handle_count",
)

# Default sample window
DEFAULT_SAMPLE_COUNT: int = 300

# IsolationForest hyperparams
_ISO_CONTAMINATION: float = 0.05
_ISO_N_ESTIMATORS: int = 100

# Z-score anomaly threshold (fallback)
_ZSCORE_ANOMALY_THRESHOLD: float = 3.0


@dataclass
class MetricBaseline:
    """Statistical baseline for a single metric."""

    mean: float = 0.0
    std_dev: float = 0.0
    sample_count: int = 0
    last_updated: int = 0


@dataclass
class ProcessBaseline:
    """Complete baseline profile for a named process."""

    process_name: str = ""
    metrics: Dict[str, MetricBaseline] = field(default_factory=dict)
    iso_forest: Any = None  # IsolationForest model or None
    feature_names: Tuple[str, ...] = BASELINE_METRICS
    last_updated: int = 0


class BaselineBuilder:
    """Builds and maintains per-app behavioural baselines.

    Injected dependencies:
        extended_buffer – ExtendedBuffer instance
        schema_manager  – SchemaManager instance (provides DuckDB access)
    """

    def __init__(
        self,
        extended_buffer,
        schema_manager,
        sample_count: int = DEFAULT_SAMPLE_COUNT,
    ):
        self._ext_buffer = extended_buffer
        self._schema = schema_manager
        self._sample_count = sample_count

        self._lock = threading.RLock()
        self._baselines: Dict[str, ProcessBaseline] = {}

        logger.info(
            "BaselineBuilder initialised (sklearn=%s, sample_count=%d)",
            _HAS_SKLEARN,
            self._sample_count,
        )

    # ── Public API ───────────────────────────────────────────────────────────

    def update_baselines(self) -> None:
        """Recompute baselines for all currently tracked processes.

        Intended to be called from the EDITH main loop every ~5 minutes.
        """
        snapshots = self._get_all_snapshots()
        if not snapshots:
            logger.debug("No process snapshots available for baseline update")
            return

        # Group snapshots by process name
        by_name: Dict[str, List[dict]] = {}
        for _pid, snap in snapshots.items():
            name = snap.get("name", "")
            if not name:
                continue
            by_name.setdefault(name, []).append(snap)

        updated = 0
        for proc_name, samples in by_name.items():
            try:
                self._build_baseline(proc_name, samples)
                updated += 1
            except Exception as exc:
                logger.warning(
                    "Baseline build failed for '%s': %s", proc_name, exc
                )

        logger.info("Baselines updated for %d processes", updated)

    def get_baseline(self, process_name: str) -> dict:
        """Return the baseline profile for a process as a plain dict.

        Returns:
            {
                "process_name": str,
                "metrics": { "cpu_pct": {"mean": ..., "std_dev": ...}, ... },
                "has_model": bool,
                "last_updated": int,
            }
        """
        with self._lock:
            bl = self._baselines.get(process_name)

        if bl is None:
            return {
                "process_name": process_name,
                "metrics": {},
                "has_model": False,
                "last_updated": 0,
            }

        metrics_dict: Dict[str, dict] = {}
        for metric_name, mb in bl.metrics.items():
            metrics_dict[metric_name] = {
                "mean": mb.mean,
                "std_dev": mb.std_dev,
                "sample_count": mb.sample_count,
            }

        return {
            "process_name": process_name,
            "metrics": metrics_dict,
            "has_model": bl.iso_forest is not None,
            "last_updated": bl.last_updated,
        }

    def is_anomalous(
        self,
        process_name: str,
        current_metrics: dict,
    ) -> List[Tuple[str, float, bool]]:
        """Check if current metrics deviate from the baseline.

        Returns:
            List of (metric_name, z_score, is_anomaly) tuples.
        """
        with self._lock:
            bl = self._baselines.get(process_name)

        if bl is None:
            return []

        results: List[Tuple[str, float, bool]] = []

        for metric in BASELINE_METRICS:
            mb = bl.metrics.get(metric)
            if mb is None or mb.sample_count < 5:
                continue

            current_val = current_metrics.get(metric)
            if current_val is None:
                continue

            z_score = self._z_score(current_val, mb.mean, mb.std_dev)
            is_anomaly = abs(z_score) > _ZSCORE_ANOMALY_THRESHOLD
            results.append((metric, round(z_score, 3), is_anomaly))

        # IsolationForest prediction (if model exists)
        if bl.iso_forest is not None and _HAS_SKLEARN:
            try:
                feature_vec = self._extract_feature_vector(current_metrics)
                if feature_vec is not None:
                    prediction = bl.iso_forest.predict(
                        np.array(feature_vec).reshape(1, -1)
                    )
                    if prediction[0] == -1:
                        # Mark all metrics that weren't already flagged
                        flagged = {r[0] for r in results if r[2]}
                        for metric in BASELINE_METRICS:
                            if metric not in flagged:
                                mb = bl.metrics.get(metric)
                                if mb is not None:
                                    current_val = current_metrics.get(metric, 0.0)
                                    z = self._z_score(current_val, mb.mean, mb.std_dev)
                                    if abs(z) > 2.0:
                                        results.append(
                                            (f"{metric}:iforest", round(z, 3), True)
                                        )
            except Exception as exc:
                logger.debug("IsolationForest predict error: %s", exc)

        return results

    # ── Internal ─────────────────────────────────────────────────────────────

    def _build_baseline(self, proc_name: str, samples: List[dict]) -> None:
        """Compute statistics and (optionally) fit IsolationForest."""
        # Trim to last N samples
        samples = samples[-self._sample_count:]
        now_ts = int(time.time())

        bl = ProcessBaseline(
            process_name=proc_name,
            last_updated=now_ts,
        )

        for metric in BASELINE_METRICS:
            values = [
                s.get(metric, 0.0)
                for s in samples
                if s.get(metric) is not None
            ]
            if not values:
                continue

            mean = sum(values) / len(values)
            variance = sum((v - mean) ** 2 for v in values) / max(len(values) - 1, 1)
            std = math.sqrt(variance)

            bl.metrics[metric] = MetricBaseline(
                mean=round(mean, 4),
                std_dev=round(std, 4),
                sample_count=len(values),
                last_updated=now_ts,
            )

        # IsolationForest (if sklearn is present and enough data)
        if _HAS_SKLEARN and len(samples) >= 30:
            try:
                matrix = []
                for s in samples:
                    vec = self._extract_feature_vector(s)
                    if vec is not None:
                        matrix.append(vec)

                if len(matrix) >= 30:
                    X = np.array(matrix)
                    forest = IsolationForest(
                        contamination=_ISO_CONTAMINATION,
                        n_estimators=_ISO_N_ESTIMATORS,
                        random_state=42,
                    )
                    forest.fit(X)
                    bl.iso_forest = forest
                    logger.debug(
                        "IsolationForest fitted for '%s' (%d samples)",
                        proc_name,
                        len(matrix),
                    )
            except Exception as exc:
                logger.debug("IsolationForest fit failed for '%s': %s", proc_name, exc)

        # Store in memory
        with self._lock:
            self._baselines[proc_name] = bl

        # Persist to DuckDB via SchemaManager
        self._persist_baseline(bl)

    def _persist_baseline(self, bl: ProcessBaseline) -> None:
        """Store baseline profile in the DuckDB baseline_profiles table."""
        iso_params = "iforest_fitted" if bl.iso_forest is not None else ""
        for metric, mb in bl.metrics.items():
            try:
                self._schema.upsert_baseline(
                    bl.process_name,
                    metric,
                    mb.mean,
                    mb.std_dev,
                    mb.sample_count,
                    iso_params,
                )
            except Exception as exc:
                logger.warning("Failed to persist baseline for '%s': %s", bl.process_name, exc)

    def _get_all_snapshots(self) -> Dict[int, dict]:
        """Retrieve all process snapshots from ExtendedBuffer."""
        try:
            return self._ext_buffer.get_all_process_snapshots()
        except Exception as exc:
            logger.warning("Failed to get process snapshots: %s", exc)
            return {}

    @staticmethod
    def _extract_feature_vector(metrics: dict) -> Optional[List[float]]:
        """Extract a fixed-length feature vector for IsolationForest."""
        values: List[float] = []
        for metric in BASELINE_METRICS:
            val = metrics.get(metric)
            if val is None:
                return None
            values.append(float(val))
        return values

    @staticmethod
    def _z_score(value: float, mean: float, std: float) -> float:
        """Compute z-score, guarding against zero std."""
        if std <= 1e-9:
            return 0.0 if abs(value - mean) < 1e-9 else float("inf") * (1 if value > mean else -1)
        return (value - mean) / std
