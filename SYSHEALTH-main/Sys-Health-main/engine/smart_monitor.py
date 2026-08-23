"""
SysHealth+ v2.0 — SMART Disk Monitor
Uses bundled smartctl binary via subprocess. Writes to HotBuffer.
"""

import threading
import time
import subprocess
import json
import os
import sys
from engine.hot_buffer import HotBuffer
from config.constants import SLOW_POLL_INTERVAL


def _get_smartctl_path():
    """Get path to the bundled smartctl binary."""
    if getattr(sys, 'frozen', False):
        base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(base, "bin", "smartctl.exe"),
        os.path.join(base, "bin", "smartctl"),
        "smartctl",  # system PATH fallback
    ]
    for c in candidates:
        if os.path.exists(c) or c == "smartctl":
            return c
    return "smartctl"


class SmartMonitor(threading.Thread):
    """Reads SMART attributes from all detected drives."""

    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True
        self.smartctl = _get_smartctl_path()
        self.cached_smart = {}
        self._lock = threading.Lock()

    def run(self):
        self._poll()
        while self.running:
            time.sleep(SLOW_POLL_INTERVAL)
            self._poll()

    def _poll(self):
        try:
            data = self._read_smart()
            if data:
                with self._lock:
                    self.cached_smart = data
                self.buffer.push_many({
                    "disk_health_pct": data.get("health_pct", 100),
                    "disk_temp": data.get("disk_temp", 0),
                    "disk_reallocated": float(data.get("reallocated_sectors", 0)),
                    "disk_pending": float(data.get("pending_sectors", 0)),
                    "disk_power_on_hours": float(data.get("power_on_hours", 0)),
                    "disk_wear_level": float(data.get("wear_level", 100)),
                })
        except Exception:
            pass

    def _read_smart(self) -> dict:
        creation_flags = 0x08000000 if os.name == "nt" else 0
        # Scan for drives
        try:
            result = subprocess.run(
                [self.smartctl, "--scan", "-j"],
                capture_output=True, text=True, timeout=10,
                creationflags=creation_flags
            )
            scan = json.loads(result.stdout) if result.stdout else {}
            devices = scan.get("devices", [])
            if not devices:
                return self._fallback_smart()
        except Exception:
            return self._fallback_smart()

        # Read first device
        dev = devices[0]
        dev_name = dev.get("name", "/dev/sda")
        dev_type = dev.get("type", "auto")
        try:
            cmd = [self.smartctl, "-A", "-H", "-j", "-d", dev_type, dev_name]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15,
                                    creationflags=creation_flags)
            data = json.loads(result.stdout) if result.stdout else {}
        except Exception:
            return self._fallback_smart()

        # Parse NVMe
        if "nvme_smart_health_information_log" in data:
            return self._parse_nvme(data)
        # Parse SATA
        elif "ata_smart_attributes" in data:
            return self._parse_sata(data)
        return self._fallback_smart()

    def _parse_nvme(self, data) -> dict:
        nvme = data.get("nvme_smart_health_information_log", {})
        temp = nvme.get("temperature", 0)
        if temp > 200:
            temp -= 273
        avail_spare = nvme.get("available_spare", 100)
        pct_used = nvme.get("percentage_used", 0)
        health = max(0, avail_spare - pct_used)
        return {
            "available": True,
            "disk_model": data.get("model_name", "NVMe SSD"),
            "health_pct": float(health),
            "disk_temp": float(temp),
            "reallocated_sectors": nvme.get("media_errors", 0),
            "pending_sectors": nvme.get("critical_warning", 0),
            "power_on_hours": nvme.get("power_on_hours", 0),
            "wear_level": max(0, 100 - pct_used),
            "total_written_gb": round((nvme.get("data_units_written", 0) * 512000) / (1024**3), 2),
        }

    def _parse_sata(self, data) -> dict:
        attrs = {}
        for attr in data.get("ata_smart_attributes", {}).get("table", []):
            attrs[attr["id"]] = attr.get("raw", {}).get("value", 0)
        health = 100
        realloc = attrs.get(5, 0)
        if realloc > 0:
            health = max(0, health - realloc * 5)
        wear = attrs.get(231, attrs.get(177, 100))
        return {
            "available": True,
            "disk_model": data.get("model_name", "SATA Drive"),
            "health_pct": float(min(health, wear)),
            "disk_temp": float(attrs.get(194, attrs.get(190, 0))),
            "reallocated_sectors": int(realloc),
            "pending_sectors": int(attrs.get(197, 0)),
            "power_on_hours": int(attrs.get(9, 0)),
            "wear_level": int(wear),
            "total_written_gb": round(float(attrs.get(241, 0)) * 512 / (1024**3), 2),
        }

    def _fallback_smart(self) -> dict:
        return {"available": False, "health_pct": 100, "disk_temp": 0,
                "reallocated_sectors": 0, "pending_sectors": 0,
                "power_on_hours": 0, "wear_level": 100, "disk_model": "Unknown"}

    def get_smart_data(self) -> dict:
        with self._lock:
            return dict(self.cached_smart)

    def stop(self):
        self.running = False
