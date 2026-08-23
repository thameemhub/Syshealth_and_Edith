# SysHealth+ v4.0 — Core Mathematical Models & Formulas

The transition to SysHealth+ v4.0 introduced entirely new mathematical models designed to prevent "health masking" and provide scientifically sound predictive maintenance.

---

## 1. Multiplicative System Integrity Index (SII)

**The Old Way (Additive):** 
In previous versions, SII was an average: `(CPU + Fan + Disk + RAM) / 4`. If the Disk was completely dead (0%) but the CPU, Fan, and RAM were perfect (100%), the system score would still be a "healthy" 75%. This is called "health masking."

**The New Way (Geometric Mean / Multiplicative):**
SysHealth+ v4.0 uses a Multiplicative Domain Model. If one critical domain collapses, the entire system score collapses.

### Step 1: Feature Extraction (Mapping sensors to 0-100 scales)
*   **CPU Thermal Health:**
    `cpu_health = 100 - ((cpu_temp - safe_temp) / (critical_temp - safe_temp)) * 100`
    *(Clamped between 0 and 100. Safe=65°C, Critical=95°C)*
*   **Fan Mechanical Health:**
    `fan_health = (fan_rpm - 1000) / 20`
    *(Assumes 1000 RPM is 0% health, 3000 RPM is 100% health)*
*   **Disk Health:**
    `disk_health = disk_health_pct` *(Direct from SMART NVMe spare/SATA wear)*
*   **CPU Usage Health:**
    `cpu_usage_health = 100 - ((cpu_load - 70) / 15) * 100` *(Only penalizes load > 70%)*
*   **Battery Health:**
    `bat_health = (FullChargeCapacity / DesignCapacity) * 100`

### Step 2: Domain Aggregation
We group the features into three fundamental hardware domains:
1.  `Thermal_Domain = (cpu_health + fan_health) / 2`
2.  `Storage_Domain = disk_health`
3.  `Operational_Domain = (bat_health + cpu_usage_health) / 2`

### Step 3: Geometric Mean Calculation
The raw SII is calculated using the geometric mean of the three domains:
`Raw_SII = (Thermal_Domain × Storage_Domain × Operational_Domain) ^ (1/3)`

### Step 4: The Critical Floor Clamp
To ensure that a truly dying component heavily penalizes the score (even if the geometric mean is somehow forgiving), we apply a clamp:
```python
lowest_domain = min(Thermal_Domain, Storage_Domain, Operational_Domain)
if lowest_domain < 40:
    Raw_SII = min(Raw_SII, lowest_domain * 2)
```

### Step 5: Age Penalty
Finally, older hardware inherently carries more risk of sudden failure. We deduct points based on the device age (derived from BIOS release date or OS install date).
*   < 1 year: `-0 pts`
*   1–2 years: `-2 pts`
*   2–3 years: `-5 pts`
*   3–4 years: `-8 pts`
*   5+ years: `-11 pts`

**`Final_SII = Raw_SII - Age_Penalty`**

---

## 2. Remaining Useful Life (RUL) — The 5 Formulas

SysHealth+ uses 5 distinct statistical formulas to project when components will fail.

### F1: SII System Trajectory (Linear Regression)
Predicts general system failure by analyzing the degradation of the SII score over a 30-day rolling window.
```python
# Using NumPy Polyfit (Degree 1)
slope, intercept = np.polyfit(historical_days, historical_sii_scores, deg=1)

# How many days until the score hits the failure threshold (25)?
rul_sii_days = (current_sii - 25) / abs(slope)
```

### F2: Battery Wear Rate
```python
daily_wear_rate = (1 - (battery_health_pct / 100)) / days_since_os_install

# Predicts days until battery hits 20% health (dead)
rul_battery_days = ((battery_health_pct / 100) - 0.20) / daily_wear_rate
```

### F3: Solid State Drive (SSD) Wear
```python
daily_wear_rate = (100 - nvme_percentage_used) / days_since_os_install

# Predicts days until NVMe wear hits 0%
rul_ssd_days = current_wear_level / daily_wear_rate
```

### F4: Hard Disk Drive (HDD) MTBF
Based on industry standard Mean Time Between Failures (MTBF).
```python
remaining_hours = 50,000 - power_on_hours
avg_daily_hours = power_on_hours / days_since_os_install

rul_hdd_days = remaining_hours / avg_daily_hours
```

### F5: Fan Bearing Degradation
Uses linear regression on Fan RPMs over the last 30 days under maximum load to detect motor wear.
```python
slope, intercept = np.polyfit(historical_days, max_rpms, deg=1)

# Predicts days until the fan can no longer reach 800 RPM (stall threshold)
rul_fan_days = (current_rpm - 800) / abs(slope)
```

### Confidence Bands (Statistical Reliability)
To tell the user how much they can trust the RUL prediction, we calculate confidence bands using the residuals from the NumPy regression.
```python
residuals = historical_scores - predicted_scores
std_dev = np.std(residuals)

band_width_days = (std_dev / abs(slope)) * 1.5
upper_bound = rul_days + band_width_days
lower_bound = rul_days - band_width_days
```
*   Band width < 14 days = **HIGH Reliability**
*   Band width 14–30 days = **MEDIUM Reliability**
*   Band width > 30 days = **LOW Reliability**

---

## 3. Statistical Process Control (SPC) — Rule Engine Layer 3

Instead of relying solely on hardcoded limits (e.g., CPU > 95°C), SysHealth+ establishes a personalized baseline for the specific user's workload using SPC methodology.

**Calibration Phase:** 
For the first 14 days of use, the system calculates the `mean` and standard deviation (`std_dev`) for temperature, RPM, and load.

**Detection Phase:**
If a sensor reading deviates too far from the personalized baseline, it flags an anomaly, even if it hasn't hit the manufacturer's critical limit.

`Anomaly_Detected = | Current_Value - Baseline_Mean | > (2.5 * Baseline_Std_Dev)`

*(Note: 2.5 Sigma represents the 98.7th percentile, meaning 98.7% of normal behavior falls inside this band. Anything outside is mathematically abnormal for this specific user).*

---

## 4. Forensic Agent Verdict Mathematics

During the 14-stage deep scan (Agent 2), the final verdict (BUY / CAUTION / AVOID) uses a descending penalty score.

Base Score = 100
*   **AVOID Trigger (Score drops by 70):**
    *   `disk_reallocated_sectors >= 5`
    *   `battery_health < 50%`
    *   `bsod_count_90d > 10`
    *   `memory_hardware_errors > 0`
*   **CAUTION Trigger (Score drops by 30):**
    *   `battery_health` between 50% and 75%
    *   `disk_reallocated_sectors` between 1 and 4
    *   `thermal_paste` == DEGRADED

**Additional Deductions:**
*   If `battery_health < 80%`: `Score -= (80 - battery_health) * 0.5`
*   If `throttle_event_count > 10`: `Score -= min(20, throttle_event_count * 0.5)`

If Score > 85 → **BUY**
If Score 50–85 → **CAUTION**
If Score < 50 → **AVOID**
