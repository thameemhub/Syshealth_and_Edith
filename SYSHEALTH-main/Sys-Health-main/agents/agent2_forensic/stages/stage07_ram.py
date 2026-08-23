import psutil
import os
import subprocess

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 7 — RAM Integrity Check
    Extract total RAM, DIMM configuration, and memory hardware errors.
    """
    info = {
        "total_gb": 0,
        "used_gb": 0,
        "available_gb": 0,
        "dimms": [],
        "memory_hardware_errors": 0,
        "mismatched_dimms": False,
        "evidence_sources": []
    }

    vm = psutil.virtual_memory()
    info["total_gb"] = round(vm.total / (1024**3), 2)
    info["used_gb"] = round(vm.used / (1024**3), 2)
    info["available_gb"] = round(vm.available / (1024**3), 2)
    info["evidence_sources"].append("psutil.virtual_memory")

    # WMI for per-DIMM info on Windows
    if os.name == "nt":
        try:
            import wmi
            w = wmi.WMI()
            dimms = []
            speeds = set()
            sizes = set()
            
            for mem in w.Win32_PhysicalMemory():
                capacity_gb = round(int(mem.Capacity) / (1024**3), 2) if mem.Capacity else 0
                speed = mem.Speed or 0
                
                dimm_info = {
                    "capacity_gb": capacity_gb,
                    "speed_mhz": speed,
                    "manufacturer": mem.Manufacturer or "Unknown",
                    "part_number": mem.PartNumber.strip() if mem.PartNumber else "Unknown",
                    "device_locator": mem.DeviceLocator or "Unknown"
                }
                dimms.append(dimm_info)
                speeds.add(speed)
                sizes.add(capacity_gb)
                
            info["dimms"] = dimms
            info["evidence_sources"].append("WMI:Win32_PhysicalMemory")
            
            # Check for mismatches
            if len(speeds) > 1 or len(sizes) > 1:
                info["mismatched_dimms"] = True
                
            # Check for memory errors in Event Log
            cmd = 'wevtutil qe System /q:"*[System[Provider[@Name=\'Microsoft-Windows-WER-SystemErrorReporting\'] and (EventID=1001)]]" /c:10 /f:text'
            result = subprocess.run(cmd, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
            
            # Simple heuristic: WER events often relate to memory corruption / BSOD
            # A true hardware memory error is WHEA-Logger Event ID 47
            whea_cmd = 'wevtutil qe System /q:"*[System[Provider[@Name=\'Microsoft-Windows-WHEA-Logger\'] and (EventID=47)]]" /c:10 /f:text'
            whea_res = subprocess.run(whea_cmd, capture_output=True, text=True, shell=True, timeout=5, creationflags=0x08000000)
            
            errors = whea_res.stdout.count("Event ID: 47")
            info["memory_hardware_errors"] = errors
            if errors > 0:
                info["evidence_sources"].append("wevtutil:WHEA-Logger:47")
                
        except Exception:
            pass

    return info
