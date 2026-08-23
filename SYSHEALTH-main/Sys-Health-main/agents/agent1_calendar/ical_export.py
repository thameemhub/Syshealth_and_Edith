"""
SysHealth+ v3.0 — iCal Export (RFC 5545)
Offline fallback: exports maintenance events as .ics file.
"""

import os
from datetime import datetime, timedelta


class ICalExporter:
    """Generates RFC 5545 compliant .ics files for offline calendar sync."""

    def export_all_events(self, events: list, output_path: str = "SysHealth_Maintenance.ics") -> str:
        """Generate .ics file with all maintenance events. Returns file path."""
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//SysHealth+//Maintenance Calendar//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:SysHealth+ Maintenance",
        ]

        for ev in events:
            uid = ev.get("details", {}).get("ical_uid", self._generate_uid(ev.get("component", "unknown")))
            date_str = ev.get("event_date", datetime.now().strftime("%Y-%m-%d"))
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            dt_start = dt.strftime("%Y%m%d")
            dt_end = (dt + timedelta(days=1)).strftime("%Y%m%d")
            now_stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

            details = ev.get("details", {})
            summary = details.get("title", f"SysHealth+ — {ev.get('component', 'Maintenance')}")
            description = details.get("description", "Scheduled maintenance event").replace("\n", "\\n")

            lines.extend([
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;VALUE=DATE:{dt_start}",
                f"DTEND;VALUE=DATE:{dt_end}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{description}",
                "STATUS:CONFIRMED",
                "BEGIN:VALARM",
                "TRIGGER:-P1D",
                "ACTION:DISPLAY",
                "DESCRIPTION:SysHealth+ Maintenance Reminder — 1 day",
                "END:VALARM",
                "BEGIN:VALARM",
                "TRIGGER:-P3D",
                "ACTION:DISPLAY",
                "DESCRIPTION:SysHealth+ Maintenance Reminder — 3 days",
                "END:VALARM",
                "END:VEVENT",
            ])

        lines.append("END:VCALENDAR")

        try:
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write("\r\n".join(lines))
            return output_path
        except Exception as e:
            print(f"[ICalExporter] Write error: {e}")
            return ""

    @staticmethod
    def _generate_uid(component: str) -> str:
        return f"syshealth-device-{component}@syshealth.local"
