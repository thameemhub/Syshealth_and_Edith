"""
SysHealth+ v2.0 — Battery Monitor
psutil + Windows powercfg forensics. Writes to HotBuffer.
"""

import threading
import time
import psutil
import platform
from engine.hot_buffer import HotBuffer
from config.constants import BATTERY_POLL_INTERVAL


class BatteryMonitor(threading.Thread):
    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True
        self.cached_battery = {}
        self._lock = threading.Lock()
        self._design_cap = None
        self._full_cap = None
        self._init_capacity()

    def _init_capacity(self):
        if platform.system() == "Windows":
            try:
                import wmi
                w = wmi.WMI()
                for b in w.Win32_Battery():
                    self._design_cap = getattr(b, "DesignCapacity", None)
                    self._full_cap = getattr(b, "FullChargeCapacity", None)
                    break
            except Exception:
                pass

    def run(self):
        self._poll()
        while self.running:
            time.sleep(BATTERY_POLL_INTERVAL)
            self._poll()

    def _poll(self):
        bat = psutil.sensors_battery()
        if bat is None:
            data = {"available": False, "battery_pct": 0, "health_pct": 100,
                    "is_charging": True, "status_text": "No Battery (Desktop)"}
        else:
            health = 100.0
            if self._design_cap and self._full_cap and self._design_cap > 0:
                health = min(100, (self._full_cap / self._design_cap) * 100)
            data = {
                "available": True,
                "battery_pct": round(bat.percent, 1),
                "health_pct": round(health, 1),
                "is_charging": bat.power_plugged,
                "status_text": "Charging" if bat.power_plugged else f"{bat.percent:.0f}%",
            }
            self.buffer.push_many({
                "battery_pct": bat.percent,
                "battery_health": health,
                "battery_charging": 1.0 if bat.power_plugged else 0.0,
            })

        with self._lock:
            self.cached_battery = data

    def get_battery_data(self) -> dict:
        with self._lock:
            return dict(self.cached_battery)

    def stop(self):
        self.running = False
