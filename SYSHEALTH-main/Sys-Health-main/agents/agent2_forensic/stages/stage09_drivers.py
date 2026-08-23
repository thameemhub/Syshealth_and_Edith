import os
import subprocess

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 9 — Driver & Hardware Event Scan
    Extracts BSODs, USB anomalies, display driver crashes.
    """
    info = {
        "bsod_count_90d": 0,
        "usb_anomaly_count": 0,
        "display_driver_restarts": 0,
        "unexpected_shutdowns": 0,
        "last_unexpected_shutdown": None,
        "evidence_sources": []
    }

    if os.name != "nt":
        return info

    try:
        # BSODs via WMI Win32_ReliabilityRecords (requires admin usually, so fallback to event log)
        cmd_bsod = 'wevtutil qe System /q:"*[System[Provider[@Name=\'Microsoft-Windows-WER-SystemErrorReporting\'] and (EventID=1001)]]" /c:50 /f:text'
        res_bsod = subprocess.run(cmd_bsod, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
        info["bsod_count_90d"] = res_bsod.stdout.count("Event ID: 1001")
        if info["bsod_count_90d"] > 0:
            info["evidence_sources"].append("wevtutil:WER:1001")

        # USB connect/disconnect issues (Event ID 20001 / 20003 usually DriverFrameworks-UserMode)
        cmd_usb = 'wevtutil qe System /q:"*[System[(EventID=20001 or EventID=20003)]]" /c:50 /f:text'
        res_usb = subprocess.run(cmd_usb, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
        info["usb_anomaly_count"] = res_usb.stdout.count("Event ID:")
        if info["usb_anomaly_count"] > 0:
            info["evidence_sources"].append("wevtutil:USB:20001/20003")

        # Display driver restarts (Event ID 4101)
        cmd_disp = 'wevtutil qe System /q:"*[System[Provider[@Name=\'Display\'] and (EventID=4101)]]" /c:50 /f:text'
        res_disp = subprocess.run(cmd_disp, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
        info["display_driver_restarts"] = res_disp.stdout.count("Event ID: 4101")
        if info["display_driver_restarts"] > 0:
            info["evidence_sources"].append("wevtutil:Display:4101")
            
        # Unexpected Shutdowns (Event ID 41 Kernel-Power)
        cmd_power = 'wevtutil qe System /q:"*[System[Provider[@Name=\'Microsoft-Windows-Kernel-Power\'] and (EventID=41)]]" /rd:true /c:10 /f:text'
        res_power = subprocess.run(cmd_power, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
        info["unexpected_shutdowns"] = res_power.stdout.count("Event ID: 41")
        
        for line in res_power.stdout.splitlines():
            if line.strip().startswith("Date:"):
                info["last_unexpected_shutdown"] = line.split("Date:")[1].strip()
                break
                
        if info["unexpected_shutdowns"] > 0:
            info["evidence_sources"].append("wevtutil:Kernel-Power:41")

    except Exception:
        pass

    return info
