def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 8 — Fan & Cooling Audit
    Extract current RPM, thermal paste inference, and fan health.
    """
    info = {
        "current_rpm": 0,
        "fan_health_status": "UNKNOWN",
        "thermal_paste_status": "UNKNOWN",
        "paste_degradation_ratio": 1.0,
        "evidence_sources": []
    }

    if buffer:
        info["current_rpm"] = buffer.get_latest("fan_rpm") or 0
        cpu_temp = buffer.get_latest("cpu_temp") or 0
        cpu_load = buffer.get_latest("cpu_load") or 0
        
        info["evidence_sources"].append("HotBuffer.fan_rpm")
        
        # Fan health logic
        if cpu_load > 50 and info["current_rpm"] < 1500:
            info["fan_health_status"] = "WARNING - LOW RPM AT HIGH LOAD"
        elif info["current_rpm"] > 1000:
            info["fan_health_status"] = "OK"
            
        # Thermal paste inference
        if cpu_load > 0 and cpu_temp > 0:
            ratio = cpu_temp / cpu_load
            info["paste_degradation_ratio"] = round(ratio, 2)
            if ratio > 1.8:  # Heuristic threshold
                info["thermal_paste_status"] = "DEGRADED"
            else:
                info["thermal_paste_status"] = "OK"
                
    if db:
        # Check historical baseline if available
        baseline = db.get_baseline("fan_rpm")
        if baseline:
            info["evidence_sources"].append("DuckDB.baselines")

    return info
