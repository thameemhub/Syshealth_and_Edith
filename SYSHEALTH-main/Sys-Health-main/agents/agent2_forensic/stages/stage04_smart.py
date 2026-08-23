import sys
import os
import subprocess
import json
from pathlib import Path

def get_smartctl_path():
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable)))
    else:
        base = Path(__file__).parent.parent.parent.parent.parent / "bin"
    
    if sys.platform == "win32":
        path = base / "smartctl.exe"
        return str(path) if path.exists() else "smartctl"
    else:
        path = base / "smartctl"
        return str(path) if path.exists() else "smartctl"

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 4 — Disk SMART Deep Read
    Extracts detailed SMART data using smartctl.
    """
    info = {
        "model": "N/A",
        "status": "N/A",
        "temperature": "N/A",
        "life_pct": "N/A",
        "power_on_hours": "N/A",
        "power_on_days": "N/A",
        "reallocated_sectors": "N/A",
        "disk_type": "N/A"
    }

    try:
        smartctl_path = get_smartctl_path()
        run_kwargs = {}
        if sys.platform == "win32":
            run_kwargs["creationflags"] = 0x08000000
        
        scan_result = subprocess.run(
            [smartctl_path, "--scan", "-j"],
            capture_output=True, text=True, timeout=15, **run_kwargs
        )
        
        if not scan_result.stdout.strip():
            return info
            
        try:
            drives = json.loads(scan_result.stdout).get("devices", [])
        except Exception:
            drives = []

        if not drives:
            return info

        drive = drives[0]
        device_path = drive["name"]

        result = subprocess.run(
            [smartctl_path, "-a", "-j", device_path],
            capture_output=True, text=True, timeout=15, **run_kwargs
        )
        
        try:
            data = json.loads(result.stdout)
        except Exception:
            return info

        info["model"] = data.get("model_name", "N/A")
        if info["model"] == "N/A":
            info["model"] = data.get("model_family", "N/A")
        
        disk_type = data.get("device", {}).get("type", "")
        info["disk_type"] = "NVMe" if "nvme" in disk_type.lower() else ("HDD" if "hdd" in disk_type.lower() else "SSD")

        smart_passed = data.get("smart_status", {}).get("passed", None)
        if smart_passed is True:
            info["status"] = "PASSED"
        elif smart_passed is False:
            info["status"] = "FAILED"
        else:
            info["status"] = "Not Supported"

        temp = data.get("temperature", {}).get("current", None)
        if temp is None:
            for attr in data.get("ata_smart_attributes", {}).get("table", []):
                if attr.get("id") in [190, 194]:
                    val = attr.get("raw", {}).get("value")
                    if val is not None:
                        temp = val
                    break
        info["temperature"] = temp if temp is not None else "N/A"

        life_remaining = None
        for attr in data.get("ata_smart_attributes", {}).get("table", []):
            if attr.get("id") in [231, 177, 173, 202]:
                val = attr.get("value")
                if val is not None:
                    life_remaining = val
                break
                
        nvme_used = data.get("nvme_smart_health_information_log", {}).get("percentage_used", None)
        if nvme_used is not None:
            life_remaining = 100 - nvme_used

        if life_remaining is None and "hdd" in disk_type.lower():
            info["life_pct"] = "N/A - HDD"
        else:
            info["life_pct"] = life_remaining if life_remaining is not None else "N/A"

        power_on_hours = data.get("power_on_time", {}).get("hours", None)
        if power_on_hours is not None:
            info["power_on_hours"] = power_on_hours
            info["power_on_days"] = round(power_on_hours / 24, 1)

        for attr in data.get("ata_smart_attributes", {}).get("table", []):
            if attr.get("id") == 5:
                info["reallocated_sectors"] = attr.get("raw", {}).get("value", "N/A")
                break

    except Exception as e:
        print(f"[DeepScan] Failed to extract SMART data: {e}")
        
    return info
