import time
import uuid
import collections
import psutil

class Fault:
    def __init__(self, fault_code, component, fault_type, severity, confidence, context, explanation):
        self.fault_id = str(uuid.uuid4())
        self.fault_code = fault_code
        self.component = component
        self.fault_type = fault_type
        self.severity = severity
        self.confidence = confidence
        self.context = context
        self.explanation = explanation
        self.timestamp = int(time.time() * 1000)

    def to_dict(self):
        return {
            "fault_id": self.fault_id,
            "fault_code": self.fault_code,
            "component": self.component,
            "fault_type": self.fault_type,
            "severity": self.severity,
            "confidence": self.confidence,
            "context": self.context,
            "explanation": self.explanation,
            "timestamp": self.timestamp
        }

    def get_action_sequence(self):
        # Maps fault code to a sequence of action IDs
        seqs = {
            "T01": ["ACT_T01", "ACT_T04"],
            "T02": ["ACT_T06", "ACT_T07"],
            "D01": ["ACT_D01", "ACT_D06"],
            "M01": ["ACT_M01"],
            "S01": ["ACT_S02", "ACT_S01"],
            # ── EDITH 2.0 action sequences ──
            "T02_SUSTAINED": ["ACT_T02_PLAN", "ACT_T02_PROC", "ACT_T02_LOG"],
            "T04_GPU": ["ACT_T04_IDLE", "ACT_T04_DRIVERRST"],
            "M02_LEAK": [],  # HYBRID — user approval required
            "M03_ZOMBIE": ["ACT_M03_REAP"],
            "N01_DNS": ["ACT_N01_FLUSH", "ACT_N01_RESOLVER", "ACT_N01_PROBE"],
            "N02_ADAPTER": ["ACT_N02_TOGGLE", "ACT_N02_DHCP", "ACT_N02_TCPIP"],
            "N03_BANDWIDTH": ["ACT_N03_IDENTIFY", "ACT_N03_THROTTLE"],
            "D02_HEALTH": ["ACT_D02_WRITECACHE", "ACT_D02_TICKET"],
            "D03_CAPACITY": ["ACT_D03_TEMPSCAN", "ACT_D03_TICKET"],
            "C01_DRIFT": [],  # HYBRID — user approval required
            "B01_BATTERY": ["ACT_B01_CHARGELIMIT", "ACT_B01_SAVER", "ACT_B01_TICKET"],
            "B02_POWER": ["ACT_B02_PLAN"],
        }
        return seqs.get(self.fault_code, [])

class FaultDetector:
    """Implements EDITH fault taxonomy — v1.0 original + v2.0 extended."""

    def __init__(self):
        """Initialize streak and history tracking for v2.0 fault patterns."""
        # ── EDITH 2.0 streak / history state ──
        self._t02_streak = 0
        self._dns_fail_streak = 0
        self._adapter_zero_streak = 0
        self._net_sat_streak = 0
        self._proc_ram_history = {}      # pid -> collections.deque(maxlen=120) (20 min at 10s)
        self._disk_history = collections.deque(maxlen=60)
        self._config_baseline = None     # set on first run

    def scan_all_patterns(self, snap: dict) -> list:
        faults = []
        
        # CPU
        cpu_temp = snap.get("cpu_temp", 0)
        cpu_load = snap.get("cpu_load", 0)
        fan_rpm = snap.get("fan_rpm", 0)
        
        # FAULT-T01: CPU Critical Overtemperature
        if cpu_temp > 95:  # Generic TjMax threshold for demo
            faults.append(Fault(
                "T01", "Processor", "FAULT-T01", "CRITICAL", 0.99,
                {"cpu_temp": cpu_temp, "threshold": 95},
                "EDITH noticed your computer is running extremely hot (over 95°C), which could damage the processor. I'm going to turn on power saver mode to help it cool down quickly."
            ))
            
        # FAULT-T02: Fan Mechanical Failure
        if cpu_temp > 85 and fan_rpm < 1500 and cpu_load < 70:
            faults.append(Fault(
                "T02", "Cooling Fan", "FAULT-T02", "CRITICAL", 0.90,
                {"cpu_temp": cpu_temp, "fan_rpm": fan_rpm},
                "Your computer is getting quite warm, but the cooling fan doesn't seem to be spinning fast enough to help. I'm going to try boosting the fan speed to max to cool things off."
            ))

        # FAULT-M01: RAM Pressure
        ram_pct = snap.get("ram_usage", 0)
        if ram_pct > 85 and cpu_load < 70:
            faults.append(Fault(
                "M01", "Memory", "FAULT-M01", "WARNING", 0.88,
                {"ram_usage": ram_pct},
                "EDITH noticed your computer is running out of memory, so I've cleared some background apps to speed things back up."
            ))

        # FAULT-D01: HDD Imminent Failure
        reallocated = snap.get("disk_reallocated", 0)
        if reallocated >= 5:
            faults.append(Fault(
                "D01", "Storage", "FAULT-D01", "CRITICAL", 0.97,
                {"reallocated_sectors": reallocated},
                "I've detected some warning signs on your storage drive that suggest it might fail soon. I strongly recommend backing up your important files right away."
            ))

        # ══════════════════════════════════════════════════════════════════════════
        # EDITH 2.0 — EXTENDED FAULT DETECTION
        # ══════════════════════════════════════════════════════════════════════════

        faults.extend(self._scan_thermal_v2(snap, cpu_temp, cpu_load))
        faults.extend(self._scan_gpu_v2(snap))
        faults.extend(self._scan_memory_v2(snap, cpu_load))
        faults.extend(self._scan_network_v2(snap))
        faults.extend(self._scan_disk_v2(snap))
        faults.extend(self._scan_config_v2(snap))
        faults.extend(self._scan_battery_v2(snap))

        return faults

    # ── THERMAL v2 ────────────────────────────────────────────────────────────

    def _scan_thermal_v2(self, snap: dict, cpu_temp: float, cpu_load: float) -> list:
        """Detect sustained CPU temperature faults."""
        faults = []

        # FAULT-T02_SUSTAINED: CPU sustained above 85°C for 3 consecutive readings
        if cpu_temp > 85:
            self._t02_streak += 1
        else:
            self._t02_streak = 0

        if self._t02_streak >= 3:
            faults.append(Fault(
                "T02_SUSTAINED", "Processor", "FAULT-T02_SUSTAINED", "CRITICAL", 0.92,
                {"cpu_temp": cpu_temp, "streak": self._t02_streak, "cpu_load": cpu_load},
                f"Your CPU has been running above 85°C for {self._t02_streak * 10} seconds. "
                f"EDITH is switching to Balanced mode and reducing the priority of the heaviest process."
            ))
            self._t02_streak = 0  # reset after firing

        return faults

    # ── GPU v2 ────────────────────────────────────────────────────────────────

    def _scan_gpu_v2(self, snap: dict) -> list:
        """Detect GPU thermal stress."""
        faults = []
        gpu_temp = snap.get("gpu_temp", 0)
        gpu_load = snap.get("gpu_load", 0)

        # FAULT-T04_GPU: GPU Thermal Stress
        if gpu_temp > 90 and gpu_load > 50:
            faults.append(Fault(
                "T04_GPU", "GPU", "FAULT-T04_GPU", "WARNING", 0.87,
                {"gpu_temp": gpu_temp, "gpu_load": gpu_load},
                f"Your GPU is in the thermal throttle zone ({gpu_temp}°C at {gpu_load}% load). "
                f"EDITH is forcing it to idle state."
            ))

        return faults

    # ── MEMORY v2 ─────────────────────────────────────────────────────────────

    def _scan_memory_v2(self, snap: dict, cpu_load: float) -> list:
        """Detect memory leaks and zombie processes."""
        faults = []

        # FAULT-M02_LEAK: Memory Leak Detection
        try:
            for proc in psutil.process_iter(["pid", "name", "memory_info"]):
                pid = proc.info["pid"]
                mem_bytes = proc.info.get("memory_info")
                if not mem_bytes:
                    continue
                rss_mb = mem_bytes.rss / (1024 * 1024)

                if pid not in self._proc_ram_history:
                    self._proc_ram_history[pid] = collections.deque(maxlen=120)
                self._proc_ram_history[pid].append(rss_mb)

                history = self._proc_ram_history[pid]
                if len(history) >= 20:
                    growth_mb = history[-1] - history[0]
                    if growth_mb > 500 and cpu_load < 60:
                        proc_name = proc.info.get("name", "Unknown")
                        faults.append(Fault(
                            "M02_LEAK", "Memory", "FAULT-M02_LEAK", "CRITICAL", 0.86,
                            {"pid": pid, "proc_name": proc_name, "growth_mb": round(growth_mb, 1)},
                            f"Process {proc_name} has grown {growth_mb:.0f} MB in 20 minutes with no CPU spike — "
                            f"classic memory leak. EDITH needs your approval to restart it safely."
                        ))
        except Exception:
            pass

        # Clean up dead pids periodically
        try:
            alive_pids = {p.pid for p in psutil.process_iter(["pid"])}
            dead_pids = [pid for pid in self._proc_ram_history if pid not in alive_pids]
            for pid in dead_pids:
                del self._proc_ram_history[pid]
        except Exception:
            pass

        # FAULT-M03_ZOMBIE: Zombie/Orphan Process Accumulation
        zombie_count = snap.get("zombie_count", 0)
        handle_count = snap.get("system_handle_count", 0)
        if zombie_count > 10 or handle_count > 50000:
            faults.append(Fault(
                "M03_ZOMBIE", "System", "FAULT-M03_ZOMBIE", "WARNING", 0.85,
                {"zombie_count": zombie_count, "system_handle_count": handle_count},
                f"EDITH found {zombie_count} orphaned processes consuming system resources. Cleaning up."
            ))

        return faults

    # ── NETWORK v2 ────────────────────────────────────────────────────────────

    def _scan_network_v2(self, snap: dict) -> list:
        """Detect DNS failure, adapter ghost state, and bandwidth saturation."""
        faults = []
        adapter_status = snap.get("adapter_status", "UP")
        dns_fail = snap.get("dns_fail_streak", 0)
        adapter_bps = snap.get("adapter_bytes_per_sec", 0)
        ping_fail = snap.get("ping_fail", False)
        net_util = snap.get("net_utilisation_pct", 0)

        # FAULT-N01_DNS: DNS Resolution Failure
        if dns_fail >= 3 and adapter_status == "UP":
            faults.append(Fault(
                "N01_DNS", "Network", "FAULT-N01_DNS", "CRITICAL", 0.95,
                {"dns_fail_streak": dns_fail, "adapter_status": adapter_status},
                f"Your network adapter is connected but DNS is failing ({dns_fail} consecutive failures). "
                f"EDITH flushed the DNS cache and switched to a backup resolver."
            ))

        # FAULT-N02_ADAPTER: Network Adapter Ghost State
        if adapter_bps == 0 and adapter_status == "UP":
            self._adapter_zero_streak += 1
        else:
            self._adapter_zero_streak = 0

        if self._adapter_zero_streak >= 6 and ping_fail and adapter_status == "UP":
            faults.append(Fault(
                "N02_ADAPTER", "Network", "FAULT-N02_ADAPTER", "CRITICAL", 0.91,
                {"adapter_bytes_per_sec": adapter_bps, "adapter_zero_seconds": self._adapter_zero_streak * 10},
                "Your network adapter is showing as connected but sending no data. EDITH is resetting it."
            ))
            self._adapter_zero_streak = 0

        # FAULT-N03_BANDWIDTH: Bandwidth Saturation
        if net_util > 90:
            self._net_sat_streak += 1
        else:
            self._net_sat_streak = 0

        if self._net_sat_streak >= 3:
            top_proc = snap.get("top_net_proc", "unknown")
            faults.append(Fault(
                "N03_BANDWIDTH", "Network", "FAULT-N03_BANDWIDTH", "WARNING", 0.86,
                {"net_utilisation_pct": net_util, "top_proc": top_proc},
                f"Network is saturated at {net_util:.0f}%. Top consumer: {top_proc}. "
                f"EDITH is reducing its I/O priority."
            ))
            self._net_sat_streak = 0

        return faults

    # ── DISK v2 ───────────────────────────────────────────────────────────────

    def _scan_disk_v2(self, snap: dict) -> list:
        """Detect critical disk health and storage capacity forecast."""
        faults = []
        disk_health = snap.get("disk_health_pct", 100)
        disk_wear = snap.get("disk_wear_level", 100)

        # FAULT-D02_HEALTH: Disk Health Critical
        if disk_health < 40 or disk_wear < 20:
            faults.append(Fault(
                "D02_HEALTH", "Storage", "FAULT-D02_HEALTH", "CRITICAL", 0.94,
                {"disk_health_pct": disk_health, "disk_wear_level": disk_wear},
                f"Your storage drive health is critically low ({disk_health}%). "
                f"EDITH is reducing write pressure and has flagged it for replacement."
            ))

        # FAULT-D03_CAPACITY: Storage Capacity Forecast
        disk_free_gb = snap.get("disk_free_gb", None)
        if disk_free_gb is not None:
            self._disk_history.append((time.time(), disk_free_gb))

        if len(self._disk_history) >= 10:
            days_to_full = self._forecast_disk_full()
            if days_to_full is not None and days_to_full < 9:
                faults.append(Fault(
                    "D03_CAPACITY", "Storage", "FAULT-D03_CAPACITY", "WARNING", 0.90,
                    {"disk_free_gb": disk_free_gb, "days_to_full": round(days_to_full, 1)},
                    f"At the current rate, your disk will be full in approximately {days_to_full:.1f} days. "
                    f"EDITH can scan for temp files to clear."
                ))

        return faults

    def _forecast_disk_full(self):
        """Linear regression on disk_free_gb history. Returns days to zero."""
        try:
            import numpy as np
            history = list(self._disk_history)
            if len(history) < 5:
                return None
            times = np.array([h[0] for h in history])
            values = np.array([h[1] for h in history])
            times_norm = times - times[0]
            if times_norm[-1] == 0:
                return None
            slope, intercept = np.polyfit(times_norm, values, 1)
            if slope >= 0:
                return None  # disk space is growing or stable
            current_free = values[-1]
            seconds_to_zero = current_free / abs(slope)
            return seconds_to_zero / 86400  # convert to days
        except Exception:
            return None

    # ── CONFIG v2 ─────────────────────────────────────────────────────────────

    def _scan_config_v2(self, snap: dict) -> list:
        """Detect configuration drift vs baseline."""
        faults = []
        drift_score = snap.get("config_drift_score", 0)

        # FAULT-C01_DRIFT: Config Drift Detected
        if drift_score > 3:
            faults.append(Fault(
                "C01_DRIFT", "System", "FAULT-C01_DRIFT", "WARNING", 0.89,
                {"config_drift_score": drift_score},
                f"EDITH detected {drift_score} configuration changes since last known-good state. "
                f"Review and approve to rollback."
            ))

        return faults

    # ── BATTERY v2 ────────────────────────────────────────────────────────────

    def _scan_battery_v2(self, snap: dict) -> list:
        """Detect critical battery health and power plan conflicts."""
        faults = []
        battery_health = snap.get("battery_health", 100)
        battery_pct = snap.get("battery_pct", 100)
        battery_rul = snap.get("battery_rul", 999)
        active_plan = snap.get("active_power_plan", "BALANCED")
        on_ac = snap.get("on_ac", True)

        # FAULT-B01_BATTERY: Battery Health Critical
        if battery_health < 40 or (battery_rul is not None and battery_rul < 30):
            faults.append(Fault(
                "B01_BATTERY", "Battery", "FAULT-B01_BATTERY", "CRITICAL", 0.96,
                {"battery_health": battery_health, "battery_rul": battery_rul},
                f"Battery health is at {battery_health}% with approximately {battery_rul} days remaining. "
                f"EDITH has capped charging at 80% to slow further degradation."
            ))

        # FAULT-B02_POWER: Power Plan Conflict
        if active_plan == "HIGH_PERFORMANCE" and battery_pct < 30 and not on_ac:
            faults.append(Fault(
                "B02_POWER", "Power", "FAULT-B02_POWER", "WARNING", 0.88,
                {"active_power_plan": active_plan, "battery_pct": battery_pct, "on_ac": on_ac},
                f"High Performance mode on battery at {battery_pct}% will drain it in minutes. "
                f"EDITH switched to Balanced mode."
            ))

        return faults
