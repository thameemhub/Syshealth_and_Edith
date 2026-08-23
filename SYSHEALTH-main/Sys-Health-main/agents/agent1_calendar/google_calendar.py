"""
SysHealth+ v3.0 — Google Calendar OAuth2 Integration
Handles authentication and event CRUD against the Google Calendar API.
"""

import os

SCOPES = ['https://www.googleapis.com/auth/calendar.events']


class GoogleCalendarClient:
    """Google Calendar API integration for SysHealth+ maintenance events."""

    def __init__(self, data_dir: str):
        self._data_dir = data_dir
        self._creds_dir = os.path.join(data_dir, "credentials")
        os.makedirs(self._creds_dir, exist_ok=True)
        self._creds_file = os.path.join(self._creds_dir, "google_credentials.json")
        self._token_file = os.path.join(self._creds_dir, "google_token.json")
        self._creds = None
        self._service = None
        self._calendar_id = None
        self._load_token()

    def _load_token(self):
        """Load existing OAuth token if available."""
        if not os.path.exists(self._token_file):
            return
        try:
            from google.oauth2.credentials import Credentials
            self._creds = Credentials.from_authorized_user_file(self._token_file, SCOPES)
            if self._creds and self._creds.valid:
                self._build_service()
            elif self._creds and self._creds.expired and self._creds.refresh_token:
                from google.auth.transport.requests import Request
                self._creds.refresh(Request())
                self._save_token()
                self._build_service()
        except Exception as e:
            print(f"[GoogleCalendar] Token load error: {e}")
            self._creds = None

    def _build_service(self):
        try:
            from googleapiclient.discovery import build
            self._service = build('calendar', 'v3', credentials=self._creds)
        except Exception as e:
            print(f"[GoogleCalendar] Service build error: {e}")
            self._service = None

    def _save_token(self):
        if self._creds:
            try:
                with open(self._token_file, 'w') as f:
                    f.write(self._creds.to_json())
            except Exception:
                pass

    def authenticate(self) -> bool:
        """Launch OAuth2 flow in browser. Returns True if successful."""
        if not os.path.exists(self._creds_file):
            print("[GoogleCalendar] No credentials file found at:", self._creds_file)
            return False
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            flow = InstalledAppFlow.from_client_secrets_file(self._creds_file, SCOPES)
            self._creds = flow.run_local_server(port=0)
            self._save_token()
            self._build_service()
            return True
        except Exception as e:
            print(f"[GoogleCalendar] Auth error: {e}")
            return False

    def is_authenticated(self) -> bool:
        return self._service is not None and self._creds is not None and self._creds.valid

    def get_or_create_syshealth_calendar(self) -> str:
        """Get or create a 'SysHealth+ Maintenance' calendar. Returns calendar_id."""
        if self._calendar_id:
            return self._calendar_id
        if not self._service:
            return "primary"
        try:
            calendars = self._service.calendarList().list().execute()
            for cal in calendars.get("items", []):
                if cal.get("summary") == "SysHealth+ Maintenance":
                    self._calendar_id = cal["id"]
                    return self._calendar_id

            new_cal = {"summary": "SysHealth+ Maintenance", "description": "Auto-managed by SysHealth+",
                       "timeZone": "UTC"}
            created = self._service.calendars().insert(body=new_cal).execute()
            self._calendar_id = created["id"]
            return self._calendar_id
        except Exception:
            return "primary"

    def upsert_event(self, event_id: str, details: dict) -> str:
        """Create or update a calendar event. Returns event_id."""
        if not self._service:
            return ""
        calendar_id = self.get_or_create_syshealth_calendar()
        event_body = {
            "summary": details.get("title", "SysHealth+ Maintenance"),
            "description": details.get("description", ""),
            "start": {"date": details.get("event_date", "2025-12-31")},
            "end": {"date": details.get("event_date", "2025-12-31")},
            "reminders": {
                "useDefault": False,
                "overrides": [{"method": "popup", "minutes": m} for m in details.get("reminder_minutes", [1440])],
            },
            "extendedProperties": {
                "private": {"source": "syshealth_plus", "component": details.get("component", "unknown")}
            },
        }
        try:
            if event_id:
                updated = self._service.events().update(calendarId=calendar_id, eventId=event_id, body=event_body).execute()
                return updated["id"]
            else:
                created = self._service.events().insert(calendarId=calendar_id, body=event_body).execute()
                return created["id"]
        except Exception as e:
            print(f"[GoogleCalendar] Upsert error: {e}")
            return ""

    def delete_event(self, event_id: str):
        """Delete an event when component RUL improves past 180 days."""
        if not self._service or not event_id:
            return
        try:
            calendar_id = self.get_or_create_syshealth_calendar()
            self._service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
        except Exception:
            pass
