# 5. Output Schema

## Financial change record

Produced by `FinancialChangeRecord` (`models.py`).

| Field | Type | Notes |
|---|---|---|
| company_id | string | |
| ticker | string | |
| financial_year | int | Current year |
| previous_financial_year | int | |
| reporting_basis | string | |
| metric_name | string\|null | Source label |
| canonical_metric | string | Stage B standardized name |
| previous_value | float\|null | analysis_value_pkr |
| current_value | float\|null | analysis_value_pkr |
| absolute_change | float\|null | |
| percentage_change | float\|null | null if undefined |
| change_direction | string | INCREASE/DECREASE/UNCHANGED/UNDEFINED |
| unit | string | `analysis_value_pkr` |
| currency | string | PKR |
| eligibility_status | string | From metric eligibility |
| comparability_status | string | COMPARABLE_YOY / COMPARABLE_MULTI_YEAR / NOT_COMPARABLE |
| evidence_status | string | COMPLETE / PARTIAL / MISSING |
| source_reference | object | Observation IDs, PDF path/page, original units |
| calculation_status | string | OK / OK_NEGATIVE_PRIOR / ABSOLUTE_ONLY_ZERO_PRIOR / REJECTED_* |
| previous_observation_id | string | Traceability |
| current_observation_id | string | Traceability |
| trend_window_years | int[] | |
| trend_values | float[] | |
| notes | string[] | |

## Metric eligibility record

See `MetricEligibilityResult` — includes usable years, consecutive run, duplicate years, exclusion list, evidence_status, reasons.

## Artifacts

- JSON: `data/cause_identification/phase1/*.json`
- CSV: `data/cause_identification/phase1/financial_changes.csv`
