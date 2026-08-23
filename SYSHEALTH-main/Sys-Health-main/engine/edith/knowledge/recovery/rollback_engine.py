from typing import Dict, Any, List
import time

class RollbackEngine:
    def __init__(self):
        self.history = []

    def verify_and_rollback(self, action_id: str, original_telemetry: Dict[str, float], new_telemetry: Dict[str, float]) -> bool:
        ram_old = original_telemetry.get("ram_usage", 0)
        ram_new = new_telemetry.get("ram_usage", 0)
        cpu_old = original_telemetry.get("cpu_load", 0)
        cpu_new = new_telemetry.get("cpu_load", 0)
        
        failed = False
        
        if ram_old > 85 and ram_new > 85:
            failed = True
            
        if cpu_old > 90 and cpu_new > 90:
            failed = True
            
        if failed:
            print(f"[RollbackEngine] Action {action_id} failed to resolve issue. Initiating rollback.")
            return False
            
        return True
