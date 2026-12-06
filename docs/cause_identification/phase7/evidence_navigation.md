# Evidence Navigation

Detail view exposes:

1. **Evidence ledger** — Phase 5 `explanation_evidence` rows (phase1/2/3/4/stage_b IDs).  
2. **Contribution / relationship / impact IDs** — stable references from Phases 3–6.  
3. **Source documents** — PDF path + page only when present on frozen Phase 1/2 `source_reference` objects. Missing paths display as unavailable; nothing is invented.

Cross-company contamination is blocked by explanation-scoped joins and optional `ticker` query mismatch checks.
