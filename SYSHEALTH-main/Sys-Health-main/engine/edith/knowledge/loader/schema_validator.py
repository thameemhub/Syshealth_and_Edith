from typing import Dict, Any, List, Tuple
from engine.edith.knowledge.models.knowledge_models import KnowledgeIssue, KnowledgeAction

class ValidationResult:
    def __init__(self, is_valid: bool, issue: KnowledgeIssue = None, errors: List[str] = None, warnings: List[str] = None):
        self.is_valid = is_valid
        self.issue = issue
        self.errors = errors or []
        self.warnings = warnings or []

class SchemaValidator:
    
    @staticmethod
    def validate_and_normalize(raw_issue: Dict[str, Any], schema_type: str) -> ValidationResult:
        errors = []
        warnings = []
        
        try:
            # Common fields normalization
            issue_id = str(raw_issue.get("id", ""))
            if not issue_id:
                errors.append("Missing required field: id")
                
            issue_name = str(raw_issue.get("issue", ""))
            
            # Severity normalization (all to UPPERCASE)
            severity = str(raw_issue.get("severity", "INFO")).upper()
            if severity not in ["CRITICAL", "HIGH", "MEDIUM", "INFO"]:
                warnings.append(f"Unsupported severity '{severity}', defaulting to INFO")
                severity = "INFO"
                
            symptoms = raw_issue.get("symptoms", [])
            if not isinstance(symptoms, list):
                symptoms = [str(symptoms)]
                
            root_causes = raw_issue.get("root_causes", [])
            
            safe_actions_normalized = []
            risky_actions_normalized = []
            diagnostic_commands = []
            verification_steps = []
            
            if schema_type == "SCHEMA_A":
                # App style
                # safe_actions are flat strings
                safe_raw = raw_issue.get("safe_actions", [])
                for i, action_str in enumerate(safe_raw):
                    action = KnowledgeAction(
                        action_id=f"{issue_id}_S{i}",
                        name=f"Action {i+1}",
                        description=str(action_str),
                        command="",
                        risk="SAFE",
                        expected_outcome="Mitigate issue"
                    )
                    safe_actions_normalized.append(action)
                    
                risky_raw = raw_issue.get("risky_actions", [])
                for i, action_str in enumerate(risky_raw):
                    action = KnowledgeAction(
                        action_id=f"{issue_id}_R{i}",
                        name=f"Risky Action {i+1}",
                        description=str(action_str),
                        command="",
                        risk="HIGH",
                        expected_outcome="Attempt recovery",
                        requires_approval=True
                    )
                    risky_actions_normalized.append(action)
                    
                # auto_commands mapping
                auto_cmds = raw_issue.get("auto_commands", {})
                if isinstance(auto_cmds, dict):
                    for k, v in auto_cmds.items():
                        diagnostic_commands.append(str(v))
                    
                verification_steps = raw_issue.get("verification", [])
                
            elif schema_type == "SCHEMA_B":
                # OS style
                safe_raw = raw_issue.get("safe_actions", [])
                for obj in safe_raw:
                    action = KnowledgeAction(
                        action_id=str(obj.get("action_id", "")),
                        name=str(obj.get("name", "")),
                        description=str(obj.get("description", "")),
                        command=str(obj.get("command", "")),
                        risk=str(obj.get("risk", "SAFE")).upper(),
                        expected_outcome=str(obj.get("expected_outcome", ""))
                    )
                    safe_actions_normalized.append(action)
                    
                risky_raw = raw_issue.get("risky_actions", [])
                for obj in risky_raw:
                    action = KnowledgeAction(
                        action_id=str(obj.get("action_id", "")),
                        name=str(obj.get("name", "")),
                        description=str(obj.get("description", "")),
                        command=str(obj.get("command", "")),
                        risk=str(obj.get("risk", "HIGH")).upper(),
                        expected_outcome="Attempt recovery",
                        requires_approval=bool(obj.get("requires_approval", True)),
                        reason=str(obj.get("reason", ""))
                    )
                    risky_actions_normalized.append(action)
                    
                diagnostic_commands = raw_issue.get("diagnostic_commands", [])
                verification_steps = raw_issue.get("verification_steps", [])
                
            else:
                errors.append(f"Unknown schema type: {schema_type}")

            category = str(raw_issue.get("category", "General"))
            escalation_threshold = str(raw_issue.get("escalation_threshold", ""))
            prevention_steps = raw_issue.get("prevention", [])

            if errors:
                return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

            issue = KnowledgeIssue(
                issue_id=issue_id,
                issue_name=issue_name,
                category=category,
                severity=severity,
                symptoms=symptoms,
                root_causes=root_causes,
                diagnostic_commands=diagnostic_commands,
                safe_actions=safe_actions_normalized,
                risky_actions=risky_actions_normalized,
                verification_steps=verification_steps,
                escalation_threshold=escalation_threshold,
                prevention_steps=prevention_steps
            )
            
            return ValidationResult(is_valid=True, issue=issue, errors=errors, warnings=warnings)
            
        except Exception as e:
            errors.append(f"Validation exception: {str(e)}")
            return ValidationResult(is_valid=False, errors=errors, warnings=warnings)
