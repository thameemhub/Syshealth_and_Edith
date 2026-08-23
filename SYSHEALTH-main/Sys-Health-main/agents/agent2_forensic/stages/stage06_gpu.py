import subprocess
import os

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 6 — GPU Audit
    Extracts GPU model, VRAM, temp, load, and driver info.
    """
    info = {
        "gpu_model": "Unknown",
        "vram_gb": 0,
        "driver_version": "Unknown",
        "driver_date": "Unknown",
        "current_temp": 0,
        "current_load": 0,
        "ecc_errors": 0,
        "evidence_sources": []
    }

    # Live data from buffer
    if buffer:
        info["current_temp"] = buffer.get_latest("gpu_temp") or 0
        info["current_load"] = buffer.get_latest("gpu_load") or 0
        info["evidence_sources"].append("HotBuffer.gpu")

    # Try pynvml first for NVIDIA cards
    try:
        import pynvml
        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        info["gpu_model"] = pynvml.nvmlDeviceGetName(handle)
        if isinstance(info["gpu_model"], bytes):
            info["gpu_model"] = info["gpu_model"].decode('utf-8')
        
        meminfo = pynvml.nvmlDeviceGetMemoryInfo(handle)
        info["vram_gb"] = round(meminfo.total / (1024**3), 2)
        
        driver_ver = pynvml.nvmlSystemGetDriverVersion()
        if isinstance(driver_ver, bytes):
            driver_ver = driver_ver.decode('utf-8')
        info["driver_version"] = driver_ver
        
        # ECC errors if supported
        try:
            # 0 = volatile, 1 = aggregate.  1 = memory error type (Volatile Uncorrectable)
            ecc = pynvml.nvmlDeviceGetTotalEccErrors(handle, 1, 1)
            info["ecc_errors"] = ecc
        except pynvml.NVMLError:
            pass
            
        info["evidence_sources"].append("pynvml")
    except Exception:
        pass

    # Windows driver query
    if os.name == "nt":
        try:
            import wmi
            w = wmi.WMI()
            for vid in w.Win32_VideoController():
                if info["gpu_model"] == "Unknown":
                    info["gpu_model"] = vid.Name
                info["driver_version"] = vid.DriverVersion
                info["driver_date"] = vid.DriverDate
                if vid.AdapterRAM and info["vram_gb"] == 0:
                    info["vram_gb"] = round(abs(vid.AdapterRAM) / (1024**3), 2)
                info["evidence_sources"].append("WMI:Win32_VideoController")
                break
        except Exception:
            pass

    # Format driver date if found
    if info["driver_date"] and info["driver_date"] != "Unknown" and len(info["driver_date"]) >= 8:
        info["driver_date"] = f"{info['driver_date'][:4]}-{info['driver_date'][4:6]}-{info['driver_date'][6:8]}"

    return info
