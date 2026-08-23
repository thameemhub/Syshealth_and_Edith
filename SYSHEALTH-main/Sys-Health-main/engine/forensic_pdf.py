import os
import time
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

class ForensicPDFReport:
    """
    Generates a professional PDF report from a DeepScanReport.
    """
    def generate(self, report, filepath):
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontName='Times-Bold', fontSize=24, textColor=colors.HexColor('#4A2D9C'))
        h2_style = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Times-Bold', textColor=colors.HexColor('#F5B942'))
        normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontName='Times-Roman', fontSize=12)
        
        elements = []
        
        # Header
        brand = report.device_identity.get("brand", report.device_identity.get("manufacturer", "Generic")).upper()
        elements.append(Paragraph(f"SysHealth : detected device brand: {brand}", title_style))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
        elements.append(Spacer(1, 24))
        
        # Verdict
        elements.append(Paragraph("Overall Verdict", h2_style))
        v_color = '#10B981' if report.sii_score >= 75 else ('#F59E0B' if report.sii_score >= 50 else '#EF4444')
        verdict_style = ParagraphStyle('Verdict', parent=normal_style, textColor=colors.HexColor(v_color), fontSize=14, fontName='Times-Bold')
        elements.append(Paragraph(f"Score: {report.sii_score:.1f}/100 - {report.verdict}", verdict_style))
        elements.append(Paragraph(report.buyer_recommendation, normal_style))
        elements.append(Spacer(1, 24))
        
        # System Identity
        elements.append(Paragraph("System Identity", h2_style))
        ident_data = [
            ["Manufacturer", report.device_identity.get("manufacturer", "Unknown")],
            ["OS", report.device_identity.get("os", "Unknown")],
            ["CPU", report.device_identity.get("cpu", "Unknown")],
            ["RAM (GB)", str(report.device_identity.get("ram_gb", 0))],
            ["GPU", report.device_identity.get("gpu", "Unknown")]
        ]
        t = Table(ident_data, colWidths=[150, 300])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F3F4F6')),
            ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('FONTNAME', (0,0), (-1,-1), 'Times-Roman'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#D1D5DB'))
        ]))
        elements.append(t)
        elements.append(Spacer(1, 24))
        
        # Components summary
        elements.append(Paragraph("Hardware Diagnostics", h2_style))
        diag_data = [
            ["Component", "Status / Value"],
            ["CPU Temp", f"{report.thermal_summary.get('current_temp', 'N/A')} °C"],
            ["RAM Usage", f"{report.ram_check.get('percent', 'N/A')} %"],
            ["Disk Health", f"{report.disk_health.get('health_pct', 100) if isinstance(report.disk_health, dict) else 100} %"],
            ["Battery Health", f"{report.battery_report.get('health_pct', 'N/A') if isinstance(report.battery_report, dict) else 'N/A'} %"]
        ]
        t2 = Table(diag_data, colWidths=[150, 300])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4A2D9C')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('FONTNAME', (0,0), (-1,0), 'Times-Bold'),
            ('FONTNAME', (0,1), (-1,-1), 'Times-Roman'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#D1D5DB'))
        ]))
        elements.append(t2)
        
        doc.build(elements)
        return True
