import logging
from typing import Dict, Any, List
from engine.forensics import Finding

logger = logging.getLogger(__name__)

def analyze(data: Dict[str, Any]) -> List[Finding]:
    findings = []
    if not data: return findings
    
    health_pct = data.get('health_percent', 100)
    if health_pct < 50:
        findings.append(Finding("Battery", "CRITICAL", f"Health: {health_pct}%", "Battery is severely degraded and needs replacement.", score_impact=20.0))
    elif health_pct < 80:
        findings.append(Finding("Battery", "WARNING", f"Health: {health_pct}%", "Battery holds less charge than when new.", score_impact=5.0))
    else:
        findings.append(Finding("Battery", "OK", f"Health: {health_pct}%", "Battery health is good.", score_impact=0.0))
        
    return findings