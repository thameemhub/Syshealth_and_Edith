import os

class LearningEngine:
    """Calibrates EDITH confidence thresholds based on past outcomes."""

    def __init__(self, db):
        self.db = db

    def run_learning_cycle(self):
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            
            # Simple calibration: count successes vs rollbacks per fault type
            res = con.execute("""
                SELECT fault_type, 
                       SUM(CASE WHEN outcome='SUCCESS' THEN 1 ELSE 0 END) as successes,
                       SUM(CASE WHEN outcome='ROLLBACK' THEN 1 ELSE 0 END) as rollbacks
                FROM edith_actions
                WHERE learned = FALSE
                GROUP BY fault_type
            """).fetchall()
            
            # In a full implementation, we'd adjust self.AUTONOMOUS_THRESHOLD 
            # or specific fault confidences here.
            
            # Mark as learned
            con.execute("UPDATE edith_actions SET learned = TRUE WHERE learned = FALSE")
            con.close()
            
        except Exception as e:
            print(f"[LearningEngine] Error: {e}")
