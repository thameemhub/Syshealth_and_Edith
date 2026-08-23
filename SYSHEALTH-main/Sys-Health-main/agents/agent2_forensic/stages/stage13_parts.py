import subprocess
import os
from datetime import datetime

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 13 — Parts Replacement Detection
    Cross-reference hardware driver installation dates vs OS install date.
    """
    info = {
        "replacements_detected": [],
        "evidence_sources": []
    }

    if os.name != "nt":
        return info

    try:
        # We need the OS install date from Stage 2. We'll pass it via kwargs or fetch from DB.
        # For standalone execution, we'll try to approximate it again.
        os_install_date = None
        try:
            win_dir = os.environ.get("windir", "C:\\Windows")
            ctime = os.path.getctime(win_dir)
            os_install_date = datetime.fromtimestamp(ctime)
        except Exception:
            pass

        if not os_install_date:
            return info

        # Get signed drivers via WMI or driverquery
        cmd = 'driverquery /v /fo csv'
        res = subprocess.run(cmd, capture_output=True, text=True, shell=True, timeout=10, creationflags=0x08000000)
        
        info["evidence_sources"].append("driverquery")
        
        # Parse CSV
        lines = res.stdout.splitlines()
        if len(lines) > 1:
            headers = [h.strip().strip('"') for h in lines[0].split(',')]
            
            date_idx = -1
            name_idx = -1
            desc_idx = -1
            
            for i, h in enumerate(headers):
                if "Date" in h: date_idx = i
                if "Device Name" in h or "Module Name" in h: name_idx = i
                if "Description" in h: desc_idx = i
                
            if date_idx >= 0 and desc_idx >= 0:
                for line in lines[1:]:
                    parts = [p.strip().strip('"') for p in line.split(',')]
                    if len(parts) > max(date_idx, desc_idx):
                        date_str = parts[date_idx]
                        desc = parts[desc_idx]
                        
                        # Parse date (format varies heavily by locale, so this is heuristic)
                        try:
                            # Try simple formats: MM/DD/YYYY HH:MM:SS AM
                            dt_part = date_str.split()[0]
                            if "/" in dt_part:
                                m, d, y = dt_part.split("/")
                                driver_dt = datetime(int(y), int(m), int(d))
                                
                                diff_days = (driver_dt - os_install_date).days
                                
                                if diff_days > 90:
                                    cat = "Unknown"
                                    if "battery" in desc.lower() or "acpi" in desc.lower(): cat = "Battery/Power"
                                    elif "nvme" in desc.lower() or "storahci" in desc.lower(): cat = "Disk Controller"
                                    elif "wifi" in desc.lower() or "net" in desc.lower() or "wlan" in desc.lower(): cat = "Network"
                                    
                                    if cat != "Unknown":
                                        confidence = "CONFIRMED" if diff_days > 180 else "PROBABLE"
                                        info["replacements_detected"].append({
                                            "component": cat,
                                            "confidence": confidence,
                                            "evidence": f"Driver '{desc}' installed {driver_dt.strftime('%Y-%m-%d')}, OS installed {os_install_date.strftime('%Y-%m-%d')}. Gap: {diff_days} days.",
                                            "source": "driverquery"
                                        })
                        except Exception:
                            pass
                            
    except Exception:
        pass

    return info
