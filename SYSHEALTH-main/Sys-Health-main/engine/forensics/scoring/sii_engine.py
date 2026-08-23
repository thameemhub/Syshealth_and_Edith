from typing import List
from engine.forensics import Finding

def calculate_sii(findings: List[Finding]) -> float:
    base = 100.0
    for f in findings:
        base -= f.score_impact
    return max(0.0, base)