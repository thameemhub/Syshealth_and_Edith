class RecommendationEngine:
    """
    Generates actionable recommendations based on sensor metrics and RuleEngine outputs.
    """
    def __init__(self, buffer=None, rule_engine=None):
        self.buffer = buffer
        self.rule_engine = rule_engine

    def get_recommendations(self):
        """Returns a list of dicts with title, explanation, priority."""
        recs = []
        if not self.buffer: return recs
        
        m = self.buffer.get_all_latest()
        
        if m.get("cpu_temp", 0) > 85:
            recs.append({
                "title": "CPU Overheating Detected",
                "explanation": "Processor temperature exceeds 85°C. Clean laptop vents and ensure proper airflow.",
                "priority": "HIGH"
            })
            
        if m.get("disk_used_pct", 0) > 90:
            recs.append({
                "title": "Storage Almost Full",
                "explanation": "Drive is over 90% capacity. Free up space to maintain optimal SSD wear leveling and performance.",
                "priority": "MEDIUM"
            })
            
        if m.get("ram_usage", 0) > 90:
            recs.append({
                "title": "High Memory Pressure",
                "explanation": "RAM usage is critical. Close heavy applications or browser tabs to prevent system stuttering.",
                "priority": "MEDIUM"
            })
            
        if m.get("battery_health", 100) < 60:
            recs.append({
                "title": "Battery Degraded",
                "explanation": "Battery health is below 60%. Consider replacing the battery soon for optimal portability.",
                "priority": "LOW"
            })

        if not recs:
            recs.append({
                "title": "System Optimized",
                "explanation": "All hardware sensors are reporting healthy metrics. No immediate actions required.",
                "priority": "LOW"
            })
            
        return recs
