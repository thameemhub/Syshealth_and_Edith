"""
SysHealth+ v2.0 — Hot Buffer & Flush Thread
In-memory deque is the SOLE write target for all sensor threads.
FlushThread is the SOLE writer to DuckDB.
"""

import time
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Optional
from config.constants import DEQUE_MAXLEN, FLUSH_INTERVAL


@dataclass
class SensorReading:
    ts: int            # Unix ms
    param: str         # e.g. 'cpu_temp', 'fan_rpm'
    value: float


class HotBuffer:
    """Thread-safe deque holding the last 60 minutes of sensor data.
    All polling threads write here. The UI reads from here. Zero disk I/O."""

    def __init__(self):
        self._buffer: deque = deque(maxlen=DEQUE_MAXLEN)
        self._latest: Dict[str, float] = {}
        self._lock = threading.Lock()

    def push(self, param: str, value: float):
        """Called by any sensor polling thread."""
        ts = int(time.time() * 1000)
        reading = SensorReading(ts=ts, param=param, value=value)
        with self._lock:
            self._buffer.append(reading)
            self._latest[param] = value

    def push_many(self, readings: Dict[str, float]):
        """Push multiple param/value pairs at once."""
        ts = int(time.time() * 1000)
        with self._lock:
            for param, value in readings.items():
                self._buffer.append(SensorReading(ts=ts, param=param, value=value))
                self._latest[param] = value

    def get_latest(self, param: str) -> Optional[float]:
        """Get the most recent value for a parameter."""
        with self._lock:
            return self._latest.get(param)

    def get_all_latest(self) -> Dict[str, float]:
        """Get all latest values — used by UI for real-time display."""
        with self._lock:
            return dict(self._latest)

    def get_history(self, param: str, count: int = 60) -> list:
        """Get recent readings for a specific parameter (for graphs)."""
        with self._lock:
            readings = [r for r in self._buffer if r.param == param]
        return readings[-count:]

    def drain_for_flush(self) -> list:
        """Drain all current readings as (ts, param, value) tuples for DB insert.
        Non-destructive — keeps data in deque for live display."""
        with self._lock:
            return [(r.ts, r.param, float(r.value)) for r in self._buffer if isinstance(r.value, (int, float))]

    def get_param_values(self, param: str, seconds: int = 300) -> list:
        """Get values for a param within the last N seconds."""
        cutoff = int((time.time() - seconds) * 1000)
        with self._lock:
            return [r.value for r in self._buffer if r.param == param and r.ts >= cutoff]


class FlushThread(threading.Thread):
    """Sole writer to DuckDB. Runs every 60 seconds."""

    def __init__(self, hot_buffer: HotBuffer, db_manager):
        super().__init__(daemon=True)
        self.buffer = hot_buffer
        self.db = db_manager
        self.running = True
        self._last_flush_ts = 0

    def run(self):
        while self.running:
            time.sleep(FLUSH_INTERVAL)
            self._flush()

    def _flush(self):
        """Bulk insert all deque readings since last flush."""
        all_rows = self.buffer.drain_for_flush()
        # Only insert rows newer than last flush
        new_rows = [(ts, p, v) for ts, p, v in all_rows if ts > self._last_flush_ts]
        if new_rows:
            try:
                self.db.bulk_insert_sensors(new_rows)
                self._last_flush_ts = max(ts for ts, _, _ in new_rows)
            except Exception as e:
                print(f"FlushThread error: {e}")
        # Prune old data periodically
        try:
            self.db.prune_old_sensor_data()
        except Exception:
            pass

    def stop(self):
        self.running = False
