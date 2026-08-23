import logging
from typing import Dict, Any, List
from engine.forensics import Finding

logger = logging.getLogger(__name__)

def analyze(data: Dict[str, Any]) -> List[Finding]:
    findings = []
    if not data: return findings
    
    total = data.get('total', 0)
    used = data.get('used', 0)
    pct = data.get('percent', 0)
    
    if pct > 90:
        findings.append(Finding("RAM", "CRITICAL", f"Usage: {pct}%", "Memory is critically full, risking severe paging slowdowns.", score_impact=15.0))
    elif pct > 75:
        findings.append(Finding("RAM", "WARNING", f"Usage: {pct}%", "Memory pressure is elevated.", score_impact=5.0))
    else:
        findings.append(Finding("RAM", "OK", f"Usage: {pct}%", "Memory has healthy capacity.", score_impact=0.0))
        
    return findings