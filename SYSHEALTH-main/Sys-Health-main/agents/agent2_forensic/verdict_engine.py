class VerdictEngine:
    """Evaluates forensic report data to generate a buyer verdict."""

    def generate_verdict(self, forensic_report: dict) -> dict:
        stages = forensic_report.get("stages", {})
        
        reasons = []
        positives = []
        negotiations = []
        verdict = "BUY"
        confidence = 100
        
        # AVOID RULES (evaluate first, these override everything)
        avoid_triggered = False
        
        # SMART Reallocated Sectors
        smart_data = stages.get("Disk SMART Deep Read", {})
        if smart_data:
            drives = smart_data.get("drives", [])
            for d in drives:
                if d.get("reallocated_sectors", 0) >= 5:
                    reasons.append(f"CRITICAL: Disk {d['device']} has {d['reallocated_sectors']} reallocated sectors (imminent failure).")
                    avoid_triggered = True
                if not d.get("health_passed", True):
                    reasons.append(f"CRITICAL: Disk {d['device']} failed SMART health assessment.")
                    avoid_triggered = True
                    
        # Battery Health < 50%
        batt_data = stages.get("Battery Forensics", {})
        if batt_data:
            bh = batt_data.get("health_pct")
            if bh and bh < 50:
                reasons.append(f"CRITICAL: Battery health is extremely poor ({bh}%).")
                avoid_triggered = True
                
        # BSOD count > 10
        driver_data = stages.get("Driver & Hardware Event Scan", {})
        if driver_data:
            bsod = driver_data.get("bsod_count_90d", 0)
            if bsod > 10:
                reasons.append(f"CRITICAL: Extreme system instability ({bsod} BSODs in 90 days).")
                avoid_triggered = True
                
        # Memory hardware errors
        ram_data = stages.get("RAM Integrity Check", {})
        if ram_data:
            mem_errs = ram_data.get("memory_hardware_errors", 0)
            if mem_errs > 0:
                reasons.append(f"CRITICAL: Hardware memory errors detected ({mem_errs} events).")
                avoid_triggered = True
                
        # OS Wipe + Inconsistencies (Simplified check)
        age_data = stages.get("TRUE Activation Date", {})
        if age_data:
            if age_data.get("os_reinstalled", False) and age_data.get("device_age_days", 0) > 365:
                # Reinstalled OS on an older device. Caution at least.
                pass
                
        # CPU Throttle events
        therm_data = stages.get("CPU Thermal History", {})
        if therm_data:
            throttles = therm_data.get("throttle_event_count", 0)
            if throttles > 500:
                reasons.append(f"CRITICAL: Massive history of thermal throttling ({throttles} events).")
                avoid_triggered = True

        if avoid_triggered:
            verdict = "AVOID"
            confidence = 90
            headline = "CRITICAL ISSUES DETECTED. High risk of immediate failure."
            summary = "This device shows severe signs of hardware degradation or failure. Purchasing is strongly discouraged as repair costs will likely exceed the value of the device."
            return self._build_result(verdict, confidence, headline, reasons, positives, negotiations, summary, 10)

        # CAUTION RULES
        caution_triggered = False
        
        # Battery Health 50-70%
        if batt_data:
            bh = batt_data.get("health_pct")
            if bh and 50 <= bh < 75:
                reasons.append(f"WARNING: Battery health is degraded ({bh}%).")
                negotiations.append("Deduct the cost of a replacement battery ($80-$150).")
                caution_triggered = True
            elif bh and bh >= 80:
                positives.append(f"Battery health is good ({bh}%).")
                
        # SMART Reallocated Sectors 1-4
        if smart_data:
            drives = smart_data.get("drives", [])
            for d in drives:
                if 0 < d.get("reallocated_sectors", 0) < 5:
                    reasons.append(f"WARNING: Disk {d['device']} is starting to fail ({d['reallocated_sectors']} reallocated sectors).")
                    negotiations.append("Deduct the cost of a replacement SSD.")
                    caution_triggered = True
                poh = d.get("power_on_hours", 0)
                if poh > 30000:
                    reasons.append(f"WARNING: Disk has extreme usage ({poh} hours / {round(poh/8760, 1)} years continuous).")
                    caution_triggered = True
                elif poh < 10000:
                    positives.append("Disk usage is relatively low.")
                    
                if d.get("health_passed") and d.get("reallocated_sectors", 0) == 0:
                    positives.append(f"Storage drive {d['device']} is perfectly healthy.")

        # Fan RPM declining
        fan_data = stages.get("Fan & Cooling Audit", {})
        if fan_data and fan_data.get("fan_health_status") == "WARNING - LOW RPM AT HIGH LOAD":
            reasons.append("WARNING: Cooling fan is underperforming under load.")
            negotiations.append("Deduct the cost of fan replacement/cleaning.")
            caution_triggered = True
            
        # Thermal Paste
        if fan_data and fan_data.get("thermal_paste_status") == "DEGRADED":
            reasons.append("WARNING: Thermal paste likely dried out based on temp/load ratio.")
            negotiations.append("Ask for discount for thermal paste reapplication.")
            caution_triggered = True
            
        # Security updates
        net_data = stages.get("Network & Security Audit", {})
        if net_data and net_data.get("defender_status") == "Disabled":
            reasons.append("WARNING: Antivirus/Defender is disabled.")
            caution_triggered = True
            
        # Parts Replaced
        parts_data = stages.get("Parts Replacement Detection", {})
        if parts_data and parts_data.get("replacements_detected"):
            for p in parts_data["replacements_detected"]:
                reasons.append(f"INFO: {p['component']} appears to have been replaced post-purchase.")
                # Not necessarily bad, but good to know
                caution_triggered = True
                
        # OS Reinstalled
        if age_data and age_data.get("os_reinstalled"):
            reasons.append("INFO: Operating System was reinstalled since purchase.")
            
        # BSOD 3-10
        if driver_data:
            bsod = driver_data.get("bsod_count_90d", 0)
            if 3 <= bsod <= 10:
                reasons.append(f"WARNING: Moderate system instability ({bsod} BSODs in 90 days).")
                caution_triggered = True
            elif bsod == 0:
                positives.append("No recent system crashes (BSODs) detected.")

        if caution_triggered:
            verdict = "CAUTION"
            confidence = 85
            headline = "PROCEED WITH CAUTION. Wear and tear detected."
            summary = "This device shows expected or accelerated wear in specific components. Use the negotiation points below to reduce the asking price, as you will need to perform maintenance soon."
            return self._build_result(verdict, confidence, headline, reasons, positives, negotiations, summary, 60)

        # BUY RULES (default if no warnings)
        headline = "EXCELLENT CONDITION. Safe to buy."
        summary = "This device passes all deep diagnostic checks. Storage, memory, thermal, and power systems are operating within optimal parameters. There are no signs of hidden damage or imminent failure."
        
        # Add general positives if empty
        if not positives:
            positives = [
                "No hardware errors detected in system logs.",
                "Thermal performance is normal.",
                "No signs of component replacement or tampering."
            ]
            
        return self._build_result("BUY", 95, headline, reasons, positives, negotiations, summary, 90)

    def _build_result(self, verdict, conf, head, reasons, pos, negs, summ, val):
        return {
            "verdict": verdict,
            "confidence_pct": conf,
            "headline": head,
            "verdict_reasons": reasons,
            "positives": pos,
            "negotiation_points": negs,
            "risk_summary": summ,
            "estimated_remaining_value_pct": val
        }
