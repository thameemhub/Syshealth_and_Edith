"""
SysHealth+ v4.0 — Event Log Collector
Reads Windows Event Log (System/Application/Security) for hardware errors,
BSODs, and scans for minidump files.
"""

import glob
import logging
import os
import struct
import subprocess
import sys
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger("SysHealth.Forensics.EventLogCollector")

__all__ = ["collect_eventlog"]

# Key Event IDs for hardware forensics
BSOD_EVENT_ID = 1001          # BugCheck in System log
UNEXPECTED_SHUTDOWN = 6008    # Unexpected shutdown
DISK_ERROR_IDS = [7, 11, 15, 51, 52, 55, 129, 153]
MEMORY_ERROR_IDS = [1, 2]     # MemoryDiagnostics-Results
WHEA_EVENT_IDS = [17, 18, 19, 20, 47]  # Windows Hardware Error Architecture
TDR_EVENT_IDS = [4101]        # Display driver TDR
DRIVER_CRASH_IDS = [7000, 7001, 7009, 7023, 7024, 7026, 7031, 7034]


def _query_event_log_ps(log_name: str, event_ids: List[int],
                        days: int = 90, max_events: int = 100) -> List[Dict[str, Any]]:
    """Query Windows Event Log via PowerShell Get-WinEvent."""
    if sys.platform != "win32":
        return []

    try:
        # Build filter
        id_filter = ",".join(str(i) for i in event_ids)
        start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")

        ps_cmd = (
            f"Get-WinEvent -FilterHashtable @{{"
            f"LogName='{log_name}';"
            f"Id={id_filter};"
            f"StartTime='{start_date}'"
            f"}} -MaxEvents {max_events} -ErrorAction SilentlyContinue | "
            f"Select-Object TimeCreated,Id,LevelDisplayName,Message | "
            f"ConvertTo-Json -Compress"
        )

        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", ps_cmd],
            capture_output=True, text=True, timeout=30,
            creationflags=0x08000000 if sys.platform == "win32" else 0,
        )

        if proc.returncode != 0 or not proc.stdout.strip():
            return []

        import json
        data = json.loads(proc.stdout)
        if isinstance(data, dict):
            data = [data]

        events: List[Dict[str, Any]] = []
        for evt in data:
            events.append({
                "time": evt.get("TimeCreated"),
                "id": evt.get("Id"),
                "level": evt.get("LevelDisplayName"),
                "message": (evt.get("Message") or "")[:500],
            })
        return events

    except subprocess.TimeoutExpired:
        logger.warning("Event log query timed out for %s", log_name)
        return []
    except Exception as exc:
        logger.warning("Event log query failed for %s: %s", log_name, exc)
        return []


def _scan_minidumps() -> List[Dict[str, Any]]:
    """Scan for minidump files in the default Windows location."""
    dumps: List[Dict[str, Any]] = []
    if sys.platform != "win32":
        return dumps

    minidump_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Minidump")
    if not os.path.isdir(minidump_dir):
        logger.info("No Minidump directory found at %s", minidump_dir)
        return dumps

    try:
        dmp_files = glob.glob(os.path.join(minidump_dir, "*.dmp"))
        for dmp_path in sorted(dmp_files, key=os.path.getmtime, reverse=True)[:20]:
            try:
                stat = os.stat(dmp_path)
                dump_info: Dict[str, Any] = {
                    "filename": os.path.basename(dmp_path),
                    "path": dmp_path,
                    "size_bytes": stat.st_size,
                    "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                }

                # Try to read bugcheck code from minidump header
                bugcheck = _read_minidump_bugcheck(dmp_path)
                if bugcheck:
                    dump_info["bugcheck_code"] = bugcheck

                dumps.append(dump_info)
            except Exception as exc:
                logger.warning("Error reading minidump %s: %s", dmp_path, exc)
    except Exception as exc:
        logger.warning("Minidump scan error: %s", exc)

    return dumps


def _read_minidump_bugcheck(dmp_path: str) -> Optional[str]:
    """Attempt to read the BugCheckCode from a Windows minidump file header."""
    try:
        with open(dmp_path, "rb") as f:
            sig = f.read(4)
            if sig != b"MDMP":
                return None

            # Skip to bugcheck code offset — this varies by dump type
            # For kernel minidumps, offset 0x20 typically has the bugcheck data
            f.seek(0x20)
            raw = f.read(4)
            if len(raw) == 4:
                code = struct.unpack("<I", raw)[0]
                if code > 0:
                    return f"0x{code:08X}"
        return None
    except Exception:
        return None


def _query_wer_reports() -> List[Dict[str, Any]]:
    """Scan Windows Error Reporting (WER) report queue."""
    reports: List[Dict[str, Any]] = []
    if sys.platform != "win32":
        return reports

    wer_paths = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "WER", "ReportQueue"),
        os.path.join(os.environ.get("ProgramData", ""), "Microsoft", "Windows", "WER", "ReportQueue"),
    ]

    for wer_dir in wer_paths:
        if not os.path.isdir(wer_dir):
            continue
        try:
            for entry in os.listdir(wer_dir):
                report_dir = os.path.join(wer_dir, entry)
                if not os.path.isdir(report_dir):
                    continue

                report_ini = os.path.join(report_dir, "Report.wer")
                if not os.path.exists(report_ini):
                    continue

                try:
                    with open(report_ini, "r", errors="ignore") as f:
                        content = f.read(2048)

                    report: Dict[str, Any] = {"folder": entry}
                    for line in content.splitlines():
                        if "=" in line:
                            key, _, val = line.partition("=")
                            key = key.strip()
                            val = val.strip()
                            if key in ("EventType", "Sig[0].Name", "Sig[0].Value",
                                       "Sig[1].Name", "Sig[1].Value",
                                       "FriendlyEventName", "AppName", "AppPath"):
                                report[key] = val
                    reports.append(report)
                except Exception:
                    pass
        except Exception as exc:
            logger.warning("WER scan error in %s: %s", wer_dir, exc)

    return reports[:20]


def collect_eventlog(days: int = 90) -> Dict[str, Any]:
    """Collect event log data for forensic analysis.

    Args:
        days: Number of days to look back for events.

    Returns:
        Dictionary with bsod_events, disk_errors, memory_errors,
        whea_errors, driver_errors, minidumps, wer_reports, and counts.
    """
    result: Dict[str, Any] = {
        "bsod_events": [],
        "unexpected_shutdowns": [],
        "disk_errors": [],
        "memory_errors": [],
        "whea_errors": [],
        "tdr_events": [],
        "driver_errors": [],
        "minidumps": [],
        "wer_reports": [],
        "summary": {},
    }

    if sys.platform != "win32":
        result["summary"]["platform"] = "non-windows"
        return result

    # BSOD events (BugCheck 1001)
    result["bsod_events"] = _query_event_log_ps("System", [BSOD_EVENT_ID], days)

    # Unexpected shutdowns
    result["unexpected_shutdowns"] = _query_event_log_ps("System", [UNEXPECTED_SHUTDOWN], days)

    # Disk errors
    result["disk_errors"] = _query_event_log_ps("System", DISK_ERROR_IDS, days)

    # Memory diagnostic results
    result["memory_errors"] = _query_event_log_ps(
        "Microsoft-Windows-MemoryDiagnostics-Results/Debug",
        MEMORY_ERROR_IDS, days
    )

    # WHEA hardware errors
    result["whea_errors"] = _query_event_log_ps("System", WHEA_EVENT_IDS, days)

    # TDR events (GPU driver recovery)
    result["tdr_events"] = _query_event_log_ps("System", TDR_EVENT_IDS, days)

    # Driver / service errors
    result["driver_errors"] = _query_event_log_ps("System", DRIVER_CRASH_IDS, days, max_events=50)

    # Minidump scan
    result["minidumps"] = _scan_minidumps()

    # WER reports
    result["wer_reports"] = _query_wer_reports()

    # Summary counts
    result["summary"] = {
        "bsod_count": len(result["bsod_events"]),
        "unexpected_shutdown_count": len(result["unexpected_shutdowns"]),
        "disk_error_count": len(result["disk_errors"]),
        "memory_error_count": len(result["memory_errors"]),
        "whea_error_count": len(result["whea_errors"]),
        "tdr_event_count": len(result["tdr_events"]),
        "driver_error_count": len(result["driver_errors"]),
        "minidump_count": len(result["minidumps"]),
        "wer_report_count": len(result["wer_reports"]),
        "days_scanned": days,
    }

    logger.info("Event log collection completed: %d BSODs, %d disk errors, %d minidumps",
                result["summary"]["bsod_count"],
                result["summary"]["disk_error_count"],
                result["summary"]["minidump_count"])
    return result
