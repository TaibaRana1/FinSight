# Recommended Phase 5 Scope

**Do not start until explicitly approved.** Suggestions only.

## Priority A — Trust & research UX (from this audit)

1. **Compare peer-industry guardrails** — require matching `industry` / `peer_sector`; warn or block cross-industry selection (**H1**).  
2. **Phase 14 evidence coverage callouts** — corpus-level banner when many rows lack evidence (**H3**).  
3. **Observation null semantics** — distinguish missing vs non-applicable CMP fields (**M2**).  
4. **Compare metric selector** — replace hardcoded `revenue` (**M3**).

## Priority B — Integration hygiene

5. Env-based Mid Enterprise links (**M1**).  
6. Optional same-tab deep links Enterprise ↔ CCAI with documented dual-origin runbook.  
7. Demo script / supervisor checklist using live KPIs.

## Priority C — Security & delivery (production path)

8. Real authentication for CCAI APIs/UI (**H2**).  
9. Allowlisted PDF viewer (Phase 1 policy).  
10. Browser E2E + CI job for Phase 1–4 suites (**M4**).

## Explicitly out of Phase 5 unless separately approved

- Regenerating Phase 13–19 findings  
- Changing detection algorithms  
- Merging CCAI into Enterprise Prisma schema  
- Treating CCAI as a fraud verdict engine
