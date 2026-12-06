# Repository Architecture Audit — CCAI Phase 1

**Status:** COMPLETE (audit only)  
**Evidence date:** verified against on-disk repository contents  
**Scope:** document existing FinSight architecture; no CCAI UI/API implementation

---

## 1. Executive summary

FinSight co-locates **three intelligence lanes** that do not share scoring or research datasets at runtime:

| Lane | Runtime | Entry | Primary data |
| --- | --- | --- | --- |
| **A. Report Trust Intelligence** | Flask `:5000` (+ offline POC modules) | `app.py` → `/mid1`, `/mid2` | Mid-1 AAPL/MSFT/GOOGL; Mid-2 SYS Final Iteration |
| **B. Fraud & Transaction Intelligence** | Next.js Enterprise `:3000` | `enterprise/` App Router | Planted ledger + Prisma ledger uploads; Smart Audit risk |
| **C. Cross-Company Financial Anomaly Intelligence (CCAI)** | Offline Python only | `scripts/run_phase13` … `run_phase19` | Frozen `data/processed/phase13`–`phase19_*` artefacts |

**Verified gap:** no `/ccai` page, no `/api/ccai/*` routes, no Enterprise imports of Phase 13–19 paths.

---

## 2. Repository top-level layout (verified)

| Path | Role |
| --- | --- |
| `app.py` | Flask bridge (Mid-1 / Mid-2) |
| `enterprise/` | Next.js fraud / ledger console + Prisma |
| `scripts/` | PSX extraction, peer/cross/hist detectors, phase runners |
| `data/raw/` | Research PDFs (`psx/`, `company_expansion/`) |
| `data/processed/` | Phase outputs including `phase13`–`phase19_research_evaluation` |
| `data/metadata/` | 20-company collection catalogue |
| `data/psx_collection/` | Collection / expansion JSON catalogues |
| `docs/research_report/` | Authoritative research narrative + company inventory |
| `docs/integration_readiness/` | Pre–Phase-1 integration audits |
| `finsight_mid1part/` | Mid-1 claim verification package |
| `FinSight Final iteration/` | Mid-2 SYS pipeline |
| `templates/`, `static/` | Flask UI assets |
| Root `*_engine.py`, `claim_extractor.py`, `trust_score.py` | Offline Report Trust POC (not served by Flask `/`) |

---

## 3. Backend entry points

### 3.1 Flask (`app.py`)

- Single `Flask(__name__)` app; **no blueprints**.
- Port `5000` (`app.run` near end of file).
- Mid-1 stores hardcoded companies: AAPL, MSFT, GOOGL.
- Mid-2 delegated to `mid2_web.py` / `mid2_actions.py`.

### 3.2 Enterprise Next.js

| Item | Path |
| --- | --- |
| Layout | `enterprise/src/app/layout.tsx` |
| Sole page | `enterprise/src/app/page.tsx` (tabbed SPA; no App Router child pages) |
| APIs | `enterprise/src/app/api/**/route.ts` |
| Engines | `enterprise/src/lib/finsight/engine/` |
| Prisma | `enterprise/prisma/schema.prisma` |

### 3.3 Research runners (offline)

| Phase | Entrypoint |
| ---: | --- |
| 13 | `scripts/run_phase13_anomaly_detection.py` + `scripts/phase13/` |
| 14 | `scripts/run_phase14_peer_expansion.py` + `scripts/phase14/` |
| 15 | `scripts/run_phase15_stage_b_remediation.py` + `scripts/phase15/` |
| 16 | `scripts/run_phase16_readiness_reassessment.py` |
| 17 | `scripts/run_phase17_gate_review.py`, `run_phase17_experimental_evaluation.py` |
| 18 | `scripts/run_phase18_evidence_lineage.py` + `scripts/phase18/` |
| 19 | `scripts/run_phase19_research_evaluation.py` + `scripts/phase19/` |

Shared engines: `scripts/peer_anomaly/`, `scripts/cross_statement/`, `scripts/psx_extraction/`.

---

## 4. Flask routes (complete)

**File:** `app.py`

| Method | Route | Handler purpose |
| --- | --- | --- |
| GET | `/` | Redirect → `/mid2` |
| GET | `/mid1` | Mid-1 UI |
| GET | `/mid2` | Mid-2 SYS UI |
| GET | `/api/mid1/companies` | List Mid-1 tickers |
| GET | `/api/mid1/companies/<ticker>/data` | Company store data |
| POST | `/api/mid1/companies/<ticker>/generate` | Generate report |
| POST | `/api/mid1/companies/<ticker>/verify` | Verify claims |
| POST | `/api/mid1/companies/<ticker>/demo-error` | Demo error injection |
| GET | `/api/mid2/status` | Mid-2 status |
| GET | `/api/mid2/bundle` | Mid-2 verification bundle |
| GET | `/api/mid2/samples` | Sample artefacts |
| POST | `/api/mid2/audit` | Live external PDF audit |
| POST | `/api/mid2/demo-error` | Demo error |

**Count:** 13 routes. **Auth:** none on Mid APIs.

---

## 5. Enterprise API routes (complete)

| Method | Route | File |
| --- | --- | --- |
| GET | `/api` | `enterprise/src/app/api/route.ts` |
| POST | `/api/analyze` | `enterprise/src/app/api/analyze/route.ts` |
| GET | `/api/analysis-history` | `enterprise/src/app/api/analysis-history/route.ts` |
| GET/POST | `/api/audit` | `enterprise/src/app/api/audit/route.ts` |
| POST | `/api/llm-context` | `enterprise/src/app/api/llm-context/route.ts` |
| POST | `/api/ledger/companies` | `enterprise/src/app/api/ledger/companies/route.ts` |
| GET/POST | `/api/ledger/uploads` | `enterprise/src/app/api/ledger/uploads/route.ts` |
| GET/DELETE | `/api/ledger/uploads/[uploadId]` | `enterprise/src/app/api/ledger/uploads/[uploadId]/route.ts` |

**Absent (Phase 1):** `/api/ccai/*`, `/ccai`.

---

## 6. Frontend navigation

### Enterprise tabs (`enterprise/src/app/page.tsx`)

overview, claims, unstructured, structured, agents, compliance, ratios, audit (Smart Audit), security, ledger upload panel.

Components under `enterprise/src/components/finsight/`.

### Flask templates

- `templates/mid1.html`, `templates/mid2.html`
- `static/mid1.js`, `static/mid2.js`, `static/mid2_report.js`

---

## 7. Prisma / Enterprise Company model

**File:** `enterprise/prisma/schema.prisma`

`Company` fields: `id` (cuid), `name`, `tokenHash`, `createdAt`, `updatedAt`, `uploads[]`.

Related: `LedgerUpload`, `LedgerAnalysisLink`, `AnalysisRun` (riskScore / Smart Audit history).

**Not a PSX issuer registry.** No CCAI finding / observation / peer models.

---

## 8. Authentication & authorization

| Mechanism | Location | Notes |
| --- | --- | --- |
| Simulated RBAC | `enterprise/src/lib/finsight/engine/rbac.ts`, `security.ts` | Role claimed in request body/query |
| Ledger company token | `ledger/persistence/httpAuth.ts` | Bearer / `X-Company-Token` vs `tokenHash` |
| Bootstrap secret | `POST /api/ledger/companies` | `LEDGER_BOOTSTRAP_SECRET` |
| NextAuth | dependency only | **Not configured** |
| Flask Mid | — | Unauthenticated |

---

## 9. `/api/analyze` behaviour (unchanged baseline)

**File:** `enterprise/src/app/api/analyze/route.ts`

1. `requirePermission(role, "run_analysis")` — auditor → 403.
2. Modes: `graphSource: "planted"` (default) or `"ledger"`.
3. Planted: demo transactions / docs — **never** Prisma uploads, **never** Phase CSVs.
4. Ledger: uploaded or inline transactions after sanitization.
5. Orchestrator: DBSCAN → graph → agents → crossval → compliance → **70/20/10 risk score** → Smart Audit.
6. Embeds Mid-2 SYS claim snapshot from `enterprise/src/lib/finsight/data/sys.ts` — Report Trust demo, not CCAI.

**CCAI must not connect to this endpoint.**

---

## 10. Report Trust modules

| Layer | Paths |
| --- | --- |
| Root POC | `finance_engine.py`, `report_generator.py`, `claim_extractor.py`, `verification_engine.py`, `temporal_checker.py`, `trust_score.py`, `test_pipeline.py` |
| Mid-1 | `finsight_mid1part/src/` (`verify.py`, `extract.py`, `temporal.py`, …) |
| Mid-2 | `mid2_web.py`, `mid2_actions.py`, `FinSight Final iteration/` |
| Distinction doc | `enterprise/docs/TRUST_SCORES.md` |

---

## 11. Fraud & transaction modules

Under `enterprise/src/lib/finsight/engine/`: `orchestrator.ts`, `dbscan.ts`, `graph.ts`, `ledgerGraph.ts`, `agents.ts`, `crossval.ts`, `compliance.ts`, `risk.ts`, `ratios.ts`, `analysis-history.ts`, `llm-context.ts`.

Ledger: `enterprise/src/lib/finsight/ledger/`.

Demo data: `enterprise/src/lib/finsight/data/` (`transactions.ts`, `graph.ts`, `docs.ts`, `sys.ts`, `benchmarks.ts`).

---

## 12. Test structure

| Area | Location |
| --- | --- |
| Root POC | `test_pipeline.py` |
| Mid-1 | `finsight_mid1part/tests/` |
| Mid-2 | `FinSight Final iteration/tests/` |
| Phase research | `scripts/phase13/test_phase13.py` … `scripts/phase19/test_phase19.py` |
| Enterprise | `enterprise/scripts/test-*.mjs` via `npm run test:ci` |
| No root `pytest.ini` | Ad hoc pytest invocation |

---

## 13. Isolation verification (Phase 1 baseline)

| Check | Result |
| --- | --- |
| CCAI ↔ `/api/analyze` | No code path |
| CCAI ↔ transaction risk score | No reuse |
| Enterprise ↔ `phase13`–`phase19` imports | None found under `enterprise/src` |
| Flask Mid ↔ Phase findings | None |
| Prisma schema ↔ research findings | No models |

---

## 14. Related prior audits

`docs/integration_readiness/` already documents lanes, registry reconciliation, and proposed CCAI APIs. This Phase 1 audit re-verified those claims against the live tree and supersedes them for CCAI Phase 1 planning under `docs/ccai/phase1/`.
