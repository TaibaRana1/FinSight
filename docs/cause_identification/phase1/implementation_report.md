# 1. Implementation Report — Cause Identification Phase 1

## Objective delivered

Isolated foundation for Automatic Anomaly Cause Identification:

1. Company and metric eligibility (metric-level)
2. Historical comparability (same reporting basis, consecutive years)
3. Financial change detection
4. Year-over-year calculations
5. Structured change / eligibility records

**Not delivered (by design):** cause attribution, contribution %, LLM explanations, frontend, upload pipeline.

## Module layout

```
scripts/cause_identification/
  __init__.py
  paths.py
  metric_dictionary.py
  models.py
  stage_b_loader.py
  eligibility.py
  change_detection.py
  engine.py
  run_phase1.py
  tests/
    test_change_detection.py
    test_eligibility.py
    test_phase1_integration.py
```

Derived outputs (never written into Stage B / CCAI frozen paths):

```
data/cause_identification/phase1/
  summary.json
  company_eligibility_results.json
  financial_change_results.json
  financial_changes.csv
  phase1_full_results.json
```

## Data source

- **Read-only:** `data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv`
- Validated row count: **8,154** (matches readiness audit)
- Values used: `analysis_value_pkr` only (absolute PKR)
- Periods used: `period_designation == current` only (CMP excluded)

## Default company tracks (audit-approved)

| Company | Reporting basis |
|---|---|
| FCCL | separate |
| KML | separate |
| KOHC | separate |
| KTML | separate |
| MLCF | consolidated |
| NCL | consolidated |
| NML | consolidated |
| SFL | unconsolidated |

Optional ATRL / FATIMA / SEARL are **not** auto-included.

## Headline results

| Metric | Value |
|---|---:|
| Companies evaluated | 8 |
| Companies with company-status ELIGIBLE | 8 |
| Supported Phase 1 metrics | 15 |
| Comparable YoY change records | **442** |
| Calculation OK | 348 |
| Calculation OK_NEGATIVE_PRIOR | 94 |

## Isolation guarantees

- No edits to Stage B CSV, CCAI Phase 13–19, Phase 4/4.1, Report Trust, or Enterprise fraud code
- No Phase 13 attribution reuse for contribution math
- No synthetic Stage B rows written

## How to re-run

```bash
python scripts/cause_identification/run_phase1.py
python -m unittest discover -s scripts/cause_identification/tests -v
```
