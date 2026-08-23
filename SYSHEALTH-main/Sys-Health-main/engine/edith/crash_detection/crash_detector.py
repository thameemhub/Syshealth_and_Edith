"""
EDITH 3.0 — Crash Detector
Multi-source crash/failure detection for Windows processes.

Data sources (all guarded):
  a. win32evtlog  — Application & System event logs
     Event IDs: 1000 (Application Error), 1001 (WER), 1002 (Application Hang),
                6008 (unexpected shutdown), 41 (kernel power)
  b. WER folder   — %LocalAppData%\\Microsoft\\Windows\\WER\\ReportArchive
  c. psutil       — disappeared processes with non-zero exit codes
  d. Crash dumps  — %SystemRoot%\\Minidump\\*.dmp

Crash types: abnormal_exit, freeze, hang, renderer_failure, dll_failure,
             crash_loop, bsod_pattern, gpu_tdr

Freeze detection:  process exists but CPU=0 for >30s while thread_count > 0.
Crash loop:        same process crashes 3+ times in 10 minutes.
"""

import glob
import hashlib
import logging
import os
import time
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Deque, Dict, List, Optional, Set, Tuple

import psutil

# ── Optional imports ─────────────────────────────────────────────────────────
_HAS_EVTLOG = False
try:
    import win32evtlog  # type: ignore[import-untyped]
    _HAS_EVTLOG = True
except ImportError:
    win32evtlog = None  # type: ignore[assignment]

logger = logging.getLogger("edith.crash_detection.crash_detector")


# ── Data class ───────────────────────────────────────────────────────────────

@dataclass
class CrashEvent:
    """Represents a detected crash or failure event."""

    pid: int
    name: str
    crash_type: str  # abnormal_exit | freeze | hang | renderer_failure | dll_failure | crash_loop | bsod_pattern | gpu_tdr
    faulting_module: str
    timestamp: int  # Unix epoch seconds
    signature: str  # hash-style unique fingerprint
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ── Constants ────────────────────────────────────────────────────────────────

# Event IDs we care about
_EVID_APP_ERROR: int = 1000
_EVID_WER: int = 1001
_EVID_APP_HANG: int = 1002
_EVID_UNEXPECTED_SHUTDOWN: int = 6008
_EVID_KERNEL_POWER: int = 41
_EVID_DRIVER_LOAD_FAIL: int = 219

_APP_CRASH_IDS: set = {_EVID_APP_ERROR, _EVID_WER, _EVID_APP_HANG}
_SYS_CRASH_IDS: set = {_EVID_UNEXPECTED_SHUTDOWN, _EVID_KERNEL_POWER}

# Freeze detection
_FREEZE_THRESHOLD_SEC: float = 30.0

# Crash loop detection
_CRASH_LOOP_COUNT: int = 3
_CRASH_LOOP_WINDOW_SEC: float = 600.0  # 10 minutes

# Event log look-back
_EVENT_LOOKBACK_SEC: int = 120  # 2 minutes


class CrashDetector:
    """Multi-source crash detection engine.

    Injected dependencies:
        extended_buffer    – ExtendedBuffer instance
        schema_manager     – SchemaManager instance
        permission_profile – PermissionProfile instance
    """

    def __init__(
        self,
        extended_buffer,
        schema_manager,
        permission_profile,
    ):
        self._ext_buffer = extended_buffer
        self._schema = schema_manager
        self._perm = permission_profile
        self._lock = threading.RLock()

        # Freeze tracking: pid → (first_seen_idle_ts, cpu_zero_count)
        self._freeze_candidates: Dict[int, Tuple[float, int]] = {}

        # Crash-loop tracking: name → deque of crash timestamps
        self._crash_history: Dict[str, Deque[float]] = defaultdict(
            lambda: deque(maxlen=20)
        )

        # Already-reported signatures (avoid duplicates)
        self._reported_sigs: Set[str] = set()
        self._max_reported_sigs: int = 5000

        # WER cache: set of already-processed report folder paths
        self._wer_seen: Set[str] = set()

        # Minidump cache
        self._dump_seen: Set[str] = set()

        logger.info(
            "CrashDetector initialised (evtlog=%s, admin=%s)",
            _HAS_EVTLOG,
            self._perm.is_admin,
        )

    # ── Public API ───────────────────────────────────────────────────────────

    def detect(self) -> List[CrashEvent]:
        """Run all crash detection sources and return new CrashEvents."""
        events: List[CrashEvent] = []

        # a. Event log crashes
        events.extend(self._detect_event_log_crashes())

        # b. WER folder
        events.extend(self._detect_wer_reports())

        # c. psutil disappeared processes (from ExtendedBuffer crash sigs)
        events.extend(self._detect_process_disappearances())

        # d. Minidump files
        events.extend(self._detect_minidumps())

        # e. Freeze detection from live snapshots
        events.extend(self._detect_freezes())

        # f. Crash-loop detection
        loop_events = self._detect_crash_loops(events)
        events.extend(loop_events)

        # Deduplicate by signature
        unique_events = self._deduplicate(events)

        # Store
        self._store_events(unique_events)

        if unique_events:
            logger.info("Detected %d crash events", len(unique_events))

        return unique_events

    # ── a. Event log crashes ─────────────────────────────────────────────────

    def _detect_event_log_crashes(self) -> List[CrashEvent]:
        """Read Application & System event logs for crash-related events."""
        if not _HAS_EVTLOG or not self._perm.has_evtlog:
            return []

        events: List[CrashEvent] = []
        now_ts = int(time.time())
        cutoff = time.time() - _EVENT_LOOKBACK_SEC

        # Application log
        events.extend(
            self._scan_event_log("Application", _APP_CRASH_IDS, cutoff, now_ts)
        )
        # System log
        events.extend(
            self._scan_event_log("System", _SYS_CRASH_IDS, cutoff, now_ts)
        )

        return events

    def _scan_event_log(
        self,
        log_name: str,
        event_ids: set,
        cutoff: float,
        now_ts: int,
    ) -> List[CrashEvent]:
        """Scan a single Windows event log for crash-related Event IDs."""
        results: List[CrashEvent] = []
        handle = None
        try:
            handle = win32evtlog.OpenEventLog(None, log_name)
            flags = (
                win32evtlog.EVENTLOG_BACKWARDS_READ
                | win32evtlog.EVENTLOG_SEQUENTIAL_READ
            )
            while True:
                records = win32evtlog.ReadEventLog(handle, flags, 0)
                if not records:
                    break
                for rec in records:
                    ev_time = rec.TimeGenerated.timestamp()
                    if ev_time < cutoff:
                        return results

                    raw_id = rec.EventID & 0xFFFF
                    if raw_id not in event_ids:
                        continue

                    crash_type = self._map_event_id_to_crash_type(raw_id)
                    source_name = rec.SourceName or "unknown"

                    # Extract faulting module from event strings
                    strings = rec.StringInserts or ()
                    faulting_module = strings[0] if strings else "unknown"

                    sig = self._make_signature(
                        source_name, crash_type, faulting_module, raw_id
                    )

                    results.append(CrashEvent(
                        pid=0,  # PID not always available from event log
                        name=source_name,
                        crash_type=crash_type,
                        faulting_module=faulting_module,
                        timestamp=int(ev_time),
                        signature=sig,
                        details={
                            "event_id": raw_id,
                            "log": log_name,
                            "source": source_name,
                            "strings": list(strings[:5]) if strings else [],
                        },
                    ))

        except Exception as exc:
            logger.debug("Event log scan error (%s): %s", log_name, exc)
        finally:
            if handle is not None:
                try:
                    win32evtlog.CloseEventLog(handle)
                except Exception:
                    pass

        return results

    @staticmethod
    def _map_event_id_to_crash_type(event_id: int) -> str:
        """Map a Windows Event ID to a CrashEvent crash_type."""
        mapping = {
            _EVID_APP_ERROR: "abnormal_exit",
            _EVID_WER: "abnormal_exit",
            _EVID_APP_HANG: "hang",
            _EVID_UNEXPECTED_SHUTDOWN: "bsod_pattern",
            _EVID_KERNEL_POWER: "bsod_pattern",
        }
        return mapping.get(event_id, "abnormal_exit")

    # ── b. WER folder ────────────────────────────────────────────────────────

    def _detect_wer_reports(self) -> List[CrashEvent]:
        """Scan WER ReportArchive for .wer files indicating crashes."""
        events: List[CrashEvent] = []
        now_ts = int(time.time())

        wer_base = os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Microsoft", "Windows", "WER", "ReportArchive",
        )
        if not os.path.isdir(wer_base):
            return events

        try:
            for report_dir in os.listdir(wer_base):
                report_path = os.path.join(wer_base, report_dir)
                if not os.path.isdir(report_path):
                    continue
                if report_path in self._wer_seen:
                    continue

                # Only process recent reports (modified in last 10 min)
                try:
                    mtime = os.path.getmtime(report_path)
                    if (time.time() - mtime) > 600:
                        self._wer_seen.add(report_path)
                        continue
                except OSError:
                    continue

                # Parse .wer file
                wer_files = glob.glob(os.path.join(report_path, "*.wer"))
                for wer_file in wer_files:
                    ev = self._parse_wer_file(wer_file, now_ts)
                    if ev is not None:
                        events.append(ev)

                self._wer_seen.add(report_path)

        except PermissionError:
            logger.debug("No permission to read WER folder: %s", wer_base)
        except Exception as exc:
            logger.debug("WER scan error: %s", exc)

        return events

    def _parse_wer_file(self, filepath: str, now_ts: int) -> Optional[CrashEvent]:
        """Extract crash info from a single .wer report file."""
        fields: Dict[str, str] = {}
        try:
            with open(filepath, "r", encoding="utf-16-le", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if "=" in line:
                        key, _, val = line.partition("=")
                        fields[key.strip()] = val.strip()
        except Exception as exc:
            logger.debug("WER file parse error (%s): %s", filepath, exc)
            return None

        app_name = fields.get("AppName", fields.get("EventType", "unknown"))
        faulting_module = fields.get("FaultingModuleName", "unknown")
        crash_type = "abnormal_exit"

        # Detect DLL failure
        if faulting_module.lower().endswith(".dll"):
            crash_type = "dll_failure"

        # Detect renderer crash
        if "renderer" in app_name.lower() or "gpu" in fields.get("EventType", "").lower():
            crash_type = "renderer_failure"

        sig = self._make_signature(app_name, crash_type, faulting_module, 0)

        return CrashEvent(
            pid=0,
            name=app_name,
            crash_type=crash_type,
            faulting_module=faulting_module,
            timestamp=now_ts,
            signature=sig,
            details={
                "wer_file": filepath,
                "fields": dict(list(fields.items())[:10]),  # limit size
            },
        )

    # ── c. Process disappearances ────────────────────────────────────────────

    def _detect_process_disappearances(self) -> List[CrashEvent]:
        """Pull crash signatures from ExtendedBuffer (written by ProcessCollector)."""
        events: List[CrashEvent] = []
        try:
            sigs = self._ext_buffer.get_crash_signatures()
        except Exception as exc:
            logger.debug("Failed to get crash signatures: %s", exc)
            return events

        for sig_dict in sigs:
            if not isinstance(sig_dict, dict):
                continue

            sig_str = sig_dict.get("signature", "")
            if not sig_str:
                continue

            name = sig_dict.get("name", "unknown")
            crash_type = sig_dict.get("crash_type", "abnormal_exit")

            # Detect renderer failure
            details = sig_dict.get("details", {})
            if details.get("renderer_active", False):
                crash_type = "renderer_failure"

            events.append(CrashEvent(
                pid=sig_dict.get("pid", 0),
                name=name,
                crash_type=crash_type,
                faulting_module=sig_dict.get("faulting_module", "unknown"),
                timestamp=sig_dict.get("timestamp", int(time.time())),
                signature=sig_str,
                details=details,
            ))

            # Feed into crash-loop tracker
            with self._lock:
                self._crash_history[name].append(time.time())

        return events

    # ── d. Minidump files ────────────────────────────────────────────────────

    def _detect_minidumps(self) -> List[CrashEvent]:
        """Check %SystemRoot%\\Minidump for recent .dmp files."""
        events: List[CrashEvent] = []
        now_ts = int(time.time())

        if not self._perm.is_admin:
            return events

        minidump_dir = os.path.join(
            os.environ.get("SystemRoot", r"C:\Windows"), "Minidump"
        )
        if not os.path.isdir(minidump_dir):
            return events

        try:
            for dmp_file in glob.glob(os.path.join(minidump_dir, "*.dmp")):
                if dmp_file in self._dump_seen:
                    continue

                try:
                    mtime = os.path.getmtime(dmp_file)
                except OSError:
                    continue

                # Only process dumps from the last 10 minutes
                if (time.time() - mtime) > 600:
                    self._dump_seen.add(dmp_file)
                    continue

                filename = os.path.basename(dmp_file)
                sig = self._make_signature("SYSTEM", "bsod_pattern", filename, 0)

                events.append(CrashEvent(
                    pid=0,
                    name="SYSTEM",
                    crash_type="bsod_pattern",
                    faulting_module=filename,
                    timestamp=int(mtime),
                    signature=sig,
                    details={
                        "dump_file": dmp_file,
                        "size_bytes": os.path.getsize(dmp_file),
                    },
                ))

                self._dump_seen.add(dmp_file)

        except PermissionError:
            logger.debug("No permission to read Minidump folder")
        except Exception as exc:
            logger.debug("Minidump scan error: %s", exc)

        return events

    # ── e. Freeze detection ──────────────────────────────────────────────────

    def _detect_freezes(self) -> List[CrashEvent]:
        """Detect frozen processes: CPU=0 for > 30s while thread_count > 0.

        Uses ExtendedBuffer snapshots to identify candidates.
        """
        events: List[CrashEvent] = []
        now = time.time()
        now_ts = int(now)

        try:
            all_snaps = self._ext_buffer.get_all_process_snapshots()
        except Exception:
            return events

        current_frozen_pids: Set[int] = set()

        for pid, snap in all_snaps.items():
            cpu_pct = snap.get("cpu_pct", -1.0)
            thread_count = snap.get("thread_count", 0)
            freeze_state = snap.get("freeze_state", "normal")

            is_idle = (cpu_pct == 0.0) and (thread_count > 0)
            is_frozen_flag = freeze_state in ("frozen", "suspected")

            if is_idle or is_frozen_flag:
                current_frozen_pids.add(pid)
                if pid not in self._freeze_candidates:
                    self._freeze_candidates[pid] = (now, 1)
                else:
                    first_seen, count = self._freeze_candidates[pid]
                    self._freeze_candidates[pid] = (first_seen, count + 1)

                    idle_duration = now - first_seen
                    if idle_duration >= _FREEZE_THRESHOLD_SEC:
                        name = snap.get("name", f"pid-{pid}")
                        sig = self._make_signature(
                            name, "freeze", f"idle_{idle_duration:.0f}s", pid
                        )
                        events.append(CrashEvent(
                            pid=pid,
                            name=name,
                            crash_type="freeze",
                            faulting_module="n/a",
                            timestamp=now_ts,
                            signature=sig,
                            details={
                                "idle_seconds": round(idle_duration, 1),
                                "cpu_pct": cpu_pct,
                                "thread_count": thread_count,
                                "freeze_state": freeze_state,
                            },
                        ))
            else:
                # Process is active — remove from freeze candidates
                self._freeze_candidates.pop(pid, None)

        # Clean up stale freeze candidates (PIDs no longer in snapshots)
        stale_pids = set(self._freeze_candidates.keys()) - set(all_snaps.keys())
        for pid in stale_pids:
            self._freeze_candidates.pop(pid, None)

        return events

    # ── f. Crash-loop detection ──────────────────────────────────────────────

    def _detect_crash_loops(self, current_events: List[CrashEvent]) -> List[CrashEvent]:
        """Detect if any process has crashed 3+ times in 10 minutes."""
        loop_events: List[CrashEvent] = []
        now = time.time()
        now_ts = int(now)

        # Feed current events into crash history
        with self._lock:
            for ev in current_events:
                if ev.crash_type in ("abnormal_exit", "dll_failure", "renderer_failure"):
                    self._crash_history[ev.name].append(now)

            # Check for loops
            for name, ts_deque in self._crash_history.items():
                # Count crashes within the window
                recent = [
                    ts for ts in ts_deque
                    if (now - ts) <= _CRASH_LOOP_WINDOW_SEC
                ]
                if len(recent) >= _CRASH_LOOP_COUNT:
                    sig = self._make_signature(
                        name, "crash_loop", f"count_{len(recent)}", 0
                    )
                    loop_events.append(CrashEvent(
                        pid=0,
                        name=name,
                        crash_type="crash_loop",
                        faulting_module="multiple",
                        timestamp=now_ts,
                        signature=sig,
                        details={
                            "crash_count": len(recent),
                            "window_sec": _CRASH_LOOP_WINDOW_SEC,
                            "timestamps": [int(ts) for ts in recent[-5:]],
                        },
                    ))

        return loop_events

    # ── Helpers ──────────────────────────────────────────────────────────────

    @staticmethod
    def _make_signature(
        name: str,
        crash_type: str,
        module: str,
        extra: int = 0,
    ) -> str:
        """Generate a deterministic signature hash for deduplication."""
        raw = f"{name}:{crash_type}:{module}:{extra}"
        return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()[:16]

    def _deduplicate(self, events: List[CrashEvent]) -> List[CrashEvent]:
        """Filter out already-reported crash events by signature."""
        unique: List[CrashEvent] = []
        with self._lock:
            for ev in events:
                if ev.signature not in self._reported_sigs:
                    self._reported_sigs.add(ev.signature)
                    unique.append(ev)

            # Cap the reported-sigs set to prevent unbounded growth
            if len(self._reported_sigs) > self._max_reported_sigs:
                # Keep only the most recent half
                excess = len(self._reported_sigs) - (self._max_reported_sigs // 2)
                for _ in range(excess):
                    try:
                        self._reported_sigs.pop()
                    except KeyError:
                        break

        return unique

    def _store_events(self, events: List[CrashEvent]) -> None:
        """Persist crash events to ExtendedBuffer and DuckDB."""
        for ev in events:
            try:
                self._ext_buffer.put_crash_signature(ev.to_dict())
            except Exception as exc:
                logger.debug("ExtendedBuffer put_crash_signature failed: %s", exc)

            try:
                self._schema.insert_crash_event(ev.to_dict())
            except Exception as exc:
                logger.debug("SchemaManager insert_crash_event failed: %s", exc)

    # ── GPU TDR detection (bonus) ────────────────────────────────────────────

    def detect_gpu_tdr(self) -> List[CrashEvent]:
        """Detect GPU Timeout Detection and Recovery (TDR) events.

        Checks System event log for Event ID 4101 (Display driver stopped responding).
        """
        if not _HAS_EVTLOG or not self._perm.has_evtlog:
            return []

        events: List[CrashEvent] = []
        now_ts = int(time.time())
        cutoff = time.time() - _EVENT_LOOKBACK_SEC

        handle = None
        try:
            handle = win32evtlog.OpenEventLog(None, "System")
            flags = (
                win32evtlog.EVENTLOG_BACKWARDS_READ
                | win32evtlog.EVENTLOG_SEQUENTIAL_READ
            )
            while True:
                records = win32evtlog.ReadEventLog(handle, flags, 0)
                if not records:
                    break
                for rec in records:
                    ev_time = rec.TimeGenerated.timestamp()
                    if ev_time < cutoff:
                        return self._deduplicate(events)

                    raw_id = rec.EventID & 0xFFFF
                    if raw_id != 4101:
                        continue

                    source = rec.SourceName or "display_driver"
                    strings = rec.StringInserts or ()
                    driver_name = strings[0] if strings else "unknown"

                    sig = self._make_signature(source, "gpu_tdr", driver_name, raw_id)

                    events.append(CrashEvent(
                        pid=0,
                        name=source,
                        crash_type="gpu_tdr",
                        faulting_module=driver_name,
                        timestamp=int(ev_time),
                        signature=sig,
                        details={
                            "event_id": raw_id,
                            "source": source,
                            "driver": driver_name,
                        },
                    ))

        except Exception as exc:
            logger.debug("GPU TDR scan error: %s", exc)
        finally:
            if handle is not None:
                try:
                    win32evtlog.CloseEventLog(handle)
                except Exception:
                    pass

        return self._deduplicate(events)
