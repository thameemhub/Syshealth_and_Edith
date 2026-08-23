from typing import Dict, Any, List

class EscalationEngine:
    def __init__(self):
        self.failure_counts: Dict[str, int] = {}
        
    def record_failure(self, issue_id: str):
        if issue_id not in self.failure_counts:
            self.failure_counts[issue_id] = 0
        self.failure_counts[issue_id] += 1
        
    def reset_failure(self, issue_id: str):
        if issue_id in self.failure_counts:
            self.failure_counts[issue_id] = 0
            
    def check_escalation(self, issue_id: str, threshold: str) -> bool:
        count = self.failure_counts.get(issue_id, 0)
        if count >= 3:
            return True
        return False
