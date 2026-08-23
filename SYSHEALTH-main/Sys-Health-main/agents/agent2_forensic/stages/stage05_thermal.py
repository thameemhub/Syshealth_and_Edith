import platform
import subprocess

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 5 — CPU Thermal History
    Extract current temp, throttle events, and stress hours.
    """
    info = {
        "current_temp": 0,
        "max_recorded_temp": 0,
        "thermal_stress_hours": 0,
        "throttle_event_count": 0,
        "evidence_sources": []
    }

    # Live data from buffer
    if buffer:
        info["current_temp"] = buffer.get_latest("cpu_temp") or 0
        info["evidence_sources"].append("HotBuffer.cpu_temp")

    # Historical data from DB
    if db:
        try:
            info["thermal_stress_hours"] = db.query_thermal_stress_hours(80.0)
            # Find max temp in sensor stream
            query = "SELECT MAX(value) FROM sensor_stream WHERE param = 'cpu_temp'"
            con = db._conn(db._sensor_path)
            try:
                res = con.execute(query).fetchone()
                if res and res[0]:
                    info["max_recorded_temp"] = res[0]
            finally:
                con.close()
            info["evidence_sources"].append("DuckDB.sensor_stream")
        except Exception:
            pass

    # OS Event Logs for throttling
    if platform.system() == "Windows":
        try:
            # Event ID 37 (Kernel-Processor-Power) indicates thermal throttling
            cmd = 'wevtutil qe System /q:"*[System[EventID=37]]" /c:100 /f:text'
            result = subprocess.run(cmd, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
            
            # Count the number of events returned
            count = result.stdout.count("Event ID: 37")
            info["throttle_event_count"] = count
            info["evidence_sources"].append("wevtutil:EventID=37")
        except Exception:
            pass

    return info
