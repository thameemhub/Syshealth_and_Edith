"""
SysHealth+ v4.0 — Battery Collector
Collects battery telemetry via Win32_Battery WMI and powercfg /batteryreport.
Calculates wear percentage from design vs full-charge capacity.
"""

import logging
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, Optional

logger = logging.getLogger("SysHealth.Forensics.BatteryCollector")

__all__ = ["collect_battery"]


def _wmi_battery() -> Optional[Dict[str, Any]]:
    """Read battery info from WMI Win32_Battery."""
    try:
        import wmi
        w = wmi.WMI()
        batteries = w.Win32_Battery()
        if not batteries:
            logger.info("No Win32_Battery instances found")
            return None

        bat = batteries[0]
        return {
            "name": getattr(bat, "Name", None),
            "status": getattr(bat, "Status", None),
            "chemistry": getattr(bat, "Chemistry", None),
            "design_voltage": getattr(bat, "DesignVoltage", None),
            "estimated_charge_remaining": getattr(bat, "EstimatedChargeRemaining", None),
            "estimated_run_time": getattr(bat, "EstimatedRunTime", None),
            "battery_status_code": getattr(bat, "BatteryStatus", None),
            "device_id": getattr(bat, "DeviceID", None),
        }
    except Exception as exc:
        logger.warning("WMI Win32_Battery failed: %s", exc)
        return None


def _wmi_portable_battery() -> Optional[Dict[str, Any]]:
    """Read from Win32_PortableBattery for capacity data."""
    try:
        import wmi
        w = wmi.WMI()
        batteries = w.Win32_PortableBattery()
        if not batteries:
            return None
        bat = batteries[0]
        return {
            "design_capacity": getattr(bat, "DesignCapacity", None),
            "manufacturer": getattr(bat, "Manufacturer", None),
            "chemistry_code": getattr(bat, "Chemistry", None),
            "max_recharge_time": getattr(bat, "MaxRechargeTime", None),
        }
    except Exception as exc:
        logger.warning("WMI Win32_PortableBattery failed: %s", exc)
        return None


def _parse_batteryreport_xml(xml_path: str) -> Optional[Dict[str, Any]]:
    """Parse the powercfg batteryreport XML for capacity data."""
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # Namespace handling — batteryreport uses a default namespace
        ns = ""
        if root.tag.startswith("{"):
            ns = root.tag.split("}")[0] + "}"

        report_data: Dict[str, Any] = {}

        # Look for Batteries/Battery elements
        for battery in root.iter(f"{ns}Battery"):
            design_cap = battery.findtext(f"{ns}DesignCapacity")
            full_charge = battery.findtext(f"{ns}FullChargeCapacity")
            cycle_count = battery.findtext(f"{ns}CycleCount")
            chemistry = battery.findtext(f"{ns}Chemistry")
            manufacturer = battery.findtext(f"{ns}Manufacturer")
            serial = battery.findtext(f"{ns}SerialNumber")

            if design_cap is not None:
                try:
                    report_data["design_capacity_mwh"] = int(design_cap)
                except ValueError:
                    report_data["design_capacity_mwh"] = None
            if full_charge is not None:
                try:
                    report_data["full_charge_capacity_mwh"] = int(full_charge)
                except ValueError:
                    report_data["full_charge_capacity_mwh"] = None
            if cycle_count is not None:
                try:
                    report_data["cycle_count"] = int(cycle_count)
                except ValueError:
                    report_data["cycle_count"] = None

            report_data["chemistry"] = chemistry
            report_data["manufacturer"] = manufacturer
            report_data["serial_number"] = serial
            break  # First battery only

        # RecentUsage entries for charge history
        usage_entries = []
        for entry in root.iter(f"{ns}UsageEntry"):
            ts = entry.get("Timestamp") or entry.findtext(f"{ns}Timestamp")
            charge_cap = entry.findtext(f"{ns}ChargeCapacity")
            if ts and charge_cap:
                try:
                    usage_entries.append({
                        "timestamp": ts,
                        "charge_capacity_mwh": int(charge_cap),
                    })
                except ValueError:
                    pass

        if usage_entries:
            report_data["usage_history_count"] = len(usage_entries)
            report_data["usage_history_sample"] = usage_entries[-10:]

        return report_data if report_data else None
    except ET.ParseError as exc:
        logger.warning("Battery report XML parse error: %s", exc)
        return None
    except Exception as exc:
        logger.warning("Battery report parse error: %s", exc)
        return None


def _run_powercfg_batteryreport() -> Optional[Dict[str, Any]]:
    """Run powercfg /batteryreport and parse the output XML."""
    if sys.platform != "win32":
        return None

    # Generate report to a temp file
    try:
        tmp_dir = tempfile.mkdtemp(prefix="syshealth_bat_")
        xml_path = os.path.join(tmp_dir, "battery-report.xml")

        proc = subprocess.run(
            ["powercfg", "/batteryreport", "/output", xml_path, "/xml"],
            capture_output=True, text=True, timeout=30,
            creationflags=0x08000000,
        )

        if proc.returncode != 0:
            logger.warning("powercfg /batteryreport failed (rc=%d): %s",
                           proc.returncode, proc.stderr)
            return None

        if not os.path.exists(xml_path):
            logger.warning("Battery report file not created at %s", xml_path)
            return None

        result = _parse_batteryreport_xml(xml_path)

        # Cleanup
        try:
            os.unlink(xml_path)
            os.rmdir(tmp_dir)
        except Exception:
            pass

        return result
    except subprocess.TimeoutExpired:
        logger.warning("powercfg /batteryreport timed out")
        return None
    except Exception as exc:
        logger.warning("powercfg error: %s", exc)
        return None


def collect_battery() -> Dict[str, Any]:
    """Collect battery information from WMI and powercfg.

    Returns:
        Dictionary with battery data including wear calculation.
        Returns {'present': False} if no battery detected.
    """
    result: Dict[str, Any] = {"present": False}

    # WMI data
    wmi_data = _wmi_battery()
    if wmi_data is None:
        logger.info("No battery detected via WMI")
        return result

    result["present"] = True
    result["wmi"] = wmi_data

    # Portable battery data (design capacity)
    portable_data = _wmi_portable_battery()
    if portable_data:
        result["portable_battery"] = portable_data

    # powercfg battery report
    powercfg_data = _run_powercfg_batteryreport()
    if powercfg_data:
        result["powercfg"] = powercfg_data

    # Calculate wear percentage
    design_cap = None
    full_charge_cap = None

    if powercfg_data:
        design_cap = powercfg_data.get("design_capacity_mwh")
        full_charge_cap = powercfg_data.get("full_charge_capacity_mwh")

    if design_cap and full_charge_cap and design_cap > 0:
        health_pct = round((full_charge_cap / design_cap) * 100, 1)
        wear_pct = round(100.0 - health_pct, 1)
        result["health_pct"] = max(0.0, min(100.0, health_pct))
        result["wear_pct"] = max(0.0, min(100.0, wear_pct))
        result["design_capacity_mwh"] = design_cap
        result["full_charge_capacity_mwh"] = full_charge_cap
    else:
        result["health_pct"] = None
        result["wear_pct"] = None

    # Cycle count
    if powercfg_data and powercfg_data.get("cycle_count") is not None:
        result["cycle_count"] = powercfg_data["cycle_count"]
    else:
        result["cycle_count"] = None

    logger.info("Battery collection completed: present=%s, health=%s%%",
                result["present"], result.get("health_pct"))
    return result
