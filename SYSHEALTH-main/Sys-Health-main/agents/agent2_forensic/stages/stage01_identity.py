import platform
import psutil
import subprocess
import os
import sys
import concurrent.futures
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

def extract_cpu():
    try:
        if sys.platform == "win32":
            res = _run_ps("(Get-CimInstance Win32_Processor).Name")
            if not res:
                out = _run_wmic("cpu get name")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: res = lines[1]
            return res if res else platform.processor() or "N/A"
        elif sys.platform.startswith("linux"):
            with open("/proc/cpuinfo", "r") as f:
                for line in f:
                    if "model name" in line:
                        return line.split(":")[1].strip()
        elif sys.platform == "darwin":
            r = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=15)
            if r.stdout: return r.stdout.strip()
        return platform.processor() or "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract cpu_name: {e}")
        return "N/A"

def extract_ram():
    try:
        ram_gb = psutil.virtual_memory().total / (1024 ** 3)
        return round(ram_gb, 1)
    except Exception as e:
        print(f"[DeepScan] Failed to extract ram_total_gb: {e}")
        return "N/A"

def extract_gpu():
    try:
        try:
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(name, bytes): name = name.decode('utf-8')
            return name
        except Exception:
            pass
        if sys.platform == "win32":
            res = _run_ps("(Get-CimInstance Win32_VideoController).Name")
            if res: return res.replace('\n', ' / ')
            out = _run_wmic("path win32_VideoController get name")
            lines = [l.strip() for l in out.split('\n') if l.strip()]
            if len(lines) > 1: return " / ".join(lines[1:])
        elif sys.platform.startswith("linux"):
            r = subprocess.run(["lspci"], capture_output=True, text=True, timeout=15)
            names = [l.split(":")[-1].strip() for l in r.stdout.splitlines() if "VGA" in l or "3D controller" in l]
            if names: return " / ".join(names)
        elif sys.platform == "darwin":
            r = subprocess.run(["system_profiler", "SPDisplaysDataType"], capture_output=True, text=True, timeout=15)
            for line in r.stdout.splitlines():
                if "Chipset Model:" in line: return line.split(":")[1].strip()
        return "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract gpu_name: {e}")
        return "N/A"

def extract_motherboard():
    try:
        if sys.platform == "win32":
            man = _run_ps("(Get-CimInstance Win32_BaseBoard).Manufacturer")
            mod = _run_ps("(Get-CimInstance Win32_BaseBoard).Product")
            if not man or not mod:
                out = _run_wmic("baseboard get manufacturer,product")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1:
                    parts = lines[1].split()
                    if parts: man = parts[0]
            return f"{man} {mod}".strip() or "N/A"
        elif sys.platform.startswith("linux"):
            try:
                r = subprocess.run(["sudo", "-n", "dmidecode", "-s", "baseboard-product-name"], capture_output=True, text=True, timeout=15)
                if r.stdout.strip(): return r.stdout.strip()
            except Exception:
                pass
            try:
                with open("/sys/class/dmi/id/board_name", "r") as f:
                    return f.read().strip()
            except Exception:
                pass
        elif sys.platform == "darwin":
            r = subprocess.run(["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=15)
            n, i = "", ""
            for line in r.stdout.splitlines():
                if "Model Name:" in line: n = line.split(":")[1].strip()
                elif "Model Identifier:" in line: i = line.split(":")[1].strip()
            res = f"{n} {i}".strip()
            return res if res else "N/A"
        return "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract motherboard: {e}")
        return "N/A"

def extract_bios_version():
    try:
        if sys.platform == "win32":
            res = _run_ps("(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion")
            if not res:
                out = _run_wmic("bios get smbiosbiosversion")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: res = lines[1]
            return res or "N/A"
        elif sys.platform.startswith("linux"):
            with open("/sys/class/dmi/id/bios_version", "r") as f:
                return f.read().strip()
        elif sys.platform == "darwin":
            r = subprocess.run(["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=15)
            for line in r.stdout.splitlines():
                if "Boot ROM Version:" in line: return line.split(":")[1].strip()
        return "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract bios_version: {e}")
        return "N/A"

def extract_bios_date():
    try:
        if sys.platform == "win32":
            raw = _run_ps("(Get-CimInstance Win32_BIOS).ReleaseDate.ToString('yyyyMMddHHmmss')")
            if not raw:
                out = _run_wmic("bios get releasedate")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: raw = lines[1]
            if raw and len(raw) >= 8:
                try:
                    dt = datetime.strptime(raw[:8], "%Y%m%d")
                    return dt.strftime("%d %B %Y"), dt
                except ValueError:
                    # sometimes powershell returns formatted date string
                    pass
        elif sys.platform.startswith("linux"):
            with open("/sys/class/dmi/id/bios_date", "r") as f:
                raw = f.read().strip()
                try:
                    dt = datetime.strptime(raw, "%m/%d/%Y")
                    return raw, dt
                except ValueError:
                    return raw, None
        elif sys.platform == "darwin":
             pass
        return "N/A", None
    except Exception as e:
        print(f"[DeepScan] Failed to extract bios_date: {e}")
        return "N/A", None

def extract_os_info():
    try:
        if sys.platform == "win32":
            res = _run_ps("(Get-CimInstance Win32_OperatingSystem).Caption")
            if not res:
                out = _run_wmic("os get caption")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: res = lines[1]
            return res or "N/A"
        return f"{platform.system()} {platform.release()} {platform.version()}"
    except Exception as e:
        print(f"[DeepScan] Failed to extract os_info: {e}")
        return "N/A"

def extract_chassis():
    try:
        if sys.platform == "win32":
            res = _run_ps("(Get-CimInstance Win32_SystemEnclosure).ChassisTypes")
            if not res:
                out = _run_wmic("systemenclosure get chassistypes")
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1: res = lines[1]
            
            import re
            match = re.search(r'(\d+)', res)
            if match:
                val = int(match.group(1))
                cmap = {3:"Desktop",4:"Low Profile Desktop",6:"Mini Tower",7:"Tower",8:"Portable",9:"Laptop",10:"Notebook",11:"Hand Held",14:"Sub Notebook",30:"Tablet",31:"Convertible",32:"Detachable"}
                return cmap.get(val, f"Type {val}")
        elif sys.platform.startswith("linux"):
            with open("/sys/class/dmi/id/chassis_type", "r") as f:
                val = int(f.read().strip())
            cmap = {3:"Desktop",4:"Low Profile Desktop",6:"Mini Tower",7:"Tower",8:"Portable",9:"Laptop",10:"Notebook",11:"Hand Held",14:"Sub Notebook",30:"Tablet",31:"Convertible",32:"Detachable"}
            return cmap.get(val, f"Type {val}")
        elif sys.platform == "darwin":
            r = subprocess.run(["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=15)
            for line in r.stdout.splitlines():
                if "Model Name:" in line:
                    if "MacBook" in line: return "Laptop"
                    if "Mac Pro" in line or "Mac mini" in line or "iMac" in line: return "Desktop"
        return "N/A"
    except Exception as e:
        print(f"[DeepScan] Failed to extract chassis_type: {e}")
        return "N/A"

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 1 — System Identity
    Extract CPU, RAM, GPU, Motherboard, BIOS, OS info.
    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        f_cpu = executor.submit(extract_cpu)
        f_ram = executor.submit(extract_ram)
        f_gpu = executor.submit(extract_gpu)
        f_mobo = executor.submit(extract_motherboard)
        f_bver = executor.submit(extract_bios_version)
        f_bdate = executor.submit(extract_bios_date)
        f_os = executor.submit(extract_os_info)
        f_chas = executor.submit(extract_chassis)

        bdate_str, bdate_obj = f_bdate.result()

        info = {
            "cpu_model": f_cpu.result() or "N/A",
            "cpu_model_source": "PS/proc/sysctl",
            "ram_total_gb": f_ram.result() or "N/A",
            "ram_total_gb_source": "psutil",
            "gpu_model": f_gpu.result() or "N/A",
            "gpu_model_source": "pynvml/PS/lspci",
            "motherboard_manufacturer": f_mobo.result() or "N/A",
            "motherboard_model": "",
            "motherboard_source": "PS/dmidecode",
            "bios_vendor": "",
            "bios_version": f_bver.result() or "N/A",
            "bios_release_date": bdate_str or "N/A",
            "_bios_date_obj": bdate_obj,
            "os_name": f_os.result() or "N/A",
            "os_version": "",
            "chassis_type": f_chas.result() or "N/A",
            "evidence_sources": ["PowerShell/WMIC", "psutil"]
        }
    return info
