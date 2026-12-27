# 15. Business Findings and Recommendations

## 1. Observed Historical Evidence (Weeks 9–16, `2026-09-28` to `2026-11-22`)
- **Night delivery is loss-making**: `-₹714,893.05` total CM (`-₹24.36/order` across `29,343` orders), whereas Day delivery is profitable at `+₹13,699,481.55` (`+₹94.88/order`).
- **Low-density cities drive 77.9% of losses**: Hyderabad (`-₹54.67/order`, `-₹276,700`) and Gurugram (`-₹53.49/order`, `-₹280,222`) vs. Mumbai (`-₹12.34/order`) and Bengaluru (`-₹4.69/order`).
- **Free delivery destroys margin & decays to zero**: `+14.86%` overall lift (`p=1.66e-10`), but decays from `+36.57%` (Week 1) to `-0.03%` (Week 8), has no daytime spillover (`p=0.275`), and reduces variable CM by `-₹12.73/assigned user`.
- **Demand concentrates early**: `71.83%` of night orders occur between `00:00` and `01:59 IST`.

## 2. Simulated Recommendation (NightOps Scenario G — Not an Observed RCT Result)
- **Pilot**: Restrict night delivery to **Bengaluru + Mumbai**, operating **00:00–02:00 IST**, with a **₹30 delivery fee**.
- **Simulated Outcome**: `12,544.5` orders, **+₹290,388.56 CM (`+₹23.15/order`)**, improving CM by `+₹1,005,281.61` vs. baseline (relies on `-4% per ₹10` fee elasticity assumption above ₹25).
- **KPIs to Monitor**: Store-night CM (`> ₹0`), orders/store-night, fee churn (fallback to `₹25` if volume drops `>10%`), and Hybrid customer daytime retention.
