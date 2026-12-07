# Milestone 5 — Evaluation Inventory

| Module | Existing evaluation | Available ground truth | Missing evaluation |
|---|---|---|---|
| Trust | Mid-2 independent/generation verification JSONs; Mid-2 pytest (~55); kernel adapter tests | Filing-derived `SYS_independent_reference.json`; claim verification statuses | No multi-company Trust labels; no fraud labels; no expert page-by-page audit of every citation |
| Temporal (Causes) | Frozen Phase 1–6 + freeze manifests; Causes phase tests; `_verify_finalization.py` | Statistical ANOMALOUS/WATCH/NORMAL detector outputs (not expert truth) | No expert-reviewed anomaly labels → no defensible P/R/F1 |
| Cross-company (CCAI) | Phase 13/14 reports; Phase 18 lineage; Phase 19 quality/robustness CSVs | Detector flags + evidence completeness audits; Stage B observations | No labelled fraud/non-fraud peer set → P/R/F1 not reported |
| Dossier | `platform_kernel` unit/integration tests (`test_synthesis`, etc.) | None (consumes other modules) | No prior research rubric; human readability study not yet run |

**Important:** Software unit-test pass rates are **not** model accuracy.
