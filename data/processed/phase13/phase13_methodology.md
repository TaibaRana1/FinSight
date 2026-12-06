# Phase 13 Methodology — Cross-Company Financial Anomaly Intelligence

Generated (UTC): `2026-12-06T15:17:24Z`

## Inputs (read-only)

- Expanded observations: `data/processed/expanded/financial_observations.csv`
- Canonical readiness: `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`
- Derived ratios/temporal (Phase 13 only): `data/processed/phase13/derived/`

## Eligibility gates

Each detector enforces its canonical participation flag independently.
Blocked companies are logged in `*_eligibility_exclusions.csv` and never scored.

## Peer-relative

Reuses `scripts/peer_anomaly` (Z / modified-Z / IQR, leave-one-out).
`allowed_peer_sectors=None` so all industries may form groups; groups remain
industry×year×basis×ratio×currency. Minimum group size = 4.

## Cross-statement

Reuses `scripts/cross_statement` R1–R6.
R5 fixed: PPE/depreciation/disposals recorded as unavailable; proxy rule compares
capex YoY vs total_assets YoY on the same basis.

## Historical

New detector on consecutive-year temporal percent changes.
Industry×metric×basis change pools; LOO Z/mod-Z/IQR; |Δ|≥20% floor;
requires multi-method agreement or modified-z for anomaly claim.

## Explanations

Reuses Phase 9 evidence retrieval/templates; extends with historical findings.
Page references copied from observation provenance only — never invented.
Verification status: automated provenance only (no visual PDF audit).

## Non-goals

Not fraud classification. Not investment advice. UI/Enterprise unchanged.
