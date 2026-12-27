# Zippto NightOps Intelligence

Enterprise Business Intelligence, Unit Economics, Experimentation, Forecasting, and Decision Simulation platform for Zippto's 10-minute grocery delivery night operations (00:00–04:00 IST).

## Documentation & Executive Reports
- **Master Knowledge Base**: Start at [`docs/INDEX.md`](docs/INDEX.md) (18 structured technical & business documents).
- **CFO Executive Report (PDF)**: [`reports/Zippto_CFO_Executive_Report.pdf`](reports/Zippto_CFO_Executive_Report.pdf)
- **Technical Project Report (PDF)**: [`reports/Zippto_Technical_Project_Report.pdf`](reports/Zippto_Technical_Project_Report.pdf)
- **One-Page CFO Memo**: [`reports/Zippto_CFO_One_Page_Memo.md`](reports/Zippto_CFO_One_Page_Memo.md)

## Key Findings
- **Night Profitability**: Loss-making at **-₹714,893.05** (**-₹24.36/order**) across 29,343 night orders (56 nights), driven by ₹2,300/store-night fixed overhead (₹2.06M), ₹58/order rider cost, and waived delivery fees.
- **Free Delivery A/B Test (N=42,000)**: Statistically significant **+14.86%** lift in night orders/assigned user (`p=1.66e-10`), but decays to **-0.03%** by Week 8 and destroys **-₹12.73/user** in variable margin.
- **NightOps Optimal Strategy (Scenario G)**: Operating **Bengaluru + Mumbai** during **00:00–02:00 IST** with a **₹30 delivery fee** simulates **+₹290,388.56 CM** (**+₹23.15/order**).

## Quickstart
```bash
pip install -r requirements.txt
streamlit run app/app.py
```
For full pipeline reproduction and testing (`36 passed`), see [`docs/14_SETUP_AND_REPRODUCTION_GUIDE.md`](docs/14_SETUP_AND_REPRODUCTION_GUIDE.md).
