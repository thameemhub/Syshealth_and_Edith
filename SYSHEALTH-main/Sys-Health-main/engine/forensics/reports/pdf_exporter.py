import json
import time

def export_report(report, path: str):
    # Dummy exporter that dumps JSON to file for now
    try:
        data = {
            "sii": report.sii_score,
            "verdict": report.risk_tier,
            "timestamp": report.timestamp,
            "findings": len(report.findings)
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except:
        pass