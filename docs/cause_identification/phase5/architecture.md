# 1. Architecture

Phase 5 is a **read-only consumer** of frozen Cause Identification Phases 1–4. It does not recompute anomalies, contributions, or relationships.

## Components

| Component | Role |
|---|---|
| `freeze_verification` | SHA256 verify Phase 1–4 manifests; create Phase 4 freeze on first Phase 5 run |
| `explanation_assembly_service` | Prioritize ANOMALOUS/WATCH; join Phase 1–4 evidence per anomaly |
| `explanation_classifier` | Map evidence to one of six explanation classes |
| `claim_generator` | Deterministic claim templates with evidence IDs |
| `contradiction_detector` | Retain supportive vs unsupported / directional conflicts |
| `explanation_output_repository` | Write versioned CSV/JSON under `data/cause_identification/phase5/` |
| `ids` | Stable `AID` / `CHG` / `EXP` / `P3` / `P4` identifiers |
| `run_phase5` | CLI runner |

## Data flow

```
Phase2 anomalies (ANOMALOUS|WATCH)
        │
        ├─► Phase1 change record (same company/basis/year/metric)
        ├─► Phase3 contribution analysis + components
        └─► Phase4 relationships (metric as target or related)
                │
                ▼
        Evidence aggregation (per anomaly only)
                │
                ▼
        Classification → Claims → Narrative template → Outputs
```

## Non-goals

- No LLM text generation
- No new anomaly / contribution / relationship algorithms
- No frontend, impact scoring, or CCAI edits
- No writes into Phase 1–4 directories
