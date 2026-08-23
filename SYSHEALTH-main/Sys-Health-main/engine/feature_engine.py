"""
SysHealth+ v2.0 — Feature Engineering
Derives computed features from smoothed sensor values.
"""

import numpy as np
from engine.hot_buffer import HotBuffer


class FeatureEngine:
    """Computes derived features from the hot buffer for the rule engine."""

    def __init__(self, buffer: HotBuffer):
        self.buffer = buffer

    def compute_all(self) -> dict:
        """Compute all derived features from current deque state."""
        features = {}

        # Sliding window means
        for param in ["cpu_temp", "cpu_load", "fan_rpm", "gpu_temp", "ram_usage"]:
            features[f"{param}_5min"] = self._window_mean(param, 300)
            features[f"{param}_15min"] = self._window_mean(param, 900)
            features[f"{param}_60min"] = self._window_mean(param, 3600)

        # Rate of change (gradient)
        for param in ["cpu_temp", "fan_rpm", "gpu_temp"]:
            now = self.buffer.get_latest(param) or 0
            ago = self._window_mean(param, 300)
            features[f"{param}_gradient"] = (now - ago) / 300 if ago else 0

        # CPU-temp-to-load ratio
        cpu_load = self.buffer.get_latest("cpu_load") or 0
        cpu_temp = self.buffer.get_latest("cpu_temp") or 0
        features["cpu_thermal_efficiency"] = (
            cpu_temp / max(cpu_load, 20) if cpu_load > 20 else 0
        )

        # Fan RPM at normalised load (40-60% CPU)
        features["fan_rpm_normalised"] = self._fan_at_normalised_load()

        # Cross-param correlation (cpu_temp vs fan_rpm)
        features["temp_fan_correlation"] = self._correlation("cpu_temp", "fan_rpm")

        return features

    def _window_mean(self, param: str, seconds: int) -> float:
        values = self.buffer.get_param_values(param, seconds)
        return float(np.mean(values)) if values else 0.0

    def _fan_at_normalised_load(self) -> float:
        """Get fan RPM readings only when CPU load is between 40-60%."""
        cpu_vals = self.buffer.get_param_values("cpu_load", 3600)
        fan_vals = self.buffer.get_param_values("fan_rpm", 3600)
        if len(cpu_vals) != len(fan_vals) or not cpu_vals:
            return self.buffer.get_latest("fan_rpm") or 0
        filtered = [f for c, f in zip(cpu_vals, fan_vals) if 40 <= c <= 60]
        return float(np.mean(filtered)) if filtered else (self.buffer.get_latest("fan_rpm") or 0)

    def _correlation(self, param_a: str, param_b: str) -> float:
        a = self.buffer.get_param_values(param_a, 3600)
        b = self.buffer.get_param_values(param_b, 3600)
        n = min(len(a), len(b))
        if n < 10:
            return 0.0
        try:
            corr = np.corrcoef(a[:n], b[:n])[0, 1]
            return float(corr) if not np.isnan(corr) else 0.0
        except Exception:
            return 0.0
