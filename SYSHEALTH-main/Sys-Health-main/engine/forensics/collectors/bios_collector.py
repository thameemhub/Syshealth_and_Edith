"""
SysHealth+ v4.0 — BIOS / SMBIOS Collector
Reads SMBIOS Type-0 (BIOS), Type-1 (System), Type-2 (Baseboard), Type-3 (Chassis)
via WMI classes.
"""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("SysHealth.Forensics.BiosCollector")

__all__ = ["collect_bios"]


def _safe_attr(obj: Any, attr: str) -> Optional[Any]:
    """Safely read a WMI object attribute."""
    try:
        return getattr(obj, attr, None)
    except Exception:
        return None


def collect_bios() -> Dict[str, Any]:
    """Collect SMBIOS data from WMI.

    Returns:
        Dictionary with type0_bios, type1_system, type2_baseboard, type3_chassis.
    """
    result: Dict[str, Any] = {
        "type0_bios": None,
        "type1_system": None,
        "type2_baseboard": None,
        "type3_chassis": None,
    }

    try:
        import wmi
        w = wmi.WMI()
    except Exception as exc:
        logger.error("WMI initialisation failed: %s", exc)
        return result

    # SMBIOS Type 0 — BIOS Information
    try:
        bios_list = w.Win32_BIOS()
        if bios_list:
            b = bios_list[0]
            result["type0_bios"] = {
                "vendor": _safe_attr(b, "Manufacturer"),
                "version": _safe_attr(b, "SMBIOSBIOSVersion"),
                "release_date": _safe_attr(b, "ReleaseDate"),
                "serial_number": _safe_attr(b, "SerialNumber"),
                "smbios_major": _safe_attr(b, "SMBIOSMajorVersion"),
                "smbios_minor": _safe_attr(b, "SMBIOSMinorVersion"),
                "bios_characteristics": _safe_attr(b, "BiosCharacteristics"),
                "embedded_controller_major": _safe_attr(b, "EmbeddedControllerMajorVersion"),
                "embedded_controller_minor": _safe_attr(b, "EmbeddedControllerMinorVersion"),
            }
    except Exception as exc:
        logger.warning("SMBIOS Type 0 collection failed: %s", exc)

    # SMBIOS Type 1 — System Information
    try:
        sys_list = w.Win32_ComputerSystemProduct()
        if sys_list:
            s = sys_list[0]
            result["type1_system"] = {
                "manufacturer": _safe_attr(s, "Vendor"),
                "product_name": _safe_attr(s, "Name"),
                "version": _safe_attr(s, "Version"),
                "serial_number": _safe_attr(s, "IdentifyingNumber"),
                "uuid": _safe_attr(s, "UUID"),
                "sku": _safe_attr(s, "SKUNumber"),
            }
    except Exception as exc:
        logger.warning("SMBIOS Type 1 collection failed: %s", exc)

    # SMBIOS Type 2 — Baseboard Information
    try:
        bb_list = w.Win32_BaseBoard()
        if bb_list:
            bb = bb_list[0]
            result["type2_baseboard"] = {
                "manufacturer": _safe_attr(bb, "Manufacturer"),
                "product": _safe_attr(bb, "Product"),
                "version": _safe_attr(bb, "Version"),
                "serial_number": _safe_attr(bb, "SerialNumber"),
                "status": _safe_attr(bb, "Status"),
            }
    except Exception as exc:
        logger.warning("SMBIOS Type 2 collection failed: %s", exc)

    # SMBIOS Type 3 — Chassis Information
    try:
        chassis_list = w.Win32_SystemEnclosure()
        if chassis_list:
            ch = chassis_list[0]
            chassis_types = _safe_attr(ch, "ChassisTypes")
            chassis_type_name = None
            if chassis_types:
                cmap = {
                    1: "Other", 2: "Unknown", 3: "Desktop", 4: "Low Profile Desktop",
                    5: "Pizza Box", 6: "Mini Tower", 7: "Tower", 8: "Portable",
                    9: "Laptop", 10: "Notebook", 11: "Hand Held", 12: "Docking Station",
                    13: "All-in-One", 14: "Sub Notebook", 30: "Tablet",
                    31: "Convertible", 32: "Detachable",
                }
                try:
                    ct_val = int(chassis_types[0]) if hasattr(chassis_types, '__iter__') else int(chassis_types)
                    chassis_type_name = cmap.get(ct_val, f"Type {ct_val}")
                except (ValueError, IndexError, TypeError):
                    chassis_type_name = str(chassis_types)

            result["type3_chassis"] = {
                "manufacturer": _safe_attr(ch, "Manufacturer"),
                "chassis_types": chassis_types,
                "chassis_type_name": chassis_type_name,
                "serial_number": _safe_attr(ch, "SerialNumber"),
                "smbios_asset_tag": _safe_attr(ch, "SMBIOSAssetTag"),
                "lock_present": _safe_attr(ch, "LockPresent"),
            }
    except Exception as exc:
        logger.warning("SMBIOS Type 3 collection failed: %s", exc)

    logger.info("BIOS/SMBIOS collection completed")
    return result
