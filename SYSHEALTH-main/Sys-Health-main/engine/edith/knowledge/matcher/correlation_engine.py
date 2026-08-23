from typing import Dict, List, Any
from engine.edith.knowledge.models.knowledge_models import KnowledgeMatch, KnowledgeIssue
from engine.edith.knowledge.matcher.symptom_matcher import SymptomMatcher
from engine.edith.knowledge.matcher.confidence_scorer import ConfidenceScorer

class KnowledgeCorrelationEngine:
    def __init__(self, symptom_matcher: SymptomMatcher):
        self.matcher = symptom_matcher

    def correlate(self, telemetry: Dict[str, float], events: List[Dict], anomalies: List[Any]) -> List[KnowledgeMatch]:
        raw_matches = self.matcher.match_telemetry(telemetry, events)
        
        results = []
        for issue, tel_score in raw_matches:
            # Check if event logs match this issue category
            has_event = False
            for ev in events:
                if issue.category.upper() in ev["category"] or issue.issue_id.split("_")[0] in ev["category"]:
                    has_event = True
                    break
                    
            confidence = ConfidenceScorer.calculate_confidence(
                telemetry_score=tel_score,
                has_event_match=has_event,
                anomaly_score=0.5 if anomalies else 0.0,
                historical_success_rate=0.8  # Defaulting to 80% for now
            )
            
            # Map event IDs as symptoms for transparency
            matched_symptoms = []
            if tel_score > 0:
                matched_symptoms.append(f"Telemetry indicates resource exhaustion for {issue.category}")
            if has_event:
                matched_symptoms.append(f"Event logs contain corresponding failure signatures")
                
            match = KnowledgeMatch(
                issue=issue,
                confidence=confidence,
                matched_symptoms=matched_symptoms,
                telemetry_evidence=telemetry,
                anomaly_evidence=anomalies,
                historical_evidence={"success_rate": 0.8},
                event_evidence=events
            )
            results.append(match)
            
        # Sort by confidence descending
        results.sort(key=lambda x: x.confidence, reverse=True)
        return results
