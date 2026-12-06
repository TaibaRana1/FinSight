# Remaining Limitations (after Phase 4.1)

1. **Simulated RBAC** — still demo-only (H2 DOCUMENTED).  
2. **Phase 14 standalone OID gap** — historical; not backfilled (would require approved lineage rewrite outside 4.1).  
3. **No PDF viewer** — references only.  
4. **Compare metric allowlist** — fixed set; not every Stage B metric.  
5. **Basis taxonomy** — `separate` vs `unconsolidated` still potentially co-present; compare uses shared intersection only.  
6. **Browser E2E** — not a full Playwright suite; API/static contract tests added.  
7. **Enterprise analyze job** — smoke via file/route presence; not a full ledger run in this remediation.  
8. **LOW audit items** (dead loop, chart `|| 0`, dual evidence shapes) left intentionally.
