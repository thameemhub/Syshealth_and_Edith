"""
SysHealth+ v4.0 — Forensic Analysis Engine
Complete forensic pipeline: collectors → analyzers → scoring → reports.
Provides dataclasses for structured forensic output.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

__version__ = "4.0.0"
__author__ = "SysHealth+ Team"


@dataclass
class Finding:
    """A single forensic finding from any analyzer."""
    component: str              # e.g. "CPU", "Storage", "Battery"
    severity: str               # CRITICAL / WARNING / INFO / OK
    technical_msg: str          # Raw data for appendix
    human_msg: str              # [what happened] + [what it means for you]
    evidence: Dict[str, Any] = field(default_factory=dict)
    score_impact: float = 0.0   # Points deducted from 100


@dataclass
class PredictionResult:
    """Output from the predictive failure analyzer."""
    component: str
    predicted_rul_days: Optional[int] = None
    failure_probability: Optional[float] = None
    anomaly_score: Optional[float] = None
    trend: str = "stable"       # degrading / stable / improving
    model_used: str = ""
    confidence: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Recommendation:
    """Actionable recommendation for the user."""
    title: str
    description: str            # Plain-English explanation
    priority: str               # CRITICAL / HIGH / MEDIUM / LOW
    category: str               # maintenance / upgrade / replacement / safety
    estimated_cost: str = ""    # e.g. "$80-$150"
    urgency_days: Optional[int] = None  # Act within N days


@dataclass
class ForensicReport:
    """Complete forensic report aggregating all analysis results."""
    timestamp: int = 0
    device_identity: Dict[str, Any] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)
    predictions: List[PredictionResult] = field(default_factory=list)
    recommendations: List[Recommendation] = field(default_factory=list)
    sii_score: float = 0.0
    authenticity_score: float = 0.0
    risk_tier: str = "HEALTHY"  # HEALTHY / GOOD / CAUTION / HIGH RISK / AVOID
    verdict_headline: str = ""
    verdict_summary: str = ""
    executive_summary: str = ""
    stage_results: Dict[str, Any] = field(default_factory=dict)
    raw_collections: Dict[str, Any] = field(default_factory=dict)


__all__ = [
    "Finding",
    "PredictionResult",
    "Recommendation",
    "ForensicReport",
    "__version__",
]
