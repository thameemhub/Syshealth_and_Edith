"""
SysHealth+ v2.0 -- Chatbot
Offline: structured command parser with live sensor templates.
Online: Claude API agent with sensor context injection and multi-turn history.
"""

import time
import json
import threading
from engine.hot_buffer import HotBuffer
from engine.database import DatabaseManager


class Chatbot:
    """Offline command parser + Online Claude API agent."""

    def __init__(self, buffer: HotBuffer, db: DatabaseManager, sii_calc=None, rul_calc=None):
        self.buffer = buffer
        self.db = db
        self.sii_calc = sii_calc
        self.rul_calc = rul_calc
        self.online = False
        self._conversation_history = []
        self._session_id = f"session_{int(time.time())}"
        self._api_key = ""
        self._lock = threading.Lock()

    def set_api_key(self, key: str):
        """Set the Claude API key."""
        with self._lock:
            self._api_key = key

    def process(self, text: str) -> str:
        """Route user input to the appropriate handler."""
        cmd = text.strip().lower()

        # Always log user message
        with self._lock:
            self._conversation_history.append({"role": "user", "content": text})

        # Offline command parsing (works regardless of online mode for known commands)
        if cmd == "help":
            return self._help()
        elif cmd == "status":
            return self._status()
        elif cmd.startswith("check cpu"):
            return self._check_cpu()
        elif cmd.startswith("check disk"):
            return self._check_disk()
        elif cmd.startswith("check fan"):
            return self._check_fan()
        elif cmd.startswith("check battery"):
            return self._check_battery()
        elif cmd == "alerts":
            return self._alerts()
        elif cmd == "history":
            return self._history()
        elif cmd == "support":
            return self._support()
        elif cmd == "scan":
            return "SCAN_TRIGGER"
        elif cmd == "clear":
            return "CLEAR"
        elif cmd == "export":
            return self._export()
        else:
            if self.online:
                return self._call_claude_api(text)
            else:
                return "Command not recognized. Type 'help' for available commands."

    def _call_claude_api(self, user_message: str) -> str:
        """Call Claude API with sensor context and conversation history."""
        import requests
        from config.constants import CLAUDE_MODEL, CLAUDE_API_URL

        api_key = self._api_key
        if not api_key:
            # Try to load from environment or config
            import os
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
            if not api_key:
                try:
                    key_path = os.path.join(self.db.data_dir, "credentials", "claude_api_key.txt")
                    if os.path.exists(key_path):
                        with open(key_path, "r") as f:
                            api_key = f.read().strip()
                except Exception:
                    pass

        if not api_key:
            return "[Error] No API key configured.\nAdd your Claude API key in Settings to enable online mode."

        # Build system prompt with live sensor context
        system_prompt = self._build_system_prompt()

        # Build messages array with full conversation history
        with self._lock:
            messages = []
            # Include up to last 20 turns for context
            recent_history = self._conversation_history[-20:]
            for msg in recent_history:
                messages.append({"role": msg["role"], "content": msg["content"]})

        # Ensure last message is the user's current message
        if not messages or messages[-1]["content"] != user_message:
            messages.append({"role": "user", "content": user_message})

        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }

        payload = {
            "model": CLAUDE_MODEL,
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": messages
        }

        try:
            response = requests.post(
                CLAUDE_API_URL,
                headers=headers,
                json=payload,
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                assistant_text = ""
                for block in data.get("content", []):
                    if block.get("type") == "text":
                        assistant_text += block.get("text", "")

                # Store assistant response in history
                with self._lock:
                    self._conversation_history.append({
                        "role": "assistant",
                        "content": assistant_text
                    })

                # Persist to DB
                try:
                    self.db.log_chat(self._session_id, "user", user_message)
                    self.db.log_chat(self._session_id, "assistant", assistant_text)
                except Exception:
                    pass

                return assistant_text

            elif response.status_code == 401:
                return "[Authentication Error] Invalid API key. Check your Claude API key in Settings."
            elif response.status_code == 429:
                return "[Rate Limit] Too many requests. Please wait a moment and try again."
            elif response.status_code == 400:
                error_detail = response.json().get("error", {}).get("message", "Bad request")
                return f"[Request Error] {error_detail}"
            else:
                return f"[API Error {response.status_code}] {response.text[:200]}"

        except requests.exceptions.Timeout:
            return "[Timeout] The AI service did not respond in time. Check your internet connection."
        except requests.exceptions.ConnectionError:
            return "[Connection Error] Cannot reach the AI service. Check your internet connection."
        except Exception as e:
            return f"[Error] {str(e)}"

    def _build_system_prompt(self) -> str:
        """Build system prompt with live sensor data injected."""
        # Get live sensor snapshot
        m = self.buffer.get_all_latest()
        sii_data = self.sii_calc.get_sii() if self.sii_calc else {"sii": 0, "status": "Unknown", "component_health": {}}

        # Get device info
        identity = self.db.get_device_identity() or {}

        # Get RUL data
        rul_data = {}
        if self.rul_calc:
            try:
                rul_data = self.rul_calc.calculate_all()
            except Exception:
                pass

        # Get recent alerts
        recent_alerts = []
        try:
            alerts = self.db.get_recent_alerts(5)
            for ts, fid, sev, comp, dismissed in alerts:
                t = time.strftime("%H:%M", time.localtime(ts / 1000))
                recent_alerts.append(f"[{sev}] {t} - {comp}: {fid}")
        except Exception:
            pass

        sensor_context = f"""LIVE SENSOR DATA (captured at {time.strftime('%Y-%m-%d %H:%M:%S')}):
- System Integrity Index (SII): {sii_data.get('sii', 0):.1f}/100 [{sii_data.get('status', 'Unknown')}]
- Critical Component: {sii_data.get('critical_component', 'none')}
- CPU Temperature: {m.get('cpu_temp', 0):.1f} C
- CPU Load: {m.get('cpu_load', 0):.0f}%
- RAM Usage: {m.get('ram_usage', 0):.0f}%
- Fan RPM: {m.get('fan_rpm', 0):.0f}
- GPU Temperature: {m.get('gpu_temp', 0):.1f} C
- GPU Load: {m.get('gpu_load', 0):.0f}%
- Battery Health: {m.get('battery_health', 100):.0f}%
- Battery Charge: {m.get('battery_pct', 0):.0f}%
- Disk Health: {m.get('disk_health_pct', 100):.0f}%
- Disk Temperature: {m.get('disk_temp', 0):.1f} C
- Reallocated Sectors: {int(m.get('disk_reallocated', 0))}
- Disk Wear Level: {m.get('disk_wear_level', 100):.0f}%

DEVICE INFO:
- CPU: {identity.get('cpu_model', 'Unknown')}
- GPU: {identity.get('gpu_model', 'Unknown')}
- RAM: {identity.get('ram_gb', 0)} GB
- OS: {identity.get('os_version', 'Unknown')}
- Monitored for: {self.db.get_install_days()} days

RUL ESTIMATES:
- SII Trajectory: {rul_data.get('sii', 'N/A')} days
- Battery: {rul_data.get('battery', 'N/A')} days
- Disk: {rul_data.get('disk', 'N/A')} days
- Fan: {rul_data.get('fan', 'N/A')} days
- System RUL: {rul_data.get('system_rul', 'N/A')} days (critical: {rul_data.get('critical_component', 'none')})

RECENT ALERTS:
{chr(10).join(recent_alerts) if recent_alerts else 'No recent alerts.'}"""

        return f"""You are the SysHealth+ AI assistant, an expert hardware diagnostic engineer built into a predictive maintenance system. You have access to real-time sensor data from this device.

Your responsibilities:
1. Diagnose hardware problems using the live sensor data provided above
2. Give clear, actionable repair guidance in plain English
3. Reference specific sensor values when explaining issues
4. Escalate urgently if RUL < 10 days or critical SMART thresholds are hit
5. Keep responses concise (3-5 sentences unless giving repair steps)
6. Never fabricate sensor values - use only the data provided

{sensor_context}"""

    def _help(self):
        return (
            "AVAILABLE COMMANDS:\n"
            "  scan          -- Run 14-stage Deep Scan\n"
            "  status        -- Current SII and sensor readings\n"
            "  check cpu     -- CPU temp, load, throttle status\n"
            "  check disk    -- SMART attributes and wear level\n"
            "  check fan     -- RPM and bearing health\n"
            "  check battery -- Health %, cycle count, days remaining\n"
            "  alerts        -- Last 10 alerts\n"
            "  history       -- SII trend (last 7 days)\n"
            "  export        -- Export sensor data summary\n"
            "  support       -- Find nearby service centers\n"
            "  help          -- This help message\n"
            "  clear         -- Clear chat"
        )

    def _status(self):
        m = self.buffer.get_all_latest()
        sii_data = self.sii_calc.get_sii() if self.sii_calc else {"sii": 0, "status": "Unknown"}
        return (
            f"SYSTEM STATUS:\n"
            f"  SII: {sii_data['sii']:.0f}/100 [{sii_data['status']}]\n"
            f"  CPU: {m.get('cpu_load', 0):.0f}% load | {m.get('cpu_temp', 0):.1f} C\n"
            f"  RAM: {m.get('ram_usage', 0):.0f}%\n"
            f"  GPU: {m.get('gpu_temp', 0):.1f} C | {m.get('gpu_load', 0):.0f}%\n"
            f"  Fan: {m.get('fan_rpm', 0):.0f} RPM\n"
            f"  Disk: {m.get('disk_health_pct', 100):.0f}% health"
        )

    def _check_cpu(self):
        m = self.buffer.get_all_latest()
        temp = m.get("cpu_temp", 0)
        load = m.get("cpu_load", 0)
        status = "Normal" if temp < 80 else ("Elevated" if temp < 95 else "CRITICAL")
        return (
            f"CPU DIAGNOSTIC:\n"
            f"  Temperature: {temp:.1f} C [{status}]\n"
            f"  Load: {load:.0f}%\n"
            f"  Throttle: {'Yes' if temp > 95 else 'No'}"
        )

    def _check_disk(self):
        m = self.buffer.get_all_latest()
        return (
            f"DISK DIAGNOSTIC:\n"
            f"  Health: {m.get('disk_health_pct', 100):.0f}%\n"
            f"  Temp: {m.get('disk_temp', 0):.1f} C\n"
            f"  Reallocated Sectors: {int(m.get('disk_reallocated', 0))}\n"
            f"  Wear Level: {m.get('disk_wear_level', 100):.0f}%\n"
            f"  Power-On Hours: {int(m.get('disk_power_on_hours', 0))}"
        )

    def _check_fan(self):
        m = self.buffer.get_all_latest()
        rpm = m.get("fan_rpm", 0)
        status = "Healthy" if rpm > 1500 else ("Low" if rpm > 1000 else "CRITICAL")
        return f"FAN DIAGNOSTIC:\n  RPM: {rpm:.0f} [{status}]"

    def _check_battery(self):
        m = self.buffer.get_all_latest()
        health = m.get("battery_health", 100)
        pct = m.get("battery_pct", 0)
        rul_text = "N/A"
        if self.rul_calc:
            try:
                rul = self.rul_calc.calculate_all()
                bat_rul = rul.get("battery")
                if bat_rul is not None:
                    rul_text = f"~{bat_rul} days"
            except Exception:
                pass
        return (
            f"BATTERY DIAGNOSTIC:\n"
            f"  Charge: {pct:.0f}%\n"
            f"  Health: {health:.0f}%\n"
            f"  Status: {'Good' if health > 80 else 'Degraded' if health > 60 else 'Replace Soon'}\n"
            f"  Estimated RUL: {rul_text}"
        )

    def _alerts(self):
        alerts = self.db.get_recent_alerts(10)
        if not alerts:
            return "No recent alerts."
        lines = ["RECENT ALERTS:"]
        for ts, fid, sev, comp, dismissed in alerts:
            t = time.strftime("%H:%M", time.localtime(ts / 1000))
            lines.append(f"  [{sev}] {t} -- {comp}: {fid}")
        return "\n".join(lines)

    def _history(self):
        history = self.db.get_sii_history(days=7)
        if not history:
            return "No SII history available yet. Keep monitoring."
        scores = [h[1] for h in history]
        avg = sum(scores) / len(scores)
        return (
            f"SII TREND (7 days):\n"
            f"  Data Points: {len(scores)}\n"
            f"  Average: {avg:.1f}\n"
            f"  Min: {min(scores):.1f}\n"
            f"  Max: {max(scores):.1f}\n"
            f"  Current: {scores[-1]:.1f}"
        )

    def _export(self):
        """Export current sensor data as formatted text."""
        m = self.buffer.get_all_latest()
        sii_data = self.sii_calc.get_sii() if self.sii_calc else {"sii": 0, "status": "Unknown"}
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        return (
            f"SYSHEALTH+ SENSOR EXPORT [{timestamp}]\n"
            f"{'=' * 40}\n"
            f"SII Score: {sii_data['sii']:.1f}/100\n"
            f"CPU Temp: {m.get('cpu_temp', 0):.1f} C\n"
            f"CPU Load: {m.get('cpu_load', 0):.0f}%\n"
            f"RAM Usage: {m.get('ram_usage', 0):.0f}%\n"
            f"GPU Temp: {m.get('gpu_temp', 0):.1f} C\n"
            f"Fan RPM: {m.get('fan_rpm', 0):.0f}\n"
            f"Battery Health: {m.get('battery_health', 100):.0f}%\n"
            f"Disk Health: {m.get('disk_health_pct', 100):.0f}%"
        )

    def _support(self):
        from engine.location_service import LocationService
        ls = LocationService()
        info = ls.get_support_info()
        brand = info.get("brand", "Unknown")
        city = info.get("city", "Unknown")
        status = info.get("location_status", "")
        link = info.get("maps_url", "")
        return (
            f"SUPPORT CENTERS ({brand}):\n"
            f"  Location: {city} [{status}]\n"
            f"  Link: <a href='{link}' style='color:#4F8EF7'>Open Google Maps</a>"
        )
