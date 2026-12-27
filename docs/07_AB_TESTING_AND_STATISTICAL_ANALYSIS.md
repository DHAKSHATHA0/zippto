# 07. A/B Testing and Statistical Analysis

Modules: [`src/experimentation/`](../src/experimentation/) (`randomization.py`, `primary_metrics.py`, `hypothesis_testing.py`, `confidence_intervals.py`, `novelty_effect.py`, `experiment_report.py`).

## 1. Experimental Design & Randomization Validation
- **Population**: All `42,000` customers assigned on `2026-09-28` (`free_delivery` = `21,098` [₹0 night fee]; `control` = `20,902` [₹25 night fee]).
- **Intention-to-Treat (ITT)**: User-level aggregation across all `42,000` assigned users (never treating orders as independent observations).
- **Balance Checks (`randomization.py`)**:
  - Sample Ratio Mismatch (50/50): `chi2 = 0.9147`, `p = 0.3389` (Balanced).
  - City Balance: `chi2 = 2.4062`, `p = 0.4925` (Balanced).
  - Pre-Experiment Orders (Weeks 1–8): `3.4076` vs `3.4141`, `p = 0.8257` (Balanced).
  - Pre-Experiment GMV (Weeks 1–8): `₹1,961.78` vs `₹1,972.91`, `p = 0.5337` (Balanced).

## 2. Primary & Secondary ITT Results (2,000-Resample User Bootstrap 95% CIs)

| Metric (per Assigned User) | Treatment | Control | Abs Diff | Rel Lift | Bootstrap 95% CI (Lift) | Welch p-value |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| **Night Orders (Primary)** | 0.7467 | 0.6501 | +0.0966 | **+14.86%** | `[+10.10%, +19.93%]` | `1.66e-10` |
| **Night Penetration (1+ Orders)** | 21.53% | 21.18% | +0.35% | +1.67% | `[-1.90%, +5.45%]` | `0.377` |
| **Night Repeat Rate (2+ Orders)** | 18.97% | 17.63% | +1.34% | +7.59% | `[+3.37%, +11.97%]` | `3.88e-04` |
| **Night Variable CM (INR)** | ₹25.71 | ₹38.44 | **-₹12.73** | **-33.13%** | `[-36.34%, -29.73%]` | `7.31e-54` |
| **Day Orders (Spillover Check)** | 3.4539 | 3.4213 | +0.0326 | +0.95% | `[-0.83%, +2.64%]` | `0.275` |
| **Night AOV (Orderers Only)** | ₹473.89 | ₹474.34 | -₹0.45 | -0.09% | `[-1.34%, +1.19%]` | `0.884` |

## 3. Novelty Effect & Statistical vs. Business Significance
- **Weekly Novelty Decay (`novelty_effect.py`)**: Lift fell from **+36.57%** (Week 1, `p=5.61e-17`) and **+27.19%** (Week 2) to **+7.47%** (Week 7, `p=0.062`) and **-0.03%** (Week 8, `p=0.994`).
- **Key Takeaway**: Free delivery is **statistically significant** on overall orders, **but financially destructive** (`-₹12.73` variable CM per assigned user) and **transient**.
- **Limitation**: Session/app-open logs are unavailable, so session-level checkout conversion cannot be estimated.
