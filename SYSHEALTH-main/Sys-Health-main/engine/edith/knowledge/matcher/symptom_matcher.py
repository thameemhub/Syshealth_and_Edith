from typing import List, Dict, Any, Tuple
from engine.edith.knowledge.models.knowledge_models import KnowledgeIssue
from engine.edith.knowledge.loader.cache_manager import CacheManager

class SymptomMatcher:
    def __init__(self, cache_manager: CacheManager):
        self.cache = cache_manager

    def match_telemetry(self, telemetry: Dict[str, float], active_events: List[Dict]) -> List[Tuple[KnowledgeIssue, float]]:
        """
        Takes raw telemetry and active event IDs, finds potentially matching issues,
        and assigns a raw similarity score based on symptoms.
        """
        matched_issues = []
        all_issues = self.cache.registry.get_all_issues()
        
        ram_usage = telemetry.get("ram_usage", 0.0)
        cpu_load = telemetry.get("cpu_load", 0.0)
        gpu_temp = telemetry.get("gpu_temp", 0.0)
        vram_used = telemetry.get("gpu_vram_used_mb", 0.0)
        
        event_ids = [e["id"] for e in active_events]
        
        for issue in all_issues:
            score = 0.0
            
            # Memory issues
            if "MEM" in issue.issue_id or "memory" in issue.category.lower():
                if ram_usage > 90:
                    score += 0.5
                if 2004 in event_ids:
                    score += 0.4
                    
            # GPU issues
            if "GPU" in issue.issue_id or "gpu" in issue.category.lower():
                if gpu_temp > 85 or vram_used > 8000:
                    score += 0.4
                if 4101 in event_ids:
                    score += 0.5
                    
            # CPU issues
            if "CPU" in issue.issue_id or "cpu" in issue.category.lower():
                if cpu_load > 95:
                    score += 0.5
                if 19 in event_ids or 37 in event_ids:
                    score += 0.4
                    
            # App crashes / Electron / Browser
            if "APP" in issue.issue_id or "ELECTRON" in issue.issue_id or "BROWSER" in issue.issue_id:
                # If high memory/CPU we assume it might be related to browser or electron crash if no other event
                if ram_usage > 85 or cpu_load > 90:
                    score += 0.3

            if score > 0.3:
                matched_issues.append((issue, min(1.0, score)))
                
        return matched_issues
