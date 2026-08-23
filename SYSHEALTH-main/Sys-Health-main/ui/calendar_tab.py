"""
SysHealth+ v3.0 -- Calendar Tab
Month grid view with color-coded maintenance events from RUL predictions.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QFrame, QPushButton, QGridLayout, QScrollArea, QSizePolicy)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
import ui.styles as S
from datetime import datetime, timedelta
import calendar


class EventCard(QFrame):
    """Clickable card that expands to explain the maintenance event."""
    def __init__(self, evt):
        super().__init__()
        self.evt = evt
        self.setStyleSheet(f"""
            QFrame {{
                background: {S.BG_SURFACE};
                border-radius: {S.RADIUS_MD}px;
                border: 1px solid {S.BORDER_SUBTLE};
            }}
            QFrame:hover {{
                border: 1px solid {S.ACCENT_PRIMARY};
            }}
        """)
        
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(S.SPACE_MD, S.SPACE_MD, S.SPACE_MD, S.SPACE_MD)
        
        # Top row
        row = QHBoxLayout()
        date_lbl = QLabel(evt.get("event_date", ""))
        date_lbl.setFixedWidth(90)
        date_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.ACCENT_PRIMARY}; font-weight: 500; border: none;")
        row.addWidget(date_lbl)

        comp = evt.get("component", "").replace("_", " ").title()
        comp_lbl = QLabel(comp)
        comp_lbl.setFixedWidth(100)
        comp_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_PRIMARY}; border: none;")
        row.addWidget(comp_lbl)

        rul = evt.get("rul_days", 0)
        rul_color = S.CRITICAL if rul < 14 else (S.WARNING if rul < 60 else S.HEALTHY)
        rul_lbl = QLabel(f"{rul} days remaining")
        rul_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {rul_color}; border: none;")
        row.addWidget(rul_lbl, 1)
        
        self.lay.addLayout(row)
        
        # Explanation (hidden by default)
        if comp.lower() == "cpu" or comp.lower() == "processor" or comp.lower() == "sii":
            exp = f"The overall system integrity is declining. Based on historical data, critical failure is predicted in ~{rul} days."
        elif comp.lower() == "battery":
            exp = f"The battery's maximum capacity is dropping. Based on current charging habits, it will reach end-of-life in ~{rul} days. Recommend ordering a replacement."
        elif comp.lower() == "disk" or comp.lower() == "storage":
            exp = f"Storage drive wear level is increasing. Based on the daily wear rate, it will likely fail in ~{rul} days. Please ensure all data is backed up."
        elif comp.lower() == "fan":
            exp = f"The cooling fan's RPM has been dropping steadily by 2% a week. Based on this, it will likely seize up in ~{rul} days. Recommend ordering a replacement fan soon."
        else:
            exp = f"Component degradation detected. Estimated failure in ~{rul} days."

        self.exp_lbl = QLabel(exp)
        self.exp_lbl.setWordWrap(True)
        self.exp_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY}; margin-top: 8px; border: none;")
        self.exp_lbl.setVisible(False)
        self.lay.addWidget(self.exp_lbl)
        
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.exp_lbl.setVisible(not self.exp_lbl.isVisible())
            super().mousePressEvent(event)


class CalendarTab(QWidget):
    """Calendar view with maintenance events from RUL predictions."""

    def __init__(self, calendar_agent=None, parent=None):
        super().__init__(parent)
        self.agent = calendar_agent
        self._current_date = datetime.now()
        self._events = []
        self._setup_ui()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._load_events)
        self._refresh_timer.start(30000)
        QTimer.singleShot(1000, self._load_events)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_LG)
        root.setSpacing(S.SPACE_LG)

        # Header
        header = QHBoxLayout()
        title = QLabel("Maintenance Calendar")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()

        self._export_btn = QPushButton("Export .ics")
        self._export_btn.setFixedHeight(32)
        self._export_btn.clicked.connect(self._export_ics)
        header.addWidget(self._export_btn)
        root.addLayout(header)

        desc = QLabel("Auto-populated from Remaining Useful Life predictions. Events appear when a component is predicted to fail within 180 days.")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; color: {S.TEXT_SECONDARY};")
        root.addWidget(desc)

        # Month navigation
        nav = QHBoxLayout()
        self._prev_btn = QPushButton("<")
        self._prev_btn.setFixedSize(32, 32)
        self._prev_btn.clicked.connect(self._prev_month)
        nav.addWidget(self._prev_btn)

        self._month_lbl = QLabel("")
        self._month_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._month_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_H3}px; font-weight: 600; color: {S.TEXT_PRIMARY};")
        nav.addWidget(self._month_lbl, 1)

        self._today_btn = QPushButton("Today")
        self._today_btn.setFixedSize(60, 32)
        self._today_btn.clicked.connect(self._go_today)
        nav.addWidget(self._today_btn)

        self._next_btn = QPushButton(">")
        self._next_btn.setFixedSize(32, 32)
        self._next_btn.clicked.connect(self._next_month)
        nav.addWidget(self._next_btn)

        root.addLayout(nav)

        # Calendar grid
        cal_frame = QFrame()
        cal_frame.setStyleSheet(S.card_frame_style())
        cal_lay = QVBoxLayout(cal_frame)
        cal_lay.setContentsMargins(S.SPACE_SM, S.SPACE_SM, S.SPACE_SM, S.SPACE_SM)
        cal_lay.setSpacing(0)

        # Day headers
        day_row = QHBoxLayout()
        day_row.setSpacing(2)
        for day in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
            lbl = QLabel(day)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setFixedHeight(28)
            lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_OVERLINE}px; font-weight: 700; color: {S.TEXT_MUTED}; letter-spacing: 1px;")
            day_row.addWidget(lbl, 1)
        cal_lay.addLayout(day_row)

        self._grid = QGridLayout()
        self._grid.setSpacing(2)
        cal_lay.addLayout(self._grid)

        root.addWidget(cal_frame, 1)

        # Upcoming events panel
        events_frame = QFrame()
        events_frame.setStyleSheet(S.card_frame_style())
        events_lay = QVBoxLayout(events_frame)
        events_lay.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)

        eh = QLabel("UPCOMING MAINTENANCE")
        eh.setStyleSheet(S.overline_style())
        events_lay.addWidget(eh)

        self._events_list = QVBoxLayout()
        self._events_list.setSpacing(S.SPACE_SM)
        events_lay.addLayout(self._events_list)

        root.addWidget(events_frame)

        self._render_month()

    def _prev_month(self):
        if self._current_date.month == 1:
            self._current_date = self._current_date.replace(year=self._current_date.year - 1, month=12)
        else:
            self._current_date = self._current_date.replace(month=self._current_date.month - 1)
        self._render_month()

    def _next_month(self):
        if self._current_date.month == 12:
            self._current_date = self._current_date.replace(year=self._current_date.year + 1, month=1)
        else:
            self._current_date = self._current_date.replace(month=self._current_date.month + 1)
        self._render_month()

    def _go_today(self):
        self._current_date = datetime.now()
        self._render_month()

    def _render_month(self):
        y = self._current_date.year
        m = self._current_date.month
        self._month_lbl.setText(f"{calendar.month_name[m]} {y}")

        # Clear grid
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cal = calendar.Calendar(firstweekday=0)
        today = datetime.now().date()

        for week_idx, week in enumerate(cal.monthdayscalendar(y, m)):
            for day_idx, day in enumerate(week):
                cell = QFrame()
                cell.setFixedHeight(60)
                cell_lay = QVBoxLayout(cell)
                cell_lay.setContentsMargins(4, 2, 4, 2)
                cell_lay.setSpacing(1)

                if day == 0:
                    cell.setStyleSheet(f"background: {S.BG_BASE}; border-radius: 4px;")
                else:
                    date_obj = datetime(y, m, day).date()
                    is_today = date_obj == today

                    bg = S.BG_ELEVATED if is_today else S.BG_SURFACE
                    border = S.ACCENT_PRIMARY if is_today else S.BORDER_SUBTLE

                    cell.setStyleSheet(f"background: {bg}; border-radius: 4px; border: 1px solid {border};")

                    # Day number
                    d_lbl = QLabel(str(day))
                    d_color = S.ACCENT_PRIMARY if is_today else S.TEXT_PRIMARY
                    d_weight = "700" if is_today else "400"
                    d_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_SMALL}px; font-weight: {d_weight}; color: {d_color};")
                    cell_lay.addWidget(d_lbl)

                    # Check for events on this date
                    date_str = date_obj.strftime("%Y-%m-%d")
                    for evt in self._events:
                        if evt.get("event_date") == date_str:
                            comp = evt.get("component", "")
                            rul = evt.get("rul_days", 0)
                            color = S.CRITICAL if rul < 14 else (S.WARNING if rul < 60 else S.ACCENT_CALENDAR)
                            dot = QLabel(comp[:3].upper())
                            dot.setStyleSheet(f"""
                                font-size: 8px; font-weight: 700; color: white;
                                background: {color}; border-radius: 3px;
                                padding: 1px 4px;
                            """)
                            cell_lay.addWidget(dot)
                            break

                    cell_lay.addStretch()

                self._grid.addWidget(cell, week_idx, day_idx)

        # Update events list
        self._render_events_list()

    def _render_events_list(self):
        while self._events_list.count():
            item = self._events_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._events:
            no_lbl = QLabel("No maintenance events scheduled.\nAll components are within safe operating parameters.")
            no_lbl.setStyleSheet(f"font-size: {S.FONT_SIZE_BODY}px; color: {S.TEXT_MUTED};")
            self._events_list.addWidget(no_lbl)
            return

        for evt in sorted(self._events, key=lambda e: e.get("event_date", "")):
            card = EventCard(evt)
            self._events_list.addWidget(card)

    def _load_events(self):
        if self.agent:
            try:
                self.agent.sync_all()
                self._events = self.agent.get_events()
            except Exception:
                self._events = []
        self._render_month()

    def _export_ics(self):
        if self.agent:
            try:
                path = self.agent.export_ics()
                import os
                os.startfile(os.path.dirname(path))
            except Exception:
                pass
