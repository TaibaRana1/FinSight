# 10. Minimum Viable Dataset Specification

## Decision: additional annual reports?

**Not required for v1.** Recalculated Stage B coverage supports cross-statement fully eligible issuers with multi-year runs and PDF page metadata.

Collect more PDFs **only** to expand beyond eligible set or to support a future payables-extraction project.

## Minimum historical periods

| Mode | Minimum |
|---|---|
| Preferred MVP | **5** consecutive same-basis years |
| Floor for demos | **3** consecutive |
| Absolute floor for any YoY | **2** consecutive (metric-level) |

## Required financial metrics (v1)

**IS:** revenue, cost_of_sales, gross_profit, administrative_expenses, distribution_cost, finance_cost, operating_profit (when present), profit_before_tax, profit_after_tax  

**BS:** trade_receivables, inventory, cash_and_cash_equivalents, current_assets, current_liabilities, short_term_borrowings, long_term_borrowings (when present), total_assets, equity  

**CF:** operating_cash_flow, investing_cash_flow, financing_cash_flow  

**Excluded:** trade_payables, separate selling_expenses, Mid-1 US samples, Enterprise ledger.

## Evidence minimum

Each cited contributor: `observation_id` + PDF relative path + page when available; else explicit **unverified** / missing-page flag.

## Reporting-basis & unit consistency

- One `reporting_basis` per series  
- Values: `analysis_value_pkr` only  

## Suitable company count

**8** cross-fully eligible companies (13 tracks) is enough for a defensible first implementation; optional +3–6 partial. More companies ≠ better MVP without eligibility.

## Essential statements

Income + balance sheet for contribution bridges; cash flow required for OCF investigation / cross-statement Tier A. Full three-statement suite for “cross fully eligible” label.

## Value field

Only Stage B current-period `analysis_value_pkr` (usable count recalculated **3,347**).
