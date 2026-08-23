"""
EDITH 3.0 — Root Cause Analysis Engine
Correlation-based root cause scoring across crash events, anomaly events,
telemetry windows, and driver state. Produces structured natural-language
reports — never raw log strings.

Author: SysHealth+ Team
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger("edith.root_cause")


# ═══════════════════════════════════════════════════════════════════════════════
# Data Classes
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RootCauseReport:
    """Immutable output of a root-cause analysis pass."""

    report_id: str
    process_name: str
    crash_type: str
    root_causes: List[Dict[str, Any]]
    explanation: str
    contributing_factors: List[str]
    recommendations: List[str]
    timestamp: int
    confidence: float


# ═══════════════════════════════════════════════════════════════════════════════
# Constants & Templates
# ═══════════════════════════════════════════════════════════════════════════════

# Severity → numeric weight used in correlation scoring.
_SEVERITY_WEIGHTS: Dict[str, float] = {
    "critical": 1.0,
    "high": 0.80,
    "warning": 0.55,
    "medium": 0.55,
    "low": 0.30,
    "info": 0.10,
}

# Metric category → human-readable label for NL output.
_METRIC_LABELS: Dict[str, str] = {
    "cpu": "CPU utilisation",
    "memory": "memory pressure",
    "ram": "memory pressure",
    "gpu": "GPU load",
    "vram": "VRAM consumption",
    "disk": "disk I/O pressure",
    "thread": "thread count",
    "handle": "handle count",
    "network": "network throughput",
    "temperature": "thermal envelope",
    "power": "power draw",
}

# Category → relevance multiplier when scoring against crash type.
_CRASH_METRIC_RELEVANCE: Dict[str, Dict[str, float]] = {
    "ACCESS_VIOLATION": {"memory": 1.0, "ram": 1.0, "handle": 0.7, "thread": 0.5},
    "HEAP_CORRUPTION": {"memory": 1.0, "ram": 1.0, "handle": 0.6},
    "STACK_OVERFLOW": {"thread": 1.0, "cpu": 0.7, "memory": 0.5},
    "UNHANDLED_EXCEPTION": {"cpu": 0.6, "memory": 0.6, "thread": 0.5},
    "GPU_HANG": {"gpu": 1.0, "vram": 0.9, "temperature": 0.7},
    "RENDERER_CRASH": {"gpu": 1.0, "vram": 0.9, "memory": 0.5},
    "OUT_OF_MEMORY": {"memory": 1.0, "ram": 1.0, "vram": 0.6},
    "HANG": {"cpu": 0.8, "thread": 0.9, "disk": 0.5, "handle": 0.6},
    "BSOD": {"memory": 0.7, "gpu": 0.7, "disk": 0.5, "temperature": 0.8},
    "DRIVER_TIMEOUT": {"gpu": 1.0, "vram": 0.8, "temperature": 0.7},
    "WATCHDOG_TIMEOUT": {"cpu": 0.9, "disk": 0.7, "thread": 0.6},
    "KERNEL_PANIC": {"memory": 0.8, "disk": 0.7, "temperature": 0.6},
}

# Cause category → recommendation strings.
_CATEGORY_RECOMMENDATIONS: Dict[str, List[str]] = {
    "memory_leak": [
        "Optimise the working-set size of the offending process.",
        "Restart the process to release leaked allocations.",
    ],
    "renderer_instability": [
        "Restart the GPU renderer subprocess.",
        "Consider disabling hardware-accelerated rendering.",
    ],
    "vram_spike": [
        "Clear the VRAM cache via nvidia-smi.",
        "Restart the renderer to release GPU allocations.",
    ],
    "thread_explosion": [
        "Reduce the process priority to BELOW_NORMAL.",
        "Restart the process to normalise the thread pool.",
    ],
    "gpu_overload": [
        "Reduce GPU workload or restart the display driver.",
    ],
    "cpu_thermal": [
        "Reduce CPU-intensive process priorities.",
        "Enable the power-saver profile to throttle clock speed.",
    ],
    "disk_pressure": [
        "Clear temporary caches to free disk bandwidth.",
        "Defer or throttle disk-heavy background tasks.",
    ],
    "freeze": [
        "Force-terminate the unresponsive process.",
        "Restart the process and verify responsiveness.",
    ],
    "driver_timeout": [
        "Restart the display driver via PnP subsystem.",
    ],
    "kernel_instability": [
        "Log the incident and alert the administrator.",
    ],
    "memory_exhaustion": [
        "Free working sets across top memory consumers.",
        "Clear the temp-file cache to reclaim virtual address space.",
    ],
    "bsod_pattern": [
        "Log the incident for offline analysis.",
        "Create a system checkpoint for safe rollback.",
    ],
}

# ── NL Template Fragments ────────────────────────────────────────────────────

_PRIMARY_TEMPLATE = (
    "{process} crashed ({crash_type}) due to {primary_cause} "
    "caused by {root_metric} ({metric_detail})."
)
_TEMPORAL_SUFFIX = " This spike occurred approximately {seconds}s before the crash."
_CONTRIBUTING_TEMPLATE = " Contributing factors include {factors}."
_DRIVER_TEMPLATE = (
    " The {driver_name} driver was in a {driver_status} state "
    "at the time of the crash, which may have exacerbated the failure."
)
_LOW_CONFIDENCE_NOTE = (
    " Note: the root cause confidence is below 50 %, "
    "so this assessment should be treated as a hypothesis."
)


# ═══════════════════════════════════════════════════════════════════════════════
# Engine
# ═══════════════════════════════════════════════════════════════════════════════

class RootCauseEngine:
    """Deterministic, correlation-based root-cause analyser.

    Inputs
    ------
    * ``CrashEvent`` — the crash that triggered analysis.
    * ``list[AnomalyEvent]`` — recent anomaly detections.
    * ``telemetry_window`` — dict of metric snapshots.
    * ``driver_state`` — optional dict of driver health info.

    Output
    ------
    ``RootCauseReport`` containing ranked causes, an NL explanation
    paragraph, contributing factors, and actionable recommendations.

    The engine never returns raw log strings — every output is rendered
    through a deterministic template engine into structured natural
    language.
    """

    # ── Time window (seconds) to correlate anomalies before a crash ──
    CORRELATION_WINDOW_S: int = 60

    def __init__(self, schema_manager: Any) -> None:
        """Initialise with a SchemaManager for DB persistence.

        Parameters
        ----------
        schema_manager:
            Provides ``insert_root_cause_report(report_dict)`` and
            ``get_crash_history(...)`` methods (injected).
        """
        self._schema = schema_manager

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def analyze(
        self,
        crash_event: Any,
        anomaly_events: List[Any],
        telemetry_window: Dict[str, Any],
        driver_state: Optional[Dict[str, Any]] = None,
    ) -> RootCauseReport:
        """Run a full root-cause analysis pass.

        Parameters
        ----------
        crash_event:
            A ``CrashEvent`` dataclass (pid, name, crash_type, …).
        anomaly_events:
            Recent ``AnomalyEvent`` instances from the anomaly detector.
        telemetry_window:
            Dict of ``{metric_name: value}`` snapshots around the crash.
        driver_state:
            Optional dict ``{driver_name, status, last_error, …}``.

        Returns
        -------
        RootCauseReport
            Fully rendered report with NL explanation.
        """
        crash_ts = self._safe_timestamp(crash_event)
        process_name = getattr(crash_event, "name", "unknown_process")
        crash_type = getattr(crash_event, "crash_type", "UNKNOWN")

        # 1. Time-correlate anomaly events within the window.
        correlated = self._correlate_anomalies(anomaly_events, crash_ts)

        # 2. Score each correlated anomaly.
        scored = self._score_anomalies(correlated, crash_ts, crash_type)

        # 3. Rank and build root-cause list.
        scored.sort(key=lambda s: s["score"], reverse=True)
        root_causes = self._build_root_causes(scored)

        # 4. Derive category and contributing factors.
        primary_category = self._infer_category(root_causes, crash_type)
        contributing = self._derive_contributing_factors(
            scored, telemetry_window, driver_state
        )

        # 5. Recommendations.
        recommendations = self._get_recommendations(primary_category)

        # 6. Composite confidence.
        confidence = self._compute_confidence(root_causes)

        # 7. Render natural-language explanation (NEVER raw logs).
        explanation = self._render_explanation(
            process_name,
            crash_type,
            root_causes,
            contributing,
            telemetry_window,
            driver_state,
            confidence,
        )

        report = RootCauseReport(
            report_id=str(uuid.uuid4()),
            process_name=process_name,
            crash_type=crash_type,
            root_causes=root_causes,
            explanation=explanation,
            contributing_factors=contributing,
            recommendations=recommendations,
            timestamp=int(time.time() * 1000),
            confidence=round(confidence, 4),
        )

        # Persist asynchronously via schema_manager (fire-and-forget).
        self._persist_report(report)

        return report

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Correlation
    # ──────────────────────────────────────────────────────────────────────────

    def _correlate_anomalies(
        self, anomaly_events: List[Any], crash_ts: int
    ) -> List[Any]:
        """Return anomalies that fall within ``CORRELATION_WINDOW_S``
        seconds before the crash timestamp."""
        window_start = crash_ts - (self.CORRELATION_WINDOW_S * 1000)
        correlated: List[Any] = []
        for event in anomaly_events:
            event_ts = self._safe_timestamp(event)
            if window_start <= event_ts <= crash_ts:
                correlated.append(event)
        return correlated

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Scoring
    # ──────────────────────────────────────────────────────────────────────────

    def _score_anomalies(
        self,
        correlated: List[Any],
        crash_ts: int,
        crash_type: str,
    ) -> List[Dict[str, Any]]:
        """Score each anomaly:  proximity × severity × relevance."""
        scored: List[Dict[str, Any]] = []
        for event in correlated:
            event_ts = self._safe_timestamp(event)
            delta_s = max((crash_ts - event_ts) / 1000.0, 0.1)

            # Temporal proximity: closer → higher (inverse linear, capped).
            proximity = max(
                0.0, 1.0 - (delta_s / self.CORRELATION_WINDOW_S)
            )

            severity_str = str(
                getattr(event, "severity", "low")
            ).lower()
            severity_w = _SEVERITY_WEIGHTS.get(severity_str, 0.30)

            category = str(
                getattr(event, "category", getattr(event, "metric", ""))
            ).lower()
            relevance_map = _CRASH_METRIC_RELEVANCE.get(
                crash_type.upper(), {}
            )
            relevance = self._best_relevance(category, relevance_map)

            score = round(proximity * severity_w * max(relevance, 0.15), 4)

            scored.append(
                {
                    "event": event,
                    "score": score,
                    "proximity": round(proximity, 4),
                    "severity_weight": severity_w,
                    "relevance": round(relevance, 4),
                    "delta_seconds": round(delta_s, 1),
                    "category": category,
                }
            )
        return scored

    @staticmethod
    def _best_relevance(category: str, relevance_map: Dict[str, float]) -> float:
        """Find the best relevance score for a category string against
        the crash-type relevance map.  Handles partial matches."""
        if not category:
            return 0.15
        # Exact match first.
        if category in relevance_map:
            return relevance_map[category]
        # Substring / partial match.
        for key, val in relevance_map.items():
            if key in category or category in key:
                return val
        return 0.15

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Root-cause list
    # ──────────────────────────────────────────────────────────────────────────

    def _build_root_causes(
        self, scored: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Build the ranked root_causes list from scored anomalies."""
        root_causes: List[Dict[str, Any]] = []
        for entry in scored:
            event = entry["event"]
            cause_label = self._cause_label(event)
            evidence = self._evidence_summary(event, entry)
            root_causes.append(
                {
                    "cause": cause_label,
                    "confidence": round(entry["score"], 4),
                    "evidence": evidence,
                }
            )
        # If no anomalies correlated, provide a generic entry.
        if not root_causes:
            root_causes.append(
                {
                    "cause": "Insufficient correlated anomaly data",
                    "confidence": 0.10,
                    "evidence": (
                        "No anomaly events were detected within "
                        f"{self.CORRELATION_WINDOW_S}s of the crash."
                    ),
                }
            )
        return root_causes

    def _cause_label(self, event: Any) -> str:
        """Derive a human-readable cause label from an anomaly event."""
        metric = getattr(event, "metric", None) or getattr(
            event, "category", "unknown_metric"
        )
        process = getattr(event, "process", "")
        severity = str(getattr(event, "severity", "")).capitalize()
        details = getattr(event, "details", {})

        metric_label = _METRIC_LABELS.get(
            str(metric).lower(), str(metric).replace("_", " ")
        )

        if isinstance(details, dict) and details.get("value") is not None:
            return (
                f"{severity} {metric_label} anomaly"
                f" ({details['value']:.1f})"
            )
        if process:
            return f"{severity} {metric_label} anomaly in {process}"
        return f"{severity} {metric_label} anomaly"

    @staticmethod
    def _evidence_summary(event: Any, entry: Dict[str, Any]) -> str:
        """Produce a one-sentence evidence string from the scored entry."""
        delta = entry["delta_seconds"]
        metric = getattr(event, "metric", "metric")
        details = getattr(event, "details", {})

        value_str = ""
        if isinstance(details, dict):
            if "value" in details and "threshold" in details:
                value_str = (
                    f"{metric} was {details['value']:.1f} "
                    f"(threshold {details['threshold']:.1f})"
                )
            elif "value" in details:
                value_str = f"{metric} reached {details['value']:.1f}"

        if value_str:
            return (
                f"{value_str} approximately {delta:.0f}s before the crash "
                f"(correlation score {entry['score']:.2f})."
            )
        return (
            f"Anomaly on {metric} detected {delta:.0f}s before the crash "
            f"(correlation score {entry['score']:.2f})."
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Category inference
    # ──────────────────────────────────────────────────────────────────────────

    def _infer_category(
        self,
        root_causes: List[Dict[str, Any]],
        crash_type: str,
    ) -> str:
        """Map the top root cause + crash type to a remediation category."""
        if not root_causes:
            return "unknown"

        top_cause = root_causes[0].get("cause", "").lower()
        ct = crash_type.upper()

        # Keyword-based mapping.
        mappings = [
            (["memory", "ram", "heap", "working set", "out_of_memory"], {
                "OUT_OF_MEMORY": "memory_exhaustion",
                "HEAP_CORRUPTION": "memory_leak",
            }, "memory_leak"),
            (["vram"], {}, "vram_spike"),
            (["gpu", "renderer"], {
                "RENDERER_CRASH": "renderer_instability",
                "GPU_HANG": "gpu_overload",
                "DRIVER_TIMEOUT": "driver_timeout",
            }, "gpu_overload"),
            (["thread"], {}, "thread_explosion"),
            (["cpu", "thermal", "temperature"], {
                "BSOD": "bsod_pattern",
            }, "cpu_thermal"),
            (["disk"], {}, "disk_pressure"),
            (["hang", "freeze", "watchdog"], {}, "freeze"),
        ]

        for keywords, ct_overrides, default_cat in mappings:
            if any(kw in top_cause for kw in keywords):
                return ct_overrides.get(ct, default_cat)

        # Fallback from crash type alone.
        ct_fallbacks: Dict[str, str] = {
            "ACCESS_VIOLATION": "memory_leak",
            "HEAP_CORRUPTION": "memory_leak",
            "STACK_OVERFLOW": "thread_explosion",
            "GPU_HANG": "gpu_overload",
            "RENDERER_CRASH": "renderer_instability",
            "OUT_OF_MEMORY": "memory_exhaustion",
            "HANG": "freeze",
            "BSOD": "bsod_pattern",
            "DRIVER_TIMEOUT": "driver_timeout",
            "KERNEL_PANIC": "kernel_instability",
        }
        return ct_fallbacks.get(ct, "unknown")

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Contributing factors
    # ──────────────────────────────────────────────────────────────────────────

    def _derive_contributing_factors(
        self,
        scored: List[Dict[str, Any]],
        telemetry: Dict[str, Any],
        driver_state: Optional[Dict[str, Any]],
    ) -> List[str]:
        """Produce a list of concise, human-readable contributing factors."""
        factors: List[str] = []

        # Secondary scored anomalies (skip the primary).
        for entry in scored[1:4]:
            event = entry["event"]
            metric = getattr(event, "metric", "unknown")
            metric_label = _METRIC_LABELS.get(
                str(metric).lower(), str(metric).replace("_", " ")
            )
            factors.append(
                f"Elevated {metric_label} "
                f"({entry['delta_seconds']:.0f}s before crash, "
                f"score {entry['score']:.2f})"
            )

        # Telemetry-derived factors.
        factors.extend(self._telemetry_factors(telemetry))

        # Driver state factor.
        if driver_state:
            drv_name = driver_state.get("driver_name", "display driver")
            drv_status = str(
                driver_state.get("status", "unknown")
            ).lower()
            if drv_status in ("error", "timeout", "hung", "not_responding"):
                factors.append(
                    f"{drv_name} driver was in a {drv_status} state"
                )

        return factors

    @staticmethod
    def _telemetry_factors(telemetry: Dict[str, Any]) -> List[str]:
        """Extract notable telemetry values as contributing factors."""
        factors: List[str] = []
        thresholds = {
            "cpu_percent": (90, "CPU utilisation was at {v:.0f}%"),
            "cpu_pct": (90, "CPU utilisation was at {v:.0f}%"),
            "memory_percent": (85, "System RAM usage was at {v:.0f}%"),
            "ram_percent": (85, "System RAM usage was at {v:.0f}%"),
            "gpu_percent": (90, "GPU load was at {v:.0f}%"),
            "gpu_load": (90, "GPU load was at {v:.0f}%"),
            "vram_percent": (85, "VRAM usage was at {v:.0f}%"),
            "disk_io_percent": (80, "Disk I/O was at {v:.0f}%"),
            "cpu_temp": (85, "CPU temperature was {v:.0f}°C"),
            "gpu_temp": (80, "GPU temperature was {v:.0f}°C"),
        }
        for key, (thresh, tpl) in thresholds.items():
            val = telemetry.get(key)
            if val is not None:
                try:
                    fval = float(val)
                    if fval >= thresh:
                        factors.append(tpl.format(v=fval))
                except (ValueError, TypeError):
                    continue
        return factors

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Recommendations
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _get_recommendations(category: str) -> List[str]:
        """Retrieve actionable recommendations for the inferred category."""
        return list(
            _CATEGORY_RECOMMENDATIONS.get(
                category,
                ["Investigate the crash logs manually for further context."],
            )
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Confidence
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _compute_confidence(root_causes: List[Dict[str, Any]]) -> float:
        """Derive an overall report confidence from the ranked causes.

        Uses the top-cause confidence, boosted slightly by supporting
        evidence from secondary causes.
        """
        if not root_causes:
            return 0.10
        top = root_causes[0].get("confidence", 0.10)
        # Boost for corroborating secondary causes (diminishing).
        for i, rc in enumerate(root_causes[1:4], start=1):
            top += rc.get("confidence", 0.0) * (0.15 / i)
        return min(round(top, 4), 1.0)

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — NL Explanation Renderer
    # ──────────────────────────────────────────────────────────────────────────

    def _render_explanation(
        self,
        process_name: str,
        crash_type: str,
        root_causes: List[Dict[str, Any]],
        contributing: List[str],
        telemetry: Dict[str, Any],
        driver_state: Optional[Dict[str, Any]],
        confidence: float,
    ) -> str:
        """Render a complete, natural-language explanation paragraph.

        This is the primary deliverable of the root-cause engine.
        """
        if not root_causes or root_causes[0].get("confidence", 0) < 0.05:
            return (
                f"{process_name} crashed with a {crash_type} fault but no "
                f"correlated anomalies were detected in the "
                f"{self.CORRELATION_WINDOW_S}-second pre-crash window. "
                f"Manual investigation is recommended."
            )

        top = root_causes[0]
        primary_cause = top["cause"]
        evidence = top["evidence"]

        # Extract metric detail from evidence for the template.
        metric_detail = evidence.split("(correlation")[0].strip().rstrip(".")

        # Build primary sentence.
        explanation = _PRIMARY_TEMPLATE.format(
            process=process_name,
            crash_type=crash_type,
            primary_cause=primary_cause,
            root_metric=self._extract_metric_name(primary_cause),
            metric_detail=metric_detail,
        )

        # Temporal detail.
        delta_match = self._extract_seconds_from_evidence(evidence)
        if delta_match is not None:
            explanation += _TEMPORAL_SUFFIX.format(seconds=int(delta_match))

        # Contributing factors.
        if contributing:
            if len(contributing) == 1:
                explanation += _CONTRIBUTING_TEMPLATE.format(
                    factors=contributing[0]
                )
            else:
                joined = ", ".join(contributing[:-1]) + (
                    f", and {contributing[-1]}"
                )
                explanation += _CONTRIBUTING_TEMPLATE.format(factors=joined)

        # Driver context.
        if driver_state:
            drv_status = str(
                driver_state.get("status", "")
            ).lower()
            if drv_status in ("error", "timeout", "hung", "not_responding"):
                explanation += _DRIVER_TEMPLATE.format(
                    driver_name=driver_state.get(
                        "driver_name", "display"
                    ),
                    driver_status=drv_status,
                )

        # Low-confidence caveat.
        if confidence < 0.50:
            explanation += _LOW_CONFIDENCE_NOTE

        return explanation

    @staticmethod
    def _extract_metric_name(cause_label: str) -> str:
        """Pull the first recognized metric label from a cause string."""
        cause_lower = cause_label.lower()
        for key, label in _METRIC_LABELS.items():
            if key in cause_lower:
                return label
        return "system metrics"

    @staticmethod
    def _extract_seconds_from_evidence(evidence: str) -> Optional[float]:
        """Extract the seconds-before-crash value from an evidence string."""
        # Pattern: "…approximately Xs before the crash…"
        marker = "approximately "
        idx = evidence.find(marker)
        if idx == -1:
            return None
        rest = evidence[idx + len(marker):]
        num_str = ""
        for ch in rest:
            if ch.isdigit() or ch == ".":
                num_str += ch
            else:
                break
        if num_str:
            try:
                return float(num_str)
            except ValueError:
                return None
        return None

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Helpers
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _safe_timestamp(event: Any) -> int:
        """Extract a millisecond timestamp from an event object.

        Falls back to current time if the event has no usable timestamp.
        """
        ts = getattr(event, "timestamp", None)
        if ts is None:
            return int(time.time() * 1000)
        # If the timestamp looks like seconds (< 1e12), convert to ms.
        if isinstance(ts, (int, float)) and ts < 1e12:
            return int(ts * 1000)
        return int(ts)

    def _persist_report(self, report: RootCauseReport) -> None:
        """Persist the report via SchemaManager (best-effort)."""
        try:
            if hasattr(self._schema, "insert_root_cause_report"):
                self._schema.insert_root_cause_report(
                    {
                        "report_id": report.report_id,
                        "process_name": report.process_name,
                        "crash_type": report.crash_type,
                        "root_causes": str(report.root_causes),
                        "explanation": report.explanation,
                        "contributing_factors": str(
                            report.contributing_factors
                        ),
                        "recommendations": str(report.recommendations),
                        "timestamp": report.timestamp,
                        "confidence": report.confidence,
                    }
                )
        except Exception as exc:
            logger.warning("Failed to persist root-cause report: %s", exc)
