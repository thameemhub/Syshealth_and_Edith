"""
EDITH 3.0 — OS Collector
Collects OS-level telemetry every 5–10 seconds:
  • Windows Event Log errors / warnings  (win32evtlog, guarded)
  • BSOD indicators / driver timeouts     (win32evtlog, guarded)
  • Memory pressure, disk I/O latency     (psutil)
  • Thermal state derived from HotBuffer cpu_temp readings
  • Failed / stopped service count        (subprocess sc query)

Writes flat keys to HotBuffer; emits os_data_collected signal each cycle.
"""

import logging
import os
import subprocess
import time
import threading
from typing import Dict, Optional, Tuple

import psutil
from PyQt6.QtCore import QThread, pyqtSignal

# ── Optional imports ─────────────────────────────────────────────────────────
_HAS_EVTLOG = False
try:
    import win32evtlog  # type: ignore[import-untyped]
    import win32con  # type: ignore[import-untyped]
    _HAS_EVTLOG = True
except ImportError:
    win32evtlog = None  # type: ignore[assignment]
    win32con = None  # type: ignore[assignment]

_HAS_WMI = False
try:
    import wmi as _wmi_mod  # type: ignore[import-untyped]
    _HAS_WMI = True
except ImportError:
    _wmi_mod = None  # type: ignore[assignment]

logger = logging.getLogger("edith.monitoring.os_collector")


class OSCollector(QThread):
    """QThread that gathers OS-level health metrics.

    Injected dependencies:
        hot_buffer          – engine.hot_buffer.HotBuffer
        permission_profile  – engine.edith.permissions.permission_profile.PermissionProfile
    """

    os_data_collected = pyqtSignal(dict)

    POLL_INTERVAL_SEC: float = 5.0
    EVENT_WINDOW_SEC: int = 60  # look-back window for event log queries

    # Thermal thresholds (°C)
    _THERMAL_WARM: float = 65.0
    _THERMAL_HOT: float = 80.0
    _THERMAL_CRITICAL: float = 95.0

    def __init__(
        self,
        hot_buffer,
        permission_profile,
        poll_interval: float = 5.0,
        parent=None,
    ):
        super().__init__(parent)
        self._hot_buffer = hot_buffer
        self._perm = permission_profile
        self.POLL_INTERVAL_SEC = max(2.0, poll_interval)

        self._running = False
        self._lock = threading.RLock()

        # Disk I/O delta tracking
        self._prev_disk_counters: Optional[psutil._common.sdiskio] = None  # type: ignore[name-defined]
        self._prev_disk_ts: float = 0.0

        self.setObjectName("EDITH-OSCollector")

    # ── QThread lifecycle ────────────────────────────────────────────────────

    def run(self) -> None:
        self._running = True
        logger.info("OSCollector started (interval=%.1fs)", self.POLL_INTERVAL_SEC)

        while self._running:
            cycle_start = time.monotonic()
            try:
                data = self._collect_cycle()
                self.os_data_collected.emit(data)
            except Exception as exc:
                logger.error("OSCollector cycle error: %s", exc, exc_info=True)

            elapsed = time.monotonic() - cycle_start
            sleep_ms = int(max(0.0, self.POLL_INTERVAL_SEC - elapsed) * 1000)
            if sleep_ms > 0:
                self.msleep(sleep_ms)

    def stop(self) -> None:
        self._running = False
        self.requestInterruption()

    # ── Main collection ──────────────────────────────────────────────────────

    def _collect_cycle(self) -> dict:
        """One complete OS telemetry cycle."""

        # Event-log metrics (default to 0 if unavailable)
        event_log_errors: int = 0
        kernel_warnings: int = 0
        bsod_indicators: int = 0
        driver_timeouts: int = 0

        if _HAS_EVTLOG and self._perm.has_evtlog:
            event_log_errors = self._count_event_log_errors()
            kernel_warnings = self._count_kernel_warnings()
            bsod_indicators = self._count_bsod_indicators()
            driver_timeouts = self._count_driver_timeouts()

        # Memory pressure
        mem_pressure_pct: float = 0.0
        try:
            vm = psutil.virtual_memory()
            mem_pressure_pct = vm.percent
        except Exception as exc:
            logger.debug("virtual_memory() failed: %s", exc)

        # Disk latency
        disk_latency_ms = self._measure_disk_latency()

        # Thermal state (derived from HotBuffer cpu_temp reading)
        thermal_state = self._compute_thermal_state()

        # Service status
        service_failed = self._count_failed_services()

        data: Dict[str, float] = {
            "edith:event_log_errors": float(event_log_errors),
            "edith:kernel_warnings": float(kernel_warnings),
            "edith:bsod_indicators": float(bsod_indicators),
            "edith:driver_timeouts": float(driver_timeouts),
            "edith:mem_pressure_pct": round(mem_pressure_pct, 2),
            "edith:disk_latency_ms": round(disk_latency_ms, 2),
            "edith:service_failed_count": float(service_failed),
        }

        # Thermal state is categorical — encode as float for HotBuffer
        thermal_numeric = {
            "NORMAL": 0.0,
            "WARM": 1.0,
            "HOT": 2.0,
            "CRITICAL": 3.0,
        }
        data["edith:thermal_state"] = thermal_numeric.get(thermal_state, 0.0)

        try:
            self._hot_buffer.push_many(data)
        except Exception as exc:
            logger.warning("HotBuffer push_many failed: %s", exc)

        # Return full dict with readable thermal_state for signal consumers
        result = dict(data)
        result["thermal_state_label"] = thermal_state
        return result

    # ── Event Log helpers ────────────────────────────────────────────────────

    def _read_recent_events(
        self,
        log_type: str,
        event_type_filter: Optional[int] = None,
        event_id_filter: Optional[set] = None,
    ) -> int:
        """Count events in a Windows Event Log within the last EVENT_WINDOW_SEC.

        Args:
            log_type:          "Application" or "System"
            event_type_filter: win32evtlog event type constant (e.g. EVENTLOG_ERROR_TYPE)
            event_id_filter:   set of specific Event IDs to count
        """
        if not _HAS_EVTLOG:
            return 0

        count = 0
        cutoff = time.time() - self.EVENT_WINDOW_SEC
        handle = None
        try:
            handle = win32evtlog.OpenEventLog(None, log_type)
            flags = (
                win32evtlog.EVENTLOG_BACKWARDS_READ
                | win32evtlog.EVENTLOG_SEQUENTIAL_READ
            )
            while True:
                events = win32evtlog.ReadEventLog(handle, flags, 0)
                if not events:
                    break
                for ev in events:
                    ev_time = ev.TimeGenerated.timestamp()
                    if ev_time < cutoff:
                        # Events are backwards-chronological; stop early
                        return count

                    type_match = (
                        event_type_filter is None
                        or ev.EventType == event_type_filter
                    )
                    id_match = (
                        event_id_filter is None
                        or ev.EventID in event_id_filter
                        # Windows event IDs can be masked; compare lower 16 bits
                        or (ev.EventID & 0xFFFF) in event_id_filter
                    )
                    if type_match and id_match:
                        count += 1
        except Exception as exc:
            logger.debug("Event log read error (%s): %s", log_type, exc)
        finally:
            if handle is not None:
                try:
                    win32evtlog.CloseEventLog(handle)
                except Exception:
                    pass
        return count

    def _count_event_log_errors(self) -> int:
        """Count error-level events in Application + System logs."""
        app_errors = self._read_recent_events(
            "Application",
            event_type_filter=win32evtlog.EVENTLOG_ERROR_TYPE if _HAS_EVTLOG else None,
        )
        sys_errors = self._read_recent_events(
            "System",
            event_type_filter=win32evtlog.EVENTLOG_ERROR_TYPE if _HAS_EVTLOG else None,
        )
        return app_errors + sys_errors

    def _count_kernel_warnings(self) -> int:
        """Count warning-level events in the System log."""
        return self._read_recent_events(
            "System",
            event_type_filter=win32evtlog.EVENTLOG_WARNING_TYPE if _HAS_EVTLOG else None,
        )

    def _count_bsod_indicators(self) -> int:
        """Check for BugCheck / WER (Event ID 1001) and kernel power (41)
        in the System log."""
        return self._read_recent_events(
            "System",
            event_id_filter={1001, 41},
        )

    def _count_driver_timeouts(self) -> int:
        """Event ID 219 in System log — driver failed to load."""
        return self._read_recent_events(
            "System",
            event_id_filter={219},
        )

    # ── Disk latency ─────────────────────────────────────────────────────────

    def _measure_disk_latency(self) -> float:
        """Estimate disk I/O latency in ms from psutil.disk_io_counters() delta.

        Computes average time per I/O operation between two polling intervals.
        Returns 0.0 if there is no previous sample or no I/O occurred.
        """
        try:
            counters = psutil.disk_io_counters()
        except Exception as exc:
            logger.debug("disk_io_counters() failed: %s", exc)
            return 0.0

        if counters is None:
            return 0.0

        now = time.monotonic()
        if self._prev_disk_counters is None:
            self._prev_disk_counters = counters
            self._prev_disk_ts = now
            return 0.0

        dt = now - self._prev_disk_ts
        if dt <= 0:
            return 0.0

        prev = self._prev_disk_counters

        # Delta I/O operations
        delta_reads = counters.read_count - prev.read_count
        delta_writes = counters.write_count - prev.write_count
        total_ops = delta_reads + delta_writes

        # Delta time spent (psutil reports in ms on Windows)
        delta_read_time = counters.read_time - prev.read_time
        delta_write_time = counters.write_time - prev.write_time
        total_time_ms = delta_read_time + delta_write_time

        self._prev_disk_counters = counters
        self._prev_disk_ts = now

        if total_ops == 0:
            return 0.0

        return total_time_ms / total_ops

    # ── Thermal state ────────────────────────────────────────────────────────

    def _compute_thermal_state(self) -> str:
        """Derive thermal state from the cpu_temp value in HotBuffer.

        Returns one of: 'NORMAL', 'WARM', 'HOT', 'CRITICAL'.
        """
        cpu_temp: Optional[float] = None
        try:
            cpu_temp = self._hot_buffer.get_latest("cpu_temp")
        except Exception:
            pass

        if cpu_temp is None:
            return "NORMAL"

        if cpu_temp >= self._THERMAL_CRITICAL:
            return "CRITICAL"
        if cpu_temp >= self._THERMAL_HOT:
            return "HOT"
        if cpu_temp >= self._THERMAL_WARM:
            return "WARM"
        return "NORMAL"

    # ── Service status ───────────────────────────────────────────────────────

    def _count_failed_services(self) -> int:
        """Count stopped/failed Windows services via `sc query type= service state= all`.

        Uses subprocess with a short timeout to avoid blocking.
        """
        try:
            result = subprocess.run(
                ["sc", "query", "type=", "service", "state=", "all"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            if result.returncode != 0:
                return 0

            # Count services whose STATE line contains "STOPPED"
            stopped_count = 0
            for line in result.stdout.splitlines():
                stripped = line.strip()
                if stripped.startswith("STATE") and "STOPPED" in stripped:
                    stopped_count += 1
            return stopped_count

        except subprocess.TimeoutExpired:
            logger.debug("sc query timed out")
            return 0
        except FileNotFoundError:
            logger.debug("sc.exe not found")
            return 0
        except Exception as exc:
            logger.debug("Service status check failed: %s", exc)
            return 0
