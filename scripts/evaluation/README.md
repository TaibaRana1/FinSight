# FinSight Milestone 5 — Research Evaluation Harness

Reproducible, read-only evaluation of Trust, Causes (temporal), CCAI (peer), and the unified dossier.

## Principles

- Do **not** treat unit-test pass rates as model accuracy.
- Do **not** report precision/recall/F1 without expert-reviewed labels.
- Do **not** modify frozen Causes/CCAI corpora.
- Reuse Mid-2 gold artefacts and Phase 19 evaluation outputs where available.

## Run

From repository root:

```bash
python scripts/evaluation/run_evaluation.py
```

## Outputs

| Path | Content |
|---|---|
| `data/evaluation/milestone5/evaluation_results.json` | Machine-readable results |
| `data/evaluation/milestone5/evaluation_results.md` | Human summary |
| `data/evaluation/milestone5/evaluation_inventory.md` | Inventory table |
| `data/evaluation/milestone5/error_analysis.md` | Error analysis |
| `data/evaluation/milestone5/human_review_protocol.md` | Review protocol (not executed) |
| `docs/research_report/FinSight_Milestone5_Evaluation_Report.md` | Research report |

## Modules

- `trust_evaluation.py` — SYS Mid-2 verification + metric tolerance checks
- `temporal_evaluation.py` — Causes Phase 2 distributions + adapter evidence coverage
- `ccai_evaluation.py` — Phase 14 stats + Phase 19 reuse
- `dossier_evaluation.py` — factual checklist rubric
- `experiments.py` — Causes∩CCAI, SYS Trust-only, dossier vs independent reports
