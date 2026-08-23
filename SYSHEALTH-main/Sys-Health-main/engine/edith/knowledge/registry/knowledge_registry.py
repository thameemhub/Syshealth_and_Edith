import threading
from typing import Dict, List, Optional
from engine.edith.knowledge.models.knowledge_models import KnowledgeIssue, KnowledgeAction

class KnowledgeRegistry:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(KnowledgeRegistry, cls).__new__(cls)
                cls._instance._init()
            return cls._instance

    def _init(self):
        self._instance_lock = threading.RLock()
        self._issues: Dict[str, KnowledgeIssue] = {}
        self._verification_rules: List[Dict] = []
        self._anomaly_rules: List[Dict] = []
        self._escalation_chains: List[Dict] = []

    def register_issue(self, issue: KnowledgeIssue):
        with self._instance_lock:
            self._issues[issue.issue_id] = issue

    def get_issue(self, issue_id: str) -> Optional[KnowledgeIssue]:
        with self._instance_lock:
            return self._issues.get(issue_id)
            
    def get_all_issues(self) -> List[KnowledgeIssue]:
        with self._instance_lock:
            return list(self._issues.values())

    def register_verification_rules(self, rules: List[Dict]):
        with self._instance_lock:
            self._verification_rules.extend(rules)

    def register_anomaly_rules(self, rules: List[Dict]):
        with self._instance_lock:
            self._anomaly_rules.extend(rules)

    def register_escalation_chains(self, chains: List[Dict]):
        with self._instance_lock:
            self._escalation_chains.extend(chains)

    def get_verification_rules(self) -> List[Dict]:
        with self._instance_lock:
            return list(self._verification_rules)
            
    def get_anomaly_rules(self) -> List[Dict]:
        with self._instance_lock:
            return list(self._anomaly_rules)
            
    def get_escalation_chains(self) -> List[Dict]:
        with self._instance_lock:
            return list(self._escalation_chains)

    def clear(self):
        with self._instance_lock:
            self._issues.clear()
            self._verification_rules.clear()
            self._anomaly_rules.clear()
            self._escalation_chains.clear()
