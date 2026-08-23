import logging
from typing import Dict, Any, List
from engine.forensics import Finding

logger = logging.getLogger(__name__)

def analyze(data: Dict[str, Any]) -> List[Finding]:
    findings = []
    if not data: return findings
    
    cpu_temp = data.get('cpu_temp', 0)
    if cpu_temp > 90:
        findings.append(Finding("Thermals", "CRITICAL", f"CPU Temp: {cpu_temp}C", "System is critically overheating.", score_impact=25.0))
    elif cpu_temp > 80:
        findings.append(Finding("Thermals", "WARNING", f"CPU Temp: {cpu_temp}C", "System is running hot.", score_impact=5.0))
    else:
        findings.append(Finding("Thermals", "OK", f"CPU Temp: {cpu_temp}C", "Temperatures are normal.", score_impact=0.0))
        
    return findings