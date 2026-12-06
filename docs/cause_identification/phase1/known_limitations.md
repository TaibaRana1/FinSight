# 10. Known Limitations

1. **No cause attribution yet** — Phase 1 stops at change records.
2. **No LLM / narrative explanations.**
3. **No frontend / API routes** in this phase.
4. **`trade_payables`, `selling_expenses`, `total_debt` unsupported** — not invented.
5. **CMP rows unused** — YoY uses successive CUR years only.
6. **Optional companies not auto-included** (ATRL, FATIMA, SEARL).
7. **Metric gaps remain** on some Tier A tracks (documented in eligibility results).
8. **Percentage with negative prior** is mathematically defined but can be counterintuitive — absolute change preferred for interpretation.
9. **Evidence completeness ≠ numerical eligibility** — MISSING evidence still allows OK calculations with `evidence_status=MISSING`.
10. **Dual-basis issuers** — only the audit-selected default track is evaluated per company.
11. **No upload ingestion** into Stage B-compatible observations yet.
12. **Derived outputs** live under `data/cause_identification/phase1/` only; Stage B remains authoritative and unmodified.

## Phase 2 readiness

Phase 1 foundation is complete. Phase 2 (contribution / cross-statement investigation) may begin **when explicitly requested** — not started automatically.
