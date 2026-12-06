# Data Flow Across Phases 1–6

```
Phase1 changes ─┐
Phase2 anomalies ┼─► Phase5 explanations (+ contrib/rel/evidence)
Phase3 contrib  ─┤         │
Phase4 relations─┘         ▼
                    Phase6 impact interpretations
                           │
                           ▼
              Phase7 presentation service → /api/causes → /causes UI
```

Phase 7 never recomputes anomalies, contributions, relationships, explanations, or impact rules.
