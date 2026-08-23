"""
EDITH 3.0 — Root Cause Viewer Widget
Structured card showing crash type, root-cause explanation, contributing
factors (bullet list), recommendations, and confidence bar.
Data is received exclusively through Qt signals/slots — no engine imports.
"""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QSizePolicy, QScrollArea, QProgressBar,
)
from PyQt6.QtCore import Qt

import ui.styles as S


class RootCauseViewer(QWidget):
    """
    Displays a structured root-cause analysis report.

    Feed data with ``update_report(report)`` where *report* is
    ``{process_name, crash_type, explanation, root_causes,
      contributing_factors, recommendations, confidence}``.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._show_placeholder(True)

    # ── UI Construction ───────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Overline header -----------------------------------------------
        header_lay = QHBoxLayout()
        header_lay.setContentsMargins(S.SPACE_LG, S.SPACE_SM, S.SPACE_LG, S.SPACE_SM)
        title = QLabel("ROOT CAUSE ANALYSIS")
        title.setStyleSheet(S.overline_style())
        header_lay.addWidget(title)
        header_lay.addStretch()
        root.addLayout(header_lay)

        # -- Scrollable card -----------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent;")

        self._card = QFrame()
        self._card.setStyleSheet(S.card_frame_style())
        self._card_layout = QVBoxLayout(self._card)
        self._card_layout.setContentsMargins(S.SPACE_XL, S.SPACE_LG, S.SPACE_XL, S.SPACE_LG)
        self._card_layout.setSpacing(S.SPACE_MD)

        # -- Header row: process + crash type badge ------------------------
        row_header = QHBoxLayout()
        row_header.setSpacing(S.SPACE_SM)

        self._proc_label = QLabel("—")
        self._proc_label.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-size: 18px; font-weight: 700; "
            f"font-family: {S.FONT_SANS};"
        )
        row_header.addWidget(self._proc_label)

        self._type_badge = QLabel("—")
        self._type_badge.setStyleSheet(S.badge_style(S.CRITICAL))
        self._type_badge.setFixedHeight(22)
        row_header.addWidget(self._type_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        row_header.addStretch()

        self._card_layout.addLayout(row_header)

        # -- Separator line ------------------------------------------------
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {S.BORDER_SUBTLE};")
        self._card_layout.addWidget(sep)

        # -- Explanation paragraph -----------------------------------------
        self._explain_label = QLabel()
        self._explain_label.setWordWrap(True)
        self._explain_label.setStyleSheet(
            f"color: {S.TEXT_PRIMARY}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_SANS}; line-height: 1.6;"
        )
        self._card_layout.addWidget(self._explain_label)

        # -- Contributing factors ------------------------------------------
        self._factors_title = QLabel("CONTRIBUTING FACTORS")
        self._factors_title.setStyleSheet(S.overline_style())
        self._card_layout.addWidget(self._factors_title)

        self._factors_container = QVBoxLayout()
        self._factors_container.setContentsMargins(S.SPACE_SM, 0, 0, 0)
        self._factors_container.setSpacing(S.SPACE_XS)
        self._card_layout.addLayout(self._factors_container)

        # -- Recommendations -----------------------------------------------
        self._rec_title = QLabel("RECOMMENDATIONS")
        self._rec_title.setStyleSheet(S.overline_style())
        self._card_layout.addWidget(self._rec_title)

        self._rec_container = QVBoxLayout()
        self._rec_container.setContentsMargins(S.SPACE_SM, 0, 0, 0)
        self._rec_container.setSpacing(S.SPACE_XS)
        self._card_layout.addLayout(self._rec_container)

        # -- Confidence bar ------------------------------------------------
        conf_row = QHBoxLayout()
        conf_row.setSpacing(S.SPACE_SM)

        conf_label = QLabel("CONFIDENCE")
        conf_label.setStyleSheet(S.overline_style())
        conf_row.addWidget(conf_label)

        self._conf_bar = QProgressBar()
        self._conf_bar.setRange(0, 100)
        self._conf_bar.setValue(0)
        self._conf_bar.setTextVisible(False)
        self._conf_bar.setFixedHeight(8)
        self._conf_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {S.BORDER_SUBTLE};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: {S.ACCENT_SUCCESS};
                border-radius: 4px;
            }}
        """)
        conf_row.addWidget(self._conf_bar, stretch=1)

        self._conf_pct = QLabel("0%")
        self._conf_pct.setStyleSheet(
            f"color: {S.TEXT_SECONDARY}; font-family: {S.FONT_MONO}; "
            f"font-size: {S.FONT_SIZE_SMALL}px; font-weight: 600;"
        )
        conf_row.addWidget(self._conf_pct)

        self._card_layout.addLayout(conf_row)

        scroll.setWidget(self._card)
        root.addWidget(scroll)

        # -- Placeholder ---------------------------------------------------
        self._placeholder = QLabel("No root cause analysis available")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_BODY}px; "
            f"font-family: {S.FONT_SANS}; padding: {S.SPACE_XL}px;"
        )
        root.addWidget(self._placeholder)

    # ── Public Slot ───────────────────────────────────────────────────────
    def update_report(self, report: dict | None):
        """
        Update the viewer with a fresh root-cause report.

        Parameters
        ----------
        report : dict or None
            ``{process_name, crash_type, explanation, root_causes,
              contributing_factors, recommendations, confidence}``
        """
        if not report:
            self._show_placeholder(True)
            return

        self._show_placeholder(False)

        self._proc_label.setText(str(report.get("process_name", "Unknown")))

        crash_type = str(report.get("crash_type", "Unknown"))
        self._type_badge.setText(crash_type.upper())
        self._type_badge.setStyleSheet(S.badge_style(S.CRITICAL))

        explanation = report.get("explanation", "")
        root_causes = report.get("root_causes", [])
        if root_causes and not explanation:
            explanation = "; ".join(str(r) for r in root_causes)
        self._explain_label.setText(str(explanation))

        # -- Contributing factors ------------------------------------------
        self._clear_layout(self._factors_container)
        factors = report.get("contributing_factors", [])
        for factor in factors:
            item = QLabel(f"  ▸  {factor}")
            item.setWordWrap(True)
            item.setStyleSheet(
                f"color: {S.TEXT_SECONDARY}; font-size: {S.FONT_SIZE_BODY}px; "
                f"font-family: {S.FONT_SANS};"
            )
            self._factors_container.addWidget(item)

        if not factors:
            empty = QLabel("  —  No contributing factors identified")
            empty.setStyleSheet(f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_SMALL}px;")
            self._factors_container.addWidget(empty)

        # -- Recommendations -----------------------------------------------
        self._clear_layout(self._rec_container)
        recs = report.get("recommendations", [])
        for i, rec in enumerate(recs, 1):
            rec_frame = QFrame()
            rec_frame.setStyleSheet(
                f"background: {S.BG_ELEVATED}; border-radius: {S.RADIUS_SM}px; "
                f"border: 1px solid {S.BORDER_SUBTLE};"
            )
            rec_lay = QHBoxLayout(rec_frame)
            rec_lay.setContentsMargins(S.SPACE_SM, S.SPACE_XS, S.SPACE_SM, S.SPACE_XS)
            rec_lay.setSpacing(S.SPACE_SM)

            num = QLabel(f"R{i}")
            num.setFixedWidth(28)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setStyleSheet(
                f"color: {S.ACCENT_COOL}; font-family: {S.FONT_MONO}; "
                f"font-size: {S.FONT_SIZE_SMALL}px; font-weight: 700;"
            )
            rec_lay.addWidget(num)

            text = QLabel(str(rec))
            text.setWordWrap(True)
            text.setStyleSheet(
                f"color: {S.TEXT_PRIMARY}; font-size: {S.FONT_SIZE_BODY}px; "
                f"font-family: {S.FONT_SANS};"
            )
            rec_lay.addWidget(text, stretch=1)

            self._rec_container.addWidget(rec_frame)

        if not recs:
            empty = QLabel("  —  No recommendations available")
            empty.setStyleSheet(f"color: {S.TEXT_MUTED}; font-size: {S.FONT_SIZE_SMALL}px;")
            self._rec_container.addWidget(empty)

        # -- Confidence bar ------------------------------------------------
        conf = float(report.get("confidence", 0))
        self._conf_bar.setValue(int(conf))
        self._conf_pct.setText(f"{conf:.0f}%")

        # Colour the bar by confidence level
        if conf >= 70:
            bar_color = S.ACCENT_SUCCESS
        elif conf >= 40:
            bar_color = S.WARNING
        else:
            bar_color = S.CRITICAL
        self._conf_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {S.BORDER_SUBTLE};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: {bar_color};
                border-radius: 4px;
            }}
        """)

    # ── Internal ──────────────────────────────────────────────────────────
    def _show_placeholder(self, show: bool):
        self._placeholder.setVisible(show)
        self._card.setVisible(not show)

    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
