"""
SysHealth+ v2.0 — Preprocessing Pipeline
Moving average smoothing, spike rejection, and drift detection.
"""

from collections import defaultdict, deque
import time
from config.constants import SMOOTHING_N_FAST, SMOOTHING_N_MEDIUM, SPIKE_STDDEV_THRESHOLD
import numpy as np


class Preprocessor:
    """Applies smoothing and spike rejection to raw sensor values."""

    # Parameters that use fast smoothing (N=5)
    FAST_PARAMS = {"cpu_temp", "cpu_load", "fan_rpm", "ram_usage"}

    def __init__(self):
        self._windows = defaultdict(lambda: deque(maxlen=10))
        self._spike_counts = defaultdict(lambda: deque(maxlen=12))  # 60s of 5s intervals

    def process(self, param: str, raw_value: float) -> float:
        """Apply smoothing and spike rejection. Returns smoothed value or None if spike."""
        window = self._windows[param]
        n = SMOOTHING_N_FAST if param in self.FAST_PARAMS else SMOOTHING_N_MEDIUM

        # Spike detection
        if len(window) >= n:
            values = list(window)
            mean = np.mean(values)
            std = np.std(values)
            if std > 0 and abs(raw_value - mean) > SPIKE_STDDEV_THRESHOLD * std:
                self._spike_counts[param].append(time.time())
                # If 3+ spikes in 60 seconds, escalate as sensor failure
                recent = [t for t in self._spike_counts[param] if time.time() - t < 60]
                if len(recent) >= 3:
                    return raw_value  # Pass through — sensor might be failing
                return mean  # Reject spike, use mean instead

        window.append(raw_value)
        # Moving average
        values = list(window)[-n:]
        return float(np.mean(values)) if values else raw_value
