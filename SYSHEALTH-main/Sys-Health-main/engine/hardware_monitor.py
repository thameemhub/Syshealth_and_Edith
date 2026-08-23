"""
SysHealth+ v2.0 — Hardware Monitor (3-Tier Polling)
All threads write to the HotBuffer only — never to DuckDB.
"""

import threading
import time
import platform
import psutil
import re
from engine.hot_buffer import HotBuffer
from engine.gpu_detector import GPUInfo
from config.constants import FAST_POLL_INTERVAL, MEDIUM_POLL_INTERVAL, SLOW_POLL_INTERVAL


class HardwareMonitorFast(threading.Thread):
    """Fast tier: CPU %, RAM %, CPU temp — every 2 seconds."""

    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True

    def run(self):
        while self.running:
            try:
                cpu_pct = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory()
                cpu_temp = self._get_cpu_temp()
                per_core = psutil.cpu_percent(interval=None, percpu=True)

                metrics = {
                    "cpu_load": cpu_pct,
                    "ram_usage": ram.percent,
                    "ram_used_gb": round(ram.used / (1024**3), 2),
                    "ram_total_gb": round(ram.total / (1024**3), 2),
                }
                if cpu_temp is not None:
                    metrics["cpu_temp"] = cpu_temp
                self.buffer.push_many(metrics)
                for i, core_pct in enumerate(per_core[:8]):
                    self.buffer.push(f"cpu_core_{i}", core_pct)
            except Exception:
                pass
            time.sleep(FAST_POLL_INTERVAL)

    def _get_cpu_temp(self) -> float:
        """Cross-platform CPU temperature reading."""
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for name in ["coretemp", "k10temp", "cpu_thermal", "cpu-thermal"]:
                    if name in temps and temps[name]:
                        return temps[name][0].current
                first = list(temps.values())[0]
                if first:
                    return first[0].current
        except Exception:
            pass
        # Windows fallback: WMIC / PowerShell
        if platform.system() == "Windows":
            # Method 1: WMI namespace (requires OHM or similar, but let's try generic)
            try:
                import wmi
                w = wmi.WMI(namespace="root\\wmi")
                temps = w.MSAcpi_ThermalZoneTemperature()
                if temps:
                    return (temps[0].CurrentTemperature - 2732) / 10.0
            except Exception:
                pass
            
            # Method 2: PowerShell (Most robust for generic Windows)
            try:
                cmd = 'powershell "get-wmiobject msacpi_thermalzonetemperature -namespace root/wmi"'
                out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode()
                match = re.search(r'CurrentTemperature\s+:\s+(\d+)', out)
                if match:
                    return (int(match.group(1)) - 2732) / 10.0
            except Exception:
                pass
        # No simulation — return None if no real sensor available
        return None

    def stop(self):
        self.running = False


class HardwareMonitorMedium(threading.Thread):
    """Medium tier: Fan RPM, Battery, GPU, Network — every 10 seconds."""

    def __init__(self, buffer: HotBuffer, gpu_info: GPUInfo):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.gpu = gpu_info
        self.running = True

    def run(self):
        while self.running:
            try:
                # Fan
                fan_rpm = self._get_fan_rpm()
                if fan_rpm is not None:
                    self.buffer.push("fan_rpm", fan_rpm)

                # GPU
                gm = self.gpu.get_gpu_metrics()
                self.buffer.push_many({
                    "gpu_temp": gm["gpu_temp"],
                    "gpu_load": gm["gpu_load"],
                    "gpu_vram_used_mb": gm["gpu_vram_used_mb"],
                })

                # Network
                net = psutil.net_io_counters()
                self.buffer.push_many({
                    "net_bytes_sent": net.bytes_sent,
                    "net_bytes_recv": net.bytes_recv,
                })
            except Exception:
                pass
            time.sleep(MEDIUM_POLL_INTERVAL)

    def _get_fan_rpm(self) -> float:
        try:
            fans = psutil.sensors_fans()
            if fans:
                first = list(fans.values())[0]
                if first:
                    return float(first[0].current)
        except Exception:
            pass
        # Windows WMI fallback
        if platform.system() == "Windows":
            try:
                import wmi
                w = wmi.WMI(namespace="root\\OpenHardwareMonitor")
                for s in w.Sensor():
                    if s.SensorType == "Fan":
                        return float(s.Value)
            except Exception:
                pass
        # No simulation — return None if no real sensor available
        return None

    def stop(self):
        self.running = False


class HardwareMonitorSlow(threading.Thread):
    """Slow tier: Disk IO, driver status — every 60 seconds."""

    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True

    def run(self):
        while self.running:
            try:
                dio = psutil.disk_io_counters()
                if dio:
                    self.buffer.push_many({
                        "disk_read_bytes": float(dio.read_bytes),
                        "disk_write_bytes": float(dio.write_bytes),
                    })
                # Disk usage
                usage = psutil.disk_usage("/")
                self.buffer.push_many({
                    "disk_used_pct": usage.percent,
                    "disk_total_gb": round(usage.total / (1024**3), 2),
                })
            except Exception:
                pass
            time.sleep(SLOW_POLL_INTERVAL)

    def stop(self):
        self.running = False
