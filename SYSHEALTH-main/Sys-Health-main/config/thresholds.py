"""
SysHealth+ v2.0 — Threshold Reference Table
Manufacturer-specific thermal and health limits.
Implemented as a data structure, not hardcoded conditionals.
"""

# ── CPU Thermal Thresholds ────────────────────────────────────────────────────
CPU_THRESHOLDS = {
    "intel_12th_plus": {"safe": 80, "warning": 100, "critical": 105, "label": "Intel Core 12th-14th Gen"},
    "intel_older":     {"safe": 70, "warning": 90,  "critical": 100, "label": "Intel Core Older Gen"},
    "amd_zen3_plus":   {"safe": 85, "warning": 95,  "critical": 95,  "label": "AMD Ryzen Zen 3/4"},
    "amd_zen2_older":  {"safe": 80, "warning": 90,  "critical": 90,  "label": "AMD Ryzen Zen 2 Older"},
    "apple_m":         {"safe": 75, "warning": 90,  "critical": 90,  "label": "Apple M1/M2/M3"},
    "generic":         {"safe": 75, "warning": 90,  "critical": 100, "label": "Generic CPU"},
}

# ── GPU Thermal Thresholds ────────────────────────────────────────────────────
GPU_THRESHOLDS = {
    "nvidia":      {"safe": 83, "warning": 90, "critical": 93, "label": "NVIDIA GTX/RTX"},
    "amd_rdna":    {"safe": 80, "warning": 90, "critical": 100, "label": "AMD Radeon RDNA"},
    "intel_arc":   {"safe": 80, "warning": 90, "critical": 100, "label": "Intel Arc / Iris Xe"},
    "apple_m_gpu": {"safe": 75, "warning": 88, "critical": 90, "label": "Apple M-Series GPU"},
    "generic":     {"safe": 80, "warning": 90, "critical": 95, "label": "Generic GPU"},
}

# ── Disk Thresholds ───────────────────────────────────────────────────────────
DISK_THRESHOLDS = {
    "hdd":  {"temp_safe": 45, "temp_warn": 55, "temp_crit": 55, "label": "HDD"},
    "sata_ssd": {"temp_safe": 60, "temp_warn": 70, "temp_crit": 70, "label": "SATA SSD"},
    "nvme": {"temp_safe": 65, "temp_warn": 75, "temp_crit": 80, "label": "NVMe SSD"},
}

DISK_SMART_LIMITS = {
    "reallocated_sectors": {"safe": 0, "warning": 5, "critical": 5},
    "ssd_wear_level":      {"safe": 80, "warning": 60, "critical": 60},
}

# ── Fan Thresholds ────────────────────────────────────────────────────────────
FAN_THRESHOLDS = {
    "generic_laptop": {"normal_min": 2000, "warning_below": 2000, "critical_below": 1000},
}

# ── Battery Thresholds ────────────────────────────────────────────────────────
BATTERY_THRESHOLDS = {
    "health_safe": 80, "health_warning": 60, "health_critical": 60,
}

# ── System Load Thresholds ────────────────────────────────────────────────────
CPU_LOAD_THRESHOLDS = {"safe": 70, "warning": 85, "critical": 85}
RAM_USAGE_THRESHOLDS = {"safe": 75, "warning": 90, "critical": 90}

# ── Helper Functions ──────────────────────────────────────────────────────────

def detect_cpu_profile(cpu_model_string: str) -> dict:
    """Match CPU model string to the correct threshold profile."""
    s = cpu_model_string.lower()
    if "apple" in s or "m1" in s or "m2" in s or "m3" in s:
        return CPU_THRESHOLDS["apple_m"]
    if "amd" in s:
        if any(k in s for k in ["7000", "9000", "7x", "zen 4", "zen 3"]):
            return CPU_THRESHOLDS["amd_zen3_plus"]
        return CPU_THRESHOLDS["amd_zen2_older"]
    if "intel" in s or "core" in s:
        if any(k in s for k in ["12th", "13th", "14th", "1200", "1300", "1400"]):
            return CPU_THRESHOLDS["intel_12th_plus"]
        return CPU_THRESHOLDS["intel_older"]
    return CPU_THRESHOLDS["generic"]


def detect_gpu_profile(gpu_model_string: str) -> dict:
    """Match GPU model string to the correct threshold profile."""
    s = gpu_model_string.lower()
    if "nvidia" in s or "geforce" in s or "rtx" in s or "gtx" in s:
        return GPU_THRESHOLDS["nvidia"]
    if "radeon" in s or "amd" in s:
        return GPU_THRESHOLDS["amd_rdna"]
    if "intel" in s or "iris" in s or "arc" in s:
        return GPU_THRESHOLDS["intel_arc"]
    if "apple" in s or "m1" in s or "m2" in s or "m3" in s:
        return GPU_THRESHOLDS["apple_m_gpu"]
    return GPU_THRESHOLDS["generic"]
