# 10. Independent Validation

Built-in checks written to `validation_checks.csv` (all **PASS**):

| Check | Intent |
|---|---|
| priority_count_72 | 25 ANOMALOUS + 47 WATCH |
| one_explanation_per_priority | No dropped / duplicated priority anomalies |
| stable_unique_explanation_ids | Deterministic unique `EXP::` IDs |
| phase2_classifications_unchanged | Phase 5 does not rewrite Phase 2 labels |
| claims_have_evidence_refs | Traceability |
| partial_not_promoted_to_math | Partial stays partial |
| math_requires_direct_phase3 | Math class only with DIRECT Phase 3 |
| no_confidence_percentages | No invented % confidence |
| no_forbidden_causal_language | Language safeguards |
| no_cross_company_contamination | Evidence company matches explanation |
| reporting_basis_matches_approved_track | Tier A basis preserved |
| partial_contributions_flagged | Limitation text on partial components |
| no_duplicate_evidence_rows | Deduped evidence ledger |

Unit/integration suite: **28 OK** (`scripts/cause_identification/phase5/tests`).
