# Evaluation Limitations (Phase 19)

## Ground truth

FinSight does **not** currently include labelled fraudulent vs non-fraudulent observations
for Pakistani listed companies in this repository. Therefore:

- Precision, recall, F1, and accuracy are **not reported**.
- False-positive rates are **not claimed**.
- Anomaly findings are **not** fraud determinations.

## What is experimentally established

- Detector mechanics (thresholds, grouping keys, rule conditions) are inspectable and reproducible.
- Peer threshold sensitivity and historical abs-% floors change flag counts in predictable directions.
- Evidence lineage for Phase 17 experimental findings is complete after Phase 18 overlay
  (52/52 complete in this audit).
- Phase 13 evidence table provides observation IDs and PDF pages for explained findings
  (audit complete rows: 365/365 across corpora in `evidence_quality_audit.csv`).

## What remains unverified

- Whether flagged peer deviations are economically material or erroneous.
- Whether cross-statement growth divergences are misstatements vs normal accounting.
- Whether historical extremes are one-offs, restatements, or structural changes.
- Predictive validity of severity labels.
- Visual confirmation of every PDF page citation (observation-record verification only).

## False-positive source catalogue (non-exhaustive)

1. Small peer groups (n=3–4 LOO peers), especially extended n=3 track.
2. Single-method peer flags (129 peer-quality rows with weaker statistical support labels).
3. Industry heterogeneity within cement / textile_composite peer sectors.
4. Standalone harmonization mixing separate vs unconsolidated labelling variants.
5. Cross-statement threshold cutoffs without firm-specific context.
6. R5 capex–assets proxy without PPE roll-forward.
7. YoY % changes with small bases / sign changes.
8. Related multi-detector signals counted separately if “risk” is naively summed.

## Academic demonstration readiness

FinSight is suitable for a **controlled academic demonstration** of an evidence-linked,
multi-detector anomaly **triage** system with explicit limitations — not for automated
fraud prosecution or unsupervised risk ranking claims.
