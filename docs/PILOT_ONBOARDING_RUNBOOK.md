# Zippto 2.0 — Repeatable Pilot Onboarding Runbook

## 1. Pre-Onboarding Checklist
1. Confirm signed pilot confidentiality & data-use consent from the retail business.
2. Provision isolated workspace on `00_Login_and_Workspace` (do **not** modify the Zippto Night Owl Demo workspace).
3. Verify subscription plan assignment (`STARTER` 30-day `TRIAL` or custom pilot limits via `PUT /api/v1/businesses/{business_id}/subscription`).

## 2. Guided Onboarding Stages & Target Timings
1. **Business Registration & Profile** (`POST /api/v1/auth/register`, `POST /api/v1/businesses`): configure business type (`Grocery`, `Supermarket`, `Quick commerce`, `Convenience store`, `General retail`), currency, and timezone.
2. **Store Setup** (`POST /api/v1/businesses/{business_id}/stores` or `stores` CSV): register physical/dark stores.
3. **Team & RBAC Access** (`POST /api/v1/businesses/{business_id}/members`): invite `ADMIN`, `ANALYST`, or `VIEWER` users.
4. **CSV Structure Inspection & Mapping** (`POST /api/v1/businesses/{business_id}/imports/inspect`): detect headers, review auto-mapped aliases, and preview 10 sample rows.
5. **Dataset Upload & Validation** (`POST /api/v1/businesses/{business_id}/imports`): upload `sales_transactions`, `products`, `inventory`, `purchase_costs`, `operating_costs`, and `returns`.
6. **Data Quality & Readiness Review** (`GET /api/v1/businesses/{business_id}/data-quality`): resolve missing `unit_cost`, unmapped `store_id`s, or invalid timestamps before presenting intelligence outputs.
7. **First Intelligence Report & Action Review**: inspect Profitability, Profit Leak Radar, Demand Intelligence, Stockout Risk, and review/approve/reject recommendations in `15_AI_Action_Center`.

## 3. Pilot Value & Customer Interview Template (For Human Pilot Execution)
- **Baseline Metrics**: Weekly hours spent preparing profitability reports; weekly stockout/leak detection effort.
- **Adoption Metrics**: Onboarding completion time, usable imported record %, recommendations reviewed/approved/completed.
- **Customer Discovery Questions**:
  1. Which intelligence view was most actionable?
  2. Which metrics or definitions were unclear?
  3. Which CSV datasets were hardest to export from your POS/ERP?
  4. Would you pay monthly (per-business or per-store) after the 30-day pilot, and at what price band?
