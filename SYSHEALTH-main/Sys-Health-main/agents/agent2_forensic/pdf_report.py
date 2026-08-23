import os
from datetime import datetime

class ForensicPDFReport:
    """Generates a professional, high-fidelity PDF report from forensic data using reportlab."""

    def generate(self, forensic_report: dict, output_path: str) -> bool:
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib import colors
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
        except ImportError as e:
            print(f"[ForensicPDF] reportlab not installed or error: {e}")
            return False

        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # Use 54pt (0.75 in) margins for a modern corporate look
            doc = SimpleDocTemplate(output_path, pagesize=letter,
                                    rightMargin=54, leftMargin=54,
                                    topMargin=54, bottomMargin=54)
            
            styles = getSampleStyleSheet()
            
            # Centralized Premium typography tokens
            styles.add(ParagraphStyle(
                name='CenterTitle',
                fontName='Helvetica-Bold',
                alignment=1,
                fontSize=26,
                spaceAfter=15,
                textColor=colors.HexColor('#0F172A')
            ))
            styles.add(ParagraphStyle(
                name='Subtitle',
                fontName='Helvetica',
                alignment=1,
                fontSize=12,
                spaceAfter=15,
                textColor=colors.HexColor('#475569')
            ))
            styles.add(ParagraphStyle(
                name='Heading1Custom',
                fontName='Helvetica-Bold',
                fontSize=15,
                spaceAfter=10,
                spaceBefore=18,
                textColor=colors.HexColor('#0F172A')
            ))
            styles.add(ParagraphStyle(
                name='NormalCustom',
                fontName='Helvetica',
                fontSize=9.5,
                leading=14,
                textColor=colors.HexColor('#334155')
            ))
            styles.add(ParagraphStyle(
                name='TableText',
                fontName='Helvetica',
                fontSize=9,
                leading=12,
                textColor=colors.HexColor('#334155')
            ))
            styles.add(ParagraphStyle(
                name='TableTextBold',
                fontName='Helvetica-Bold',
                fontSize=9,
                leading=12,
                textColor=colors.HexColor('#0F172A')
            ))
            styles.add(ParagraphStyle(
                name='TableHeader',
                fontName='Helvetica-Bold',
                fontSize=9.5,
                leading=12,
                textColor=colors.white
            ))
            
            # Premium HSL-curated color mapping for verdicts
            v_colors = {
                "BUY": colors.HexColor('#10B981'),      # Vibrant Emerald Green
                "CAUTION": colors.HexColor('#F59E0B'),  # Warm Amber Yellow
                "AVOID": colors.HexColor('#EF4444')     # Premium Rose Red
            }
            
            story = []
            
            # --- COVER PAGE ---
            verdict_data = forensic_report.get("verdict", {})
            v_text = verdict_data.get("verdict", "UNKNOWN")
            v_color = v_colors.get(v_text, colors.gray)
            
            device_id = "Unknown Device"
            stages = forensic_report.get("stages", {})
            id_data = stages.get("System Identity", {})
            if id_data:
                device_id = id_data.get("cpu_model", "Unknown Device")
                
            story.append(Spacer(1, 40))
            story.append(Paragraph("SYSHEALTH+ FORENSIC REPORT", styles['Subtitle']))
            story.append(Paragraph("Enterprise System Health Audit", styles['CenterTitle']))
            story.append(Paragraph(f"Analysis for: {device_id}", styles['Subtitle']))
            story.append(Paragraph(f"Reference ID: {datetime.now().strftime('%Y%m%d-%H%M')}", styles['Subtitle']))
            
            story.append(Spacer(1, 30))
            
            # Verdict Box (Premium Centered Design)
            v_style = ParagraphStyle(name='VerdictBox', alignment=1, fontSize=24, fontName='Helvetica-Bold', textColor=colors.white)
            v_box = Table([[Paragraph(f"OVERALL AUDIT VERDICT: {v_text}", v_style)]], colWidths=[460], rowHeights=[60])
            v_box.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), v_color),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
                ('TOPPADDING', (0, 0), (-1, -1), 15),
            ]))
            story.append(v_box)
            
            story.append(Spacer(1, 30))
            story.append(Paragraph(verdict_data.get("headline", ""), ParagraphStyle(name='C', alignment=1, fontSize=16, fontName='Helvetica-Bold', textColor=colors.HexColor('#1E293B'))))
            story.append(Spacer(1, 10))
            story.append(Paragraph(f"Reliability Index: {forensic_report.get('sii_score', 0)}/100", ParagraphStyle(name='C2', alignment=1, fontSize=13, fontName='Helvetica-Bold', textColor=colors.HexColor('#475569'))))
            
            story.append(PageBreak())
            
            # --- EXECUTIVE SUMMARY ---
            story.append(Paragraph("1. Executive Summary", styles['Heading1Custom']))
            story.append(Paragraph(verdict_data.get("risk_summary", "No summary provided."), styles['NormalCustom']))
            
            summary_data = []
            if verdict_data.get("verdict_reasons"):
                for reason in verdict_data["verdict_reasons"]:
                    summary_data.append([Paragraph(f"• {reason}", styles['NormalCustom'])])
            
            if summary_data:
                st = Table(summary_data, colWidths=[480])
                st.setStyle(TableStyle([
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                story.append(Spacer(1, 10))
                story.append(Paragraph("Key Findings & Remediation Steps:", ParagraphStyle(name='SubH', fontName='Helvetica-Bold', fontSize=10.5, spaceAfter=8, textColor=colors.HexColor('#0F172A'))))
                story.append(st)

            story.append(Spacer(1, 15))
            
            # --- HARDWARE IDENTITY ---
            story.append(Paragraph("2. Hardware Identity & Telemetry", styles['Heading1Custom']))
            
            # Function to safely wrap cells in Paragraph to guarantee wrap & avoid clipping
            def wrap_p(txt, bold=False):
                style = styles['TableTextBold'] if bold else styles['TableText']
                return Paragraph(str(txt), style)

            def wrap_h(txt):
                return Paragraph(str(txt), styles['TableHeader'])
            
            data = [
                [wrap_h("Component"), wrap_h("Detected Specification")],
                [wrap_p("Processor (CPU)", True), wrap_p(id_data.get("cpu_model", "N/A"))],
                [wrap_p("Memory (RAM)", True), wrap_p(f"{id_data.get('ram_total_gb', 'N/A')} GB")],
                [wrap_p("Graphics (GPU)", True), wrap_p(id_data.get("gpu_model", "N/A"))],
                [wrap_p("Motherboard", True), wrap_p(f"{id_data.get('motherboard_manufacturer', 'N/A')} {id_data.get('motherboard_model', '')}")],
                [wrap_p("BIOS Version", True), wrap_p(f"{id_data.get('bios_vendor', 'N/A')} {id_data.get('bios_version', '')}")],
                [wrap_p("BIOS Date", True), wrap_p(id_data.get("bios_release_date", "N/A"))],
                [wrap_p("Operating System", True), wrap_p(f"{id_data.get('os_name', 'N/A')} ({id_data.get('os_version', '')})")],
                [wrap_p("Chassis Type", True), wrap_p(id_data.get("chassis_type", "N/A"))]
            ]
            
            t = Table(data, colWidths=[140, 340])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E293B')), # Premium Dark Slate Header
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F8FAFC'), colors.HexColor('#F1F5F9')]), # Sleek alternating row fills
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ]))
            story.append(t)
            
            story.append(PageBreak())
            
            # --- DEVICE HISTORY ---
            story.append(Paragraph("3. Lifecycle & Age Verification", styles['Heading1Custom']))
            age_data = stages.get("TRUE Activation Date", {})
            
            age_table = [
                [wrap_h("Metric"), wrap_h("Value"), wrap_h("Status")],
                [wrap_p("Original BIOS Date", True), wrap_p(age_data.get("bios_date", "N/A")), wrap_p("Hardware Origin")],
                [wrap_p("OS Installation", True), wrap_p(age_data.get("os_install_date", "N/A")), wrap_p("Software Origin")],
                [wrap_p("Estimated Total Age", True), wrap_p(f"{age_data.get('device_age_days', 0)} Days"), wrap_p("Cumulative")],
                [wrap_p("Usage Since Install", True), wrap_p(f"{age_data.get('usage_age_days', 0)} Days"), wrap_p("Active State")]
            ]
            
            t2 = Table(age_table, colWidths=[150, 160, 170])
            t2.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334155')),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F8FAFC'), colors.HexColor('#F1F5F9')]),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ]))
            story.append(t2)
            
            story.append(Spacer(1, 15))
            
            # --- COMPONENT HEALTH ---
            story.append(Paragraph("4. Component Health Deep Dive", styles['Heading1Custom']))
            
            # Battery Section
            bat_data = stages.get("Battery Forensics", {})
            if bat_data:
                story.append(Paragraph("Battery Health Audit:", ParagraphStyle(name='SubH2', fontName='Helvetica-Bold', fontSize=10.5, spaceAfter=6, textColor=colors.HexColor('#0F172A'))))
                b_info = [
                    [wrap_h("Metric"), wrap_h("Value")],
                    [wrap_p("Design Capacity", True), wrap_p(f"{bat_data.get('design_capacity', 0)} mWh")],
                    [wrap_p("Full Charge Capacity", True), wrap_p(f"{bat_data.get('full_charge_capacity', 0)} mWh")],
                    [wrap_p("Health Percentage", True), wrap_p(f"{bat_data.get('health_pct', 0)}%")],
                    [wrap_p("Cycle Count", True), wrap_p(str(bat_data.get('cycle_count', 'N/A')))]
                ]
                tb = Table(b_info, colWidths=[200, 280])
                tb.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#475569')),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F8FAFC'), colors.HexColor('#F1F5F9')]),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ]))
                story.append(tb)
                story.append(Spacer(1, 15))

            # Disk Section
            disk_data = stages.get("Disk SMART Deep Read", {})
            if disk_data:
                story.append(Paragraph("Storage & SMART Analysis:", ParagraphStyle(name='SubH3', fontName='Helvetica-Bold', fontSize=10.5, spaceAfter=6, textColor=colors.HexColor('#0F172A'))))
                d_info = [
                    [wrap_h("Attribute"), wrap_h("Status / Value")],
                    [wrap_p("Primary Disk Model", True), wrap_p(disk_data.get("model", "N/A"))],
                    [wrap_p("SMART Status", True), wrap_p(disk_data.get("status", "N/A"))],
                    [wrap_p("Temperature", True), wrap_p(f"{disk_data.get('temperature', 'N/A')} °C")],
                    [wrap_p("Life Remaining", True), wrap_p(f"{disk_data.get('life_pct', 'N/A')}%")]
                ]
                td = Table(d_info, colWidths=[200, 280])
                td.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#475569')),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F8FAFC'), colors.HexColor('#F1F5F9')]),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ]))
                story.append(td)
            
            story.append(Spacer(1, 30))
            story.append(Paragraph("— END OF FORENSIC AUDIT REPORT —", ParagraphStyle(name='FooterLine', alignment=1, fontSize=9, fontName='Helvetica-Bold', textColor=colors.HexColor('#94A3B8'))))
            
            # Add premium custom footer to all pages
            def add_footer(canvas, doc):
                canvas.saveState()
                canvas.setFont('Helvetica', 8)
                canvas.setFillColor(colors.HexColor('#64748B'))
                canvas.drawString(54, 30, f"SysHealth+ v4.0 Enterprise Forensic Report | {datetime.now().strftime('%Y-%m-%d %H:%M')}")
                canvas.drawString(54, 20, "CONFIDENTIAL - Generated locally. No data has been transmitted externally.")
                canvas.drawRightString(558, 30, f"Page {doc.page}")
                canvas.restoreState()
                
            # Build PDF
            doc.build(story, onFirstPage=add_footer, onLaterPages=add_footer)
            return True
            
        except Exception as e:
            import traceback
            print(f"[ForensicPDF] Generation error: {e}")
            traceback.print_exc()
            return False
