# Phase 9 Evaluation Report

Generated (UTC): `2026-12-06T13:47:27Z`

## Processing counts

- Phase 7 findings processed: **144** (from 472 scored cells)
- Phase 8 findings processed: **59** (from 600 rule rows)
- Unified findings: **203**
- Evidence rows: **471**
- Explanations (individual + combined): **209**
- Combined related explanations: **6**
- Exclusions (incomplete evidence): **41**

## Evidence retrieval

- Findings with ≥1 evidence row: **203/203** (100.0%)
- Complete evidence: **162**
- Partial evidence: **41**
- Insufficient evidence: **0**

## Relationships

- Related pairs: **6**
- Potentially related pairs: **18**
- Not related pairs (audited same company-year): **111**
- Relationship type mix: `{'not_related': 111, 'potentially_related': 18, 'related': 6}`

## Synthetic tests

- Pass: **13/13**

## Validation checks

- Pass: **9/9**

- `unified_has_source_finding_id`: **pass** — n=203
- `evidence_observation_ids_exist_in_phase6`: **pass** — bad=0
- `evidence_provenance_matches_phase6`: **pass** — mismatches=0
- `no_basis_mix_in_evidence`: **pass** — mix=0
- `no_synthetic_in_unified`: **pass** — 
- `explanations_have_text`: **pass** — n=209
- `related_not_independent_confirmation`: **pass** — related_pairs=6
- `no_fraud_score_populated`: **pass** — 
- `counts_p7_p8`: **pass** — {'p7_input_rows': 472, 'p8_input_rows': 600, 'p7_findings': 144, 'p8_findings': 59}

## Reproducibility

- Consecutive-run output hash match: **yes**

## Source integrity (Phase 6–8 unchanged)

- Pre/post hash equality: **yes**

| Path | SHA256 (after) |
| --- | --- |
| `data/processed/phase6/financial_observations.csv` | `ccca878df7d40dbff772331a9ab6ebd91189a69afeccd70535d263a3fffb66e2` |
| `data/processed/phase6/financial_ratios.csv` | `295fd9fe13b3bbf3b0e78bf6da4442dadcf0c274a27f85b3320944701031ed3d` |
| `data/processed/phase7/peer_anomaly_results.csv` | `38cfae2bb43217225f708363ceb493dcd6fddaa83073fccb8591bd101c9fc1dc` |
| `data/processed/phase8/cross_statement_results.csv` | `0d0bfe9cf34adbe9a1601a0e2613f5a02ffae59cb32c806286fd932da07786bc` |

## Known limitations

1. Explanations describe unusualness / inconsistency signals — not fraud.
2. Concept links are heuristic; related ≠ independent confirmation.
3. Phase 8 R5 remains unevaluable (no PPE metrics in Phase 6).
4. Partial evidence when observation IDs or peer stats are incomplete.
5. No calibrated confidence or fraud probability is produced.

## Recommendation for Phase 10

**Yes — proceed to Phase 10** for packaging analyst-facing investigation briefs or trustworthy report assembly, provided Phase 10 keeps Phase 7/8 engines separable, preserves provenance, and continues to avoid fraud classification language.
