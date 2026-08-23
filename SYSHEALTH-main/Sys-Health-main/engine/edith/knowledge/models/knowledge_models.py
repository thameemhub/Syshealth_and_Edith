from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any

@dataclass
class KnowledgeAction:
    action_id: str
    name: str
    description: str
    command: str
    risk: str  # "SAFE", "MODERATE", "HIGH", "CRITICAL"
    expected_outcome: str
    requires_approval: bool = False
    rollback_supported: bool = False
    reason: str = ""

@dataclass
class KnowledgeIssue:
    issue_id: str
    issue_name: str
    category: str
    severity: str  # "CRITICAL", "HIGH", "MEDIUM", "INFO"
    symptoms: List[str]
    root_causes: List[str]
    diagnostic_commands: List[str]
    safe_actions: List[KnowledgeAction]
    risky_actions: List[KnowledgeAction]
    verification_steps: List[str]
    escalation_threshold: str = ""
    prevention_steps: List[str] = field(default_factory=list)

@dataclass
class KnowledgeMatch:
    issue: KnowledgeIssue
    confidence: float
    matched_symptoms: List[str]
    telemetry_evidence: Dict[str, Any]
    anomaly_evidence: List[Any]
    historical_evidence: Dict[str, Any]
    event_evidence: List[Any]
