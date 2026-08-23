import time
from engine.forensics import ForensicReport
from engine.forensics.scoring import sii_engine, authenticity_score, risk_score_engine

def build_report(findings, predictions, raw_data) -> ForensicReport:
    report = ForensicReport()
    report.timestamp = int(time.time() * 1000)
    report.findings = findings
    report.predictions = predictions
    report.raw_collections = raw_data
    
    report.sii_score = sii_engine.calculate_sii(findings)
    report.authenticity_score = authenticity_score.calculate()
    report.risk_tier = risk_score_engine.calculate(report.sii_score)
    
    report.verdict_headline = report.risk_tier
    report.verdict_summary = f"System scored {report.sii_score:.0f}/100. Status: {report.risk_tier}."
    
    return report