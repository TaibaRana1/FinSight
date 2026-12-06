# Phase 9 Methodology — Evidence-Grounded Explanations

Generated (UTC): `2026-12-06T13:47:27Z`

## Research framing

Module: **Cross-Company Financial Anomaly Intelligence**  
Parent: AI-Powered Trustworthy Financial Intelligence  

Phase 9 explains Phase 7 peer-relative flags and Phase 8 cross-statement flags.  
It does **not** classify fraud and does **not** merge engines into one score.

## Architecture

1. Load Phase 6 observations/ratios and Phase 7/8 result CSVs (read-only).
2. Select findings: Phase 7 `is_anomaly=yes`; Phase 8 potential/detected inconsistency.
3. Assign stable `explanation_id` while preserving original `anomaly_id`.
4. Retrieve Phase 6 evidence by observation ID (fallback: company/year/basis/metric).
5. Relate P7–P8 pairs via shared financial concepts (never by company-year alone).
6. Emit deterministic explanation templates + investigation suggestions.
7. Run synthetic tests separately from real outputs.

Code: `scripts/evidence_explanations/` via `scripts/run_phase9_explanations.py`.

## Input schemas

See `schema_inspection_report.md` in this folder.

## Finding identification

Join keys: `company_id` + `financial_year` + `reporting_basis` (+ metric/rule).  
Never join on company name alone. Never mix reporting bases.

## Evidence retrieval

- Prefer `source_observation_ids` from Phase 7/8.
- Exact source values retained in `financial_value`; display rounding is separate.
- Missing pages/IDs/values are recorded — never fabricated.

## Relationship matching

Concept maps link ratio metrics to cross-statement rules (e.g. OCF/PAT ↔ R1; debt/equity ↔ R4).  
Labels: `related`, `potentially_related`, `not_related`, `insufficient_information`.  
Related findings are **not** independent confirmations.

## Explanation templates

Deterministic peer, cross-statement, and combined templates. No LLM generation of facts.

## Comparability restrictions

Separate / unconsolidated / consolidated never mixed; PKR provenance preserved from sources.

## Reproducibility

Re-run `python scripts/run_phase9_explanations.py`. Compare output hashes across consecutive runs.
