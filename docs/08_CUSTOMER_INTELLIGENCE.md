# 08. Customer Intelligence

Modules: [`src/customer_intelligence/`](../src/customer_intelligence/) (`feature_engineering.py`, `segmentation.py`, `cohort_analysis.py`, `retention.py`, `spillover_analysis.py`, `customer_value.py`).

## 1. Mutually Exclusive Segments vs. Behavioral Tiers
To avoid overlapping counts, `segmentation.py` separates:
1. **Primary Segment (`segment`, mutually exclusive)** across `37,580` post-launch active customers:
   - **Day-Only**: `28,612` (`76.1%`) — `3.97` avg orders, `₹2,242.54` avg net GMV, `+₹376.68` avg CM.
   - **Hybrid**: `7,740` (`20.6%`) — `7.26` avg orders (`3.27` night, `3.98` day), `₹3,762.20` avg net GMV, `+₹298.52` avg CM.
   - **Night-Only**: `1,228` (`3.3%`) — `3.27` avg night orders, `₹1,496.74` avg net GMV, `-₹84.39` avg CM.
2. **Night Frequency Tier (`night_frequency_tier`, independent attribute)**:
   - **Night Repeat (2+ night orders)**: `7,687` (`85.72%` of the `8,968` night-ordering users).
   - **Night Occasional (1 night order)**: `1,281` (`14.28%`).
   - **No Night Orders**: `28,612`.

## 2. Cohort Retention & Daytime Spillover
- **Weekly Retention (`cohort_analysis.py`, `retention.py`)**: Hybrid users retain at **57.1%–59.5%** across Weeks 1–7, vs. **35.7%–41.2%** (Day-Only) and **30.2%–36.5%** (Night-Only).
- **Correlation vs. Causation on Spillover (`spillover_analysis.py`)**:
  - *Descriptive*: Hybrid users place `3.9848` day orders vs Day-Only `3.9683` (`p=0.662`), reflecting omnichannel selection rather than causation.
  - *Causal RCT*: Free delivery vs Control shows **no significant daytime spillover** (`3.4539` vs `3.4213`, `+0.95%`, `p=0.275`).
- **Value Proxy Note**: The 8-week realized CM/GMV figures are **historical realized values**, not forward Lifetime Value (LTV).
