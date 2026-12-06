# 1. Architecture and Implementation

## Role

Phase 2 is a **read-only consumer** of Phase 1 derived change records. It classifies which comparable YoY changes are unusual relative to each company's own history.

```text
Phase 1 (frozen)
  financial_change_results.json (442 records)
        │
        ▼
phase1_freeze_manifest (SHA256 gate)
        │
        ▼
historical_baseline → robust_statistics → anomaly_classifier
        │
        ▼
data/cause_identification/phase2/  (new derived only)
```

## Components (`scripts/cause_identification/phase2/`)

| Module | Responsibility |
|---|---|
| `freeze_manifest.py` | Hash-lock Phase 1 artifacts; refuse run if mutated |
| `historical_baseline.py` | Prior YoY series per company/basis/metric |
| `robust_statistics.py` | Median, MAD, modified Z helpers |
| `metric_detection_config.py` | Metric-specific thresholds / features |
| `anomaly_classifier.py` | NORMAL / WATCH / ANOMALOUS / INSUFFICIENT / NOT_EVALUABLE |
| `anomaly_detection_service.py` | Orchestration over Phase 1 records |
| `anomaly_output_repository.py` | Versioned Phase 2 writes |
| `run_phase2.py` | CLI |

## Preservation

- Phase 1 Python, docs, and `data/cause_identification/phase1/` are not modified by Phase 2.
- Stage B, CCAI, Report Trust, Enterprise untouched.
- No contribution / cause / LLM / frontend work.

## Run

```bash
python scripts/cause_identification/phase2/run_phase2.py
python -m unittest discover -s scripts/cause_identification/phase2/tests -v
```
