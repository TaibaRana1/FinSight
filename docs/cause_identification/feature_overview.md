# Feature Overview — Automatic Identification of Anomaly Causes

## Purpose and problem statement

Unusual year-over-year movements in published financial statements are easy to flag and hard to interpret responsibly. Analysts need a transparent trail from:

1. comparable historical values,  
2. company-specific anomaly classification,  
3. accounting composition (where identities exist),  
4. cross-statement context (without claiming causation),  
5. an evidence-grounded explanation, and  
6. a clearly labeled *potential* financial implication.

This FinSight feature provides that pipeline for a fixed Tier A research set. It does **not** assert fraud, collection failure, or liquidity crisis as proven facts.

## Seven-phase architecture

| Phase | Role | Status |
|---|---|---|
| 1 | Metric eligibility and YoY change detection | Frozen |
| 2 | Company-specific anomaly detection (ANOMALOUS / WATCH / …) | Frozen |
| 3 | Accounting contribution analysis | Frozen |
| 4 | Cross-statement relationship analysis | Frozen |
| 5 | Evidence-grounded explanation assembly | Frozen |
| 6 | Financial impact interpretation (potential implications) | Frozen |
| 7 | Analyst UI (`/causes`) and read-only API (`/api/causes`) | Presentation |

## Inputs, outputs, and data flow

**Inputs (immutable research artefacts):** Stage B observations / Cause Identification Phase 1–6 derived JSON & CSV under `data/cause_identification/phase{1–6}/`.

**Outputs:** Phase-specific derived files; Phase 7 reads them only and serves:

- UI: `http://127.0.0.1:5000/causes`
- API: `http://127.0.0.1:5000/api/causes/*`

```
Phase1 changes → Phase2 anomalies → Phase3 contributions
                              ↘
                               Phase5 explanations ← Phase4 relationships
                                      ↓
                               Phase6 potential impacts
                                      ↓
                         Phase7 presentation (/causes)
```

## How this differs from CCAI

| | Cause Identification | CCAI |
|---|---|---|
| Purpose | Explain Tier A YoY anomalies with accounting/relationship evidence | Cross-company research browser over Phase 13–19 findings |
| UI | `/causes` | `/ccai` |
| API | `/api/causes` | `/api/ccai` |
| Scope | 8 tracks, 15 metrics, Phases 1–7 | Broader research corpus; separate Flask SPA |
| Coupling | Independent lane | Not merged with Cause Identification analytics |

Acceptance record: `docs/cause_identification/final_acceptance_audit.md` — **PASS WITH LIMITATIONS** for FYP demonstration.
