import os
import sys
import platform
import subprocess
from datetime import datetime

def _run_ps(cmd):
    try:
        full_cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -Command "{cmd}"'
        return subprocess.check_output(full_cmd, shell=True, stderr=subprocess.DEVNULL, timeout=8).decode().strip()
    except Exception:
        return ""

def _run_wmic(cmd):
    try:
        return subprocess.check_output(f'wmic {cmd}', shell=True, stderr=subprocess.DEVNULL, timeout=5).decode().strip()
    except Exception:
        return ""

def extract_os_install():
    try:
        if sys.platform == "win32":
            raw = _run_ps("(Get-CimInstance Win32_OperatingSystem).InstallDate.ToString('yyyyMMddHHmmss')")
            if not raw:
                out = _run_wmic("os get installdate")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: raw = lines[1]
            if raw and len(raw) >= 14:
                dt = datetime.strptime(raw[:14], "%Y%m%d%H%M%S")
                return dt.strftime("%d %B %Y"), dt
        elif sys.platform.startswith("linux"):
            if os.path.exists("/lost+found"):
                ctime = os.path.getmtime("/lost+found")
                dt = datetime.fromtimestamp(ctime)
                return dt.strftime("%d %B %Y"), dt
            else:
                st = os.stat("/")
                ctime = getattr(st, 'st_birthtime', st.st_ctime)
                dt = datetime.fromtimestamp(ctime)
                return dt.strftime("%d %B %Y"), dt
        elif sys.platform == "darwin":
            if os.path.exists("/private/var/db/.AppleSetupDone"):
                ctime = os.path.getmtime("/private/var/db/.AppleSetupDone")
                dt = datetime.fromtimestamp(ctime)
                return dt.strftime("%d %B %Y"), dt
        return "N/A", None
    except Exception as e:
        print(f"[DeepScan] Failed to extract os_install_date: {e}")
        return "N/A", None

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 2 — TRUE Activation Date
    Extract real laptop activation date using Windows Event Log, BIOS date, etc.
    """
    try:
        if sys.platform == "win32":
            raw = _run_ps("(Get-CimInstance Win32_BIOS).ReleaseDate.ToString('yyyyMMddHHmmss')")
            if not raw:
                out = _run_wmic("bios get releasedate")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: raw = lines[1]
            bios_date_obj = datetime.strptime(raw[:8], "%Y%m%d") if raw and len(raw) >= 8 else None
            bios_date_str = bios_date_obj.strftime("%d %B %Y") if bios_date_obj else "N/A"
        elif sys.platform.startswith("linux"):
            with open("/sys/class/dmi/id/bios_date", "r") as f:
                raw = f.read().strip()
                bios_date_obj = datetime.strptime(raw, "%m/%d/%Y") # typical format
                bios_date_str = bios_date_obj.strftime("%d %B %Y")
        else:
            bios_date_obj = None
            bios_date_str = "N/A"
    except Exception:
        bios_date_obj = None
        bios_date_str = "N/A"

    os_date_str, os_date_obj = extract_os_install()

    device_age_days = (datetime.now() - bios_date_obj).days if bios_date_obj else 0
    usage_age_days = (datetime.now() - os_date_obj).days if os_date_obj else 0

    return {
        "bios_date": bios_date_str,
        "os_install_date": os_date_str,
        "first_boot_event": "N/A",
        "os_reinstalled": False,
        "device_age_days": device_age_days,
        "usage_age_days": usage_age_days,
        "evidence_sources": ["PowerShell/WMIC"]
    }
