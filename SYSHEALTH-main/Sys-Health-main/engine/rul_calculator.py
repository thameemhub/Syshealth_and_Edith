"""
SysHealth+ v2.0 — RUL Calculator (5 Formulas)
System RUL = min(RUL_sii, RUL_battery, RUL_disk, RUL_fan).
"""

import numpy as np
from engine.database import DatabaseManager
from engine.hot_buffer import HotBuffer
from config.constants import (RUL_SII_FAILURE_THRESHOLD, RUL_BATTERY_HEALTH_FAILURE,
                               RUL_HDD_REALLOC_CRITICAL, RUL_HDD_MTBF_HOURS,
                               RUL_FAN_RPM_MINIMUM, RUL_MIN_DAYS_FOR_SII)


class RULCalculator:
    """Computes Remaining Useful Life using 5 deterministic formulas."""

    def __init__(self, db: DatabaseManager, buffer: HotBuffer):
        self.db = db
        self.buffer = buffer
        self._cached_results = None
        self._last_calc_time = 0

    def get_latest(self) -> dict:
        """Returns cached RUL results if within 60 seconds, otherwise recalculates in background."""
        import time
        import threading
        now = time.time()
        
        if not hasattr(self, "_lock"):
            self._lock = threading.Lock()
        if not hasattr(self, "_update_thread"):
            self._update_thread = None
            
        with self._lock:
            if not self._cached_results:
                self._trigger_background_update()
                return {}
            if (now - self._last_calc_time) > 60:
                self._trigger_background_update()
            return dict(self._cached_results)

    def _trigger_background_update(self):
        import threading
        if hasattr(self, "_update_thread") and self._update_thread and self._update_thread.is_alive():
            return
            
        def run_update():
            try:
                import time
                results = self.calculate_all()
                with self._lock:
                    self._cached_results = results
                    self._last_calc_time = time.time()
            except Exception:
                pass
                
        self._update_thread = threading.Thread(target=run_update, daemon=True)
        self._update_thread.start()

    def calculate_all(self) -> dict:
        """Returns per-component RUL and system-wide minimum with confidence bands."""
        results = {}
        results["sii"] = self._rul_sii()
        results["battery"] = self._rul_battery()
        results["disk"] = self._rul_disk()
        results["fan"] = self._rul_fan()

        # System RUL = minimum of all non-None components
        valid = {k: v for k, v in results.items() if v is not None and v.get("rul", 0) > 0}
        if valid:
            min_key = min(valid, key=lambda k: valid[k]["rul"])
            min_rul = valid[min_key]
            
            days = min_rul["rul"]
            lower = min_rul["lower"]
            upper = min_rul["upper"]
            band_width = upper - lower
            
            if band_width < 14: rel = "HIGH"
            elif band_width < 30: rel = "MEDIUM"
            else: rel = "LOW"
            
            rec = "Order part now" if lower < 30 else "Schedule maintenance"
            
            results["system_rul"] = {
               "days": days,
               "lower_bound": lower,
               "upper_bound": upper,
               "band_width": band_width,
               "reliability": rel,
               "critical_component": min_key,
               "recommendation": rec
            }
        else:
            results["system_rul"] = {
               "days": 9999,
               "lower_bound": 9999,
               "upper_bound": 9999,
               "band_width": 0,
               "reliability": "HIGH",
               "critical_component": "none",
               "recommendation": "No action needed"
            }

        return results

    def _rul_sii(self):
        """Formula 1: SII trajectory regression with confidence band."""
        history = self.db.get_sii_history(days=30)
        if len(history) < RUL_MIN_DAYS_FOR_SII:
            return None
        days = np.array([(h[0] / 86400000) for h in history])
        scores = np.array([h[1] for h in history])
        if len(days) < 2:
            return None
        days = days - days[0]  # Normalize to start at 0
        try:
            poly_coeff = np.polyfit(days, scores, deg=1)
            slope = poly_coeff[0]
            intercept = poly_coeff[1]
        except Exception:
            return None
        if slope >= 0:
            return None  # System improving
            
        current_sii = scores[-1] if len(scores) > 0 else 100
        rul = (current_sii - RUL_SII_FAILURE_THRESHOLD) / abs(slope)
        rul_int = max(0, int(rul))
        
        # Calculate confidence band
        predictions = slope * days + intercept
        residuals = scores - predictions
        slope_std = np.std(residuals)
        confidence_days = (slope_std / abs(slope)) * 1.5 if abs(slope) > 0 else 0
        
        return {
            "rul": rul_int,
            "lower": max(0, int(rul_int - confidence_days)),
            "upper": int(rul_int + confidence_days)
        }

    def _rul_battery(self):
        """Formula 2: Battery capacity-based RUL with confidence band."""
        latest = self.buffer.get_all_latest()
        health = latest.get("battery_health", 100)
        if health >= 95:
            return None  # Battery is fine
        install_days = self.db.get_install_days()
        health_fraction = health / 100.0
        daily_loss = (1.0 - health_fraction) / max(install_days, 1)
        if daily_loss <= 0:
            return None
            
        rul_int = max(0, int((health_fraction - RUL_BATTERY_HEALTH_FAILURE) / daily_loss))
        
        # Fallback std_dev estimation
        std_dev_daily_loss = daily_loss * 0.5 
        confidence_days = (std_dev_daily_loss / daily_loss) * rul_int * 0.2 if daily_loss > 0 else rul_int * 0.1
        
        return {
            "rul": rul_int,
            "lower": max(0, int(rul_int - confidence_days)),
            "upper": int(rul_int + confidence_days)
        }

    def _rul_disk(self):
        """Formula 3/4: HDD reallocation rate or SSD wear rate with confidence band."""
        latest = self.buffer.get_all_latest()
        realloc = latest.get("disk_reallocated", 0)

        # Critical override
        if realloc >= RUL_HDD_REALLOC_CRITICAL:
            return {"rul": 0, "lower": 0, "upper": 0}  # Immediate failure risk

        rul_int = None
        confidence_days = 0
        wear = latest.get("disk_wear_level", 100)
        if wear < 100:
            install_days = self.db.get_install_days()
            daily_wear = (100 - wear) / max(install_days, 1)
            if daily_wear > 0:
                rul_int = max(0, int(wear / daily_wear))
                confidence_days = rul_int * 0.1 # Coefficient of variation fallback

        # MTBF method for clean disks
        if rul_int is None:
            poh = latest.get("disk_power_on_hours", 0)
            if poh > 0:
                remaining_h = RUL_HDD_MTBF_HOURS - poh
                avg_daily_hours = poh / max(self.db.get_install_days(), 1)
                if avg_daily_hours > 0:
                    rul_int = max(0, int(remaining_h / avg_daily_hours))
                    confidence_days = rul_int * 0.25 # CV for MTBF
                    
        if rul_int is not None:
            return {
                "rul": rul_int,
                "lower": max(0, int(rul_int - confidence_days)),
                "upper": int(rul_int + confidence_days)
            }
        return None

    def _rul_fan(self):
        """Formula 5: Fan bearing wear via RPM slope at normalised load with confidence band."""
        # Need significant history for trend analysis
        history = self.db.query_sensor("fan_rpm", since_ts=int((
            __import__("time").time() - 30 * 86400) * 1000), limit=1000)
        if len(history) < 30:
            return None
        days = np.array([(h[0] / 86400000) for h in history])
        rpms = np.array([h[1] for h in history])
        days = days - days[0]
        try:
            poly_coeff = np.polyfit(days, rpms, deg=1)
            slope = poly_coeff[0]
            intercept = poly_coeff[1]
        except Exception:
            return None
        if slope >= 0:
            return None  # Fan is healthy
        current_rpm = rpms[-1] if len(rpms) > 0 else 2000
        rul = (current_rpm - RUL_FAN_RPM_MINIMUM) / abs(slope)
        rul_int = max(0, int(rul))
        
        predictions = slope * days + intercept
        residuals = rpms - predictions
        slope_std = np.std(residuals)
        confidence_days = (slope_std / abs(slope)) * 1.5 if abs(slope) > 0 else 0
        
        return {
            "rul": rul_int,
            "lower": max(0, int(rul_int - confidence_days)),
            "upper": int(rul_int + confidence_days)
        }
