"""
SysHealth+ v4.0 — GPU Analyzer
Detects TDR events, VRAM pressure, and ECC errors from collected data.
"""

import logging
from typing import Any, Dict, List, Optional

from engine.forensics import Finding

logger = logging.getLogger("SysHealth.Forensics.GPUAnalyzer")

__all__ = ["analyze_gpu"]


def analyze_gpu(hardware_data: Dict[str, Any],
                eventlog_data: Dict[str, Any],
                runtime_data: Dict[str, Any],
                buffer: Optional[Any] = None) -> List[Finding]:
    """Analyze GPU health: TDR events, VRAM pressure, ECC errors.

    Args:
        hardware_data: Output from hardware_collector.
        eventlog_data: Output from eventlog_collector.
        runtime_data: Output from runtime_collector.
        buffer: HotBuffer for live GPU metrics.

    Returns:
        List of Finding objects.
    """
    findings: List[Finding] = []

    # --- TDR events (GPU driver recovery) ---
    tdr_events = eventlog_data.get("tdr_events", [])
    tdr_count = len(tdr_events)

    if tdr_count > 10:
        findings.append(Finding(
            component="GPU",
            severity="CRITICAL",
            technical_msg=f"TDR (Timeout Detection and Recovery) events: {tdr_count} in last 90 days.",
            human_msg=(
                f"The graphics driver crashed and recovered {tdr_count} times. "
                "This is a serious sign of GPU instability — the graphics card may be failing, "
                "overheating, or have a driver compatibility issue."
            ),
            evidence={"tdr_count": tdr_count, "events": tdr_events[:5]},
            score_impact=20.0,
        ))
    elif tdr_count > 3:
        findings.append(Finding(
            component="GPU",
            severity="WARNING",
            technical_msg=f"Moderate TDR events: {tdr_count} in last 90 days.",
            human_msg=(
                f"The graphics driver has crashed {tdr_count} times recently. "
                "This may be caused by overheating, unstable overclocks, or aging hardware."
            ),
            evidence={"tdr_count": tdr_count},
            score_impact=10.0,
        ))
    elif tdr_count == 0:
        findings.append(Finding(
            component="GPU",
            severity="OK",
            technical_msg="No TDR events detected in event logs.",
            human_msg="The graphics driver has been stable with no crash/recovery events.",
            score_impact=0.0,
        ))

    # --- VRAM pressure from live data ---
    gpu_temp = None
    gpu_load = None
    vram_used = None

    if buffer is not None:
        try:
            gpu_temp = buffer.get_latest("gpu_temp")
            gpu_load = buffer.get_latest("gpu_load")
            vram_used = buffer.get_latest("gpu_vram_used_mb")
        except Exception:
            pass

    # Check VRAM from GPU processes
    gpu_procs = runtime_data.get("gpu_processes")
    if gpu_procs:
        for gpu in gpu_procs:
            total_vram_mb = 0
            for proc in gpu.get("processes", []):
                mem = proc.get("gpu_memory_mb")
                if mem:
                    total_vram_mb += mem

            if total_vram_mb > 0:
                findings.append(Finding(
                    component="GPU",
                    severity="INFO",
                    technical_msg=(
                        f"GPU '{gpu.get('gpu_name')}' has {len(gpu.get('processes', []))} "
                        f"processes using ~{total_vram_mb:.0f} MB VRAM."
                    ),
                    human_msg=(
                        f"GPU processes are using {total_vram_mb:.0f} MB of video memory. "
                        "This is normal for active graphics workloads."
                    ),
                    evidence={"gpu_name": gpu.get("gpu_name"), "total_vram_mb": total_vram_mb},
                    score_impact=0.0,
                ))

    # GPU adapter RAM from WMI
    video_controllers = hardware_data.get("video_controllers", [])
    for vc in video_controllers:
        adapter_ram = vc.get("AdapterRAM")
        driver_ver = vc.get("DriverVersion")
        status = vc.get("Status")

        if status and status.lower() != "ok":
            findings.append(Finding(
                component="GPU",
                severity="WARNING",
                technical_msg=f"GPU '{vc.get('Name')}' status: {status}. Driver: {driver_ver}.",
                human_msg=(
                    f"The graphics card '{vc.get('Name')}' is reporting a non-OK status ({status}). "
                    "This could indicate a driver problem or hardware issue."
                ),
                evidence={"gpu_name": vc.get("Name"), "status": status, "driver": driver_ver},
                score_impact=12.0,
            ))

    # --- ECC errors from SMART data on GPU (if NVMe controller) ---
    # GPU ECC is typically available via pynvml
    try:
        import pynvml
        pynvml.nvmlInit()
        count = pynvml.nvmlDeviceGetCount()
        for i in range(count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            gpu_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode("utf-8")

            # Check ECC errors
            try:
                ecc_mode = pynvml.nvmlDeviceGetEccMode(handle)
                if ecc_mode.current:
                    sbe = pynvml.nvmlDeviceGetTotalEccErrors(
                        handle, pynvml.NVML_SINGLE_BIT_ECC, pynvml.NVML_VOLATILE_ECC
                    )
                    dbe = pynvml.nvmlDeviceGetTotalEccErrors(
                        handle, pynvml.NVML_DOUBLE_BIT_ECC, pynvml.NVML_VOLATILE_ECC
                    )
                    if dbe > 0:
                        findings.append(Finding(
                            component="GPU",
                            severity="CRITICAL",
                            technical_msg=f"GPU '{gpu_name}' double-bit ECC errors: {dbe}.",
                            human_msg=(
                                f"GPU '{gpu_name}' has uncorrectable memory errors ({dbe}). "
                                "This indicates failing GPU VRAM that can cause visual artifacts and crashes."
                            ),
                            evidence={"gpu": gpu_name, "dbe": dbe, "sbe": sbe},
                            score_impact=25.0,
                        ))
                    elif sbe > 100:
                        findings.append(Finding(
                            component="GPU",
                            severity="WARNING",
                            technical_msg=f"GPU '{gpu_name}' single-bit ECC errors: {sbe}.",
                            human_msg=(
                                f"GPU '{gpu_name}' has correctable memory errors ({sbe}). "
                                "These are being handled but may indicate early VRAM degradation."
                            ),
                            evidence={"gpu": gpu_name, "sbe": sbe},
                            score_impact=8.0,
                        ))
            except Exception:
                pass  # ECC not supported on this GPU

        pynvml.nvmlShutdown()
    except Exception:
        pass  # pynvml not available or no NVIDIA GPU

    # GPU thermal from live buffer
    if gpu_temp is not None and gpu_temp > 90:
        findings.append(Finding(
            component="GPU",
            severity="WARNING",
            technical_msg=f"GPU temperature elevated: {gpu_temp:.1f}°C.",
            human_msg=(
                f"GPU is running at {gpu_temp:.1f}°C which is above safe limits. "
                "This can cause thermal throttling, instability, and reduced GPU lifespan."
            ),
            evidence={"gpu_temp": gpu_temp},
            score_impact=10.0,
        ))

    return findings
