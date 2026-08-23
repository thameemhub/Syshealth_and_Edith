"""
EDITH 3.0 — Permission Profile (Singleton)
Probes system capabilities once at init time and caches the results.
Used by all EDITH subsystems to gate privileged operations.
"""

import ctypes
import logging
import threading
from typing import Optional

logger = logging.getLogger("edith.permissions")


class PermissionProfile:
    """Thread-safe singleton that detects system capabilities at first access.

    Capabilities checked exactly once (not repeatedly):
      - is_admin:   Can this process elevate / manage services?
      - has_gpu:    Is an NVIDIA GPU reachable via NVML?
      - has_wmi:    Can we query WMI for hardware telemetry?
      - has_evtlog: Can we read Windows Event Logs?

    Usage::

        profile = PermissionProfile.get()
        if profile.is_admin:
            ...
    """

    _instance: Optional["PermissionProfile"] = None
    _init_lock: threading.Lock = threading.Lock()

    # ── capability flags ────────────────────────────────────────────────────
    is_admin: bool = False
    has_gpu: bool = False
    has_wmi: bool = False
    has_evtlog: bool = False

    def __init__(self) -> None:
        """Direct instantiation is allowed but discouraged — use get()."""
        self._detect_capabilities()

    # ── singleton accessor ──────────────────────────────────────────────────

    @classmethod
    def get(cls) -> "PermissionProfile":
        """Return the singleton instance, creating it on first call.

        Thread-safe: concurrent callers will block until the first
        initialisation completes, then immediately receive the cached
        instance.
        """
        if cls._instance is not None:
            return cls._instance
        with cls._init_lock:
            # Double-checked locking — another thread may have won the race.
            if cls._instance is None:
                cls._instance = cls()
        return cls._instance

    # ── derived property ────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        """Operating mode derived from privilege level.

        Returns
        -------
        str
            ``'AUTONOMOUS_RECOVERY'`` when running as administrator,
            ``'MONITORING_ONLY'`` otherwise.
        """
        return "AUTONOMOUS_RECOVERY" if self.is_admin else "MONITORING_ONLY"

    # ── internal probes ─────────────────────────────────────────────────────

    def _detect_capabilities(self) -> None:
        """Run all capability probes exactly once."""
        self._probe_admin()
        self._probe_gpu()
        self._probe_wmi()
        self._probe_evtlog()
        logger.info(
            "PermissionProfile initialised — admin=%s  gpu=%s  wmi=%s  evtlog=%s  mode=%s",
            self.is_admin,
            self.has_gpu,
            self.has_wmi,
            self.has_evtlog,
            self.mode,
        )

    def _probe_admin(self) -> None:
        """Check whether the current process has administrator privileges."""
        try:
            self.is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError) as exc:
            logger.debug("Admin probe failed (non-Windows or restricted): %s", exc)
            self.is_admin = False

    def _probe_gpu(self) -> None:
        """Attempt to initialise NVML to confirm NVIDIA GPU presence."""
        try:
            import pynvml  # type: ignore[import-untyped]

            pynvml.nvmlInit()
            self.has_gpu = True
            pynvml.nvmlShutdown()
        except Exception as exc:
            logger.debug("GPU probe failed: %s", exc)
            self.has_gpu = False

    def _probe_wmi(self) -> None:
        """Attempt to create a WMI connection."""
        try:
            import wmi as wmi_mod  # type: ignore[import-untyped]

            wmi_mod.WMI()
            self.has_wmi = True
        except Exception as exc:
            logger.debug("WMI probe failed: %s", exc)
            self.has_wmi = False

    def _probe_evtlog(self) -> None:
        """Attempt to open the Application event log."""
        try:
            import win32evtlog  # type: ignore[import-untyped]

            handle = win32evtlog.OpenEventLog(None, "Application")
            win32evtlog.CloseEventLog(handle)
            self.has_evtlog = True
        except Exception as exc:
            logger.debug("Event-log probe failed: %s", exc)
            self.has_evtlog = False

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return (
            f"PermissionProfile(mode={self.mode!r}, admin={self.is_admin}, "
            f"gpu={self.has_gpu}, wmi={self.has_wmi}, evtlog={self.has_evtlog})"
        )
