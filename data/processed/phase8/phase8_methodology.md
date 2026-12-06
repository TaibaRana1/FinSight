# Phase 8 Methodology — Cross-Statement Inconsistency Detection

Generated (UTC): `2026-12-06T13:41:19Z`

## Research framing

Module: **Cross-Company Financial Anomaly Intelligence**  
Parent direction: AI-Powered Trustworthy Financial Intelligence

Phase 8 identifies **unusual relationships across financial statements**.  
It does **not** classify fraud, misconduct, or distress.

## Independence from Phase 7

Phase 7 peer-relative scores are **not** merged into Phase 8 rule scores.  
Both experiments remain independently reproducible from Phase 6 inputs.

## Authoritative inputs (read-only)

- `data/processed/phase6/financial_observations.csv`
- Supporting Phase 6 docs (`ratio_formulas.md`, quality report)

## Comparability rules

Primary experiments use:
- `period_designation = current`
- `currency = PKR`
- `availability_status = available` (absolute PKR analysis values)
- Exact `reporting_basis` match for current vs prior-year comparisons

Never mixed: separate/unconsolidated/consolidated; currencies; units; current vs comparative as independent firm-years.

## Rules

### R1 — net_profit_vs_operating_cash_flow

- Statements: profit_or_loss + cash_flows
- Required: profit_after_tax, operating_cash_flow
- Optional: none
- Logic: Directional divergence between net profit and operating cash flow

### R2 — revenue_vs_trade_receivables

- Statements: profit_or_loss + financial_position
- Required: revenue, trade_receivables
- Optional: none
- Logic: Receivables growth outpacing revenue growth

### R3 — inventory_vs_cost_of_sales

- Statements: profit_or_loss + financial_position
- Required: inventory, cost_of_sales
- Optional: none
- Logic: Inventory growth outpacing cost-of-sales growth

### R4 — borrowings_vs_finance_costs

- Statements: financial_position + profit_or_loss
- Required: finance_cost
- Optional: short_term_borrowings, long_term_borrowings
- Logic: Finance-cost changes inconsistent with borrowing-level changes

### R5 — capital_expenditure_vs_ppe_movements

- Statements: cash_flows + financial_position/notes
- Required: capital_expenditure
- Optional: investing_cash_flow
- Logic: Capex versus PPE/depreciation movements (PPE metrics unavailable in Phase 6)

### R6 — balance_sheet_accounting_identity

- Statements: financial_position
- Required: total_assets, total_liabilities, equity
- Optional: none
- Logic: Total assets vs total liabilities + equity identity

## Threshold summary

- **R1**: PAT growth ≥ +20% with OCF growth ≤ −20% (or reverse); larger opposite moves (|g|≥35%) escalate severity.
- **R2**: Receivables growth ≥ 30% and growth gap vs revenue ≥ 25% (≥50% gap escalates).
- **R3**: Inventory growth ≥ 30% and growth gap vs COS ≥ 25% (≥50% gap escalates).
- **R4**: Borrowings vs finance-cost opposite moves with 20–40% thresholds; total borrowings = ST + LT when available.
- **R5**: Capex present but Phase 6 lacks PPE/depreciation/disposals → `insufficient_evidence` (no fabricated PPE).
- **R6**: `|Assets − (Liabilities + Equity)|` beyond abs PKR 1,000 and 0.5% relative tolerance; ≥2% relative → detected.

Zero / near-zero denominators and missing priors yield insufficient evidence, not ordinary ratios.

## Evidence and explanations

Deterministic templates cite metric values, growth/ratios, detection condition, and PDF path/page provenance from Phase 6 observations. No LLM generation.

## Synthetic tests

Controlled numeric cases for clear flags, normal movement, missing inputs, zero denominators, rounding, and PPE absence — stored separately.

## Outputs

`data/processed/phase8/` via `scripts/run_phase8_cross_statement.py` and `scripts/cross_statement/`.
