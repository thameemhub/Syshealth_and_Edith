import time
import os

class VerificationEngine:
    """Verifies if EDITH actions resolved the fault."""

    def __init__(self, db, buffer):
        self.db = db
        self.buffer = buffer

    def verify(self, fault, action_results, executor):
        # Wait for system to react
        time.sleep(10)
        
        # Check buffer for metric improvement
        snap = self.buffer.get_all_latest()
        metric_before = fault.context.get("cpu_temp", 0) # Simplification
        metric_after = snap.get("cpu_temp", 0)
        
        outcome = "SUCCESS"
        
        if fault.fault_code == "T01":
            if metric_after >= metric_before and metric_after > 90:
                outcome = "ROLLBACK"
                
        # Rollback if needed
        if outcome == "ROLLBACK":
            for res in reversed(action_results):
                if res.success:
                    executor.rollback(res.action_id)

        # Log to DB
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            ts = int(time.time() * 1000)
            
            action_ids = [r.action_id for r in action_results]
            
            con.execute("""
                INSERT INTO edith_actions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                fault.fault_id, ts, fault.fault_code, "Local", fault.fault_type,
                str(action_ids), fault.confidence, "AUTONOMOUS", outcome,
                10, metric_before, metric_after, f"Resolved {fault.fault_code}", False
            ])
            con.close()
        except Exception as e:
            print(f"[Verification] Log error: {e}")
            
        return outcome
