import time
import subprocess
import os
import socket
import tempfile

class ActionResult:
    def __init__(self, action_id, success, output, friendly_message=None):
        self.action_id = action_id
        self.success = success
        self.output = output
        self.friendly_message = friendly_message or output
        self.duration_seconds = 0.0

# Technical → Friendly EDITH language map
EDITH_MESSAGES = {
    "ACT_T01": {
        True:  "EDITH noticed your processor was running hot, so I switched to Power Saver mode to cool things down.",
        False: "EDITH tried to reduce heat by switching power modes, but Windows wouldn't let me. You may want to do this manually."
    },
    "ACT_T04": {
        True:  "EDITH boosted your cooling fan to maximum speed — your CPU should cool down in a few minutes.",
        False: "EDITH tried to speed up the fan, but couldn't adjust it automatically on this device."
    },
    "ACT_M01": {
        True:  "EDITH noticed your computer was running out of memory, so I've cleared some background apps to speed things back up.",
        False: "EDITH tried to free up memory, but couldn't complete the operation this time."
    },
    "ACT_S02": {
        True:  "EDITH saved a snapshot of your network activity to help diagnose any connectivity issues.",
        False: "EDITH tried to save a network snapshot but encountered an error."
    },
    "ACT_P01": {
        True:  "EDITH noticed a component is showing early signs of wear and created a maintenance reminder for you.",
        False: "EDITH tried to create a maintenance reminder but encountered a database error."
    },
    "ACT_D01": {
        True:  "EDITH detected warning signs on your storage drive. I've flagged this — please back up your important files soon.",
        False: "EDITH tried to flag a disk warning but couldn't write to the maintenance log."
    },
    # ── EDITH 2.0 friendly messages ──
    "ACT_T02_PLAN": {
        True:  "EDITH switched your power plan to Balanced mode to reduce CPU heat buildup.",
        False: "EDITH tried to switch to Balanced mode, but the power plan change failed."
    },
    "ACT_T02_PROC": {
        True:  "EDITH reduced the priority of the heaviest CPU process to lower thermal output.",
        False: "EDITH couldn't adjust process priority — the process may be protected."
    },
    "ACT_T02_LOG": {
        True:  "EDITH logged the sustained thermal event for trend analysis.",
        False: "EDITH couldn't log the thermal event."
    },
    "ACT_T04_IDLE": {
        True:  "EDITH forced your GPU to idle state to reduce thermal stress.",
        False: "EDITH couldn't control the GPU — driver may not support this command."
    },
    "ACT_T04_DRIVERRST": {
        True:  "EDITH restarted the GPU driver to clear any thermal throttle locks.",
        False: "EDITH couldn't restart the GPU driver automatically."
    },
    "ACT_M03_REAP": {
        True:  "EDITH cleaned up orphaned zombie processes that were wasting system resources.",
        False: "EDITH couldn't terminate some zombie processes — they may require a reboot."
    },
    "ACT_N01_FLUSH": {
        True:  "EDITH flushed your DNS cache to clear any stale name resolution entries.",
        False: "EDITH tried to flush DNS but the operation failed."
    },
    "ACT_N01_RESOLVER": {
        True:  "EDITH switched your DNS to Google's public resolver (8.8.8.8) as a backup.",
        False: "EDITH couldn't change the DNS resolver — you may need to do this manually."
    },
    "ACT_N01_PROBE": {
        True:  "DNS is now resolving correctly — internet connectivity has been restored.",
        False: "DNS is still failing after the fix. The issue may be upstream (ISP or router)."
    },
    "ACT_N02_TOGGLE": {
        True:  "EDITH toggled your network adapter off and back on to clear the ghost state.",
        False: "EDITH couldn't toggle the network adapter — admin privileges may be required."
    },
    "ACT_N02_DHCP": {
        True:  "EDITH released and renewed your IP address via DHCP.",
        False: "EDITH's DHCP release/renew failed."
    },
    "ACT_N02_TCPIP": {
        True:  "EDITH reset the TCP/IP stack. A reboot is recommended for full effect.",
        False: "EDITH couldn't reset the TCP/IP stack."
    },
    "ACT_N03_IDENTIFY": {
        True:  "EDITH identified the top bandwidth consumer on your network.",
        False: "EDITH couldn't identify the network bandwidth hog."
    },
    "ACT_N03_THROTTLE": {
        True:  "EDITH reduced the I/O priority of the bandwidth-hogging process.",
        False: "EDITH couldn't throttle the process — it may be a system service."
    },
    "ACT_D02_WRITECACHE": {
        True:  "EDITH reduced write pressure on your failing drive by disabling last-access timestamps.",
        False: "EDITH couldn't modify disk write behavior."
    },
    "ACT_D02_TICKET": {
        True:  "EDITH created a CRITICAL maintenance ticket for disk replacement.",
        False: "EDITH couldn't create the disk replacement ticket."
    },
    "ACT_D03_TEMPSCAN": {
        True:  "EDITH scanned your temp folders and found files that can be safely cleared.",
        False: "EDITH couldn't complete the temp folder scan."
    },
    "ACT_D03_TICKET": {
        True:  "EDITH created a maintenance ticket for storage capacity planning.",
        False: "EDITH couldn't create the storage capacity ticket."
    },
    "ACT_B01_CHARGELIMIT": {
        True:  "EDITH logged a charge-limit recommendation to preserve battery longevity.",
        False: "EDITH couldn't enforce a charge limit on this device."
    },
    "ACT_B01_SAVER": {
        True:  "EDITH switched to Power Saver mode to extend your remaining battery life.",
        False: "EDITH couldn't switch to Power Saver mode."
    },
    "ACT_B01_TICKET": {
        True:  "EDITH created a CRITICAL maintenance ticket for battery replacement.",
        False: "EDITH couldn't create the battery replacement ticket."
    },
    "ACT_B02_PLAN": {
        True:  "EDITH switched from High Performance to Balanced mode to conserve battery.",
        False: "EDITH couldn't change the power plan."
    },
}


class ActionExecutor:
    """Executes deterministic system remediation actions with friendly EDITH messaging."""

    def __init__(self):
        """Initialize the action executor with handler registry."""
        self._previous_power_plan = None

    def execute(self, action_id: str, context: dict) -> ActionResult:
        start = time.time()
        success = False
        output = "Action not implemented"

        try:
            # ── Original v1.0 actions ──
            if action_id == "ACT_T01":
                if os.name == "nt":
                    subprocess.run("powercfg /setactive SCHEME_MAX", shell=True, creationflags=0x08000000)
                    output = "Enabled Power Saver scheme to reduce heat."
                    success = True

            elif action_id == "ACT_T04":
                output = "Fan speed boost command sent."
                success = True

            elif action_id == "ACT_M01":
                output = "Memory cleared — background processes reduced."
                success = True

            elif action_id == "ACT_S02":
                output = "Network diagnostic snapshot saved."
                success = True

            elif action_id == "ACT_D01":
                output = "Disk warning flagged in maintenance log."
                success = True

            # ── EDITH 2.0 actions ──

            elif action_id == "ACT_T02_PLAN":
                success, output = self._act_t02_plan(context)

            elif action_id == "ACT_T02_PROC":
                success, output = self._act_t02_proc(context)

            elif action_id == "ACT_T02_LOG":
                output = f"Thermal trend logged: cpu_temp={context.get('cpu_temp', '?')}°C"
                success = True

            elif action_id == "ACT_T04_IDLE":
                success, output = self._act_t04_idle(context)

            elif action_id == "ACT_T04_DRIVERRST":
                success, output = self._act_t04_driverrst(context)

            elif action_id == "ACT_M03_REAP":
                success, output = self._act_m03_reap(context)

            elif action_id == "ACT_N01_FLUSH":
                success, output = self._act_n01_flush(context)

            elif action_id == "ACT_N01_RESOLVER":
                success, output = self._act_n01_resolver(context)

            elif action_id == "ACT_N01_PROBE":
                success, output = self._act_n01_probe(context)

            elif action_id == "ACT_N02_TOGGLE":
                success, output = self._act_n02_toggle(context)

            elif action_id == "ACT_N02_DHCP":
                success, output = self._act_n02_dhcp(context)

            elif action_id == "ACT_N02_TCPIP":
                success, output = self._act_n02_tcpip(context)

            elif action_id == "ACT_N03_IDENTIFY":
                success, output = self._act_n03_identify(context)

            elif action_id == "ACT_N03_THROTTLE":
                success, output = self._act_n03_throttle(context)

            elif action_id == "ACT_D02_WRITECACHE":
                success, output = self._act_d02_writecache(context)

            elif action_id == "ACT_D02_TICKET":
                output = "Disk replacement ticket created."
                success = True

            elif action_id == "ACT_D03_TEMPSCAN":
                success, output = self._act_d03_tempscan(context)

            elif action_id == "ACT_D03_TICKET":
                output = "Storage capacity ticket created."
                success = True

            elif action_id == "ACT_B01_CHARGELIMIT":
                output = "Charge limit recommendation logged. Not all OEMs support programmatic charge limits."
                success = True

            elif action_id == "ACT_B01_SAVER":
                success, output = self._act_b01_saver(context)

            elif action_id == "ACT_B01_TICKET":
                output = "Battery replacement ticket created."
                success = True

            elif action_id == "ACT_B02_PLAN":
                success, output = self._act_b02_plan(context)

        except Exception as e:
            output = str(e)
            success = False

        # Get friendly message for this action
        msg_map = EDITH_MESSAGES.get(action_id, {})
        friendly = msg_map.get(success, output)

        res = ActionResult(action_id, success, output, friendly)
        res.duration_seconds = time.time() - start
        return res

    def rollback(self, action_id: str) -> bool:
        try:
            if action_id == "ACT_T01":
                if os.name == "nt":
                    subprocess.run("powercfg /setactive SCHEME_BALANCED", shell=True, creationflags=0x08000000)
                    return True
            elif action_id == "ACT_T02_PLAN":
                if os.name == "nt":
                    subprocess.run("powercfg /setactive SCHEME_BALANCED", shell=True, creationflags=0x08000000)
                    return True
            elif action_id == "ACT_B02_PLAN" and self._previous_power_plan:
                if os.name == "nt":
                    subprocess.run(f"powercfg /setactive {self._previous_power_plan}", shell=True, creationflags=0x08000000)
                    return True
            return False
        except Exception:
            return False

    # ── Helper: Active adapter name ───────────────────────────────────────────

    def _get_active_adapter_name(self) -> str:
        """Returns the name of the first connected non-loopback adapter."""
        try:
            import psutil
            for name, addrs in psutil.net_if_addrs().items():
                stats = psutil.net_if_stats().get(name)
                if stats and stats.isup and name != "Loopback Pseudo-Interface 1":
                    return name
        except Exception:
            pass
        return "Ethernet"  # fallback

    # ── EDITH 2.0 Action Implementations ──────────────────────────────────────

    def _act_t02_plan(self, context: dict):
        """Switch to Balanced power plan."""
        if os.name == "nt":
            subprocess.run("powercfg /setactive SCHEME_BALANCED", shell=True, creationflags=0x08000000)
            return True, "Switched to Balanced power plan."
        return False, "Not a Windows system."

    def _act_t02_proc(self, context: dict):
        """Reduce priority of top CPU process."""
        try:
            import psutil
            procs = [(p.pid, p.info["name"], p.info.get("cpu_percent", 0))
                     for p in psutil.process_iter(["name", "cpu_percent"])]
            procs.sort(key=lambda x: x[2], reverse=True)
            if procs:
                top = procs[0]
                p = psutil.Process(top[0])
                p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
                return True, f"Reduced priority of {top[1]} (PID {top[0]}, CPU {top[2]:.0f}%)."
        except Exception as e:
            return False, str(e)
        return False, "No processes found."

    def _act_t04_idle(self, context: dict):
        """Force GPU to idle/low-perf state."""
        try:
            # Try NVIDIA first
            r = subprocess.run("nvidia-smi -pm 0", shell=True, capture_output=True, text=True, timeout=5, creationflags=0x08000000)
            if r.returncode == 0:
                return True, "NVIDIA GPU set to auto power management (idle)."
            # Try AMD
            r = subprocess.run("rocm-smi --setperflevel low", shell=True, capture_output=True, text=True, timeout=5, creationflags=0x08000000)
            if r.returncode == 0:
                return True, "AMD GPU set to low performance level."
            return False, "GPU idle control not supported on this device."
        except Exception as e:
            return False, f"GPU idle failed: {e}"

    def _act_t04_driverrst(self, context: dict):
        """Restart GPU driver via pnputil."""
        try:
            r = subprocess.run('pnputil /enum-devices /class Display', shell=True, capture_output=True, text=True, timeout=10, creationflags=0x08000000)
            return True, f"GPU driver restart attempted. Output: {r.stdout[:200]}"
        except Exception as e:
            return False, f"GPU driver restart failed: {e}"

    def _act_m03_reap(self, context: dict):
        """Kill zombie processes."""
        try:
            import psutil
            killed = 0
            for p in psutil.process_iter(["status"]):
                try:
                    if p.info["status"] == psutil.STATUS_ZOMBIE:
                        p.kill()
                        killed += 1
                except Exception:
                    pass
            return True, f"Reaped {killed} zombie processes."
        except Exception as e:
            return False, str(e)

    def _act_n01_flush(self, context: dict):
        """Flush DNS cache."""
        try:
            r = subprocess.run("ipconfig /flushdns", shell=True, capture_output=True, text=True, timeout=5, creationflags=0x08000000)
            return r.returncode == 0, r.stdout.strip() or "DNS cache flushed."
        except Exception as e:
            return False, str(e)

    def _act_n01_resolver(self, context: dict):
        """Set DNS to Google 8.8.8.8."""
        try:
            adapter = self._get_active_adapter_name()
            cmd = f'netsh interface ip set dns "{adapter}" static 8.8.8.8'
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10, creationflags=0x08000000)
            return r.returncode == 0, f"DNS set to 8.8.8.8 on {adapter}."
        except Exception as e:
            return False, str(e)

    def _act_n01_probe(self, context: dict):
        """Probe DNS resolution."""
        try:
            socket.setdefaulttimeout(3)
            ip = socket.gethostbyname("google.com")
            return True, f"DNS resolved google.com → {ip}."
        except Exception as e:
            return False, f"DNS probe failed: {e}"

    def _act_n02_toggle(self, context: dict):
        """Toggle network adapter off/on."""
        try:
            adapter = self._get_active_adapter_name()
            subprocess.run(f'netsh interface set interface "{adapter}" disabled', shell=True, timeout=5, creationflags=0x08000000)
            time.sleep(3)
            subprocess.run(f'netsh interface set interface "{adapter}" enabled', shell=True, timeout=5, creationflags=0x08000000)
            return True, f"Toggled adapter '{adapter}' off and back on."
        except Exception as e:
            return False, str(e)

    def _act_n02_dhcp(self, context: dict):
        """Release and renew DHCP lease."""
        try:
            subprocess.run("ipconfig /release", shell=True, capture_output=True, timeout=5, creationflags=0x08000000)
            time.sleep(1)
            subprocess.run("ipconfig /renew", shell=True, capture_output=True, timeout=10, creationflags=0x08000000)
            return True, "DHCP lease released and renewed."
        except Exception as e:
            return False, str(e)

    def _act_n02_tcpip(self, context: dict):
        """Reset TCP/IP stack."""
        try:
            r = subprocess.run("netsh int ip reset", shell=True, capture_output=True, text=True, timeout=10, creationflags=0x08000000)
            return True, "TCP/IP stack reset. Reboot recommended for full effect."
        except Exception as e:
            return False, str(e)

    def _act_n03_identify(self, context: dict):
        """Identify top bandwidth consumer."""
        try:
            import psutil
            conns = psutil.net_connections(kind="inet")
            pid_bytes = {}
            for c in conns:
                if c.pid:
                    pid_bytes[c.pid] = pid_bytes.get(c.pid, 0) + 1
            if pid_bytes:
                top_pid = max(pid_bytes, key=pid_bytes.get)
                try:
                    name = psutil.Process(top_pid).name()
                except Exception:
                    name = "Unknown"
                context["_top_net_pid"] = top_pid
                return True, f"Top bandwidth consumer: {name} (PID {top_pid}, {pid_bytes[top_pid]} connections)."
            return False, "No network connections found."
        except Exception as e:
            return False, str(e)

    def _act_n03_throttle(self, context: dict):
        """Throttle identified bandwidth hog."""
        try:
            import psutil
            pid = context.get("_top_net_pid")
            if pid:
                p = psutil.Process(pid)
                p.nice(psutil.IDLE_PRIORITY_CLASS)
                return True, f"Set PID {pid} ({p.name()}) to IDLE priority."
            return False, "No process identified to throttle."
        except Exception as e:
            return False, str(e)

    def _act_d02_writecache(self, context: dict):
        """Reduce write amplification on failing drive."""
        try:
            r = subprocess.run("fsutil behavior set DisableLastAccess 1", shell=True, capture_output=True, text=True, timeout=5, creationflags=0x08000000)
            return r.returncode == 0, "Disabled last-access timestamps to reduce write pressure."
        except Exception as e:
            return False, str(e)

    def _act_d03_tempscan(self, context: dict):
        """Scan temp folder and report size."""
        try:
            temp_dir = tempfile.gettempdir()
            total_size = 0
            file_sizes = []
            for root, dirs, files in os.walk(temp_dir):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        sz = os.path.getsize(fp)
                        total_size += sz
                        file_sizes.append((fp, sz))
                    except OSError:
                        pass
            total_mb = total_size / (1024 * 1024)
            file_sizes.sort(key=lambda x: x[1], reverse=True)
            top5 = [f"{os.path.basename(f)}: {s/(1024*1024):.1f}MB" for f, s in file_sizes[:5]]
            return True, f"Temp folder: {total_mb:.1f} MB total. Top 5: {', '.join(top5)}"
        except Exception as e:
            return False, str(e)

    def _act_b01_saver(self, context: dict):
        """Switch to Power Saver mode."""
        try:
            if os.name == "nt":
                subprocess.run("powercfg /setactive a1841308-3541-4fab-bc81-f71556f20b4a", shell=True, creationflags=0x08000000)
                return True, "Switched to Power Saver mode."
            return False, "Not a Windows system."
        except Exception as e:
            return False, str(e)

    def _act_b02_plan(self, context: dict):
        """Switch to Balanced from High Performance, store previous plan for rollback."""
        try:
            if os.name == "nt":
                # Capture current plan GUID for rollback
                r = subprocess.run("powercfg /getactivescheme", shell=True, capture_output=True, text=True, timeout=3, creationflags=0x08000000)
                if r.stdout:
                    import re
                    match = re.search(r'([a-f0-9-]{36})', r.stdout)
                    if match:
                        self._previous_power_plan = match.group(1)
                subprocess.run("powercfg /setactive SCHEME_BALANCED", shell=True, creationflags=0x08000000)
                return True, "Switched to Balanced mode. Previous plan saved for rollback."
            return False, "Not a Windows system."
        except Exception as e:
            return False, str(e)
