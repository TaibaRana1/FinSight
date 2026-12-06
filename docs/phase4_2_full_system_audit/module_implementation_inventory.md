# 2. Module-by-Module Implementation Inventory

Legend: **REAL** = executable logic with artefacts; **DEMO** = works with planted/gold data; **PARTIAL** = limited scope; **VIEWER** = primarily loads precomputed outputs; **ABSENT** = not implemented.

---

## A. Report Trust Intelligence

### Mid-1 (US filings pilot)

| Capability | Status | Evidence |
|---|---|---|
| Company selection | PARTIAL | `app.py` `_MID1_COMPANIES` AAPL/MSFT/GOOGL; offline sample file only **AAPL** (`finsight_mid1part/data/sample/`) |
| SEC ingest | REAL | `finsight_mid1part/src/ingest.py` `fetch_sec`; needs `SEC_USER_AGENT` |
| FinQA source | PARTIAL | `finqa.py`; cached AAPL companyfacts; repo `dataset/` tables largely absent |
| Parse / align / store | REAL | `clean.py`, `align.py`, `store.py`, `pipeline.build_store` |
| Ratios | REAL | `metrics.py` — growth, margins, D/E, current ratio |
| Report generation | REAL | `writer.generate_report` (template ± optional LLM) |
| Claim extract + verify | REAL | `extract.py`, `verify.py`, `temporal.py` |
| Trust score | DEMO/HEURISTIC | Claim support rate `Supported/total×100` — code docstring disclaims scientific trust |
| Demo error injection | REAL | `demo_tools.py`; `/api/mid1/.../demo-error` |
| UI | REAL | `templates/mid1.html`, `static/mid1.js` |

### Mid-2 (Systems Limited / PKR)

| Capability | Status | Evidence |
|---|---|---|
| Gold pipeline offline | REAL | `FinSight Final iteration/pipeline_mid2.py` + data stages |
| Flask UI load | VIEWER | `mid2_web.load_bundle()` — does **not** re-run pipeline |
| Company/year switch | ABSENT | Hard-coded SYS FY2025 artefacts |
| Independent verification track | REAL (artefact) | `SYS_FY2025_independent_verification.json`; preferred in bundle |
| Live demo-error | REAL | `mid2_actions.run_demo_error` → `initial_verification/verify` |
| External PDF audit | PARTIAL | `external_audit/`; sample PDF list empty in repo (upload/demo narrative) |
| Dual-basis FY2024 ratios | REAL | `data_processing/metrics.py` → `SYS_metrics.json` |

---

## B. Fraud & Anomaly Intelligence (Enterprise)

| Capability | Status | Evidence |
|---|---|---|
| SPA console | REAL | `enterprise/src/app/page.tsx` tabs |
| Ledger CSV/XLSX parse | REAL | `ledger/csvImport.ts`, `excelImport.ts`, `parseLedgerFile.ts` |
| JSON file upload | ABSENT as file type | Persist via API `transactions[]` + `contentType: json` only |
| DBSCAN | REAL | `engine/dbscan.ts`; `orchestrator.runStructuredPipeline` |
| Graph analysis | HYBRID | `engine/graph.ts` real algorithms; planted `data/graph.ts`; ledger graph filters cycle/shared/RP (`orchestrator.resolveGraph`) |
| Six rule agents | REAL | `engine/agents.ts` invoice/payment/revenue/disclosure/vendor/compliance |
| Cross-validation | REAL | `engine/crossval.ts` |
| Risk 70/20/10 | REAL | `engine/risk.ts` |
| Compliance checks | REAL | `engine/compliance.ts` |
| Ratios (mode-aware) | REAL | `engine/ratios.ts` |
| Smart Audit history | REAL | Prisma `AnalysisRun` via `analysis-history.ts` |
| LLM agents | ABSENT | Optional doc LLM (`/api/llm-context`) **excluded from risk** |
| RBAC | DEMO | Client-claimed role `rbac.ts` / `security.ts` |
| Vendor analysis | PARTIAL | Agent + escalations; no vendor master DB; ledger lacks shell-ring fields |

---

## C. CCAI (Phases 1–4.1)

| Capability | Status | Evidence |
|---|---|---|
| Read APIs (8) | REAL | `scripts/ccai/api/routes.py` |
| SPA explorers | REAL | `static/ccai/ccai-app.js` |
| Live detection at request time | ABSENT (by design) | Serves frozen Phase 13–19 CSVs |
| Counts 33/313/177/52/8154 | REAL | Coverage API; derived `corpus_index_v1.json` |
| Peer compare safeguards (4.1) | REAL | `compareCompatibility` industry/peer/year/basis |
| Phase 14 OID honesty | REAL | 56 linked / 121 absent documented |
| Observation semantics | REAL | `value_semantics` |
| PDF streaming | ABSENT | Allowlisted refs only |
| Auth | DEMO | Simulated `X-FinSight-Role` |

---

## D. Shared / offline research pipelines

| Component | Status | Evidence |
|---|---|---|
| Phase 13–19 scripts | REAL (offline) | `scripts/` phase runners; outputs under `data/processed/` |
| Stage B observations | REAL | `phase15.../corrected_observations.csv` (8154) |
| CCAI derived generator | REAL | `scripts/ccai/generate_derived.py` |
| Unified company DB across lanes | ABSENT | Separate Mid tickers, SYS gold, PSX registry, Prisma tenants |
