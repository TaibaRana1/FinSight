# 6. Company Eligibility Results

**Source:** `data/cause_identification/phase1/company_eligibility_results.json`  
**Run:** Phase 1 engine against Stage B (8,154 rows validated).

All eight Tier A default tracks received company-level status **ELIGIBLE** (at least one metric with ≥5 consecutive years). Metric-level gaps remain as designed.

| Company | Basis | Company status | Fully eligible metrics (count) | Partial | Ineligible |
|---|---|---|---:|---|---|
| FCCL | separate | ELIGIBLE | 12 | profit_after_tax, trade_receivables | long_term_borrowings |
| KML | separate | ELIGIBLE | 13 | operating_cash_flow | cost_of_sales |
| KOHC | separate | ELIGIBLE | 11 | operating_profit | administrative_expenses, trade_receivables, short_term_borrowings |
| KTML | separate | ELIGIBLE | 15 | — | — |
| MLCF | consolidated | ELIGIBLE | 12 | operating_profit, short_term_borrowings | long_term_borrowings |
| NCL | consolidated | ELIGIBLE | 15 | — | — |
| NML | consolidated | ELIGIBLE | 15 | — | — |
| SFL | unconsolidated | ELIGIBLE | 14 | — | long_term_borrowings |

Optional companies ATRL / FATIMA / SEARL: **not evaluated** in this run.
