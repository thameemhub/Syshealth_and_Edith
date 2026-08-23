import sys
import platform
import subprocess
import os
import xml.etree.ElementTree as ET
from pathlib import Path
import tempfile

def extract_battery():
    info = {
        "design_capacity": 0,
        "full_charge_capacity": 0,
        "health_pct": 0,
        "cycle_count": "N/A",
        "battery_status": "N/A",
        "chemistry": "N/A",
        "manufacturer": "N/A",
        "evidence_sources": ["Custom Battery Extractor"]
    }
    try:
        if sys.platform == "win32":
            temp_dir = tempfile.gettempdir()
            report_path = os.path.join(temp_dir, "syshealth_battery_report.xml")
            subprocess.run(["powercfg", "/batteryreport", "/output", str(report_path), "/xml"], capture_output=True, timeout=15, creationflags=0x08000000)
            if os.path.exists(report_path):
                tree = ET.parse(report_path)
                root = tree.getroot()
                ns = {"b": "http://schemas.microsoft.com/battery/2012"}
                dc = root.find(".//b:DesignCapacity", ns)
                fc = root.find(".//b:FullChargeCapacity", ns)
                cc = root.find(".//b:CycleCount", ns)
                if dc is not None and dc.text:
                    info["design_capacity"] = int(dc.text)
                if fc is not None and fc.text:
                    info["full_charge_capacity"] = int(fc.text)
                if cc is not None and cc.text:
                    info["cycle_count"] = int(cc.text)
                os.remove(report_path)
        elif sys.platform.startswith("linux"):
            base = Path("/sys/class/power_supply/")
            bat_dir = None
            if base.exists():
                for p in base.iterdir():
                    if p.name.startswith("BAT"):
                        bat_dir = p
                        break
            if bat_dir:
                dc_path = bat_dir / "charge_full_design"
                if not dc_path.exists(): dc_path = bat_dir / "energy_full_design"
                if dc_path.exists(): info["design_capacity"] = int(dc_path.read_text().strip()) // 1000

                fc_path = bat_dir / "charge_full"
                if not fc_path.exists(): fc_path = bat_dir / "energy_full"
                if fc_path.exists(): info["full_charge_capacity"] = int(fc_path.read_text().strip()) // 1000

                cc_path = bat_dir / "cycle_count"
                if cc_path.exists(): info["cycle_count"] = int(cc_path.read_text().strip())
        elif sys.platform == "darwin":
            r = subprocess.run(["ioreg", "-l", "-w0", "-n", "AppleSmartBattery"], capture_output=True, text=True, timeout=15)
            for line in r.stdout.splitlines():
                if '"DesignCapacity"' in line: info["design_capacity"] = int(line.split("=")[1].strip())
                elif '"MaxCapacity"' in line: info["full_charge_capacity"] = int(line.split("=")[1].strip())
                elif '"CycleCount"' in line: info["cycle_count"] = int(line.split("=")[1].strip())

        if isinstance(info["design_capacity"], int) and info["design_capacity"] > 0:
            info["health_pct"] = round((info["full_charge_capacity"] / info["design_capacity"]) * 100, 1)
        
        # Rule: Never show 0 for capacity values
        if info["design_capacity"] == 0:
            info["design_capacity"] = "N/A"
            info["full_charge_capacity"] = "N/A"
            info["health_pct"] = "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract battery: {e}")
        info["design_capacity"] = "N/A"
        info["full_charge_capacity"] = "N/A"
        info["health_pct"] = "N/A"
    return info

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 3 — Battery Forensics
    Extract battery health, cycle count, and manufacture date via powercfg /batteryreport.
    """
    return extract_battery()
