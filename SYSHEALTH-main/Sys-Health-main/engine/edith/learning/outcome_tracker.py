from typing import List, Dict

class OutcomeTracker:
    """Tracks success rates of recovery actions to guide future autonomous decisions."""

    def __init__(self, schema_manager):
        self.schema_manager = schema_manager

    def record_outcome(self, action_id: str, fault_type: str, success: bool, 
                       metric_before: float, metric_after: float, 
                       confidence: float, mode: str, duration: float):
        try:
            # We assume the recovery_executor already logs the initial attempt.
            # This class can be used to update it or read from it for learning.
            pass
        except Exception as e:
            print(f"Outcome log error: {e}")

    def get_success_rate(self, action_id: str) -> float:
        try:
            con = self.schema_manager.get_connection()
            result = con.execute("""
                SELECT 
                    COUNT(*) as total, 
                    SUM(CASE WHEN success = TRUE THEN 1 ELSE 0 END) as successes
                FROM remediation_history 
                WHERE action_id = ?
            """, [action_id]).fetchone()
            con.close()
            
            if not result or result[0] == 0:
                return 0.5 # Default prior for unknown actions
                
            return float(result[1]) / float(result[0])
        except Exception:
            return 0.5

    def get_success_rate_for_fault(self, fault_type: str) -> float:
        try:
            con = self.schema_manager.get_connection()
            result = con.execute("""
                SELECT 
                    COUNT(*) as total, 
                    SUM(CASE WHEN success = TRUE THEN 1 ELSE 0 END) as successes
                FROM remediation_history 
                WHERE fault_type = ?
            """, [fault_type]).fetchone()
            con.close()
            
            if not result or result[0] == 0:
                return 0.5
                
            return float(result[1]) / float(result[0])
        except Exception:
            return 0.5

    def get_recent_outcomes(self, limit: int = 50) -> List[Dict]:
        return self.schema_manager.get_remediation_history(limit)

    def promote_to_playbook(self, fault_type: str, action_sequence: str, confidence: float):
        """Auto-promote highly successful patterns to static playbooks."""
        # Future feature: update playbook_promotions table
        pass
