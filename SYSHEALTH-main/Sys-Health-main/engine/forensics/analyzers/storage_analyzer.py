import logging
from typing import Dict, Any, List
from engine.forensics import Finding

logger = logging.getLogger(__name__)

def analyze(data: Dict[str, Any]) -> List[Finding]:
    findings = []
    if not data: return findings
    
    for disk in data.get('disks', []):
        name = disk.get('name', 'Disk')
        health = disk.get('health', 'Unknown')
        temp = disk.get('temperature', 0)
        
        if health.lower() == 'failing':
            findings.append(Finding(f"Storage ({name})", "CRITICAL", f"SMART status: {health}", "Drive is predicting imminent failure. Back up immediately.", score_impact=40.0))
        elif temp > 60:
            findings.append(Finding(f"Storage ({name})", "WARNING", f"Temp: {temp}C", "Drive is running hot, which reduces lifespan.", score_impact=10.0))
        else:
            findings.append(Finding(f"Storage ({name})", "OK", f"Health: {health}", "Drive reports healthy status.", score_impact=0.0))
            
    return findings