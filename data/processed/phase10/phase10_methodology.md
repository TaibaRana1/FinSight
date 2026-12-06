# Phase 10 Methodology — Research Evaluation

Generated (UTC): `2026-12-06T13:51:59Z`

## Framing

Evaluation-only phase for **Cross-Company Financial Anomaly Intelligence**.  
No new detection features; no UI; no fraud labels; no Phase 4–9 overwrites.

## Inputs (read-only)

Phase 6 canonical CSVs; Phase 7–9 result CSVs; Phase 5 quality metadata.

## Experiments

- **A**: Phase 7 peer-size (3–6) and threshold sensitivity; method agreement; Jaccard stability on flagged `company|year|basis|metric` keys.
- **B**: Phase 8 threshold sensitivity (baseline/permissive/strict); historical coverage; basis integrity; R6 identity; R5 data gap.
- **C**: Phase 9 numerical audit, evidence traceability, relationship recomputation, unsupported-claim patterns, completeness rates.
- **D**: Dataset/provenance quality using automated consistency + documented Phase 5 15/16 spot-check (unchanged).
- **E**: Double re-runs of Phase 7/8 engines; source SHA256 integrity; config/environment recording.

## Metrics used

Jaccard similarity, method overlap counts, explanation exact/near-match rate, traceable-evidence rate, hash consistency, coverage percentages.

## Metrics not claimed

Fraud precision/recall/F1/accuracy/ROC-AUC (no ground-truth fraud labels).  
Synthetic tests = software validation only.

## Reproducibility

`python scripts/run_phase10_evaluation.py`
