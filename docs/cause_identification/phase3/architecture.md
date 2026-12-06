# 1. Architecture

```text
Phase 1 (frozen) ──► YoY levels / observation IDs
Phase 2 (frozen) ──► ANOMALOUS + WATCH priority set (72)
        │
        ▼
freeze_verification (SHA256 Phase 1 + Phase 2)
        │
        ▼
accounting_identity_registry
        │
        ▼
contribution_calculator + reconciliation
        │
        ▼
data/cause_identification/phase3/
```

## Components (`scripts/cause_identification/phase3/`)

| Module | Role |
|---|---|
| `freeze_verification.py` | Verify Phase 1/2 hashes; create Phase 2 freeze manifest once |
| `accounting_identity_registry.py` | Versioned identities + sign conventions |
| `contribution_calculator.py` | Signed contributions + residual |
| `contribution_analysis_service.py` | Orchestrate priority anomalies |
| `contribution_output_repository.py` | Write Phase 3 derived only |
| `run_phase3.py` | CLI |

## Preservation

Does not modify Phase 1/2 code or outputs, Stage B, CCAI, Report Trust, or Enterprise.
