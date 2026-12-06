# Architecture and Code Quality Audit

---

## 1. Actual architecture (three disconnected stacks)

```text
[A] Research CCAI (offline Python)
    collect/extract → phase6 / expanded → phase7 peer → phase8 cross
    → phase9 explain → phase10 eval → phase11 coverage → phase12 expand/readiness
    → phase12b_reconciliation (canonical freeze)
    Outputs: data/processed/**  |  Consumers: scripts only (no UI)

[B] Flask Mid-1 / Mid-2 (+ optional Streamlit)
    app.py → finsight_mid1part (SEC samples) + FinSight Final iteration (SYS)
    Outputs: Mid-2 JSON under FinSight Final iteration/data/

[C] Enterprise Next.js Smart Audit
    enterprise/src → DBSCAN/graph/agents/Prisma
    Demo ledger + static SYS snapshot (sys.ts)
```

**Phase 13 risk:** Building “another” detector inside Enterprise while research detectors already exist offline would duplicate the wrong stack.

---

## 2. Duplication and conflicts

| Duplication | Impact |
| --- | --- |
| Root POC verification vs Mid-2 verification vs Enterprise agents | Three claim-check philosophies; only Mid-2/Enterprise share SYS artefacts |
| Phase 8 CROSS rules vs readiness CROSS_PAIRS vs Phase 13 freeze pairs | Conflicting definitions of “cross-statement ready” |
| Audit A vs Audit B overall Ready (resolved by reconciliation but both reports remain) | Mis-citation risk |
| Flask Mid-2 UI vs Streamlit Mid-2 vs Enterprise SYS panel | Parallel UIs for same SYS bundle |
| `report_generation/` shim vs `FinSight Final iteration/report_generation/` | Harmless if understood; confusing otherwise |
| `FinSight_snapshots/` frozen tree | Dead weight; not CI-linked |

---

## 3. Disconnected components

- Phase 7–12 CSVs ↔ Enterprise: **no code references**
- Phase 7–12 CSVs ↔ Flask: **no code references**
- `canonical_capability_readiness.csv` ↔ detectors: **no code references**
- `phase6/peer_groups.csv` ↔ Phase 7 runner: **documented but unloaded**
- Expanded 8136 obs ↔ Phase 7/8: **not wired**

---

## 4. Hardcoded / mock / synthetic surfaces

| Surface | Nature |
| --- | --- |
| `data/sample_data.py` | Explicit fictional companies |
| `enterprise/.../transactions.ts` | Planted demo ledger |
| `enterprise/.../docs.ts` / `graph.ts` | Planted forensic enrichment |
| Phase 7/8/9 `synthetic.py` | Isolated software tests (OK if separate) |
| Mid-1 AAPL/MSFT/GOOGL | Hardcoded demo tickers |
| Mid-2 / Enterprise demo-error APIs | Intentional injection |

Research real outputs under `phase7/peer_anomaly_results.csv` etc. are **not** synthetic merges (validated by phase9 `no_synthetic_in_unified`).

---

## 5. Separation of detection vs explanation

**Good:** Phase 9 is a separate package that consumes finding CSVs and Phase 6 observations without mutating Phase 7/8.

**Weak:** Explanation completeness depends on observation ID quality from detectors; no shared “Finding” schema library — each phase re-implements CSV contracts.

---

## 6. Error handling / integrity

- Phase runners generally skip missing values rather than impute — **good**.
- Silent broad `except` patterns: **Unverified** exhaustively; Mid-2/Enterprise have their own patterns.
- Phase 10 Experiment E + hash checks provide offline integrity for Phase 6–9 artefacts.
- No end-to-end integrity check that expanded hashes match readiness inputs at detection time.

---

## 7. Performance

- Offline CSV pipelines acceptable for FYP batch scale (~8k observations).
- Enterprise ledger DBSCAN is small demo scale.
- Not a current blocker for Phase 13 research engine.

---

## 8. Security / data integrity (research-relevant)

- Local PDFs and CSVs; no claim of secure multi-tenant research DB.
- Enterprise encrypts ledger uploads (demo product concern, not CCAI).
- `.env` present at repo root — **do not commit secrets** (process note; contents not audited here).

---

## 9. Technical debt prioritized for Phase 13

1. Single readiness consumer module (canonical only)
2. Single observation/ratio access layer (phase6 vs expanded selectable)
3. Align cross-statement pair definitions
4. Explicit package boundary: `research/` vs `demo_ui/` documentation
5. Add `tests/research/` CI job
6. Avoid rewriting working Phase 7 statistics / Phase 9 templates
