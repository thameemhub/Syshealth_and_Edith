from typing import Dict, Any, List, Optional
import time

from engine.edith.knowledge.registry.knowledge_registry import KnowledgeRegistry
from engine.edith.knowledge.loader.knowledge_loader import KnowledgeLoader
from engine.edith.knowledge.loader.cache_manager import CacheManager
from engine.edith.knowledge.matcher.symptom_matcher import SymptomMatcher
from engine.edith.knowledge.matcher.correlation_engine import KnowledgeCorrelationEngine
from engine.edith.knowledge.runtime.event_correlation_engine import EventCorrelationEngine
from engine.edith.knowledge.recovery.escalation_engine import EscalationEngine
from engine.edith.knowledge.recovery.rollback_engine import RollbackEngine

class KnowledgeRuntimeEngine:
    def __init__(self, buffer, knowledge_base_dir: str):
        self.buffer = buffer
        
        # 1. Init Registry
        self.registry = KnowledgeRegistry()
        
        # 2. Init Loader & Cache
        self.loader = KnowledgeLoader(self.registry)
        self.loader.load_from_directory(knowledge_base_dir)
        
        self.cache = CacheManager(self.registry)
        self.cache.rebuild_cache()
        
        # 3. Init Matcher & Correlation
        self.symptom_matcher = SymptomMatcher(self.cache)
        self.correlation_engine = KnowledgeCorrelationEngine(self.symptom_matcher)
        
        # 4. Init Event Engine
        self.event_engine = EventCorrelationEngine(buffer)
        self.event_engine.start()
        
        # 5. Init Recovery
        self.escalation_engine = EscalationEngine()
        self.rollback_engine = RollbackEngine()

    def process_tick(self, telemetry: Dict[str, float], anomalies: List[Any]) -> Optional[Dict[str, Any]]:
        # 1. Gather active events
        active_events = self.event_engine.get_recent_events(window_seconds=300)
        
        # 2. Correlate and Match
        matches = self.correlation_engine.correlate(telemetry, active_events, anomalies)
        
        if not matches:
            return None
            
        best_match = matches[0]
        
        if best_match.confidence < 40.0:
            return None
            
        issue = best_match.issue
        
        # 3. Root Cause Reasoning
        reasoning = self._generate_reasoning(best_match)
        
        # 4. Escalate?
        escalate = False
        if issue.escalation_threshold:
            escalate = self.escalation_engine.check_escalation(issue.issue_id, issue.escalation_threshold)
            
        return {
            "issue_id": issue.issue_id,
            "issue_name": issue.issue_name,
            "category": issue.category,
            "confidence": best_match.confidence,
            "reasoning": reasoning,
            "safe_actions": [a.__dict__ for a in issue.safe_actions],
            "risky_actions": [a.__dict__ for a in issue.risky_actions],
            "escalated": escalate,
            "match": best_match
        }
        
    def _generate_reasoning(self, match) -> str:
        issue = match.issue
        reasons = []
        if match.telemetry_evidence.get("ram_usage", 0) > 90:
            reasons.append(f"RAM utilization exceeded 90% ({match.telemetry_evidence['ram_usage']}%)")
        if match.telemetry_evidence.get("cpu_load", 0) > 90:
            reasons.append(f"CPU utilization exceeded 90% ({match.telemetry_evidence['cpu_load']}%)")
        if match.telemetry_evidence.get("gpu_temp", 0) > 85:
            reasons.append(f"GPU Temp exceeded 85C ({match.telemetry_evidence['gpu_temp']}C)")
            
        if match.event_evidence:
            events = [str(e['id']) for e in match.event_evidence]
            reasons.append(f"Event IDs {', '.join(events)} detected in System Logs")
            
        if not reasons:
            reasons.append("Anomalous resource consumption detected")
            
        return f"{issue.issue_name} detected. " + ", combined with ".join(reasons) + "."

    def stop(self):
        self.event_engine.stop()
