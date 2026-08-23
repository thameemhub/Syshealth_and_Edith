"""
SysHealth+ v4.0 — Hardware Collector
WMI-based collection of system hardware identity:
Win32_ComputerSystem, Processor, VideoController, PhysicalMemory,
BIOS, BaseBoard, DiskDrive.
"""

import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger("SysHealth.Forensics.HardwareCollector")

__all__ = ["collect_hardware"]


def _safe_wmi_query(w: Any, wmi_class: str, properties: List[str]) -> List[Dict[str, Any]]:
    """Execute a WMI query and return list of dicts with requested properties."""
    results: List[Dict[str, Any]] = []
    try:
        items = getattr(w, wmi_class)()
        for item in items:
            row: Dict[str, Any] = {}
            for prop in properties:
                try:
                    row[prop] = getattr(item, prop, None)
                except Exception:
                    row[prop] = None
            results.append(row)
    except Exception as exc:
        logger.warning("WMI query %s failed: %s", wmi_class, exc)
    return results


def collect_hardware() -> Dict[str, Any]:
    """Collect comprehensive hardware identity via WMI.

    Returns:
        Dictionary with keys: computer_system, processors, video_controllers,
        physical_memory, bios, baseboard, disk_drives.  Each value is a list
        of dicts or a single dict.  Returns None-valued fields on failure.
    """
    result: Dict[str, Any] = {
        "computer_system": None,
        "processors": [],
        "video_controllers": [],
        "physical_memory": [],
        "bios": None,
        "baseboard": None,
        "disk_drives": [],
    }

    try:
        import wmi
        w = wmi.WMI()
    except Exception as exc:
        logger.error("Failed to initialise WMI: %s", exc)
        return result

    # Win32_ComputerSystem
    cs_props = [
        "Manufacturer", "Model", "SystemType", "TotalPhysicalMemory",
        "NumberOfProcessors", "Domain", "UserName", "PCSystemType",
    ]
    cs_rows = _safe_wmi_query(w, "Win32_ComputerSystem", cs_props)
    if cs_rows:
        result["computer_system"] = cs_rows[0]

    # Win32_Processor
    cpu_props = [
        "Name", "Manufacturer", "MaxClockSpeed", "CurrentClockSpeed",
        "NumberOfCores", "NumberOfLogicalProcessors", "ProcessorId",
        "SocketDesignation", "L2CacheSize", "L3CacheSize",
        "Architecture", "Family", "Stepping",
    ]
    result["processors"] = _safe_wmi_query(w, "Win32_Processor", cpu_props)

    # Win32_VideoController
    gpu_props = [
        "Name", "AdapterRAM", "DriverVersion", "DriverDate",
        "VideoProcessor", "CurrentRefreshRate", "Status",
        "PNPDeviceID", "AdapterCompatibility",
    ]
    result["video_controllers"] = _safe_wmi_query(w, "Win32_VideoController", gpu_props)

    # Win32_PhysicalMemory
    mem_props = [
        "Manufacturer", "Capacity", "Speed", "MemoryType",
        "FormFactor", "PartNumber", "SerialNumber",
        "ConfiguredClockSpeed", "DeviceLocator", "BankLabel",
        "DataWidth", "TotalWidth",
    ]
    result["physical_memory"] = _safe_wmi_query(w, "Win32_PhysicalMemory", mem_props)

    # Win32_BIOS
    bios_props = [
        "Manufacturer", "SMBIOSBIOSVersion", "ReleaseDate",
        "SerialNumber", "Version", "BIOSVersion",
        "SMBIOSMajorVersion", "SMBIOSMinorVersion",
    ]
    bios_rows = _safe_wmi_query(w, "Win32_BIOS", bios_props)
    if bios_rows:
        result["bios"] = bios_rows[0]

    # Win32_BaseBoard
    bb_props = [
        "Manufacturer", "Product", "SerialNumber", "Version", "Status",
    ]
    bb_rows = _safe_wmi_query(w, "Win32_BaseBoard", bb_props)
    if bb_rows:
        result["baseboard"] = bb_rows[0]

    # Win32_DiskDrive
    disk_props = [
        "Model", "SerialNumber", "InterfaceType", "MediaType",
        "Size", "FirmwareRevision", "Status", "DeviceID",
        "Partitions", "BytesPerSector", "PNPDeviceID",
    ]
    result["disk_drives"] = _safe_wmi_query(w, "Win32_DiskDrive", disk_props)

    logger.info("Hardware collection completed: %d CPUs, %d GPUs, %d DIMMs, %d drives",
                len(result["processors"]), len(result["video_controllers"]),
                len(result["physical_memory"]), len(result["disk_drives"]))
    return result
