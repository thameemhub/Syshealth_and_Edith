"""
SysHealth+ v4.0 — SMART Collector
Reads SMART data from all detected drives using smartctl (JSON mode).
Supports both ATA-8 SMART attributes and NVMe SMART/Health Information (SMART-2).
"""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("SysHealth.Forensics.SmartCollector")

__all__ = ["collect_smart"]

# ATA SMART attribute IDs considered critical
CRITICAL_ATA_IDS: Dict[int, str] = {
    1:   "Raw_Read_Error_Rate",
    5:   "Reallocated_Sector_Ct",
    7:   "Seek_Error_Rate",
    10:  "Spin_Retry_Count",
    184: "End-to-End_Error",
    187: "Reported_Uncorrectable_Errors",
    188: "Command_Timeout",
    196: "Reallocated_Event_Count",
    197: "Current_Pending_Sector",
    198: "Offline_Uncorrectable",
    199: "UDMA_CRC_Error_Count",
    200: "Multi_Zone_Error_Rate",
}

# Informational / wear IDs
WEAR_ATA_IDS: Dict[int, str] = {
    9:   "Power_On_Hours",
    12:  "Power_Cycle_Count",
    173: "Wear_Leveling_Count",
    177: "Wear_Leveling_Count",
    190: "Airflow_Temperature",
    194: "Temperature_Celsius",
    231: "SSD_Life_Left",
    232: "Endurance_Remaining",
    233: "Media_Wearout_Indicator",
    241: "Total_LBAs_Written",
    242: "Total_LBAs_Read",
}


def _get_smartctl_path() -> str:
    """Locate bundled or system smartctl binary."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable)))
    else:
        base = Path(__file__).resolve().parents[3] / "bin"

    if sys.platform == "win32":
        path = base / "smartctl.exe"
        return str(path) if path.exists() else "smartctl"
    else:
        path = base / "smartctl"
        return str(path) if path.exists() else "smartctl"


def _run_smartctl(args: List[str]) -> Optional[Dict[str, Any]]:
    """Run smartctl with given arguments and return parsed JSON or None."""
    smartctl = _get_smartctl_path()
    cmd = [smartctl] + args

    run_kwargs: Dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": 20,
    }
    if sys.platform == "win32":
        run_kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW

    try:
        proc = subprocess.run(cmd, **run_kwargs)
        # smartctl may return non-zero for warnings; only reject if no output
        if not proc.stdout or not proc.stdout.strip():
            logger.warning("smartctl returned empty output for %s", args)
            return None
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        logger.warning("smartctl JSON parse error: %s", exc)
        return None
    except subprocess.TimeoutExpired:
        logger.warning("smartctl timed out for %s", args)
        return None
    except FileNotFoundError:
        logger.warning("smartctl binary not found")
        return None
    except Exception as exc:
        logger.warning("smartctl error: %s", exc)
        return None


def _parse_ata_drive(data: Dict[str, Any], device_path: str) -> Dict[str, Any]:
    """Parse ATA/SATA SMART attributes from smartctl JSON."""
    drive_info: Dict[str, Any] = {
        "device": device_path,
        "type": "ATA",
        "model": data.get("model_name", data.get("model_family")),
        "serial": data.get("serial_number"),
        "firmware": data.get("firmware_version"),
        "health_passed": data.get("smart_status", {}).get("passed"),
        "temperature": data.get("temperature", {}).get("current"),
        "power_on_hours": data.get("power_on_time", {}).get("hours"),
        "power_cycle_count": None,
        "critical_attributes": {},
        "wear_attributes": {},
        "all_attributes": {},
    }

    table = data.get("ata_smart_attributes", {}).get("table", [])
    for attr in table:
        attr_id = attr.get("id")
        attr_name = attr.get("name", f"Attr_{attr_id}")
        raw_val = attr.get("raw", {}).get("value")
        norm_val = attr.get("value")
        worst_val = attr.get("worst")
        thresh_val = attr.get("thresh")

        entry = {
            "id": attr_id,
            "name": attr_name,
            "raw": raw_val,
            "normalized": norm_val,
            "worst": worst_val,
            "threshold": thresh_val,
        }

        drive_info["all_attributes"][attr_id] = entry

        if attr_id in CRITICAL_ATA_IDS:
            drive_info["critical_attributes"][attr_id] = entry
        if attr_id in WEAR_ATA_IDS:
            drive_info["wear_attributes"][attr_id] = entry

        # Extract specific values
        if attr_id == 5:
            drive_info["reallocated_sectors"] = raw_val or 0
        elif attr_id == 197:
            drive_info["pending_sectors"] = raw_val or 0
        elif attr_id == 198:
            drive_info["offline_uncorrectable"] = raw_val or 0
        elif attr_id == 12:
            drive_info["power_cycle_count"] = raw_val
        elif attr_id in (190, 194) and drive_info["temperature"] is None:
            drive_info["temperature"] = raw_val

    # Life remaining from wear attributes
    for wear_id in (231, 177, 173, 233, 232):
        if wear_id in drive_info["all_attributes"]:
            val = drive_info["all_attributes"][wear_id].get("normalized")
            if val is not None:
                drive_info["life_remaining_pct"] = val
                break

    # Error log count
    error_log = data.get("ata_smart_error_log", {})
    drive_info["error_log_count"] = error_log.get("summary", {}).get("count", 0)

    # Self-test log
    self_tests = data.get("ata_smart_self_test_log", {})
    test_table = self_tests.get("standard", {}).get("table", [])
    drive_info["self_test_count"] = len(test_table)
    drive_info["last_test_status"] = test_table[0].get("status", {}).get("string") if test_table else None

    return drive_info


def _parse_nvme_drive(data: Dict[str, Any], device_path: str) -> Dict[str, Any]:
    """Parse NVMe SMART/Health Information Log from smartctl JSON."""
    nvme_log = data.get("nvme_smart_health_information_log", {})

    drive_info: Dict[str, Any] = {
        "device": device_path,
        "type": "NVMe",
        "model": data.get("model_name"),
        "serial": data.get("serial_number"),
        "firmware": data.get("firmware_version"),
        "health_passed": data.get("smart_status", {}).get("passed"),
        "temperature": nvme_log.get("temperature"),
        "power_on_hours": nvme_log.get("power_on_hours"),
        "power_cycle_count": nvme_log.get("power_cycles"),
        "percentage_used": nvme_log.get("percentage_used"),
        "available_spare": nvme_log.get("available_spare"),
        "available_spare_threshold": nvme_log.get("available_spare_threshold"),
        "critical_warning": nvme_log.get("critical_warning"),
        "media_errors": nvme_log.get("media_errors"),
        "num_err_log_entries": nvme_log.get("num_err_log_entries"),
        "unsafe_shutdowns": nvme_log.get("unsafe_shutdowns"),
        "data_units_read": nvme_log.get("data_units_read"),
        "data_units_written": nvme_log.get("data_units_written"),
        "host_reads": nvme_log.get("host_reads"),
        "host_writes": nvme_log.get("host_writes"),
        "critical_attributes": {},
        "all_attributes": {},
    }

    # Compute life remaining
    pct_used = nvme_log.get("percentage_used")
    if pct_used is not None:
        drive_info["life_remaining_pct"] = max(0, 100 - pct_used)

    # Fix Kelvin temperatures
    if drive_info["temperature"] and drive_info["temperature"] > 200:
        drive_info["temperature"] = drive_info["temperature"] - 273

    # Total written in GB
    units_written = nvme_log.get("data_units_written")
    if units_written is not None:
        drive_info["total_written_gb"] = round((units_written * 512000) / (1024 ** 3), 2)
    else:
        drive_info["total_written_gb"] = None

    # Flag critical attributes
    if nvme_log.get("critical_warning", 0) > 0:
        drive_info["critical_attributes"]["critical_warning"] = nvme_log["critical_warning"]
    if nvme_log.get("media_errors", 0) > 0:
        drive_info["critical_attributes"]["media_errors"] = nvme_log["media_errors"]
    spare = nvme_log.get("available_spare")
    spare_thresh = nvme_log.get("available_spare_threshold")
    if spare is not None and spare_thresh is not None and spare <= spare_thresh:
        drive_info["critical_attributes"]["spare_below_threshold"] = True

    return drive_info


def collect_smart() -> Dict[str, Any]:
    """Collect SMART data from all detected drives.

    Returns:
        Dictionary with 'drives' list and 'scan_error' if scan failed.
    """
    result: Dict[str, Any] = {"drives": [], "scan_error": None}

    scan_data = _run_smartctl(["--scan", "-j"])
    if scan_data is None:
        result["scan_error"] = "smartctl scan failed or not available"
        logger.warning("smartctl --scan failed")
        return result

    devices = scan_data.get("devices", [])
    if not devices:
        result["scan_error"] = "No drives detected by smartctl"
        logger.info("No drives found in smartctl --scan")
        return result

    for dev in devices:
        device_path = dev.get("name", "")
        dev_type = dev.get("type", "auto")

        # Get full SMART data with JSON output
        detail_data = _run_smartctl(["-a", "--json=o", "-d", dev_type, device_path])
        if detail_data is None:
            logger.warning("Failed to read SMART from %s", device_path)
            result["drives"].append({
                "device": device_path,
                "type": "unknown",
                "error": "Failed to read SMART data",
            })
            continue

        # Determine drive type and parse
        if "nvme_smart_health_information_log" in detail_data:
            drive_info = _parse_nvme_drive(detail_data, device_path)
        elif "ata_smart_attributes" in detail_data:
            drive_info = _parse_ata_drive(detail_data, device_path)
        else:
            # Unknown type — capture what we can
            drive_info = {
                "device": device_path,
                "type": dev_type,
                "model": detail_data.get("model_name"),
                "serial": detail_data.get("serial_number"),
                "health_passed": detail_data.get("smart_status", {}).get("passed"),
                "temperature": detail_data.get("temperature", {}).get("current"),
                "power_on_hours": detail_data.get("power_on_time", {}).get("hours"),
            }

        result["drives"].append(drive_info)

    logger.info("SMART collection completed: %d drives", len(result["drives"]))
    return result
