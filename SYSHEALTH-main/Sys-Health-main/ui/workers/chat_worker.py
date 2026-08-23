"""
SysHealth+ v4.0 — ChatWorker
Runs LLM chat calls off the UI thread via QThread.
"""

import logging
from PyQt6.QtCore import QThread, pyqtSignal

__all__ = ["ChatWorker"]

logger = logging.getLogger("SysHealth.ChatWorker")


class ChatWorker(QThread):
    """Wraps SysHealthAgent.chat() in a background thread.

    Signals:
        response_ready(str): Emitted with the LLM response text.
        error_occurred(str): Emitted with error message on failure.
    """

    response_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, agent, message: str, context: dict = None, parent=None):
        super().__init__(parent)
        self.agent = agent
        self.message = message
        self.context = context or {}

    def run(self):
        try:
            if self.agent is None:
                self.error_occurred.emit("Chat agent is not initialized.")
                return

            # Build context-enriched prompt
            prompt = self._build_prompt()

            # Call agent — this blocks, which is fine because we're in a QThread
            if hasattr(self.agent, 'chat'):
                response = self.agent.chat(prompt)
            elif hasattr(self.agent, 'invoke'):
                result = self.agent.invoke({"input": prompt})
                response = result.get("output", str(result))
            else:
                response = str(self.agent(prompt))

            if response:
                self.response_ready.emit(str(response))
            else:
                self.error_occurred.emit("Received empty response from EDITH.")

        except Exception as e:
            logger.error(f"ChatWorker error: {e}", exc_info=True)
            self.error_occurred.emit(str(e))

    def _build_prompt(self) -> str:
        """Build context-enriched prompt from system data."""
        parts = []

        # System context prefix
        ctx = self.context
        if ctx.get("os_snapshot"):
            snap = ctx["os_snapshot"]
            parts.append(
                f"[System Context] CPU: {snap.get('cpu_percent', 0):.0f}%, "
                f"RAM: {snap.get('ram_used_gb', 0):.1f}/{snap.get('ram_total_gb', 0):.0f} GB, "
                f"GPU: {snap.get('gpu_percent', 0):.0f}%, "
                f"Temp: {snap.get('cpu_temp', 'N/A')}°C, "
                f"SII: {snap.get('sii_score', 'N/A')}"
            )

        if ctx.get("edith_detections"):
            dets = ctx["edith_detections"]
            det_str = "; ".join(str(d) for d in dets[:3])
            parts.append(f"[Recent Anomalies] {det_str}")

        if ctx.get("recent_events"):
            evts = ctx["recent_events"]
            evt_str = "; ".join(str(e) for e in evts[:3])
            parts.append(f"[Recent Events] {evt_str}")

        if ctx.get("forensic_report"):
            fr = ctx["forensic_report"]
            parts.append(
                f"[Forensic Report] Verdict: {fr.get('verdict', 'N/A')}, "
                f"SII: {fr.get('sii_score', 'N/A')}, "
                f"Findings: {fr.get('findings_count', 0)} stages completed"
            )

        if parts:
            prefix = "\n".join(parts) + "\n\n"
            return prefix + f"User question: {self.message}"
        return self.message
