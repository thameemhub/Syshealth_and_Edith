"""
SysHealth+ v4.0 — Runtime Collector
Collects process tree via psutil, GPU process map via pynvml, handle leak detection.
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("SysHealth.Forensics.RuntimeCollector")

__all__ = ["collect_runtime"]


def _collect_process_tree() -> List[Dict[str, Any]]:
    """Snapshot current process tree with CPU/memory stats."""
    procs: List[Dict[str, Any]] = []
    try:
        import psutil
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent",
                                          "num_threads", "status", "create_time",
                                          "num_handles"]):
            try:
                info = proc.info
                procs.append({
                    "pid": info.get("pid"),
                    "name": info.get("name"),
                    "cpu_percent": info.get("cpu_percent"),
                    "memory_percent": round(info.get("memory_percent", 0), 2),
                    "num_threads": info.get("num_threads"),
                    "status": info.get("status"),
                    "create_time": info.get("create_time"),
                    "num_handles": info.get("num_handles"),
                })
            except Exception:
                pass
    except Exception as exc:
        logger.warning("Process tree collection failed: %s", exc)

    return procs


def _detect_handle_leaks(procs: List[Dict[str, Any]],
                         threshold: int = 10000) -> List[Dict[str, Any]]:
    """Flag processes with handle counts above threshold (possible leak)."""
    leaks: List[Dict[str, Any]] = []
    for p in procs:
        handles = p.get("num_handles")
        if handles is not None and handles > threshold:
            leaks.append({
                "pid": p["pid"],
                "name": p["name"],
                "num_handles": handles,
            })
    return leaks


def _collect_gpu_processes() -> Optional[List[Dict[str, Any]]]:
    """Get GPU process map via pynvml."""
    try:
        import pynvml
        pynvml.nvmlInit()
        device_count = pynvml.nvmlDeviceGetCount()
        gpu_procs: List[Dict[str, Any]] = []

        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            gpu_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode("utf-8")

            try:
                procs = pynvml.nvmlDeviceGetComputeRunningProcesses(handle)
            except Exception:
                procs = []

            try:
                graphics_procs = pynvml.nvmlDeviceGetGraphicsRunningProcesses(handle)
            except Exception:
                graphics_procs = []

            all_procs = []
            seen_pids = set()
            for p in list(procs) + list(graphics_procs):
                if p.pid not in seen_pids:
                    seen_pids.add(p.pid)
                    mem_mb = None
                    if hasattr(p, "usedGpuMemory") and p.usedGpuMemory:
                        mem_mb = round(p.usedGpuMemory / (1024 * 1024), 1)
                    all_procs.append({
                        "pid": p.pid,
                        "gpu_memory_mb": mem_mb,
                    })

            gpu_procs.append({
                "gpu_index": i,
                "gpu_name": gpu_name,
                "processes": all_procs,
            })

        pynvml.nvmlShutdown()
        return gpu_procs
    except Exception as exc:
        logger.info("GPU process collection not available: %s", exc)
        return None


def _get_system_summary() -> Dict[str, Any]:
    """Get overall system resource summary."""
    summary: Dict[str, Any] = {}
    try:
        import psutil
        vm = psutil.virtual_memory()
        summary["ram_total_gb"] = round(vm.total / (1024 ** 3), 2)
        summary["ram_used_gb"] = round(vm.used / (1024 ** 3), 2)
        summary["ram_percent"] = vm.percent
        summary["swap_total_gb"] = round(psutil.swap_memory().total / (1024 ** 3), 2)
        summary["swap_used_pct"] = psutil.swap_memory().percent
        summary["cpu_count_logical"] = psutil.cpu_count(logical=True)
        summary["cpu_count_physical"] = psutil.cpu_count(logical=False)
        summary["cpu_percent"] = psutil.cpu_percent(interval=None)
        summary["boot_time"] = psutil.boot_time()
    except Exception as exc:
        logger.warning("System summary failed: %s", exc)
    return summary


def collect_runtime() -> Dict[str, Any]:
    """Collect runtime process information, GPU processes, and handle leaks.

    Returns:
        Dictionary with process_tree, gpu_processes, handle_leaks, system_summary.
    """
    result: Dict[str, Any] = {
        "process_tree": [],
        "gpu_processes": None,
        "handle_leaks": [],
        "system_summary": {},
        "top_cpu_processes": [],
        "top_memory_processes": [],
    }

    # Process tree
    procs = _collect_process_tree()
    result["process_tree"] = procs
    result["total_processes"] = len(procs)

    # Handle leaks
    result["handle_leaks"] = _detect_handle_leaks(procs)

    # Top consumers
    cpu_sorted = sorted(
        [p for p in procs if p.get("cpu_percent") is not None],
        key=lambda x: x.get("cpu_percent", 0), reverse=True
    )
    result["top_cpu_processes"] = cpu_sorted[:10]

    mem_sorted = sorted(
        [p for p in procs if p.get("memory_percent") is not None],
        key=lambda x: x.get("memory_percent", 0), reverse=True
    )
    result["top_memory_processes"] = mem_sorted[:10]

    # GPU processes
    result["gpu_processes"] = _collect_gpu_processes()

    # System summary
    result["system_summary"] = _get_system_summary()

    logger.info("Runtime collection completed: %d processes, %d handle leaks",
                result["total_processes"], len(result["handle_leaks"]))
    return result
