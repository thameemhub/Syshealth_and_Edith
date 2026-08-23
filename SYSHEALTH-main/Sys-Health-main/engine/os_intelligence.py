"""
SysHealth+ v4.0 — OS Intelligence
Reads from HotBuffer instead of calling psutil directly.
This module is called from the UI timer, so it MUST NOT do blocking I/O.
"""

import platform
import logging

__all__ = ["OSIntelligence"]

logger = logging.getLogger("SysHealth.OSIntelligence")


class OSIntelligence:
    """Collects OS-level metrics from HotBuffer for the EDITH panel.
    
    All data comes from HotBuffer (populated by HardwareMonitorFast and
    EdithSensorMonitor). No psutil calls are made here — this is safe
    to call on the UI thread.
    """

    def __init__(self, buffer=None):
        self.buffer = buffer

    def get_os_health(self) -> dict:
        """Returns dictionary of OS health metrics from HotBuffer.
        
        Returns:
            dict with keys: score, memory_pressure, swap_used_pct,
            os_version, os_release
        """
        # Read from HotBuffer — never psutil
        if self.buffer:
            ram_pct = self.buffer.get_latest("ram_usage") or 0
            swap_pct = self.buffer.get_latest("swap_usage") or 0
        else:
            ram_pct = 0
            swap_pct = 0

        score = 100
        if ram_pct > 90:
            score -= 20
        elif ram_pct > 80:
            score -= 10
        if swap_pct > 50:
            score -= 15

        return {
            "score": max(0, score),
            "memory_pressure": ram_pct,
            "swap_used_pct": swap_pct,
            "os_version": platform.version(),
            "os_release": platform.release(),
        }
