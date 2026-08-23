"""
EDITH 3.0 — Telemetry Dispatcher
Normalises raw collector output, pushes to HotBuffer + ExtendedBuffer,
and asynchronously persists batches to DuckDB via SchemaManager.

All DuckDB writes happen on a dedicated background thread — callers
never block on disk I/O.
"""

import logging
import queue
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from engine.edith.hotbuffer.extended_buffer import ExtendedBuffer

logger = logging.getLogger("edith.telemetry")

# Sentinel used to signal the writer thread to shut down.
_STOP = object()


class TelemetryDispatcher:
    """Fan-out normaliser that bridges collectors → buffers → database.

    Parameters
    ----------
    hot_buffer : object
        The existing :class:`HotBuffer` instance (``push`` / ``push_many``).
    extended_buffer : ExtendedBuffer
        The EDITH extended in-memory buffer.
    schema_manager : object, optional
        Injected :class:`SchemaManager` for DB persistence.  If ``None``,
        database writes are silently skipped (useful during testing or
        early boot before the DB is ready).
    flush_interval : float
        Seconds between automatic DB-flush cycles on the writer thread.
    """

    def __init__(
        self,
        hot_buffer: Any,
        extended_buffer: ExtendedBuffer,
        schema_manager: Any = None,
        flush_interval: float = 5.0,
    ) -> None:
        self._hot = hot_buffer
        self._ext = extended_buffer
        self._schema: Any = schema_manager
        self._flush_interval = flush_interval

        # Pending DB writes — unbounded queue drained by the writer thread.
        self._write_queue: queue.Queue = queue.Queue()

        # Background writer thread (daemon so it won't block app shutdown).
        self._writer_thread: Optional[threading.Thread] = None
        self._running = False

    # ── lifecycle ───────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start the background DB-writer thread."""
        if self._running:
            return
        self._running = True
        self._writer_thread = threading.Thread(
            target=self._writer_loop,
            name="edith-telemetry-writer",
            daemon=True,
        )
        self._writer_thread.start()
        logger.info("TelemetryDispatcher writer thread started (interval=%.1fs).", self._flush_interval)

    def stop(self, timeout: float = 5.0) -> None:
        """Signal the writer thread to drain remaining items and exit."""
        if not self._running:
            return
        self._running = False
        self._write_queue.put(_STOP)
        if self._writer_thread is not None:
            self._writer_thread.join(timeout=timeout)
        logger.info("TelemetryDispatcher writer thread stopped.")

    # ── public dispatch methods (called from collector threads) ─────────────

    def dispatch_process_metrics(self, pid: int, raw_metrics: dict) -> None:
        """Normalise per-process metrics and push to both buffers.

        Expected keys in *raw_metrics* (all optional, defaults to 0/False):
            ``name``, ``cpu_pct``, ``ram_mb``, ``vram_mb``, ``gpu_pct``,
            ``thread_count``, ``handle_count``, ``response_ms``,
            ``renderer_active``, ``crash_count``, ``exit_code``,
            ``freeze_state``.
        """
        normalised = self._normalise_process(pid, raw_metrics)

        # 1. Push scalar values into HotBuffer for the live-dashboard.
        name = normalised.get("name", f"pid_{pid}")
        scalar_map: Dict[str, float] = {
            f"{name}.cpu_pct": normalised["cpu_pct"],
            f"{name}.ram_mb": normalised["ram_mb"],
            f"{name}.gpu_pct": normalised["gpu_pct"],
            f"{name}.thread_count": float(normalised["thread_count"]),
        }
        try:
            self._hot.push_many(scalar_map)
        except Exception as exc:
            logger.debug("HotBuffer push_many failed: %s", exc)

        # 2. Push full dict into ExtendedBuffer for EDITH analysis.
        self._ext.put_process_snapshot(pid, normalised)

        # 3. Enqueue for background DB write.
        self._write_queue.put(("app", normalised))

    def dispatch_os_metrics(self, raw_metrics: dict) -> None:
        """Normalise OS-level metrics and push to HotBuffer.

        Expected keys (all optional, defaults to 0):
            ``event_log_errors``, ``kernel_warnings``, ``bsod_indicators``,
            ``driver_timeouts``, ``mem_pressure_pct``, ``disk_latency_ms``,
            ``thermal_state``, ``service_status``.
        """
        normalised = self._normalise_os(raw_metrics)

        # Push scalar subset into HotBuffer.
        scalar_map: Dict[str, float] = {
            "os.mem_pressure_pct": normalised["mem_pressure_pct"],
            "os.disk_latency_ms": normalised["disk_latency_ms"],
            "os.event_log_errors": float(normalised["event_log_errors"]),
            "os.kernel_warnings": float(normalised["kernel_warnings"]),
            "os.bsod_indicators": float(normalised["bsod_indicators"]),
            "os.driver_timeouts": float(normalised["driver_timeouts"]),
        }
        try:
            self._hot.push_many(scalar_map)
        except Exception as exc:
            logger.debug("HotBuffer push_many failed: %s", exc)

        # Enqueue for background DB write.
        self._write_queue.put(("os", normalised))

    def batch_to_db(self, schema_manager: Any, metrics_batch: List[dict]) -> int:
        """Bulk-insert a list of pre-normalised metric dicts directly.

        Each dict must contain a ``"_type"`` key of ``"app"`` or ``"os"``.

        Parameters
        ----------
        schema_manager : SchemaManager
            The schema manager to use for insertion.
        metrics_batch : list[dict]
            Pre-normalised metric dicts.

        Returns
        -------
        int
            Number of rows successfully written.
        """
        written = 0
        for item in metrics_batch:
            item_type = item.get("_type", "app")
            try:
                if item_type == "os":
                    schema_manager.insert_os_telemetry(
                        event_log_errors=item.get("event_log_errors", 0),
                        kernel_warnings=item.get("kernel_warnings", 0),
                        bsod_indicators=item.get("bsod_indicators", 0),
                        driver_timeouts=item.get("driver_timeouts", 0),
                        mem_pressure_pct=item.get("mem_pressure_pct", 0.0),
                        disk_latency_ms=item.get("disk_latency_ms", 0.0),
                        thermal_state=item.get("thermal_state", "NORMAL"),
                        service_status=item.get("service_status", "OK"),
                    )
                else:
                    schema_manager.insert_app_telemetry(
                        pid=item.get("pid", 0),
                        name=item.get("name", ""),
                        cpu_pct=item.get("cpu_pct", 0.0),
                        ram_mb=item.get("ram_mb", 0.0),
                        vram_mb=item.get("vram_mb", 0.0),
                        gpu_pct=item.get("gpu_pct", 0.0),
                        thread_count=item.get("thread_count", 0),
                        handle_count=item.get("handle_count", 0),
                        response_ms=item.get("response_ms", 0.0),
                        renderer_active=item.get("renderer_active", False),
                        crash_count=item.get("crash_count", 0),
                        exit_code=item.get("exit_code", 0),
                        freeze_state=item.get("freeze_state", "NONE"),
                    )
                written += 1
            except Exception as exc:
                logger.error("batch_to_db insert failed: %s", exc)
        return written

    # ── normalisation ───────────────────────────────────────────────────────

    @staticmethod
    def _normalise_process(pid: int, raw: dict) -> dict:
        """Coerce raw collector output into the canonical app-telemetry schema."""
        return {
            "_type": "app",
            "pid": int(pid),
            "name": str(raw.get("name", "")),
            "cpu_pct": float(raw.get("cpu_pct", 0.0)),
            "ram_mb": float(raw.get("ram_mb", 0.0)),
            "vram_mb": float(raw.get("vram_mb", 0.0)),
            "gpu_pct": float(raw.get("gpu_pct", 0.0)),
            "thread_count": int(raw.get("thread_count", 0)),
            "handle_count": int(raw.get("handle_count", 0)),
            "response_ms": float(raw.get("response_ms", 0.0)),
            "renderer_active": bool(raw.get("renderer_active", False)),
            "crash_count": int(raw.get("crash_count", 0)),
            "exit_code": int(raw.get("exit_code", 0)),
            "freeze_state": str(raw.get("freeze_state", "NONE")),
        }

    @staticmethod
    def _normalise_os(raw: dict) -> dict:
        """Coerce raw collector output into the canonical os-telemetry schema."""
        return {
            "_type": "os",
            "event_log_errors": int(raw.get("event_log_errors", 0)),
            "kernel_warnings": int(raw.get("kernel_warnings", 0)),
            "bsod_indicators": int(raw.get("bsod_indicators", 0)),
            "driver_timeouts": int(raw.get("driver_timeouts", 0)),
            "mem_pressure_pct": float(raw.get("mem_pressure_pct", 0.0)),
            "disk_latency_ms": float(raw.get("disk_latency_ms", 0.0)),
            "thermal_state": str(raw.get("thermal_state", "NORMAL")),
            "service_status": str(raw.get("service_status", "OK")),
        }

    # ── background writer ───────────────────────────────────────────────────

    def _writer_loop(self) -> None:
        """Drain the write queue and batch-insert into DuckDB.

        Runs on a daemon thread.  Exits when it receives the ``_STOP``
        sentinel or ``_running`` is cleared.
        """
        batch: List[dict] = []
        last_flush = time.monotonic()

        while True:
            # Block up to flush_interval waiting for new items.
            try:
                item = self._write_queue.get(timeout=self._flush_interval)
                if item is _STOP:
                    # Drain anything remaining before exiting.
                    self._flush_batch(batch)
                    return
                record_type, data = item
                data_copy = dict(data)
                data_copy["_type"] = record_type
                batch.append(data_copy)
            except queue.Empty:
                pass

            # Flush when interval elapses or batch gets large.
            elapsed = time.monotonic() - last_flush
            if batch and (elapsed >= self._flush_interval or len(batch) >= 50):
                self._flush_batch(batch)
                batch = []
                last_flush = time.monotonic()

    def _flush_batch(self, batch: List[dict]) -> None:
        """Write accumulated records to DB via SchemaManager."""
        if not batch or self._schema is None:
            return
        try:
            written = self.batch_to_db(self._schema, batch)
            logger.debug("Flushed %d/%d telemetry records to DB.", written, len(batch))
        except Exception as exc:
            logger.error("Telemetry flush failed: %s", exc)

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return (
            f"TelemetryDispatcher(running={self._running}, "
            f"queue_depth={self._write_queue.qsize()})"
        )
