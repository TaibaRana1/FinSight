# Phase 8 Evaluation Report

Generated (UTC): `2026-12-06T13:41:19Z`

## Real-company scope

- Companies with evaluable available inputs: **17**
- Companies: `ACPL, ANL, BWCL, CHCC, DGKC, FCCL, FML, GATM, KML, KOHC, KTML, MLCF, NCL, NML, PIOC, POWER, SFL`
- Financial years: **2021, 2022, 2023, 2024, 2025**
- Company–year–basis cells: **100**
- Result rows (all rules): **600**
- Potential/detected flags: **59**

## Per-rule outcomes

| Rule | Attempted | Potential | Detected | Insufficient/Not evaluated | Not flagged |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | 100 | 12 | 0 | 46 | 42 |
| R2 | 100 | 8 | 6 | 43 | 43 |
| R3 | 100 | 3 | 17 | 41 | 39 |
| R4 | 100 | 13 | 0 | 33 | 54 |
| R5 | 100 | 0 | 0 | 100 | 0 |
| R6 | 100 | 0 | 0 | 54 | 46 |

## Exclusions

- Missing-required-metric exclusions logged: **107**

- missing_required_metrics:total_liabilities: 32
- missing_required_metrics:trade_receivables: 15
- missing_required_metrics:operating_cash_flow: 12
- missing_required_metrics:total_liabilities,equity: 10
- missing_required_metrics:profit_after_tax: 8
- missing_required_metrics:inventory: 6
- missing_required_metrics:cost_of_sales: 5
- missing_required_metrics:equity: 3
- missing_required_metrics:total_assets,total_liabilities: 3
- missing_required_metrics:total_assets,equity: 3
- missing_required_metrics:revenue,trade_receivables: 2
- missing_required_metrics:finance_cost: 2

## Evidence / PDF provenance (flagged rows)

- Flagged with page references: **59/59**
- Flagged with PDF paths: **59/59**

Page references are inherited from Phase 6 observation provenance (1-based PDF indices). Accuracy depends on Phase 5 page finding.

## Synthetic tests

- Tests: 18
- Pass: 18
- Fail: 0

Synthetic outcomes validate rule mechanics only — not real-world precision/recall.

## Historical coverage

- no_prior_year_same_basis: 162
- sufficient_prior_year: 438

## Visualizations

- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\flags_by_rule.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\status_mix.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\company_rule_heatmap.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\r1_pat_vs_ocf_growth.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\flags_by_year.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase8\figures\synthetic_test_outcomes.png`

## Known methodological limitations

1. Flags are relationship unusualness signals, not fraud labels.
2. R5 cannot be fully tested: Phase 6 has no PPE/depreciation/disposal metrics.
3. Growth rules need prior-year same-basis observations; first years are limited.
4. Interest-rate regimes and seasonality are not modeled explicitly.
5. Balance-sheet identity breaches may reflect extraction/unit issues.
6. No independently reviewed ground-truth inconsistency labels → no P/R/F1 claims.
7. Phase 7 peer scores intentionally not fused into Phase 8 detections.

## Recommendation for Phase 9

**Yes — results justify proceeding to Phase 9** for packaging trustworthy investigation briefs / report generation, provided Phase 9 preserves provenance, keeps peer-relative and cross-statement experiments separable, and continues to avoid fraud classification language. Evidence: 17 companies across FY2021–FY2025; 59 potential/detected flags with PDF page provenance; synthetic checks 18/18 passed.
