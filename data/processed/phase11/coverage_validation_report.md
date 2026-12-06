# Phase 11A Coverage Validation Report

Generated (UTC): `2026-12-06T14:07:48Z`

## Summary

- Passed: **19**
- Failed: **0**
- Warnings: **1**
- Unresolved: **0**

## Passed checks

- PASS: Unique company_id count=20
- PASS: Unique ticker count=20
- PASS: Metadata company set matches phase6 catalog
- PASS: Catalog contains 20 companies
- PASS: ANL complete_fy2021_2025=no
- PASS: ANL available years={2021,2022}
- PASS: Completeness labels checked against year sets
- PASS: Report vs processed consistency checked
- PASS: Company-year observation flags match Phase6 current observations
- PASS: No complete_fy label without absolute-PKR observations in each target year
- PASS: Available ratio counts match Phase6 ratios
- PASS: Phase7 unique participating companies=14
- PASS: Phase7 participation flags match peer_anomaly_results.csv
- PASS: DGKC exclusion documented: peer_group_size_insufficient_max_comparable_bucket=3_reporting_bases=consolidated,unconsolidated
- PASS: MLCF exclusion documented: peer_group_size_insufficient_max_comparable_bucket=3_reporting_bases=consolidated,unconsolidated
- PASS: LUCK exclusion documented: zero_available_ratios_unit_unknown_dominant
- PASS: ILP exclusion documented: zero_available_ratios_unit_unknown_dominant
- PASS: ADMM exclusion documented: no_local_pdfs_no_observations
- PASS: Pre-Phase11 source integrity hashes unchanged for monitored files

## Failed checks

- None

## Warnings

- WARN: phase6/companies.csv legacy sample_status overstates completeness for: ANL,CHCC,FML,GATM,ILP,LUCK — preserved historically; Phase11 metadata is authoritative

## Unresolved

- None

## Notes

- Validation does not modify Phase 4–10 experimental outputs or observation values.
- `data/processed/phase11/company_coverage_metadata.csv` is the corrected coverage authority.
- Legacy `phase6/companies.csv` `sample_status` values are retained as historical artefacts.
