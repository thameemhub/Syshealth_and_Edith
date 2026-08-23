import psutil
import os
import subprocess

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 10 — Network & Security Audit
    Extracts connections, anomaly index, defender status, last update.
    """
    info = {
        "active_connections": 0,
        "listening_ports": 0,
        "network_anomaly_index": 0.0,
        "defender_status": "Unknown",
        "last_windows_update": "Unknown",
        "evidence_sources": []
    }

    try:
        conns = psutil.net_connections(kind="inet")
        active = 0
        listening = 0
        for c in conns:
            if c.status == "ESTABLISHED":
                active += 1
            elif c.status == "LISTEN":
                listening += 1
                
        info["active_connections"] = active
        info["listening_ports"] = listening
        info["evidence_sources"].append("psutil.net_connections")
        
        # Simple anomaly heuristic based on sheer volume if buffer available
        if buffer:
            net_bytes = buffer.get_latest("network_bytes_sent") or 0
            if net_bytes > 100 * 1024 * 1024: # 100MB/s is suspicious for baseline
                info["network_anomaly_index"] = 0.5
    except Exception:
        pass

    if os.name == "nt":
        # Defender status via PowerShell
        try:
            cmd_def = 'powershell -Command "Get-MpComputerStatus | Select-Object -ExpandProperty AMServiceEnabled"'
            res_def = subprocess.run(cmd_def, capture_output=True, text=True, shell=True, timeout=10, creationflags=0x08000000)
            if "True" in res_def.stdout:
                info["defender_status"] = "Enabled"
            elif "False" in res_def.stdout:
                info["defender_status"] = "Disabled"
            info["evidence_sources"].append("PowerShell:Get-MpComputerStatus")
        except Exception:
            pass
            
        # Last Windows Update via WMI
        try:
            import wmi
            w = wmi.WMI()
            latest_date = ""
            for qfe in w.Win32_QuickFixEngineering():
                if qfe.InstalledOn and len(qfe.InstalledOn) > 4:
                    # Formats vary, e.g. "11/12/2023" or "20231112"
                    if qfe.InstalledOn > latest_date:
                        latest_date = qfe.InstalledOn
            if latest_date:
                info["last_windows_update"] = latest_date
                info["evidence_sources"].append("WMI:Win32_QuickFixEngineering")
        except Exception:
            pass

    return info
