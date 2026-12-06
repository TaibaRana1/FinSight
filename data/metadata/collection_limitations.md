# Remaining collection limitations (Phase 5)

Generated (UTC): `2026-12-06T13:29:48Z`

## Unresolved annual-report gaps

| Ticker | Gap | Reason |
| --- | --- | --- |
| ADMM | FY2021–FY2025 | No verified full annual-report PDF URLs from issuer/PSX; only financial-results / AGM packets located. Company retained in sample; no fabricated URLs. |
| ACPL | FY2021 | FY2022–FY2025 collected; FY2021 full AR URL not independently verified this pass. |
| POWER | FY2021 | FY2022–FY2025 collected; FY2021 full AR referenced in shareholding excerpts but no stable direct PDF confirmed. |

## Extraction limitations on collected PDFs

| Report | Issue |
| --- | --- |
| ANL FY2023–FY2025 | Collected, but statement face pages not detected (CDR/font/text-layer limitation). |
| BWCL FY2021 | Very low observation count (short packet / layout). |
| GATM FY2022 | Low observation count / fragile layout. |
| Selected PIOC/GATM CF faces | Empty extraction logged for specific statement pages. |

## Sample policy

- Original 20-company sample preserved.
- ADMM was **not** replaced because candidate substitutes lacked a clean verified FY2021–FY2025 public PDF set in this pass; replacing with a partial set would not meet the research-panel standard.
- No unofficial mirror summaries used as substitutes for annual reports.

## Out of scope (unchanged)

- Next.js application untouched.
- Anomaly detection not implemented.
- Original PDFs not overwritten.
- No git commit/push performed by this phase.
