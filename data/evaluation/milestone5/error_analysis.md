# Milestone 5 — Error Analysis

Representative issues identified from evaluation outputs (not silently dropped).

## Trust

- Claim verification (independent): {'total_claims': 17, 'supported': 17, 'contradicted': 0, 'unverifiable': 0, 'temporal_flags': 0, 'logical_issues': 0, 'support_rate': 1.0, 'regime': {'reference_role': 'independent_verification_reference', 'independence_summary': {'fields_from_ar2024_original': 8, 'total_reference_fields': 16, 'limited_independence': False, 'note': 'FY2024 metrics with AR2024 originals are independently sourced relative to the AR2025-restated generation store. FY2025 still comes from AR2025; verification against FY2025 is therefore limited-independence and must be labeled as such.'}, 'cross_source_differences': [{'period': 'FY2024', 'metric': 'CostOfRevenue', 'generation_value': 51315319855.0, 'reference_value': 51437339563.0, 'delta': 122019708.0, 'status': 'restatement_or_source_difference', 'independence': 'independent_original_filing'}, {'period': 'FY2024', 'metric': 'GrossProfit', 'generation_value': 16157701305.0, 'reference_value': 16035681597.0, 'delta': -122019708.0, 'status': 'restatement_or_source_difference', 'independence': 'independent_original_filing'}, {'period': 'FY2024', 'metric': 'CurrentAssets', 'generation_value': 41456141503.0, 'reference_value': 41359569532.0, 'delta': -96571971.0, 'status': 'restatement_or_source_difference', 'independence': 'independent_original_filing'}, {'period': 'FY2024', 'metric': 'CurrentLiabilities', 'generation_value': 16513413806.0, 'reference_value': 16416841835.0, 'delta': -96571971.0, 'status': 'restatement_or_source_difference', 'independence': 'independent_original_filing'}, {'period': 'FY2024', 'metric': 'TotalLiabilities', 'generation_value': 18816678736.0, 'reference_value': 18720106765.0, 'delta': -96571971.0, 'status': 'restatement_or_source_difference', 'independence': 'independent_original_filing'}], 'closed_loop': {'generation_summary': {'total_claims': 17, 'supported': 17, 'contradicted': 0, 'unverifiable': 0, 'temporal_flags': 0}, 'warning': 'Generation-store verification is closed-loop when the report was produced from the same cleaned/metrics files. Prefer independent/limited reference results.'}}}
- Metric pairs outside tolerance (sample count): 3
- Example mismatch: period=FY2024 metric=GrossProfitMargin metrics=23.94690652236388 reference=23.766064304389598 rel_err=0.007609262335492334
- Restatement-driven flag: True
- Impact: ratio drift between generation metrics store (often AR2025-restated FY2024) and independent AR2024 originals — expected under dual-basis policy.
- Class: data/methodology (basis selection), not silent calculation bugs. Do not rewrite frozen references to hide differences.
- All out-of-tolerance metrics: GrossProfitMargin@FY2024, DebtToEquity@FY2024, CurrentRatio@FY2024
- Unsupported evidence: independent UNVERIFIABLE claims (if any) reduce interpretability.

## Temporal (Causes)

- Classification distribution: {'INSUFFICIENT_HISTORY': 225, 'NORMAL': 145, 'WATCH': 47, 'ANOMALOUS': 25}
- False positives cannot be counted without expert labels; small-base YoY moves remain a known FP risk.
- Unsupported explanations: Phase 5 associations ≠ confirmed causes (methodology limitation).
- Class: methodology / presentation — fixable in UI/docs without changing frozen anomaly scores.

## Cross-company (CCAI)

- Phase 14 anomalies without source observation IDs: 121
- Anomalies with peer_group_size < 3: 10
- Impact: elevated false-positive risk and weaker source traceability.
- Class: data/methodology — disclosed in dossier; cannot invent OIDs; frozen CSV unchanged.
- Robustness: threshold experiments change flag counts without labelled precision estimates.

## Dossier synthesis

- SYS: all factual rubric items passed.
- FCCL: all factual rubric items passed.
- KML: all factual rubric items passed.
- KOHC: all factual rubric items passed.
- KTML: all factual rubric items passed.
- MLCF: all factual rubric items passed.
- NCL: all factual rubric items passed.
- NML: all factual rubric items passed.
- SFL: all factual rubric items passed.

- Incompatible metric mappings: Mid-2 D/E vs CCAI peer D/E explicitly not linked as equivalent.
- Related-family links disclose non-equivalence; treating them as identical would be an integration error (guards present).
