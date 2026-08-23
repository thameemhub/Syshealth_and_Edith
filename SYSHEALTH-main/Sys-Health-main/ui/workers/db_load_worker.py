"""
SysHealth+ v4.0 — DBLoadWorker
Runs DuckDB queries off the UI thread via QThread.
"""

import logging
from PyQt6.QtCore import QThread, pyqtSignal

__all__ = ["DBLoadWorker"]

logger = logging.getLogger("SysHealth.DBLoadWorker")


class DBLoadWorker(QThread):
    """Runs arbitrary DuckDB queries in a background thread.

    Signals:
        data_ready(dict): Emitted with query results keyed by query name.
    """

    data_ready = pyqtSignal(dict)

    def __init__(self, db, queries: dict = None, parent=None):
        """
        Args:
            db: DatabaseManager instance.
            queries: Dict of {name: (method_name, args, kwargs)} to execute.
                     Example: {"alerts": ("get_recent_alerts", [20], {})}
        """
        super().__init__(parent)
        self.db = db
        self.queries = queries or {}

    def run(self):
        results = {}
        for name, spec in self.queries.items():
            try:
                method_name = spec[0]
                args = spec[1] if len(spec) > 1 else []
                kwargs = spec[2] if len(spec) > 2 else {}
                method = getattr(self.db, method_name, None)
                if method:
                    results[name] = method(*args, **kwargs)
                else:
                    results[name] = None
                    logger.warning(f"DB method not found: {method_name}")
            except Exception as e:
                logger.error(f"DBLoadWorker query '{name}' failed: {e}")
                results[name] = None
        self.data_ready.emit(results)
