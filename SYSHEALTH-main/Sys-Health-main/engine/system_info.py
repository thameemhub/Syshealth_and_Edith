import platform
import subprocess
import os
import re

def _run_ps(cmd):
    """Utility to run PowerShell commands safely."""
    try:
        full_cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -Command "{cmd}"'
        return subprocess.check_output(full_cmd, shell=True, stderr=subprocess.DEVNULL, timeout=8).decode().strip()
    except Exception:
        return ""

def _run_wmic(cmd):
    """Fallback to WMIC if needed."""
    try:
        return subprocess.check_output(f'wmic {cmd}', shell=True, stderr=subprocess.DEVNULL, timeout=5).decode().strip()
    except Exception:
        return ""

def get_system_brand():
    """Detects the system brand (Manufacturer) using PowerShell."""
    brand = _run_ps("(Get-CimInstance Win32_ComputerSystem).Manufacturer")
    
    if not brand:
        out = _run_wmic('computersystem get manufacturer')
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) > 1:
            brand = lines[1]

    if not brand or brand.lower() == "unknown":
        brand = "Generic"
    
    # Normalize brands
    brand_map = {
        "dell": "DELL",
        "lenovo": "LENOVO",
        "hp": "HP",
        "hewlett-packard": "HP",
        "apple": "APPLE",
        "asustek": "ASUS",
        "asus": "ASUS",
        "acer": "ACER",
        "msi": "MSI",
        "microsoft": "MICROSOFT",
        "razer": "RAZER",
        "gigabyte": "GIGABYTE",
        "samsung": "SAMSUNG",
    }
    
    brand_clean = brand.lower()
    for key, val in brand_map.items():
        if key in brand_clean:
            return val
            
    return brand if brand else "Generic"

def get_device_name():
    """Gets a friendly name for the device."""
    model = _run_ps("(Get-CimInstance Win32_ComputerSystem).Model")
    if not model:
        out = _run_wmic('computersystem get model')
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) > 1:
            model = lines[1]
    return model if model else platform.node()

def get_cpu_model():
    """Gets the friendly CPU name."""
    name = _run_ps("(Get-CimInstance Win32_Processor).Name")
    if not name:
        out = _run_wmic('cpu get name')
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) > 1:
            name = lines[1]
    return name if name else platform.processor() or "Unknown CPU"

def get_motherboard_info():
    """Returns (Manufacturer, Model)."""
    man = _run_ps("(Get-CimInstance Win32_BaseBoard).Manufacturer")
    mod = _run_ps("(Get-CimInstance Win32_BaseBoard).Product")
    
    if not man or not mod:
        out = _run_wmic('baseboard get manufacturer,product')
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) > 1:
            parts = re.split(r'\s{2,}', lines[1])
            if len(parts) >= 2:
                man, mod = parts[0], parts[1]
            elif len(parts) == 1:
                man = parts[0]
                
    return (man or "Unknown"), (mod or "Unknown")

def get_bios_info():
    """Returns (Vendor, Version, ReleaseDate)."""
    ven = _run_ps("(Get-CimInstance Win32_BIOS).Manufacturer")
    ver = _run_ps("(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion")
    date = _run_ps("(Get-CimInstance Win32_BIOS).ReleaseDate")
    
    # PowerShell ReleaseDate can be a full timestamp, normalize to YYYY-MM-DD
    if date and ' ' in date:
        date = date.split(' ')[0]
    elif date and len(date) > 8:
        date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"

    if not ven:
        out = _run_wmic('bios get manufacturer,smbiosbiosversion,releasedate')
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) > 1:
            parts = re.split(r'\s{2,}', lines[1])
            if len(parts) >= 3:
                # WMIC order: Manufacturer, ReleaseDate, SMBIOSBIOSVersion
                ven, date, ver = parts[0], parts[1], parts[2]
                if len(date) >= 8:
                    date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
                
    return (ven or "Unknown"), (ver or "Unknown"), (date or "Unknown")

def get_chassis_type():
    """Detects if it's a Laptop, Desktop, etc."""
    ct = _run_ps("(Get-CimInstance Win32_SystemEnclosure).ChassisTypes")
    # Result might be like "9" or "{9}"
    match = re.search(r'(\d+)', ct)
    if match:
        t = int(match.group(1))
        chassis_map = {
            8: "Portable", 9: "Laptop", 10: "Notebook", 11: "Handheld", 
            3: "Desktop", 4: "Low Profile Desktop", 6: "Mini Tower", 7: "Tower"
        }
        return chassis_map.get(t, f"Type {t}")
    return "Unknown"

def get_os_info():
    """Returns friendly OS name and version."""
    name = _run_ps("(Get-CimInstance Win32_OperatingSystem).Caption")
    ver = _run_ps("(Get-CimInstance Win32_OperatingSystem).Version")
    if not name:
        name = f"{platform.system()} {platform.release()}"
        ver = platform.version()
    return name, ver
