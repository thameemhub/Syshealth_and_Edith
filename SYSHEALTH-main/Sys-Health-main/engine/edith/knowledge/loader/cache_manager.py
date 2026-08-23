import threading
from typing import Dict, List, Optional
from engine.edith.knowledge.registry.knowledge_registry import KnowledgeRegistry
from engine.edith.knowledge.models.knowledge_models import KnowledgeIssue

class CacheManager:
    """
    Lock-protected memory cache for fast issue lookups 
    without repeated iterations over the entire registry.
    """
    def __init__(self, registry: KnowledgeRegistry):
        self.registry = registry
        self._lock = threading.RLock()
        
        # Indexes
        self._issues_by_category: Dict[str, List[KnowledgeIssue]] = {}
        self._issues_by_symptom: Dict[str, List[KnowledgeIssue]] = {}
        
    def rebuild_cache(self):
        with self._lock:
            self._issues_by_category.clear()
            self._issues_by_symptom.clear()
            
            all_issues = self.registry.get_all_issues()
            for issue in all_issues:
                # Index by category
                cat = issue.category.lower()
                if cat not in self._issues_by_category:
                    self._issues_by_category[cat] = []
                self._issues_by_category[cat].append(issue)
                
                # Index by symptom keywords (simple tokenization for fast matching)
                for symptom in issue.symptoms:
                    tokens = [t.lower() for t in symptom.split()]
                    for token in tokens:
                        if len(token) > 3:  # Skip small words
                            if token not in self._issues_by_symptom:
                                self._issues_by_symptom[token] = []
                            if issue not in self._issues_by_symptom[token]:
                                self._issues_by_symptom[token].append(issue)

    def get_issues_by_category(self, category: str) -> List[KnowledgeIssue]:
        with self._lock:
            return self._issues_by_category.get(category.lower(), [])

    def find_issues_by_symptoms(self, observed_symptoms: List[str]) -> List[KnowledgeIssue]:
        """Returns issues that might match the observed symptoms using token intersection."""
        with self._lock:
            potential_issues = set()
            for obs in observed_symptoms:
                tokens = [t.lower() for t in obs.split()]
                for token in tokens:
                    if len(token) > 3 and token in self._issues_by_symptom:
                        for issue in self._issues_by_symptom[token]:
                            potential_issues.add(issue.issue_id)
            
            return [self.registry.get_issue(iid) for iid in potential_issues]
