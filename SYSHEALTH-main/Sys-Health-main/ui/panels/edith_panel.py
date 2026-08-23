"""
SysHealth+ v4.0 — Panel 4: App Intelligence
Groups processes by application, shows aggregate metrics + health trajectory.
All data from EDITH's extended buffer — no direct psutil.
"""

import logging
from collections import defaultdict
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QLineEdit
)
from PyQt6.QtCore import Qt, pyqtSlot
import ui.styles as S

__all__ = ["AppIntelligencePanel"]

logger = logging.getLogger("SysHealth.AppIntelligence")


class AppCard(QFrame):
    """Card for a single application group."""

    def __init__(self, app_name: str, data: dict, parent=None):
        super().__init__(parent)
        self._setup_ui(app_name, data)

    def _setup_ui(self, name: str, data: dict):
        cpu = data.get("total_cpu", 0)
        ram = data.get("total_ram_mb", 0)
        gpu = data.get("total_gpu", 0)
        count = data.get("process_count", 1)
        health = data.get("health_score", 100)

        # Health-based left border color
        if health < 30:
            border_color = S.CRITICAL
        elif health < 60:
            border_color = S.WARNING
        else:
            border_color = S.BORDER_DEFAULT

        self.setStyleSheet(
            f"AppCard {{ background: {S.BG_SURFACE}; "
            f"border: 1px solid {S.BORDER_DEFAULT}; "
            f"border-left: 3px solid {border_color}; "
            f"border-radius: {S.RADIUS_LG}px; }}"
        )
        self.setMinimumHeight(80)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_LG, S.SPACE_MD, S.SPACE_LG, S.SPACE_MD)
        layout.setSpacing(S.SPACE_XS)

        # Top row: name + health badge
        top = QHBoxLayout()
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {S.TEXT_PRIMARY}; background: transparent;"
        )
        top.addWidget(name_lbl)

        proc_lbl = QLabel(f"{count} process{'es' if count > 1 else ''}")
        proc_lbl.setStyleSheet(
            f"font-size: 11px; color: {S.TEXT_MUTED}; background: transparent;"
        )
        top.addWidget(proc_lbl)
        top.addStretch()

        health_color = S.CRITICAL if health < 30 else (S.WARNING if health < 60 else S.HEALTHY)
        health_badge = QLabel(f"Health: {health:.0f}")
        health_badge.setStyleSheet(S.scan_badge_style(health_color))
        health_badge.setFixedHeight(20)
        top.addWidget(health_badge)

        layout.addLayout(top)

        # Metrics row
        metrics = QHBoxLayout()
        metrics.setSpacing(S.SPACE_XL)
        for label, value, unit in [
            ("CPU", f"{cpu:.1f}", "%"),
            ("RAM", f"{ram:.0f}", "MB"),
            ("GPU", f"{gpu:.0f}", "%"),
        ]:
            m = QVBoxLayout()
            m.setSpacing(0)
            lbl = QLabel(label)
            lbl.setStyleSheet(
                f"font-size: 10px; color: {S.TEXT_MUTED}; background: transparent;"
            )
            m.addWidget(lbl)
            val = QLabel(f"{value}{unit}")
            val.setStyleSheet(
                f"font-size: 13px; font-weight: 600; color: {S.TEXT_PRIMARY}; "
                f"font-family: '{S.FONT_MONO}'; background: transparent;"
            )
            m.addWidget(val)
            metrics.addLayout(m)
        metrics.addStretch()
        layout.addLayout(metrics)

        # Explanation (if available)
        explanation = data.get("explanation", "")
        if explanation:
            exp_lbl = QLabel(explanation)
            exp_lbl.setWordWrap(True)
            exp_lbl.setStyleSheet(
                f"font-size: 11px; color: {S.TEXT_SECONDARY}; "
                f"font-style: italic; background: transparent;"
            )
            layout.addWidget(exp_lbl)


class AppIntelligencePanel(QWidget):
    """Panel 4: App Intelligence.

    Groups processes by executable base name, shows aggregate metrics
    and health trajectory. Degrading apps float to top.
    """

    def __init__(self, edith_agent=None, buffer=None, parent=None):
        super().__init__(parent)
        self.edith_agent = edith_agent
        self.buffer = buffer
        self._app_groups = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(S.SPACE_XL, S.SPACE_XL, S.SPACE_XL, S.SPACE_XL)
        layout.setSpacing(S.SPACE_MD)

        header = QHBoxLayout()
        title = QLabel("App Intelligence")
        title.setStyleSheet(S.section_title_style())
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        # Search
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search applications...")
        self.search.setFixedHeight(32)
        self.search.textChanged.connect(self._refresh)
        layout.addWidget(self.search)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.cards_widget = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_widget)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(S.SPACE_SM)
        self.cards_layout.addStretch()
        scroll.setWidget(self.cards_widget)
        layout.addWidget(scroll, 1)

    def on_processes_updated(self, processes):
        """Connected to edith_agent.processes_updated signal."""
        self._group_processes(processes)
        self._refresh()

    def _group_processes(self, processes: list):
        """Group processes by executable base name."""
        groups = defaultdict(lambda: {
            "total_cpu": 0, "total_ram_mb": 0, "total_gpu": 0,
            "process_count": 0, "health_score": 100, "pids": []
        })

        for proc in processes:
            if not isinstance(proc, dict):
                continue
            name = proc.get("name", proc.get("process_name", "unknown"))
            # Strip extension and normalize
            base_name = name.replace(".exe", "").replace(".EXE", "").strip()
            if not base_name:
                continue

            g = groups[base_name]
            g["total_cpu"] += proc.get("cpu_percent", proc.get("cpu_pct", 0))
            g["total_ram_mb"] += proc.get("memory_mb", proc.get("ram_mb", 0))
            g["total_gpu"] += proc.get("gpu_percent", proc.get("gpu_pct", 0))
            g["process_count"] += 1
            g["pids"].append(proc.get("pid", 0))

            # Health = min across child processes
            child_health = proc.get("health_score", 100)
            g["health_score"] = min(g["health_score"], child_health)

        # Generate explanations
        try:
            from engine.explanation_engine import ExplanationEngine
            engine = ExplanationEngine()
            for name, g in groups.items():
                result = engine.explain_process(name, {
                    "cpu_pct": g["total_cpu"],
                    "ram_mb": g["total_ram_mb"],
                    "gpu_pct": g["total_gpu"],
                })
                g["explanation"] = result.get("human", "")
        except Exception:
            pass

        self._app_groups = dict(groups)

    def _refresh(self, search_text: str = ""):
        """Rebuild the app cards list."""
        search = (search_text or self.search.text()).lower()

        # Clear existing
        while self.cards_layout.count() > 1:  # Keep stretch
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Sort by health (degrading first)
        sorted_apps = sorted(
            self._app_groups.items(),
            key=lambda x: x[1].get("health_score", 100)
        )

        for name, data in sorted_apps:
            if search and search not in name.lower():
                continue
            card = AppCard(name, data)
            self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)
