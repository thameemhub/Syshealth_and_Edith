"""
EDITH 3.0 — Process Collector
Collects per-process metrics every 1–2 seconds via psutil.
Writes aggregated stats to HotBuffer and per-PID snapshots to ExtendedBuffer.
Tracks process lifetimes to detect disappearances (potential crashes).

Never call psutil from the UI thread — this runs exclusively on its own QThread.
"""

import logging
import time
import threading
from typing import Dict, List, Optional, Set, Tuple

import psutil
from PyQt6.QtCore import QThread, pyqtSignal

# ── Optional imports (guarded) ───────────────────────────────────────────────
_HAS_PYNVML = False
try:
    import pynvml
    pynvml.nvmlInit()
    _HAS_PYNVML = True
except Exception:
    pynvml = None  # type: ignore[assignment]

logger = logging.getLogger("edith.monitoring.process_collector")


class ProcessCollector(QThread):
    """QThread that polls every process via psutil and emits summary stats.

    Injected dependencies (no circular imports):
        hot_buffer      – engine.hot_buffer.HotBuffer instance
        extended_buffer  – engine.edith.hotbuffer.extended_buffer.ExtendedBuffer
        permission_profile – engine.edith.permissions.permission_profile.PermissionProfile
    """

    # Emits a dict of summary stats each cycle
    data_collected = pyqtSignal(dict)

    # ── Constants ────────────────────────────────────────────────────────────
    POLL_INTERVAL_SEC: float = 1.5
    _GPU_HANDLE_CACHE_TTL: float = 30.0  # refresh GPU handle list every 30s

    def __init__(
        self,
        hot_buffer,
        extended_buffer,
        permission_profile,
        poll_interval: float = 1.5,
        parent=None,
    ):
        super().__init__(parent)
        self._hot_buffer = hot_buffer
        self._extended_buffer = extended_buffer
        self._perm = permission_profile
        self.POLL_INTERVAL_SEC = max(0.5, poll_interval)

        self._running = False
        self._lock = threading.RLock()

        # Lifetime tracking
        self._previous_pids: Set[int] = set()
        self._process_exit_info: Dict[int, dict] = {}  # pid → last known info
        self._crash_counts: Dict[str, int] = {}  # name → crash counter

        # GPU handle cache
        self._gpu_handles: list = []
        self._gpu_handle_ts: float = 0.0
        self._gpu_pid_map: Dict[int, dict] = {}  # pid → {vram_mb, gpu_pct}

        self.setObjectName("EDITH-ProcessCollector")

    # ── QThread lifecycle ────────────────────────────────────────────────────

    def run(self) -> None:
        """Main collection loop — runs on a dedicated thread."""
        self._running = True
        logger.info("ProcessCollector started (interval=%.1fs)", self.POLL_INTERVAL_SEC)

        # Pre-warm: populate _previous_pids so the first cycle doesn't
        # report every existing process as "disappeared".
        try:
            self._previous_pids = set(psutil.pids())
        except Exception as exc:
            logger.warning("Failed to pre-warm PID list: %s", exc)

        while self._running:
            cycle_start = time.monotonic()
            try:
                summary = self._collect_cycle()
                self.data_collected.emit(summary)
            except Exception as exc:
                logger.error("ProcessCollector cycle error: %s", exc, exc_info=True)

            elapsed = time.monotonic() - cycle_start
            sleep_time = max(0.0, self.POLL_INTERVAL_SEC - elapsed)
            if sleep_time > 0:
                # Use QThread.msleep so Qt can still process quit requests
                self.msleep(int(sleep_time * 1000))

    def stop(self) -> None:
        """Signal the thread to stop gracefully."""
        self._running = False
        self.requestInterruption()

    # ── Core collection ──────────────────────────────────────────────────────

    def _collect_cycle(self) -> dict:
        """Run one full collection cycle. Returns summary dict."""
        current_pids: Set[int] = set()
        snapshots: List[dict] = []
        total_cpu: float = 0.0
        total_ram_mb: float = 0.0
        total_threads: int = 0

        # Refresh GPU info if available
        self._refresh_gpu_map()

        for proc in psutil.process_iter(
            attrs=[
                "pid", "name", "cpu_percent", "memory_info",
                "num_threads", "num_handles", "create_time",
                "cmdline", "status",
            ]
        ):
            try:
                info = proc.info  # type: ignore[attr-defined]
                pid: int = info["pid"]
                name: str = info["name"] or f"pid-{pid}"
                current_pids.add(pid)

                # ── Per-process metrics ──────────────────────────────────
                cpu_pct: float = info.get("cpu_percent") or 0.0
                mem_info = info.get("memory_info")
                ram_mb: float = (mem_info.rss / (1024 * 1024)) if mem_info else 0.0
                thread_count: int = info.get("num_threads") or 0
                handle_count: int = info.get("num_handles") or 0

                # Response latency: time since process was created
                create_time = info.get("create_time") or 0.0
                response_ms: float = 0.0
                if create_time > 0:
                    response_ms = (time.time() - create_time) * 1000.0

                # Renderer detection
                cmdline = info.get("cmdline") or []
                renderer_active: bool = any(
                    "--type=renderer" in arg for arg in cmdline
                )

                # Status / freeze detection
                status_str = info.get("status") or "running"
                freeze_state: str = "normal"
                if status_str in ("stopped", "zombie", "dead"):
                    freeze_state = "frozen"
                elif status_str == "sleeping" and cpu_pct == 0.0 and thread_count > 0:
                    freeze_state = "suspected"

                # GPU metrics
                gpu_info = self._gpu_pid_map.get(pid, {})
                vram_mb: float = gpu_info.get("vram_mb", 0.0)
                gpu_pct: float = gpu_info.get("gpu_pct", 0.0)

                # Crash count (accumulated from lifetime tracking)
                crash_count = self._crash_counts.get(name, 0)

                snapshot = {
                    "pid": pid,
                    "name": name,
                    "cpu_pct": cpu_pct,
                    "ram_mb": round(ram_mb, 2),
                    "vram_mb": round(vram_mb, 2),
                    "gpu_pct": round(gpu_pct, 2),
                    "thread_count": thread_count,
                    "handle_count": handle_count,
                    "response_ms": round(response_ms, 1),
                    "renderer_active": renderer_active,
                    "crash_count": crash_count,
                    "exit_code": None,  # only set on disappearance
                    "freeze_state": freeze_state,
                    "ts": int(time.time()),
                }

                snapshots.append(snapshot)
                total_cpu += cpu_pct
                total_ram_mb += ram_mb
                total_threads += thread_count

                # Store last-known info for disappearance tracking
                with self._lock:
                    self._process_exit_info[pid] = {
                        "name": name,
                        "cpu_pct": cpu_pct,
                        "ram_mb": ram_mb,
                        "renderer_active": renderer_active,
                        "ts": int(time.time()),
                    }

            except psutil.NoSuchProcess:
                # Process vanished between iteration start and access
                continue
            except psutil.AccessDenied:
                # No permission — skip silently
                continue
            except Exception as exc:
                logger.debug("Error reading process: %s", exc)
                continue

        # ── Detect disappeared processes ─────────────────────────────────
        disappeared = self._previous_pids - current_pids
        self._handle_disappeared(disappeared)

        # ── Update previous PID set ──────────────────────────────────────
        with self._lock:
            self._previous_pids = current_pids

        # ── Write to ExtendedBuffer (per-PID snapshots) ──────────────────
        for snap in snapshots:
            try:
                self._extended_buffer.put_process_snapshot(snap["pid"], snap)
            except Exception as exc:
                logger.debug("ExtendedBuffer write error (pid=%d): %s", snap["pid"], exc)

        # ── Write aggregated stats to HotBuffer ──────────────────────────
        proc_count = len(current_pids)
        summary = {
            "edith:proc_count": float(proc_count),
            "edith:total_cpu": round(total_cpu, 2),
            "edith:total_ram_mb": round(total_ram_mb, 2),
            "edith:total_threads": float(total_threads),
            "edith:disappeared_count": float(len(disappeared)),
        }
        try:
            self._hot_buffer.push_many(summary)
        except Exception as exc:
            logger.warning("HotBuffer push_many failed: %s", exc)

        return summary

    # ── Disappeared-process handling ─────────────────────────────────────────

    def _handle_disappeared(self, disappeared_pids: Set[int]) -> None:
        """Track processes that vanished — potential crashes or normal exits."""
        if not disappeared_pids:
            return

        with self._lock:
            for pid in disappeared_pids:
                last_info = self._process_exit_info.pop(pid, None)
                if last_info is None:
                    continue

                name = last_info.get("name", f"pid-{pid}")

                # Try to retrieve exit code via psutil (best effort)
                exit_code: Optional[int] = None
                try:
                    p = psutil.Process(pid)
                    exit_code = p.wait(timeout=0)
                except (psutil.NoSuchProcess, psutil.TimeoutExpired):
                    pass
                except Exception:
                    pass

                # A non-zero / unknown exit code with certain heuristics
                # indicates a likely crash rather than a clean shutdown.
                is_crash = (
                    exit_code is not None and exit_code != 0
                ) or last_info.get("renderer_active", False)

                if is_crash:
                    self._crash_counts[name] = self._crash_counts.get(name, 0) + 1
                    logger.info(
                        "Process disappeared (likely crash): name=%s pid=%d exit=%s",
                        name, pid, exit_code,
                    )
                    try:
                        self._extended_buffer.put_crash_signature({
                            "pid": pid,
                            "name": name,
                            "crash_type": "abnormal_exit",
                            "exit_code": exit_code,
                            "faulting_module": "unknown",
                            "timestamp": int(time.time()),
                            "signature": f"{name}:abnormal_exit:{exit_code}",
                            "details": last_info,
                        })
                    except Exception as exc:
                        logger.debug("Failed to store crash signature: %s", exc)

    # ── GPU helpers ──────────────────────────────────────────────────────────

    def _refresh_gpu_map(self) -> None:
        """Build a pid → {vram_mb, gpu_pct} map from pynvml.

        Refreshes GPU handle list every _GPU_HANDLE_CACHE_TTL seconds.
        """
        if not _HAS_PYNVML or not self._perm.has_gpu:
            return

        now = time.monotonic()
        if (now - self._gpu_handle_ts) > self._GPU_HANDLE_CACHE_TTL or not self._gpu_handles:
            try:
                count = pynvml.nvmlDeviceGetCount()
                self._gpu_handles = [
                    pynvml.nvmlDeviceGetHandleByIndex(i) for i in range(count)
                ]
                self._gpu_handle_ts = now
            except pynvml.NVMLError as exc:
                logger.debug("NVML device enumeration failed: %s", exc)
                self._gpu_handles = []
                return

        gpu_map: Dict[int, dict] = {}
        for handle in self._gpu_handles:
            try:
                procs = pynvml.nvmlDeviceGetComputeRunningProcesses(handle)
            except pynvml.NVMLError:
                procs = []
            try:
                gfx_procs = pynvml.nvmlDeviceGetGraphicsRunningProcesses(handle)
            except pynvml.NVMLError:
                gfx_procs = []

            # GPU utilisation per-device (shared across processes as approximation)
            device_gpu_pct: float = 0.0
            try:
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                device_gpu_pct = float(util.gpu)
            except pynvml.NVMLError:
                pass

            all_procs = list(procs) + list(gfx_procs)
            unique_pids = set()
            for p in all_procs:
                pid = p.pid
                if pid in unique_pids:
                    continue
                unique_pids.add(pid)
                vram_bytes = getattr(p, "usedGpuMemory", 0) or 0
                existing = gpu_map.get(pid, {"vram_mb": 0.0, "gpu_pct": 0.0})
                existing["vram_mb"] += vram_bytes / (1024 * 1024)
                # Approximate per-process GPU % — split evenly among GPU-using pids
                existing["gpu_pct"] = device_gpu_pct
                gpu_map[pid] = existing

        self._gpu_pid_map = gpu_map

    # ── Public accessors ─────────────────────────────────────────────────────

    def get_crash_counts(self) -> Dict[str, int]:
        """Return a copy of the crash-count accumulator."""
        with self._lock:
            return dict(self._crash_counts)

    def get_previous_pids(self) -> Set[int]:
        """Return the PID set from the last collection cycle."""
        with self._lock:
            return set(self._previous_pids)
