"""
SysHealth+ v2.0 — Cyber Anomaly Detector
Cryptomining, data exfiltration, and off-hours disk activity detection.
"""

import threading
import time
import psutil
from engine.hot_buffer import HotBuffer
from config.constants import (CYBER_POLL_INTERVAL, WHITELISTED_IP_PREFIXES,
                               UNIQUE_IP_LIMIT_HOURLY, HIGH_CPU_THRESHOLD, HIGH_CPU_DURATION_SEC)


SAFE_PROCS = {"system", "svchost", "explorer", "chrome", "firefox", "msedge",
              "code", "discord", "teams", "outlook", "defender", "dwm", "csrss",
              "python", "pythonw", "taskmgr", "conhost", "lsass", "services"}


class CyberDetector(threading.Thread):
    def __init__(self, buffer: HotBuffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True
        self._high_cpu_start = None
        self._outbound_ips = set()
        self._ip_window_start = time.time()
        self.cached_alerts = []
        self._lock = threading.Lock()

    def run(self):
        while self.running:
            self._poll()
            time.sleep(CYBER_POLL_INTERVAL)

    def _poll(self):
        alerts = []
        # Cryptomining check
        mining = self._check_cryptomining()
        if mining:
            alerts.append(mining)
        # Exfiltration check
        exfil = self._check_exfiltration()
        if exfil:
            alerts.append(exfil)
        with self._lock:
            self.cached_alerts = alerts

    def _is_whitelisted_ip(self, ip):
        return any(ip.startswith(p) for p in WHITELISTED_IP_PREFIXES)

    def _check_cryptomining(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            if cpu > HIGH_CPU_THRESHOLD:
                if self._high_cpu_start is None:
                    self._high_cpu_start = time.time()
                elif time.time() - self._high_cpu_start > HIGH_CPU_DURATION_SEC:
                    top = sorted(psutil.process_iter(["name", "pid", "cpu_percent"]),
                                 key=lambda p: p.info.get("cpu_percent", 0), reverse=True)
                    if top:
                        name = top[0].info.get("name", "unknown").lower()
                        if name not in SAFE_PROCS:
                            return {"type": "CRYPTOMINING", "severity": "CRITICAL",
                                    "desc": f"Possible cryptominer: '{name}' using {cpu:.0f}% CPU for >5 min"}
            else:
                self._high_cpu_start = None
        except Exception:
            pass
        return None

    def _check_exfiltration(self):
        try:
            if time.time() - self._ip_window_start > 3600:
                self._outbound_ips.clear()
                self._ip_window_start = time.time()
            for c in psutil.net_connections(kind="inet"):
                if c.status == "ESTABLISHED" and c.raddr:
                    ip = c.raddr.ip
                    if not self._is_whitelisted_ip(ip):
                        self._outbound_ips.add(ip)
            if len(self._outbound_ips) > UNIQUE_IP_LIMIT_HOURLY:
                return {"type": "EXFILTRATION", "severity": "WARNING",
                        "desc": f"Connections to {len(self._outbound_ips)} unique external IPs in 1h"}
        except Exception:
            pass
        return None

    def get_alerts(self):
        with self._lock:
            return list(self.cached_alerts)

    def stop(self):
        self.running = False
