# Phase 15 Stage B – Completion Report

**Version:** `phase15_remediation_v1`  
**Generated (UTC):** `2026-12-06T15:39:41.204919+00:00`  
**Output directory:** `data/processed/phase15_dataset_remediation/stage_b/`

## Safety

- Phase 4–14 outputs: **not modified**
- Original expanded observation CSV: **not modified** (SHA256 `949211ef8bde7efe…`)
- Raw PDFs: **not modified**
- PSO: **not** added to the 34-company universe
- ADMM: retained as **excluded shell** (0 observations)

## Required counts

| # | Metric | Value |
|---|---|---:|
| 1 | ILP observations corrected (unit thousand) | **310** |
| 2 | LUCK observations corrected (unit thousand) | **449** |
| 3 | LUCK revenue observations quarantined (note reference) | **4** |
| 4 | Source-verified corrections (unit + rebind) | **777** |
| 5 | Unresolved unit observations (ILP/LUCK after pass) | **0** |
| 6 | Usable companies before → after | **31 → 33** |
| 7 | Usable current abs-PKR observations before → after | **3305 → 3694** |
| 8 | Validation | **17 pass / 0 fail** |
| — | LUCK consol rebind rows added (revenue + cost_of_sales) | **18** |
| — | LUCK note-reference quarantines (all metrics) | **9** |
| — | LUCK quarantine rows (all reasons) | **18** |

## What was done

1. **Unit parser:** `detect_unit` now recognizes Unicode left quote `‘` (U+2018) and `PKR in ‘000’` headers; regression tests in `scripts/phase15/test_detect_unit_unicode.py`.
2. **ILP / LUCK:** Each `unit_unknown` row was checked against its PDF statement page (±2). Normalized ×1000 only when header=thousand **and** value present; originals preserved in place.
3. **LUCK consol P&L note-ids:** Revenue `31.1` and cost_of_sales `31.2`/`29.2` current rows quarantined (never scaled). Column-misaligned comparatives quarantined. Source-verified current/comparative amounts rebound as new Phase 15 rows with evidence (revenue + cost_of_sales).
4. **ADMM / PSO:** Exclusion decisions recorded; no fabrication; PSO remains catalogue-only pending P&L/revenue recovery.

## Frozen detector eligibility (unchanged)

| Capability | Frozen eligible | Auto-changed? |
|---|---:|---|
| Peer-relative | 23 | **No** |
| Cross-statement | 31 | **No** |
| Historical | 25 | **No** |
| Evidence | 33 | **No** |

Shadow review flags (see `company_eligibility.csv`): ILP/LUCK may **justify** a future readiness revisit after this remediation, but Phase 13/14 findings were **not** regenerated.

## Validation detail

See `validation_checks.csv`.

## Remaining limitations

- Residual `unit_unknown` at ACPL/CHCC/FML/GATM **not** remediated in this primary Stage B pass (deferred).
- ADMM still has no PDFs.
- PSO still lacks recoverable P&L/revenue in expansion extracts.
- Peer *n* / basis rules were not re-run; shadow flags are advisory only.
- Unresolved ILP/LUCK rows (if any) remain unknown where page evidence was insufficient.

## Artefacts

- `corrected_observations.csv`
- `unit_reconciliation.csv`
- `luck_misextraction_quarantine.csv`
- `source_evidence.csv`
- `corrected_company_inventory.csv`
- `company_year_coverage.csv`
- `indicator_availability.csv`
- `company_eligibility.csv`
- `exclusion_decisions.csv`
- `data_quality_issues.csv`
- `validation_checks.csv`
- `before_after_comparison.csv`
- `remediation_manifest.json`
- `stage_b_completion_report.md` (this file)
