"""
EDITH 3.0 — Recommendation Engine
Maps root-cause categories to ranked remediation actions, weighted by
historical success rate and estimated impact.

Author: SysHealth+ Team
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger("edith.recommendations")


# ═══════════════════════════════════════════════════════════════════════════════
# Data Classes
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Recommendation:
    """A single actionable remediation recommendation."""

    action_id: str
    description: str
    priority: int          # 1 = highest
    estimated_impact: float  # 0.0–1.0
    historical_success_rate: float  # 0.0–1.0


# ═══════════════════════════════════════════════════════════════════════════════
# Action Catalogue — maps category → candidate actions
# ═══════════════════════════════════════════════════════════════════════════════

_ACTION_CATALOGUE: Dict[str, List[Dict[str, Any]]] = {
    "memory_leak": [
        {
            "action_id": "optimize_memory",
            "description": (
                "Free working-set pages of the top memory consumers "
                "to reduce physical memory pressure."
            ),
            "estimated_impact": 0.70,
        },
        {
            "action_id": "restart_process",
            "description": (
                "Restart the offending process to release all "
                "leaked memory allocations."
            ),
            "estimated_impact": 0.85,
        },
    ],
    "renderer_instability": [
        {
            "action_id": "restart_renderer",
            "description": (
                "Restart the GPU renderer sub-process to clear "
                "unstable rendering state."
            ),
            "estimated_impact": 0.80,
        },
        {
            "action_id": "disable_gpu_accel",
            "description": (
                "Disable hardware-accelerated rendering to fall back "
                "to software rasterisation."
            ),
            "estimated_impact": 0.60,
        },
    ],
    "thread_explosion": [
        {
            "action_id": "reduce_priority",
            "description": (
                "Lower the process priority to BELOW_NORMAL to "
                "contain thread-pool runaway."
            ),
            "estimated_impact": 0.55,
        },
        {
            "action_id": "restart_process",
            "description": (
                "Restart the process to normalise its thread pool."
            ),
            "estimated_impact": 0.80,
        },
    ],
    "vram_spike": [
        {
            "action_id": "clear_vram_cache",
            "description": (
                "Flush the VRAM cache via nvidia-smi to reclaim GPU "
                "memory allocations."
            ),
            "estimated_impact": 0.65,
        },
        {
            "action_id": "restart_renderer",
            "description": (
                "Restart the renderer process to release VRAM-resident "
                "surfaces and textures."
            ),
            "estimated_impact": 0.75,
        },
    ],
    "freeze": [
        {
            "action_id": "force_kill",
            "description": (
                "Force-terminate the unresponsive process and allow "
                "the system to recover."
            ),
            "estimated_impact": 0.90,
        },
        {
            "action_id": "restart_process",
            "description": (
                "Restart the frozen process after termination."
            ),
            "estimated_impact": 0.85,
        },
    ],
    "gpu_overload": [
        {
            "action_id": "reduce_gpu_load",
            "description": (
                "Reduce GPU load by suspending non-essential GPU "
                "consumers."
            ),
            "estimated_impact": 0.60,
        },
        {
            "action_id": "restart_driver",
            "description": (
                "Restart the display driver via PnP subsystem to "
                "clear GPU hang state."
            ),
            "estimated_impact": 0.75,
        },
    ],
    "driver_timeout": [
        {
            "action_id": "restart_driver",
            "description": (
                "Restart the display driver to recover from the "
                "timeout / TDR event."
            ),
            "estimated_impact": 0.80,
        },
    ],
    "kernel_instability": [
        {
            "action_id": "log_and_alert",
            "description": (
                "Log the kernel instability event and alert the "
                "system administrator for manual review."
            ),
            "estimated_impact": 0.30,
        },
    ],
    "memory_exhaustion": [
        {
            "action_id": "optimize_memory",
            "description": (
                "Reclaim physical pages by emptying working sets "
                "of the heaviest memory consumers."
            ),
            "estimated_impact": 0.70,
        },
        {
            "action_id": "clear_temp_cache",
            "description": (
                "Purge temp files and caches to free virtual "
                "address space and disk-backed pages."
            ),
            "estimated_impact": 0.50,
        },
    ],
    "bsod_pattern": [
        {
            "action_id": "log_and_alert",
            "description": (
                "Record the BSOD pattern for offline analysis "
                "and alert the administrator."
            ),
            "estimated_impact": 0.25,
        },
        {
            "action_id": "system_checkpoint",
            "description": (
                "Create a system restore checkpoint for safe "
                "rollback if the pattern recurs."
            ),
            "estimated_impact": 0.40,
        },
    ],
    "cpu_thermal": [
        {
            "action_id": "reduce_priority",
            "description": (
                "Lower CPU-intensive process priorities to reduce "
                "thermal output."
            ),
            "estimated_impact": 0.55,
        },
        {
            "action_id": "enable_power_saver",
            "description": (
                "Switch to the Power Saver profile to throttle "
                "clock speed and reduce heat."
            ),
            "estimated_impact": 0.65,
        },
    ],
    "disk_pressure": [
        {
            "action_id": "clear_temp_cache",
            "description": (
                "Delete temporary files and caches to free disk "
                "I/O bandwidth and space."
            ),
            "estimated_impact": 0.55,
        },
        {
            "action_id": "optimize_disk",
            "description": (
                "Defer background disk-heavy tasks and optimise "
                "I/O scheduling."
            ),
            "estimated_impact": 0.45,
        },
    ],
}

# Default fallback action when no category matches.
_FALLBACK_ACTION: Dict[str, Any] = {
    "action_id": "log_and_alert",
    "description": (
        "Log the incident for manual investigation. No automated "
        "remediation could be confidently recommended."
    ),
    "estimated_impact": 0.20,
}


# ═══════════════════════════════════════════════════════════════════════════════
# Engine
# ═══════════════════════════════════════════════════════════════════════════════

class RecommendationEngine:
    """Generates ranked remediation recommendations.

    For each root-cause category present in a ``RootCauseReport``,
    the engine looks up candidate actions, enriches them with historical
    success rates from the ``remediation_history`` table, and ranks by
    ``historical_success_rate × estimated_impact``.
    """

    # Default success rate when no history exists for an action.
    _DEFAULT_SUCCESS_RATE: float = 0.50

    def __init__(self, schema_manager: Any) -> None:
        """Initialise with a SchemaManager for DB access.

        Parameters
        ----------
        schema_manager:
            Must expose ``get_success_rate(action_id) -> float`` or
            ``query_remediation_history(action_id) -> list[dict]``.
        """
        self._schema = schema_manager

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def generate(
        self,
        root_cause_report: Any,
        anomaly_events: Optional[List[Any]] = None,
    ) -> List[Recommendation]:
        """Produce a ranked list of ``Recommendation`` objects.

        Parameters
        ----------
        root_cause_report:
            A ``RootCauseReport`` dataclass — must have ``root_causes``
            (list of dicts with ``cause``), ``crash_type``, and
            ``process_name``.
        anomaly_events:
            Optional list of ``AnomalyEvent`` for severity boosting.

        Returns
        -------
        list[Recommendation]
            Sorted by composite score (success_rate × impact), highest
            first.  ``priority`` is 1-indexed rank order.
        """
        categories = self._extract_categories(root_cause_report)
        if not categories:
            categories = [
                self._infer_category_from_crash_type(
                    getattr(root_cause_report, "crash_type", "UNKNOWN")
                )
            ]

        # Collect candidate actions across all categories.
        seen_action_ids: set = set()
        candidates: List[Dict[str, Any]] = []

        for cat in categories:
            actions = _ACTION_CATALOGUE.get(cat, [_FALLBACK_ACTION])
            for action in actions:
                aid = action["action_id"]
                if aid not in seen_action_ids:
                    seen_action_ids.add(aid)
                    candidates.append(dict(action))

        # Boost with severity from anomaly events.
        severity_boost = self._severity_boost(anomaly_events)

        # Enrich with historical success rate and compute composite score.
        enriched: List[Dict[str, Any]] = []
        for cand in candidates:
            success_rate = self._lookup_success_rate(cand["action_id"])
            impact = cand["estimated_impact"] * (1.0 + severity_boost * 0.15)
            impact = min(impact, 1.0)
            composite = success_rate * impact
            enriched.append(
                {
                    **cand,
                    "historical_success_rate": round(success_rate, 4),
                    "estimated_impact": round(impact, 4),
                    "composite": round(composite, 4),
                }
            )

        # Sort descending by composite score.
        enriched.sort(key=lambda e: e["composite"], reverse=True)

        # Build Recommendation list with priority = rank order.
        recommendations: List[Recommendation] = []
        for rank, entry in enumerate(enriched, start=1):
            recommendations.append(
                Recommendation(
                    action_id=entry["action_id"],
                    description=entry["description"],
                    priority=rank,
                    estimated_impact=entry["estimated_impact"],
                    historical_success_rate=entry[
                        "historical_success_rate"
                    ],
                )
            )

        return recommendations

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Category extraction
    # ──────────────────────────────────────────────────────────────────────────

    def _extract_categories(self, report: Any) -> List[str]:
        """Derive remediation categories from the root-cause report."""
        categories: List[str] = []
        root_causes = getattr(report, "root_causes", [])

        for rc in root_causes:
            cause_str = str(rc.get("cause", "")).lower()
            cat = self._cause_to_category(cause_str)
            if cat and cat not in categories:
                categories.append(cat)

        return categories

    @staticmethod
    def _cause_to_category(cause: str) -> Optional[str]:
        """Map a root-cause label to a remediation category."""
        keyword_map = [
            (["memory_leak", "leaked", "working set", "heap"], "memory_leak"),
            (["renderer", "render"], "renderer_instability"),
            (["vram"], "vram_spike"),
            (["thread", "thread_explosion"], "thread_explosion"),
            (["gpu", "gpu_overload"], "gpu_overload"),
            (["driver_timeout", "tdr"], "driver_timeout"),
            (["kernel"], "kernel_instability"),
            (["out_of_memory", "memory_exhaustion", "memory pressure"], "memory_exhaustion"),
            (["bsod", "blue screen"], "bsod_pattern"),
            (["thermal", "temperature", "cpu_thermal"], "cpu_thermal"),
            (["disk", "io", "disk_pressure"], "disk_pressure"),
            (["freeze", "hang", "unresponsive"], "freeze"),
        ]
        for keywords, category in keyword_map:
            if any(kw in cause for kw in keywords):
                return category
        return None

    @staticmethod
    def _infer_category_from_crash_type(crash_type: str) -> str:
        """Fallback: derive a category from the crash type alone."""
        ct_map: Dict[str, str] = {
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
            "WATCHDOG_TIMEOUT": "freeze",
        }
        return ct_map.get(crash_type.upper(), "unknown")

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Historical success rate lookup
    # ──────────────────────────────────────────────────────────────────────────

    def _lookup_success_rate(self, action_id: str) -> float:
        """Query the schema manager for historical success rate.

        Falls back to ``_DEFAULT_SUCCESS_RATE`` if the schema manager
        does not provide the method or returns ``None``.
        """
        try:
            if hasattr(self._schema, "get_success_rate"):
                rate = self._schema.get_success_rate(action_id)
                if rate is not None:
                    return float(rate)

            if hasattr(self._schema, "query_remediation_history"):
                rows = self._schema.query_remediation_history(action_id)
                if rows:
                    successes = sum(
                        1 for r in rows if r.get("success", False)
                    )
                    return round(successes / len(rows), 4)
        except Exception as exc:
            logger.warning(
                "Success rate lookup failed for %s: %s", action_id, exc
            )

        return self._DEFAULT_SUCCESS_RATE

    # ──────────────────────────────────────────────────────────────────────────
    # Internal — Severity boost
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _severity_boost(anomaly_events: Optional[List[Any]]) -> float:
        """Compute a boost factor [0.0–1.0] from anomaly severity.

        Higher severity anomalies increase estimated impact slightly to
        prioritise more aggressive remediation when the situation is
        critical.
        """
        if not anomaly_events:
            return 0.0
        severity_scores = {
            "critical": 1.0,
            "high": 0.75,
            "warning": 0.50,
            "medium": 0.50,
            "low": 0.25,
            "info": 0.0,
        }
        total = 0.0
        count = 0
        for event in anomaly_events:
            sev = str(getattr(event, "severity", "low")).lower()
            total += severity_scores.get(sev, 0.25)
            count += 1
        return round(total / max(count, 1), 4)
