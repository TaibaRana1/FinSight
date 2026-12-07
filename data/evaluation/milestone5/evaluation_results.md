# Milestone 5 Evaluation Results (`m5-v1`)

Generated (UTC): `2026-12-07T18:05:56+00:00`
Random seed: `42` (reserved; evaluation is deterministic).

## Module statuses

- **trust**: `evaluated`
- **temporal_causes**: `evaluated`
- **ccai_peer**: `evaluated`
- **dossier**: `evaluated`

## Headline numbers (traceable)

### Trust (SYS)
- Independent claims: 17/17 supported (rate=1.0)
- Metric pairs within tolerance: 6/9
- Mean relative error: 0.0018105336541861328

### Temporal (Causes Tier A)
- Classification distribution: `{'INSUFFICIENT_HISTORY': 225, 'NORMAL': 145, 'WATCH': 47, 'ANOMALOUS': 25}`
- Adapter evidence coverage: `{'temporal_anomaly_findings': 72, 'with_evidence_references': 72, 'evidence_coverage_rate': 1.0}`

### CCAI (Phase 14 + Phase 19 reuse)
- Phase 14 anomalies: 177 (Tier A=121)
- With / without source OIDs: 56 / 121
- Robustness experiments reused: 15

### Dossier rubric
- Aggregate factual checklist: passed 90/90 (weighted_score=1.0)

## Experiments

### exp1_causes_ccai
- Summary: `{"companies_with_both_perspectives_fy2024_2025": 7, "companies_with_related_family_overlap": 5, "companies_with_exact_metric_name_overlap": 0, "interpretation": "Exact metric-name overlap between Causes line-items and CCAI ratio panels is expected to be zero. Related-family overlaps, when present, are complementary perspectives with disclosed non-equivalence \u2014 not confirmation of fraud or causation. Single-perspective findings remain informative alone."}`

### exp2_trust_only_sys
- Interpretation: SYS evaluates Trust verification and metric consistency only. The dossier correctly withholds Temporal and CCAI analyses rather than fabricating empty completed results.

### exp3_dossier_vs_independent
- Summary: `{"cases_with_added_relationships": 3, "interpretation": "The consolidated dossier adds structured cross-module relationships and an executive summary grounded in finding counts. It does not merge scores or assert improved analyst decisions without human evaluation."}`

## Precision / recall / F1

Not reported for Trust fraud, Causes anomalies, or CCAI peer anomalies — no expert-reviewed ground-truth labels available.
