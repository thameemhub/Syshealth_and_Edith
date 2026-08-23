"""
SysHealth+ v2.0 -- Settings Screen
Plain English configuration options.
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QScrollArea, QWidget, QFrame)
from PyQt6.QtCore import Qt
import ui.styles as S
import time


class SettingsDialog(QDialog):
    """Configuration and device info."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("SysHealth+ Settings")
        self.setMinimumSize(600, 700)
        self.setStyleSheet(f"background: {S.BG_BASE};")
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(16)

        # Top bar
        top = QHBoxLayout()
        back = QPushButton("<  Back")
        back.setStyleSheet(f"color: {S.TEXT_SECONDARY}; font-size: 13px; padding: 4px 12px;")
        back.clicked.connect(self.close)
        top.addWidget(back)
        top.addStretch()
        title = QLabel("YOUR SETTINGS")
        title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        top.addWidget(title)
        top.addStretch()
        root.addLayout(top)

        # Main scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(24)
        lay.setContentsMargins(0, 10, 0, 10)

        # Your Device
        dev = self._card()
        dl = QVBoxLayout(dev)
        dt = QLabel("YOUR DEVICE")
        dt.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        dl.addWidget(dt)
        
        ident = self.db.get_device_identity() or {}
        cpu = ident.get("cpu_model", "Unknown")
        gpu = ident.get("gpu_model", "Unknown")
        ram = f"{ident.get('ram_gb', 0)} GB"
        os_v = ident.get("os_version", "Unknown")
        days = self.db.get_install_days()
        
        for k, v in [("Processor:", cpu), ("Graphics:", gpu), ("Memory:", ram), 
                     ("System:", os_v), ("Monitored for:", f"{days} days")]:
            row = QHBoxLayout()
            l1 = QLabel(k)
            l1.setFixedWidth(120)
            l1.setStyleSheet(f"font-size: 13px; color: {S.TEXT_SECONDARY};")
            row.addWidget(l1)
            l2 = QLabel(v)
            l2.setStyleSheet(f"font-size: 13px; color: {S.TEXT_PRIMARY};")
            row.addWidget(l2, 1)
            dl.addLayout(row)
        lay.addWidget(dev)

        # Permissions
        perm = self._card()
        pl = QVBoxLayout(perm)
        pt = QLabel("PERMISSIONS")
        pt.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        pl.addWidget(pt)
        
        # Temp toggle
        pl.addWidget(self._setting_toggle(
            "Deep Temperature Reads",
            "Read exact processor temperatures from hardware.\nRequires administrator permission.",
            False,
            "Basic temperature monitoring is active without this. Enable for more precise readings."
        ))
        pl.addSpacing(12)
        # AI toggle
        pl.addWidget(self._setting_toggle(
            "AI Assistant (Online Mode)",
            "When you're connected to the internet, get smarter answers.\nYour sensor data is never sent — only a brief description of the issue.",
            False
        ))
        lay.addWidget(perm)

        # Baseline
        base = self._card()
        bl = QVBoxLayout(base)
        bt = QLabel("BASELINE")
        bt.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        bl.addWidget(bt)
        
        bl.addWidget(self._txt(f"Your computer's personal baseline was calculated with {days} days of data."))
        
        btn = QPushButton("Recalculate Baseline")
        btn.setFixedWidth(160)
        btn.setStyleSheet(f"""
            QPushButton {{ background: {S.BG_ELEVATED}; color: {S.TEXT_PRIMARY};
                          border: 1px solid {S.BORDER}; border-radius: 6px;
                          padding: 8px 16px; font-size: 12px; }}
            QPushButton:hover {{ background: {S.BG_HOVER}; }}
        """)
        bl.addWidget(btn)
        bl.addSpacing(8)
        
        bl.addWidget(self._txt("What's a baseline?", S.TEXT_PRIMARY, True))
        bl.addWidget(self._txt("SysHealth+ learns what 'normal' looks like for your specific computer.\nAfter about 2 weeks, it can detect when something changes — even subtly."))
        lay.addWidget(base)

        # Limitations
        lim = self._card()
        ll = QVBoxLayout(lim)
        lt = QLabel("KNOWN LIMITATIONS")
        lt.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {S.TEXT_SECONDARY}; letter-spacing: 2px;")
        ll.addWidget(lt)
        
        ll.addWidget(self._txt("What SysHealth+ cannot detect:"))
        ll.addWidget(self._txt("• Physical damage — drops, liquid spills, or physical shock cannot be predicted\n"
                               "• Keyboard and touchpad issues are estimated, not directly measured\n"
                               "• Some laptops do not report fan speed — temperature is used instead on those devices"))
        ll.addSpacing(8)
        ll.addWidget(self._txt("These are not software problems. They are limitations of what hardware sensors can measure."))
        lay.addWidget(lim)

        lay.addStretch()
        scroll.setWidget(w)
        root.addWidget(scroll, 1)

    def _card(self):
        f = QFrame()
        f.setStyleSheet(f"background: {S.BG_SURFACE}; border-radius: 12px; border: 1px solid {S.BORDER};")
        return f

    def _txt(self, text, color=S.TEXT_SECONDARY, bold=False):
        l = QLabel(text)
        l.setWordWrap(True)
        fw = "font-weight: 600;" if bold else ""
        l.setStyleSheet(f"font-size: 13px; color: {color}; {fw}")
        return l

    def _setting_toggle(self, title, desc, state, sub_note=None):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0,0,0,0)
        
        r = QHBoxLayout()
        tl = QVBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {S.TEXT_PRIMARY};")
        tl.addWidget(t_lbl)
        d_lbl = QLabel(desc)
        d_lbl.setWordWrap(True)
        d_lbl.setStyleSheet(f"font-size: 12px; color: {S.TEXT_SECONDARY};")
        tl.addWidget(d_lbl)
        r.addLayout(tl, 1)
        
        # Fake toggle button
        btn = QPushButton("ON" if state else "OFF")
        btn.setFixedSize(48, 24)
        c = S.HEALTHY if state else S.BORDER
        btn.setStyleSheet(f"""
            QPushButton {{ background: {c}; color: {S.BG_BASE if state else S.TEXT_SECONDARY};
                          border-radius: 12px; font-size: 11px; font-weight: 700; }}
        """)
        r.addWidget(btn)
        l.addLayout(r)
        
        if sub_note:
            n = QLabel(sub_note)
            n.setWordWrap(True)
            n.setStyleSheet(f"font-size: 11px; color: {S.TEXT_SECONDARY}; font-style: italic; margin-top: 4px;")
            l.addWidget(n)
            
        return w
