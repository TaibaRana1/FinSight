# Phase 11A — Company Coverage Metadata Methodology

Generated for the Cross-Company Financial Anomaly Intelligence research module.

## Purpose

Establish an accurate, reproducible company and company-year coverage foundation that supports:

1. **Peer-Relative Anomaly Detection** — eligibility, historical years, sector, reporting-basis comparability.
2. **Cross-Statement Inconsistency Detection** — presence of profitability, cash flow, assets/liabilities, receivables, inventory indicators.
3. **Evidence-Grounded Explanations** — traceability to observations, periods, figures, and PDF provenance (via Phase 6 observation IDs; this phase does not alter values).

This phase **does not** expand the dataset, change detection algorithms, alter reporting bases, fix units, or regenerate Phase 7–10 experiments.

## Authoritative artefacts

| File | Role |
| --- | --- |
| `company_coverage_metadata.csv` | Company-level corrected coverage (authoritative) |
| `company_year_coverage.csv` | Company×FY coverage |
| `coverage_validation_report.md` | Independent validation results |
| `pre_phase11_source_integrity_hashes.csv` | SHA256 of Phase 6–10 monitored files before/at build |

Legacy `data/processed/phase6/companies.csv` `sample_status` values are **historical** and may overstate completeness (e.g. ANL). They were **not** silently rewritten.

## Distinct coverage states

These must never be collapsed:

1. In catalog  
2. Annual report collected  
3. Report processed (extraction produced rows)  
4. Financial observations exist  
5. Absolute-PKR `available` metrics exist  
6. Ratios calculable  
7. Peer-eligible under n≥4 comparable bucket rule  
8. Actually present in stored Phase 7 primary results  

## Status definitions

### `complete_fy2021_2025` (company-level)

`yes` only if **each** of FY2021–FY2025 has ≥1 **current-period** observation with `availability_status=available` (absolute PKR usable for analysis).

- First/last year span alone is **insufficient**.  
- Years with only `unit_unknown` / missing do **not** count.  
- Example: ILP/LUCK have observation rows for five years but unit_unknown-only → `complete_fy2021_2025=no`.  
- Example: ANL observations only FY2021–FY2022 → `no` (legacy phase6 label was wrong).

### `has_current_observation_each_target_year`

Weaker flag: any current-period row each year (including unit_unknown-only).

### Company-year `coverage_status`

| Status | Meaning |
| --- | --- |
| `complete` | Observations + core cross-statement metrics (revenue, PAT, OCF, total assets, equity) available PKR + ratios available |
| `partial` | Some observations/metrics but core set incomplete |
| `missing_report` | No collected annual report for that FY |
| `missing_observations` | Report collected/indicated but no current observations |
| `insufficient_metrics` | Observations exist but no available-PKR metrics and no ratios |
| `not_peer_eligible` | Ratios exist but company not peer-eligible under n≥4 |
| `not_evaluated` | Catch-all residual |

### Statement coverage

- Income: intersection with income metric set non-empty among available-PKR metrics  
- Balance sheet: same for BS set  
- Cash flow: same for CF set  

Core cross-statement set: `revenue`, `profit_after_tax`, `operating_cash_flow`, `total_assets`, `equity`.

## Phase 7 participation

`primary_phase7_participant=yes` iff `company_id` appears in stored `phase7/peer_anomaly_results.csv` (not recomputed).

Exclusion reasons are documented for non-participants (no PDFs, zero available ratios / unit_unknown, peer bucket size &lt; 4 given current reporting-basis labels). **Bases and units are not changed in Phase 11A.**

## Reproducibility

```bash
python scripts/build_phase11_coverage.py
python scripts/validate_phase11_coverage.py
```

Validation must exit 0. It fails if completeness is overstated, Phase 7 flags disagree with results, exclusion reasons are missing, or monitored Phase 6–10 hashes change.
