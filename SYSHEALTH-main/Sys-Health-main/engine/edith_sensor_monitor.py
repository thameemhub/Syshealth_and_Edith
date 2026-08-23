"""
SysHealth+ v4.0 — EDITH 2.0 Extended Sensor Monitor
Collects network, process health, and power metrics for EDITH 2.0 fault detection.
Pushes to the shared HotBuffer alongside existing hardware monitors.
"""

import threading
import time
import socket
import subprocess
import platform
import psutil
from engine.hot_buffer import HotBuffer


class EdithSensorMonitor(threading.Thread):
    """Collects EDITH 2.0 sensor fields every 10 seconds."""

    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True
        self._last_net_bytes = None
        self._last_net_time = None

    def run(self):
        while self.running:
            try:
                data = {}
                data.update(self._collect_network_stats())
                data.update(self._collect_process_stats())
                data.update(self._collect_power_stats())
                data.update(self._collect_disk_free())
                self.buffer.push_many(data)
            except Exception:
                pass
            time.sleep(10)

    def stop(self):
        """Stop the monitor thread."""
        self.running = False

    def _collect_network_stats(self) -> dict:
        """Collect adapter status, throughput, DNS, and ping metrics."""
        stats = {}
        try:
            # Adapter status
            nics = psutil.net_if_stats()
            active = next((n for n, s in nics.items() if s.isup and "Loopback" not in n), None)
            stats["adapter_status"] = 1.0 if active else 0.0

            # Bytes per second (delta from last reading)
            counters = psutil.net_io_counters()
            now = time.time()
            total_bytes = counters.bytes_sent + counters.bytes_recv

            if self._last_net_bytes is not None and self._last_net_time is not None:
                elapsed = now - self._last_net_time
                if elapsed > 0:
                    bps = (total_bytes - self._last_net_bytes) / elapsed
                    stats["adapter_bytes_per_sec"] = max(0, bps)

                    # Net utilisation (assume 1 Gbps max for percentage)
                    if active:
                        nic_speed = nics[active].speed  # Mbps
                        if nic_speed and nic_speed > 0:
                            max_bps = nic_speed * 125000  # Mbps → Bytes/s
                            stats["net_utilisation_pct"] = min(100.0, (bps / max_bps) * 100)
                        else:
                            stats["net_utilisation_pct"] = 0.0
                    else:
                        stats["net_utilisation_pct"] = 0.0
                else:
                    stats["adapter_bytes_per_sec"] = 0.0
                    stats["net_utilisation_pct"] = 0.0
            else:
                stats["adapter_bytes_per_sec"] = 0.0
                stats["net_utilisation_pct"] = 0.0

            self._last_net_bytes = total_bytes
            self._last_net_time = now

            # DNS probe
            try:
                socket.setdefaulttimeout(2)
                socket.gethostbyname("google.com")
                stats["dns_fail_streak"] = 0
            except Exception:
                prev = self.buffer.get_latest("dns_fail_streak")
                stats["dns_fail_streak"] = (prev or 0) + 1

            # Ping probe
            try:
                socket.setdefaulttimeout(2)
                s = socket.create_connection(("8.8.8.8", 53), timeout=2)
                s.close()
                stats["ping_fail"] = 0  # False as float for buffer
            except Exception:
                stats["ping_fail"] = 1  # True as float for buffer

        except Exception:
            stats.setdefault("adapter_status", "UNKNOWN")
            stats.setdefault("adapter_bytes_per_sec", 0.0)
            stats.setdefault("net_utilisation_pct", 0.0)
            stats.setdefault("dns_fail_streak", 0)
            stats.setdefault("ping_fail", 0)

        return stats

    def _collect_process_stats(self) -> dict:
        """Count zombie processes and total system handles."""
        stats = {"zombie_count": 0, "system_handle_count": 0}
        try:
            zombies = 0
            handles = 0
            for p in psutil.process_iter(["status"]):
                try:
                    if p.info["status"] == psutil.STATUS_ZOMBIE:
                        zombies += 1
                except Exception:
                    pass
                try:
                    handles += p.num_handles()
                except Exception:
                    pass
            stats["zombie_count"] = zombies
            stats["system_handle_count"] = handles
        except Exception:
            pass
        return stats

    def _collect_power_stats(self) -> dict:
        """Detect active power plan and AC/battery status."""
        stats = {"active_power_plan": "BALANCED", "on_ac": 1}
        try:
            if platform.system() == "Windows":
                result = subprocess.run(
                    ["powercfg", "/getactivescheme"],
                    capture_output=True, text=True, timeout=3,
                    creationflags=0x08000000
                )
                out = result.stdout.lower() if result.stdout else ""
                if "a1841308" in out:
                    stats["active_power_plan"] = "POWER_SAVER"
                elif "8c5e7fda" in out:
                    stats["active_power_plan"] = "HIGH_PERFORMANCE"
                else:
                    stats["active_power_plan"] = "BALANCED"
        except Exception:
            pass
        try:
            battery = psutil.sensors_battery()
            if battery:
                stats["on_ac"] = 1 if battery.power_plugged else 0
            else:
                stats["on_ac"] = 1  # Desktop — always on AC
        except Exception:
            pass
        return stats

    def _collect_disk_free(self) -> dict:
        """Collect free disk space for EDITH capacity forecast."""
        stats = {}
        try:
            usage = psutil.disk_usage("/")
            stats["disk_free_gb"] = round(usage.free / (1024 ** 3), 2)
        except Exception:
            pass
        return stats
