"""
EDITH 3.0 — Extended Buffer
Structured in-memory ring buffers for process snapshots, anomaly flags,
crash signatures, predictions, and active alerts.

Complements :class:`HotBuffer` (which stores scalar param/value pairs)
by holding richer per-PID and per-event dicts.
"""

import logging
import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional

logger = logging.getLogger("edith.hotbuffer")

# Default capacity — 300 entries ≈ 5 minutes at 1 sample/sec.
_DEFAULT_MAX_ENTRIES: int = 300
_CRASH_MAX: int = 100
_ALERT_MAX: int = 50


class ExtendedBuffer:
    """Thread-safe structured ring buffer for EDITH runtime data.

    All public methods acquire ``_lock`` (an :class:`threading.RLock`)
    before touching internal collections.

    Parameters
    ----------
    max_entries : int
        Default capacity for anomaly-flag and process-snapshot deques.
    """

    def __init__(self, max_entries: int = _DEFAULT_MAX_ENTRIES) -> None:
        self._lock = threading.RLock()
        self._max_entries = max_entries

        # Per-PID latest metrics snapshot (dict is not bounded — PIDs recycle).
        self._process_snapshots: Dict[int, dict] = {}

        # Ring buffers with bounded capacity.
        self._anomaly_flags: Deque[dict] = deque(maxlen=max_entries)
        self._crash_signatures: Deque[dict] = deque(maxlen=_CRASH_MAX)
        self._active_alerts: Deque[dict] = deque(maxlen=_ALERT_MAX)

        # Per-process prediction state (latest only).
        self._prediction_states: Dict[str, dict] = {}

    # ── process snapshots ───────────────────────────────────────────────────

    def put_process_snapshot(self, pid: int, metrics: dict) -> None:
        """Store (or overwrite) the latest metrics snapshot for *pid*.

        A ``_ts`` key is injected automatically with the current Unix timestamp
        in milliseconds so consumers can detect stale entries.
        """
        snapshot = dict(metrics)
        snapshot["_ts"] = int(time.time() * 1000)
        with self._lock:
            self._process_snapshots[pid] = snapshot

    def get_process_snapshot(self, pid: int) -> Optional[dict]:
        """Return the most recent snapshot for *pid*, or ``None``."""
        with self._lock:
            snap = self._process_snapshots.get(pid)
            return dict(snap) if snap is not None else None

    def get_all_process_snapshots(self) -> Dict[int, dict]:
        """Return a shallow copy of all current process snapshots."""
        with self._lock:
            return {pid: dict(snap) for pid, snap in self._process_snapshots.items()}

    def remove_process_snapshot(self, pid: int) -> None:
        """Remove the snapshot for a terminated process."""
        with self._lock:
            self._process_snapshots.pop(pid, None)

    # ── anomaly flags ───────────────────────────────────────────────────────

    def put_anomaly_flag(self, key: str, event: dict) -> None:
        """Append an anomaly flag event to the ring buffer.

        Parameters
        ----------
        key : str
            A short identifier for the anomaly (e.g. ``"cpu_spike:chrome.exe"``).
        event : dict
            Arbitrary event payload.
        """
        entry = dict(event)
        entry["_key"] = key
        entry["_ts"] = int(time.time() * 1000)
        with self._lock:
            self._anomaly_flags.append(entry)

    def get_anomaly_flags(self) -> List[dict]:
        """Return all buffered anomaly flags (oldest → newest)."""
        with self._lock:
            return [dict(e) for e in self._anomaly_flags]

    def clear_stale_anomalies(self, max_age_seconds: int = 300) -> int:
        """Remove anomaly flags older than *max_age_seconds*.

        Returns
        -------
        int
            Number of entries removed.
        """
        cutoff = int((time.time() - max_age_seconds) * 1000)
        with self._lock:
            before = len(self._anomaly_flags)
            self._anomaly_flags = deque(
                (e for e in self._anomaly_flags if e.get("_ts", 0) >= cutoff),
                maxlen=self._max_entries,
            )
            removed = before - len(self._anomaly_flags)
        if removed:
            logger.debug("Cleared %d stale anomaly flags (age > %ds).", removed, max_age_seconds)
        return removed

    # ── crash signatures ────────────────────────────────────────────────────

    def put_crash_signature(self, sig: dict) -> None:
        """Append a crash-signature record to the ring buffer."""
        entry = dict(sig)
        entry.setdefault("_ts", int(time.time() * 1000))
        with self._lock:
            self._crash_signatures.append(entry)

    def get_crash_signatures(self) -> List[dict]:
        """Return all buffered crash signatures (oldest → newest)."""
        with self._lock:
            return [dict(s) for s in self._crash_signatures]

    # ── prediction states ───────────────────────────────────────────────────

    def put_prediction(self, process_name: str, prediction: dict) -> None:
        """Store (or overwrite) the latest prediction for *process_name*."""
        entry = dict(prediction)
        entry["_ts"] = int(time.time() * 1000)
        with self._lock:
            self._prediction_states[process_name] = entry

    def get_prediction(self, process_name: str) -> Optional[dict]:
        """Return the latest prediction for *process_name*, or ``None``."""
        with self._lock:
            pred = self._prediction_states.get(process_name)
            return dict(pred) if pred is not None else None

    def get_all_predictions(self) -> Dict[str, dict]:
        """Return a copy of all current prediction states."""
        with self._lock:
            return {name: dict(p) for name, p in self._prediction_states.items()}

    # ── active alerts ───────────────────────────────────────────────────────

    def put_alert(self, alert: dict) -> None:
        """Append an active alert to the ring buffer."""
        entry = dict(alert)
        entry.setdefault("_ts", int(time.time() * 1000))
        with self._lock:
            self._active_alerts.append(entry)

    def get_active_alerts(self) -> List[dict]:
        """Return all buffered active alerts (oldest → newest)."""
        with self._lock:
            return [dict(a) for a in self._active_alerts]

    # ── diagnostics ─────────────────────────────────────────────────────────

    def stats(self) -> Dict[str, int]:
        """Return current buffer occupancy for monitoring."""
        with self._lock:
            return {
                "process_snapshots": len(self._process_snapshots),
                "anomaly_flags": len(self._anomaly_flags),
                "crash_signatures": len(self._crash_signatures),
                "prediction_states": len(self._prediction_states),
                "active_alerts": len(self._active_alerts),
            }

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        s = self.stats()
        return (
            f"ExtendedBuffer(snapshots={s['process_snapshots']}, "
            f"anomalies={s['anomaly_flags']}, crashes={s['crash_signatures']}, "
            f"predictions={s['prediction_states']}, alerts={s['active_alerts']})"
        )
