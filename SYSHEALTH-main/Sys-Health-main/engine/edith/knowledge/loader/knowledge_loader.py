import os
import json
from typing import Dict, List, Any
from engine.edith.knowledge.registry.knowledge_registry import KnowledgeRegistry
from engine.edith.knowledge.loader.schema_validator import SchemaValidator

class KnowledgeLoader:
    def __init__(self, registry: KnowledgeRegistry):
        self.registry = registry

    def load_from_directory(self, directory_path: str):
        if not os.path.exists(directory_path):
            print(f"[KnowledgeLoader] Error: Directory not found: {directory_path}")
            return
            
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                if file.endswith(".json"):
                    file_path = os.path.join(root, file)
                    self._load_file(file_path)

    def _load_file(self, file_path: str):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"[KnowledgeLoader] Malformed JSON in {file_path}: {e}")
            return

        print(f"[KnowledgeLoader] Loading file: {os.path.basename(file_path)}")

        # Check Verification Rules schema (Schema C)
        if "verification_rules" in data and "anomaly_detection_rules" in data:
            self.registry.register_verification_rules(data.get("verification_rules", []))
            self.registry.register_anomaly_rules(data.get("anomaly_detection_rules", []))
            self.registry.register_escalation_chains(data.get("escalation_chains", []))
            print(f"  -> Loaded verification rules from {os.path.basename(file_path)}")
            return

        # Schema B: OS Style (has "knowledge_type" or "issues" array)
        if "issues" in data:
            schema_type = "SCHEMA_B"
            issues_list = data["issues"]
            file_category = data.get("category", "General")
        else:
            # Schema A: App Style (has named collections)
            schema_type = "SCHEMA_A"
            issues_list = []
            file_category = "General"
            for k, v in data.items():
                if k != "_meta" and isinstance(v, list):
                    issues_list.extend(v)

        for raw_issue in issues_list:
            if "category" not in raw_issue:
                raw_issue["category"] = file_category
                
            result = SchemaValidator.validate_and_normalize(raw_issue, schema_type)
            if result.is_valid:
                # Check for duplicate ID
                existing = self.registry.get_issue(result.issue.issue_id)
                if existing:
                    print(f"  -> WARNING: Duplicate issue ID {result.issue.issue_id}. Overwriting.")
                self.registry.register_issue(result.issue)
            else:
                print(f"  -> ERROR validating {raw_issue.get('id', 'UNKNOWN')}: {result.errors}")
