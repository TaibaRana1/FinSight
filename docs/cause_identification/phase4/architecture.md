# 1. Architecture

```text
Phase 1 (frozen) ──► YoY change records
Phase 2 (frozen) ──► anomaly / watch labels
Phase 3 (frozen) ──► contribution classifications
        │
        ▼
freeze_verification (SHA256 Phase 1–3)
        │
        ▼
relationship_registry → analyzer → classifier → evidence linker
        │
        ▼
data/cause_identification/phase4/
```

## Components

| Module | Role |
|---|---|
| `freeze_verification.py` | Immutable Phase 1–3 gate (+ create Phase 3 freeze) |
| `relationship_registry.py` | Versioned A–F relationships |
| `relationship_analyzer.py` | Directional / relative-growth / debt-finance patterns |
| `relationship_classifier.py` | STRONG…INSUFFICIENT classes |
| `cross_statement_analysis_service.py` | Orchestration |
| `relationship_output_repository.py` | Derived writes only |
| `run_phase4.py` | CLI |

No Pearson correlation on short series. No LLM narratives. No CCAI Phase 4 overwrite.
