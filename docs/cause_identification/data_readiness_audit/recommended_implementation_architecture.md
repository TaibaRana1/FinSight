# Recommended Implementation Architecture

Superseded in detail by [proposed_analytical_architecture.md](./proposed_analytical_architecture.md) and [api_frontend_integration_proposal.md](./api_frontend_integration_proposal.md).

## Summary

```mermaid
flowchart TB
  UI[CCAI or /causes UI]
  API[New read API /api/causes]
  ENG[CauseBridgeEngine]
  OBS[ObservationsService Stage B]
  REG[EligibilityGate]
  PDF[PDF ref / allowlist 122]
  OPT[Optional finding_id link]

  UI --> API --> ENG
  ENG --> OBS
  ENG --> REG
  ENG --> PDF
  ENG -.-> OPT
```

1. **Eligibility gate** — metric/family bands; refuse basis mixes.  
2. **Series builder** — Stage B CUR `analysis_value_pkr`.  
3. **Change + contribution + cross-statement** — new module.  
4. **Explanation composer** — typed factors, hedged language, evidence.  
5. **Flask + CCAI SPA** — no Node duplicate; no Phase 13–19 writes.

## Non-goals for v1

Regenerating Phase 13–19; fabricating payables; Enterprise agents; causal proof claims; user-upload without Mid verify bridge.
