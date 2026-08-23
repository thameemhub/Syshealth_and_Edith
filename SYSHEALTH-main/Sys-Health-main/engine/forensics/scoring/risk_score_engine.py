def calculate(sii: float) -> str:
    if sii >= 75: return "HEALTHY"
    if sii >= 60: return "GOOD"
    if sii >= 45: return "CAUTION"
    if sii >= 25: return "HIGH RISK"
    return "AVOID"