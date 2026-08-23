"""
SysHealth+ v4.0 — Unified Design System
Two visual identities:
  1. Dashboard (GitHub-dark):  #0D1117 base, teal/amber/red semantics
  2. Forensic Scan (Cyber):    #080B10 base, neon-green accent

All legacy aliases preserved to prevent crashes in unmodified code.
"""

from PyQt6.QtGui import QColor, QFont

# ══════════════════════════════════════════════════════════════════════
# DASHBOARD PALETTE  (GitHub-dark specification)
# ══════════════════════════════════════════════════════════════════════

BG_BASE         = "#0D1117"   # Near-black base
BG_PRIMARY      = "#0D1117"   # Alias for legacy code
BG_SURFACE      = "#161B22"   # Cards, panels
BG_ELEVATED     = "#1C2128"   # Modals, dropdowns, expanded rows
BG_CARD         = "#161B22"   # Alias for legacy (was purple, now surface)
BG_INPUT        = "#0D1117"   # Input fields flush with base
BG_PANEL        = "#161B22"   # Legacy alias
BG_HOVER        = "#1C2128"   # Legacy alias → elevated

ACCENT_PRIMARY  = "#388BFD"   # Primary actions, live indicators, links
ACCENT_SECONDARY = "#388BFD"  # Legacy alias
ACCENT_CYAN     = "#388BFD"   # Legacy alias
ACCENT_GREEN    = "#39D353"   # Healthy / normal
ACCENT_SUCCESS  = "#39D353"   # Legacy alias
ACCENT_WARN     = "#E3B341"   # Warning / degraded
ACCENT_CRITICAL = "#F85149"   # Critical / error / danger
ACCENT_DANGER   = "#F85149"   # Legacy alias
AI_PURPLE       = "#BC8CFF"   # EDITH / AI content

TEXT_PRIMARY    = "#E6EDF3"   # Primary text (near-white)
TEXT_SECONDARY  = "#8B949E"   # Secondary text (gray)
TEXT_MUTED      = "#484F58"   # Muted / disabled text
TEXT_DIM        = "#484F58"   # Legacy alias

BORDER_DEFAULT  = "#30363D"   # Default borders / separators
BORDER_SUBTLE   = "#21262D"   # Subtle borders (very faint)
BORDER_ACTIVE   = "#388BFD"   # Active / focused border
BORDER_GLOW     = "#388BFD33" # Blue glow (20% opacity)

# ── Status Color Aliases ──
HEALTHY   = "#39D353"
MONITOR   = "#E3B341"
WARNING   = "#E3B341"
DEGRADED  = "#E3B341"
CRITICAL  = "#F85149"
EMERGENCY = "#F85149"

# ══════════════════════════════════════════════════════════════════════
# FORENSIC SCAN PALETTE  (Cyber theme)
# ══════════════════════════════════════════════════════════════════════

SCAN_BG       = "#080B10"     # Deep black for scan overlay
SCAN_ACCENT   = "#00FFB3"     # Primary scan accent (neon teal)
SCAN_RISK     = "#FF4444"     # HIGH RISK / AVOID
SCAN_WARN     = "#FFAA00"     # CAUTION
SCAN_OK       = "#00FF88"     # HEALTHY / BUY
SCAN_GOOD     = "#66FFD0"     # GOOD tier (lighter teal)

# ══════════════════════════════════════════════════════════════════════
# CHART COLORS  (consistent, distinguishable series)
# ══════════════════════════════════════════════════════════════════════

CHART_CPU      = "#388BFD"    # Blue
CHART_RAM      = "#BC8CFF"    # Purple
CHART_GPU      = "#F778BA"    # Pink
CHART_DISK     = "#39D353"    # Teal-green
CHART_FAN      = "#79C0FF"    # Light blue
CHART_BATTERY  = "#E3B341"    # Amber
CHART_NETWORK  = "#56D4DD"    # Cyan
CHART_TEMP     = "#F85149"    # Red

# ══════════════════════════════════════════════════════════════════════
# TYPOGRAPHY
# ══════════════════════════════════════════════════════════════════════

FONT_FAMILY     = "Inter"
FONT_MONO       = "JetBrains Mono"
FONT_SANS_STR   = '"Inter", "Segoe UI", sans-serif'
FONT_MONO_STR   = '"JetBrains Mono", "Consolas", monospace'
FONT_SERIF_STR  = '"Inter", "Segoe UI", sans-serif'  # No serif in spec

FONT_SIZE_OVERLINE = 10
FONT_SIZE_CAPTION  = 11
FONT_SIZE_SMALL    = 12
FONT_SIZE_BODY     = 13
FONT_SIZE_H3       = 15
FONT_SIZE_H2       = 20
FONT_SIZE_H1       = 28
FONT_SIZE_DISPLAY  = 36

# ══════════════════════════════════════════════════════════════════════
# SPACING / RADIUS GRID
# ══════════════════════════════════════════════════════════════════════

SPACE_XS  = 4
SPACE_SM  = 8
SPACE_MD  = 12
SPACE_LG  = 16
SPACE_XL  = 24
SPACE_2XL = 32

RADIUS_SM = 4
RADIUS_MD = 6
RADIUS_LG = 8
RADIUS_XL = 12

# ══════════════════════════════════════════════════════════════════════
# ZONE BACKGROUNDS  (Timeline, overlays)
# ══════════════════════════════════════════════════════════════════════

ZONE_HEALTHY_BG  = "rgba(57, 211, 83, 0.06)"
ZONE_MONITOR_BG  = "rgba(227, 179, 65, 0.06)"
ZONE_DEGRADED_BG = "rgba(227, 179, 65, 0.10)"
ZONE_CRITICAL_BG = "rgba(248, 81, 73, 0.08)"

# ══════════════════════════════════════════════════════════════════════
# METRIC EXPLANATIONS  (for tooltip popover)
# ══════════════════════════════════════════════════════════════════════

METRIC_EXPLANATIONS = {
    "cpu_load": "The central processor's current capacity. Sustained high load may indicate resource starvation or background tasks.",
    "ram_usage": "Active memory consumption. Nearing 100% causes disk paging, severely degrading overall system responsiveness.",
    "gpu_load": "Graphics processor utilization. High levels are expected during gaming or rendering, but anomalous on desktop.",
    "gpu_vram_used_mb": "Graphics memory in use. Exceeding limits will cause stuttering as data is swapped to much slower system RAM.",
    "net_bytes_sent": "Current outbound network bandwidth utilization.",
    "net_bytes_recv": "Current inbound network bandwidth utilization.",
    "disk_used_pct": "Primary storage consumption. Solid state drives require at least 15% free space for optimal wear leveling.",
    "cpu_temp": "Processor die temperature. Sustained operation above 85°C triggers thermal throttling.",
    "fan_rpm": "Cooling fan rotational speed. Low RPM under load indicates potential cooling failure.",
    "battery_health": "Battery's current maximum capacity vs. original design capacity.",
}

def get_explanation(metric_name: str) -> str:
    """Return a plain-English explanation for a metric name."""
    return METRIC_EXPLANATIONS.get(metric_name, "Monitored hardware metric.")

# ══════════════════════════════════════════════════════════════════════
# TOKEN DICTIONARY  (for theme_loader.py QSS substitution)
# ══════════════════════════════════════════════════════════════════════

TOKENS = {
    "bg-primary":       BG_BASE,
    "bg-surface":       BG_SURFACE,
    "bg-card":          BG_CARD,
    "bg-input":         BG_INPUT,
    "bg-elevated":      BG_ELEVATED,
    "accent-primary":   ACCENT_PRIMARY,
    "accent-secondary": AI_PURPLE,
    "accent-green":     ACCENT_GREEN,
    "accent-warn":      ACCENT_WARN,
    "accent-critical":  ACCENT_CRITICAL,
    "ai-purple":        AI_PURPLE,
    "text-primary":     TEXT_PRIMARY,
    "text-secondary":   TEXT_SECONDARY,
    "text-muted":       TEXT_MUTED,
    "border-default":   BORDER_DEFAULT,
    "border-subtle":    BORDER_SUBTLE,
    "border-glow":      BORDER_GLOW,
    "font-sans":        "Inter, Segoe UI, sans-serif",
    "font-mono":        "JetBrains Mono, Consolas, monospace",
}

# Dummy STYLESHEET string to prevent legacy crash before theme loader runs
STYLESHEET = ""

# ══════════════════════════════════════════════════════════════════════
# QFont FACTORIES
# ══════════════════════════════════════════════════════════════════════

def get_font_brand():     return QFont(FONT_FAMILY, 16, QFont.Weight.DemiBold)
def get_font_section():   return QFont(FONT_FAMILY, 13, QFont.Weight.DemiBold)
def get_font_card_title():return QFont(FONT_FAMILY, 13, QFont.Weight.DemiBold)
def get_font_body():      return QFont(FONT_FAMILY, 11, QFont.Weight.Normal)
def get_font_explain():   return QFont(FONT_FAMILY, 12, QFont.Weight.Normal)
def get_font_mono():      return QFont(FONT_MONO, 11, QFont.Weight.Normal)
def get_font_metric():    return QFont(FONT_FAMILY, 20, QFont.Weight.DemiBold)
def get_font_display():   return QFont(FONT_FAMILY, 28, QFont.Weight.Bold)
def get_font_telemetry(): return QFont(FONT_MONO, 13, QFont.Weight.Normal)

# ══════════════════════════════════════════════════════════════════════
# STATUS FUNCTIONS
# ══════════════════════════════════════════════════════════════════════

def status_color(sii: float) -> str:
    """Return the appropriate color for a SII score."""
    if sii >= 75: return HEALTHY
    if sii >= 50: return WARNING
    if sii >= 30: return ACCENT_WARN
    return CRITICAL

def status_label(sii: float) -> str:
    """Return a human-readable status label for a SII score."""
    if sii >= 75: return "HEALTHY"
    if sii >= 50: return "MONITOR"
    if sii >= 30: return "DEGRADED"
    if sii >= 10: return "CRITICAL"
    return "EMERGENCY"

def status_sentence(sii: float) -> str:
    """Return a status sentence for display."""
    if sii >= 75: return "System operating within expected parameters."
    if sii >= 50: return "Warning: Suboptimal performance. Active monitoring recommended."
    return "Critical: Immediate maintenance required."

def rul_human(days) -> str:
    """Convert RUL days to human-readable string."""
    if days is None: return "N/A"
    if days > 365: return f"~{days // 30} mo"
    if days > 120: return f"~{days // 30} mo"
    if days > 30:  return f"~{days // 7} wk"
    if days > 7:   return f"~{days} days"
    return "This week"

def load_sentence(load: float) -> str:
    """Return a sentence for CPU load."""
    if load < 50: return "Normal"
    if load < 85: return "Elevated"
    return "Critical"

def forensic_verdict_color(verdict: str) -> str:
    """Return color for a forensic verdict tier."""
    verdict = verdict.upper()
    if verdict == "HEALTHY":   return SCAN_OK
    if verdict == "GOOD":      return SCAN_GOOD
    if verdict == "CAUTION":   return SCAN_WARN
    if verdict == "HIGH RISK": return SCAN_RISK
    if verdict == "AVOID":     return SCAN_RISK
    # Legacy BUY/CAUTION/AVOID mapping
    if verdict == "BUY":       return SCAN_OK
    return TEXT_SECONDARY

# ══════════════════════════════════════════════════════════════════════
# QSS STYLE FACTORIES
# ══════════════════════════════════════════════════════════════════════

def badge_style(color=HEALTHY):
    """Return QSS for a status badge."""
    return (f"background-color: transparent; border: 1px solid {color}; "
            f"color: {color}; font-family: {FONT_SANS_STR}; font-weight: 600; "
            f"font-size: 11px; padding: 2px 8px; border-radius: 10px;")

def section_title_style():
    """Return QSS for section headings."""
    return (f"font-size: {FONT_SIZE_H2}px; font-weight: 700; color: {TEXT_PRIMARY}; "
            f"font-family: {FONT_SANS_STR}; letter-spacing: 0.5px;")

def card_frame_style():
    """Return QSS for card containers."""
    return (f"background: {BG_SURFACE}; border-radius: {RADIUS_LG}px; "
            f"border: 1px solid {BORDER_DEFAULT};")

def overline_style():
    """Return QSS for overline text (small caps label above content)."""
    return (f"font-size: {FONT_SIZE_OVERLINE}px; font-weight: 700; "
            f"color: {TEXT_SECONDARY}; letter-spacing: 1.5px; "
            f"text-transform: uppercase; font-family: {FONT_SANS_STR};")

def segmented_control_style(active=False):
    """Return QSS for segmented control buttons (tab pills)."""
    if active:
        return (f"QPushButton {{ background: {ACCENT_PRIMARY}; color: {BG_BASE}; "
                f"border: none; border-radius: {RADIUS_MD}px; font-size: {FONT_SIZE_SMALL}px; "
                f"font-weight: 600; padding: 0 16px; }}")
    return (f"QPushButton {{ background: transparent; color: {TEXT_SECONDARY}; "
            f"border: 1px solid {BORDER_DEFAULT}; border-radius: {RADIUS_MD}px; "
            f"font-size: {FONT_SIZE_SMALL}px; font-weight: 500; padding: 0 16px; }} "
            f"QPushButton:hover {{ border-color: {ACCENT_PRIMARY}; color: {TEXT_PRIMARY}; }}")

def scan_card_style(severity_color: str):
    """Return QSS for forensic scan result cards with severity-coded left border."""
    return (f"background: {BG_SURFACE}; border-radius: {RADIUS_LG}px; "
            f"border: 1px solid {BORDER_DEFAULT}; "
            f"border-left: 3px solid {severity_color}; padding: {SPACE_LG}px;")

def scan_badge_style(color: str):
    """Return QSS for forensic severity badges with translucent background."""
    # Convert hex to rgba with 0.12 alpha
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    bg_rgba = f"rgba({r},{g},{b},0.12)"
    return (f"background: {bg_rgba}; color: {color}; font-weight: 700; "
            f"font-size: {FONT_SIZE_CAPTION}px; padding: 2px 10px; "
            f"border-radius: {RADIUS_SM}px; border: none;")
