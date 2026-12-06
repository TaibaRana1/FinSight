# Architecture and Data Flow

Phase 6 is a **read-only consumer** of frozen Cause Identification Phases 1–5 (primarily Phase 5 explanations plus linked contribution/relationship evidence).

```
Phase 5 explanations (72 ANOMALOUS|WATCH)
        │
        ├─► values / direction / Phase 2 class
        ├─► Phase 3 contribution rows (via explanation_id)
        └─► Phase 4 relationship rows (via explanation_id)
                │
                ▼
        Deterministic impact rule registry (metric × direction)
                │
                ▼
        Severity classifier (documented thresholds)
                │
                ▼
        Interpretations + coverage + validation → data/cause_identification/phase6/
```

## Components

| Module | Role |
|---|---|
| `freeze_verification` | SHA256 verify Phases 1–5; create Phase 5 freeze on first run |
| `impact_rule_registry` | Metric/direction → potential impact category + template |
| `severity_classifier` | ELEVATED / MODERATE / LIMITED / NOT_ASSIGNED |
| `impact_interpretation_service` | Assembly, context rules, safeguards |
| `impact_output_repository` | CSV/JSON outputs |
| `run_phase6` | CLI |

## Boundaries

- Does not modify Phases 1–5 or CCAI derived research artefacts  
- Does not call Flask routes or change the frontend  
- Does not use an LLM or external API  
