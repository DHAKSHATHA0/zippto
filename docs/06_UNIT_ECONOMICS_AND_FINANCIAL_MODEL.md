# 06. Unit Economics and Financial Model

Modules: [`src/unit_economics/`](../src/unit_economics/) (`revenue.py`, `cost_allocation.py`, `contribution_margin.py`, `break_even.py`, `sensitivity_analysis.py`). Config: `data/cost_sheet.json` & `data/cost_rider_by_hour.csv`.

## 1. Accounting Formulas (Zero Double-Counting)
- **Goods Gross Profit**: `0.22 × (GMV - Discount)`
- **Gross Revenue Contribution**: `Goods Gross Profit + Delivery Fee`
- **Refund Margin Impact**: `0.22 × Refunded_GMV` (raw refund rows carry 0 discount and 0 delivery fee)
- **Net Revenue Contribution**: `0.22 × (GMV - Discount - Refunded_GMV) + Delivery Fee`
- **Variable Costs**: `Rider Cost` (`₹58` for 00–03h, `₹42` for 04–05h/22–23h, `₹34` for 06–21h) + `Packaging Cost` (`₹7.00/order`)
- **Variable Contribution Margin**: `Net Revenue Contribution - Rider Cost - Packaging Cost`
- **Fixed Night Store Cost**: `₹2,300` per night-enabled store per night across all **896 store-nights** (`16 stores × 56 nights` from `2026-09-28` to `2026-11-22`; `2026-11-23` has `0` orders in `cleaned_orders`). Zero-order store-nights still incur `₹2,300` without division-by-zero (`0` zero-order nights observed).
- **Final Contribution Margin**: `Variable Contribution Margin - Fixed Night Store Cost`

Why GMV ≠ Revenue: Zippto is a quick-commerce retailer earning a `22%` gross margin on goods plus delivery fees; treating full GMV as revenue overstates revenue by ~4.5x.

## 2. Step-by-Step Historical Night Baseline (29,343 Orders, 56 Nights)

| Line Item | Total (INR) | Per Order (INR) |
| :--- | ---: | ---: |
| Gross GMV | ₹13,940,154.26 | ₹475.08 |
| (-) Discounts | ₹318,078.94 | ₹10.84 |
| (-) Refunded GMV | ₹378,998.28 | ₹12.92 |
| **Goods Gross Profit (22% of GMV − Discount)** | **₹2,996,856.57** | **₹102.13** |
| (+) Delivery Fee Revenue | ₹339,725.00 | ₹11.58 |
| (-) Refund Margin Impact (22% of Refunds) | ₹83,379.62 | ₹2.84 |
| **Net Revenue Contribution** | **₹3,253,201.95** | **₹110.87** |
| (-) Rider Cost (`₹58`/order) | ₹1,701,894.00 | ₹58.00 |
| (-) Packaging Cost (`₹7`/order) | ₹205,401.00 | ₹7.00 |
| **Variable Contribution Margin** | **+₹1,345,906.95** | **+₹45.87** |
| (-) Fixed Night Store Cost (`896 × ₹2,300`) | ₹2,060,800.00 | ₹70.23 |
| **Final Night Contribution Margin** | **-₹714,893.05** | **-₹24.36** |

## 3. City Night Profitability & Break-Even Analysis

| City | Night Orders | Orders / Store-Night | Var CM/Order | Fixed/Order | Net CM/Order | Total Night CM | Break-Even Orders/Store-Night |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Bengaluru** | 10,070 | 44.96 | +₹46.47 | ₹51.16 | **-₹4.69** | -₹47,252.86 | 49.49 (+10.1%) |
| **Mumbai** | 8,973 | 40.06 | +₹45.08 | ₹57.42 | **-₹12.34** | -₹110,717.87 | 51.02 (+27.4%) |
| **Gurugram** | 5,239 | 23.39 | +₹44.85 | ₹98.34 | **-₹53.49** | -₹280,221.90 | 51.28 (+119.3%) |
| **Hyderabad** | 5,061 | 22.59 | +₹47.12 | ₹101.80 | **-₹54.67** | -₹276,700.42 | 48.81 (+116.0%) |
| **All Cities** | **29,343** | **32.75** | **+₹45.87** | **₹70.23** | **-₹24.36** | **-₹714,893.05** | **50.14 (+53.1%)** |
