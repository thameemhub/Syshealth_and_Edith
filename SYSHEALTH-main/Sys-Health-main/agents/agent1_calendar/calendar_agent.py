"""
SysHealth+ v3.0 — Calendar Agent
Converts RUL outputs into actionable calendar events.
Syncs with Google Calendar (online) or exports .ics (offline).
"""

import time
import os
import threading
from datetime import datetime, timedelta
from engine.database import DatabaseManager
from engine.rul_calculator import RULCalculator


BUFFER_DAYS = {
    "battery": 14,
    "disk": 21,
    "fan": 10,
    "sii": 14,
    "thermal_paste": 7,
}


class CalendarAgent:
    """Orchestrates RUL → Calendar event synchronisation."""

    def __init__(self, db: DatabaseManager, rul_calc: RULCalculator):
        self.db = db
        self.rul_calc = rul_calc
        self._google_client = None
        self._lock = threading.Lock()
        self._last_rul = {}
        self._events_cache = []
        self._last_sync_ts = 0
        
        # Defer table initialization and Google Calendar client load to a background thread
        # to ensure zero database lock or network request latency on the UI thread.
        def init_background():
            self._init_db_table()
            try:
                from agents.agent1_calendar.google_calendar import GoogleCalendarClient
                client = GoogleCalendarClient(self.db.data_dir)
                with self._lock:
                    self._google_client = client
            except Exception:
                pass
        threading.Thread(target=init_background, daemon=True).start()

    # ── DB Table ──────────────────────────────────────────────────────────
    def _init_db_table(self):
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            con.execute("""
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id            BIGINT,
                    ts            BIGINT NOT NULL,
                    component     VARCHAR NOT NULL,
                    rul_days      INTEGER,
                    event_date    VARCHAR,
                    google_event_id VARCHAR,
                    ical_uid      VARCHAR,
                    last_synced   BIGINT,
                    sync_status   VARCHAR
                )
            """)
            con.close()
        except Exception as e:
            print(f"[CalendarAgent] DB init error: {e}")

    def _try_load_google(self):
        try:
            from agents.agent1_calendar.google_calendar import GoogleCalendarClient
            self._google_client = GoogleCalendarClient(self.db.data_dir)
        except Exception:
            self._google_client = None

    # ── Core Sync ─────────────────────────────────────────────────────────
    def sync_all(self):
        """Called every 60 seconds — syncs all RUL values to calendar events."""
        try:
            rul_data = self.rul_calc.calculate_all()
        except Exception:
            return

        events = []
        for component in ["battery", "disk", "fan", "sii"]:
            rul_days = rul_data.get(component)
            if rul_days is None or rul_days > 180:
                continue

            event_date = self.calculate_event_date(component, rul_days)
            details = self.get_event_details(component, rul_days)
            events.append({
                "component": component,
                "rul_days": rul_days,
                "event_date": event_date.strftime("%Y-%m-%d"),
                "details": details,
            })

            # Check if RUL shifted significantly from last sync
            old_rul = self._last_rul.get(component)
            if old_rul is not None and abs(rul_days - old_rul) > 3:
                self._upsert_event(component, event_date, details)

            self._last_rul[component] = rul_days

        with self._lock:
            self._events_cache = events
            self._last_sync_ts = int(time.time() * 1000)

    def calculate_event_date(self, component: str, rul_days: int) -> datetime:
        buffer = BUFFER_DAYS.get(component, 14)
        return datetime.now() + timedelta(days=max(1, rul_days - buffer))

    def get_event_details(self, component: str, rul_days: int) -> dict:
        comp_name = component.replace("_", " ").title()
        identity = self.db.get_device_identity() or {}
        device_name = identity.get("cpu_model", "Unknown Device")

        actions = {
            "battery": "Order a replacement battery. Check compatibility with your device model.",
            "disk": "Back up all critical data immediately. Order a replacement SSD/HDD.",
            "fan": "Schedule a cooling system inspection. Clean vents and check for bearing noise.",
            "sii": "Schedule a full system checkup. Multiple components may need attention.",
            "thermal_paste": "Book a thermal paste reapplication service.",
        }

        return {
            "title": f"SysHealth+ — Replace {comp_name} · {device_name}",
            "description": (
                f"Component: {comp_name}\n"
                f"Estimated failure in: {rul_days} days\n"
                f"Recommended action: {actions.get(component, 'Schedule maintenance')}\n\n"
                f"This event was auto-generated by SysHealth+ predictive maintenance.\n"
                f"If ignored, this component may fail, causing data loss or system downtime."
            ),
            "reminder_minutes": [1440, 4320],
            "color_id": "11" if rul_days < 14 else ("5" if rul_days < 60 else "2"),
        }

    def _upsert_event(self, component: str, event_date: datetime, details: dict):
        """Write event to DB and optionally sync to Google Calendar."""
        try:
            import duckdb
            path = os.path.join(self.db.data_dir, "syshealth_records.duckdb")
            con = duckdb.connect(path)
            ts = int(time.time() * 1000)
            uid = self._generate_uid(component)
            sync_status = "ical_only"

            # Try Google Calendar sync
            google_event_id = None
            if self._google_client and self._google_client.is_authenticated():
                try:
                    google_event_id = self._google_client.upsert_event(None, details)
                    sync_status = "synced_google"
                except Exception:
                    sync_status = "failed"

            con.execute("""
                INSERT INTO calendar_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [ts, ts, component, self._last_rul.get(component, 0),
                  event_date.strftime("%Y-%m-%d"), google_event_id or "", uid, ts, sync_status])
            con.close()
        except Exception as e:
            print(f"[CalendarAgent] Upsert error: {e}")

    def _generate_uid(self, component: str) -> str:
        identity = self.db.get_device_identity() or {}
        device_id = identity.get("cpu_model", "unknown")[:20].replace(" ", "_")
        return f"syshealth-{device_id}-{component}@syshealth.local"

    # ── Public Getters ────────────────────────────────────────────────────
    def get_events(self) -> list:
        with self._lock:
            return list(self._events_cache)

    def get_last_sync_ts(self) -> int:
        with self._lock:
            return self._last_sync_ts

    def is_google_connected(self) -> bool:
        return self._google_client is not None and self._google_client.is_authenticated()

    def connect_google(self):
        """Initiate Google OAuth2 flow."""
        if self._google_client:
            return self._google_client.authenticate()
        return False

    def export_ics(self, output_path: str = None) -> str:
        """Export all events as .ics file."""
        from agents.agent1_calendar.ical_export import ICalExporter
        exporter = ICalExporter()
        events = self.get_events()
        if not output_path:
            output_path = os.path.join(self.db.data_dir, "SysHealth_Maintenance.ics")
        return exporter.export_all_events(events, output_path)
