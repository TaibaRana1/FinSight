# FinSight Iteration 2 Snapshot

This folder is a frozen copy of **FinSight Final iteration** at the end of:

- Data Processing  
- Report Generation  
- Claim Extraction  
- Initial Verification  

## Why this snapshot exists

Preserve a working, evaluable baseline before the next development phase.

## Important artifacts

| Artifact | Path |
|---|---|
| Raw SYS dataset | `data/raw/SYS/SYS_annual.json` |
| Source annual/quarterly PDFs | `data/reports/*.pdf` |
| Cleaned data | `data/clean/SYS_cleaned.json` |
| Metrics | `data/metrics/SYS_metrics.json` |
| Generated report | `data/reports/generated/SYS_FY2025_report.txt` |
| Extracted claims | `data/claims/SYS_FY2025_claims.json` |
| Verification results | `data/verification/SYS_FY2025_verification.json` |
| Controlled test results | `data/verification/SYS_FY2025_controlled_tests.json` |
| Architecture doc | `ITERATION2_ARCHITECTURE.md` |

## Live verification summary

- Total claims: 13  
- Supported: 13  
- Contradicted: 0  
- Unverifiable: 0  

## Controlled tests

All 7 controlled negative/edge tests passed (temporary claim copies only).

Treat this directory as read-only reference unless you intentionally create a new branch of work from it.
