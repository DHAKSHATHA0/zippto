# 10. NightOps Simulator

Modules: [`src/nightops/`](../src/nightops/) (`scenario_config.py`, `operating_strategy.py`, `demand_response.py`, `cost_engine.py`, `break_even.py`, `scenario_engine.py`, `scenario_comparison.py`, `sensitivity.py`, `simulation_runner.py`).

## 1. Architecture & Evidence-Tiered Demand Response
NightOps reuses the exact Phase 4 contribution margin accounting (`cost_engine.py`) and separates demand adjustments into three transparent tiers (`demand_response.py`):
1. **Actual Observed**: Baseline 56-night split (`29,343` orders, `-₹714,893.05` CM).
2. **Experimentally Estimated**: Free delivery (`₹0`) vs Control (`₹25`) RCT lift (`+14.855%`) applied only to the arm whose fee changes (preventing double-counting).
3. **Empirical Shares & Scenario Assumptions**: Shorter hours (`00:00–02:00`) use the observed `71.83%` hourly share; fees `>₹25` (`-4%` per `₹10` base) and MOV thresholds (`58%` retention / `+32%` AOV at `₹600` base) are explicitly labeled `Scenario Assumption` with `conservative`/`base`/`optimistic` bounds.

## 2. All 15 Scenarios (56-Night Equivalent)

| Scenario | Orders | Net Revenue (₹) | Variable Cost (₹) | Fixed Cost (₹) | CM (₹) | CM/Order | Profitable? |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **A. Current Operations** | 29,343.0 | 3,253,201.95 | 1,907,295.00 | 2,060,800.0 | **-714,893.05** | -24.36 | No |
| **B. Shorter Hours (00–02h)** | 21,077.0 | 2,335,314.24 | 1,370,005.00 | 1,030,400.0 | -65,090.76 | -3.09 | No |
| **C1. Bengaluru Only** | 10,070.0 | 1,122,497.14 | 654,550.00 | 515,200.0 | -47,252.86 | -4.69 | No |
| **C2. Mumbai Only** | 8,973.0 | 987,727.13 | 583,245.00 | 515,200.0 | -110,717.87 | -12.34 | No |
| **C3. Bengaluru + Mumbai** | 19,043.0 | 2,110,224.27 | 1,237,795.00 | 1,030,400.0 | -157,970.73 | -8.30 | No |
| **D1. Flat Fee ₹20** | 27,305.4 | 3,256,992.16 | 1,774,852.63 | 2,060,800.0 | -578,660.47 | -21.19 | No |
| **D2. Flat Fee ₹25** | 27,305.4 | 3,393,519.29 | 1,774,852.63 | 2,060,800.0 | -442,133.34 | -16.19 | No |
| **D3. Flat Fee ₹30** | 26,759.3 | 3,459,445.48 | 1,739,355.58 | 2,060,800.0 | -340,710.09 | -12.73 | No |
| **D4. Flat Fee ₹35** | 26,213.2 | 3,519,910.60 | 1,703,858.52 | 2,060,800.0 | -244,747.93 | -9.34 | No |
| **E1. MOV ₹500** | 21,127.0 | 2,814,884.57 | 1,373,252.40 | 2,060,800.0 | -619,167.83 | -29.31 | No |
| **E2. MOV ₹550** | 19,073.0 | 2,638,177.50 | 1,239,741.75 | 2,060,800.0 | -662,364.25 | -34.73 | No |
| **E3. MOV ₹600** | 17,018.9 | 2,440,586.25 | 1,106,231.10 | 2,060,800.0 | -726,444.85 | -42.68 | No |
| **F1. Targeted Free (Hybrid)** | 30,807.1 | 3,152,421.82 | 2,002,459.72 | 2,060,800.0 | -910,837.89 | -29.57 | No |
| **F2. Targeted Free (Repeat)** | 31,181.7 | 3,126,264.34 | 2,026,812.35 | 2,060,800.0 | -961,348.01 | -30.83 | No |
| **G. Combined Optimal** | **12,544.5** | **1,620,983.18** | **815,394.62** | **515,200.0** | **+290,388.56** | **+23.15** | **Yes** |

## 3. Scenario G Exact Derivation
In `Bengaluru + Mumbai` during `00:00–02:00`: `6,335` control orders + `7,426` free-delivery orders. Removing the RCT lift on free-delivery (`7,426 / 1.14855 = 6,465.54`) and applying the `₹30` fee elasticity (`× 0.98`) yields `(6,335 + 6,465.54) × 0.98 = 12,544.5` orders, with fixed cost halved twice (`8 stores × 56 nights × ₹2,300 × 0.5 = ₹515,200`).
