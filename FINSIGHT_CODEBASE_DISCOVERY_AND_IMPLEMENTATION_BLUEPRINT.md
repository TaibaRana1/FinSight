# FinSight — Codebase Discovery & Implementation Blueprint

**Document type:** Read-only discovery + FYP implementation planning  
**Date:** 2026-12-07  
**Scope:** No application code changes in this task  
**Mandatory prior reference:** `CRITICAL_CORRECTNESS_FIXES.md` (Phase 1 correctness audit — preserve its fixes; do not re-litigate them)

**Product vision mapping (intended):**

| Vision module | Closest existing codebase lane |
|---|---|
| A. Report Trust Intelligence | Mid-1 (`finsight_mid1part`) + Mid-2 (`FinSight Final iteration`) + Flask `/mid1` `/mid2` |
| B. Temporal Anomaly Intelligence | Cause Identification Phases 1–7 (`scripts/cause_identification`, `/causes`) |
| C. Cross-Company Intelligence | CCAI (`scripts/ccai`, `/ccai`) + offline `peer_anomaly` / phase13–19 producers |
| D. Fraud & Transaction Investigation | Enterprise Next.js (`enterprise/`, port 3000) |
| E. Reporting / Dossier | Multiple partial report writers; **no consolidated dossier implemented** |

---

## 1. Executive summary

FinSight today is a **multi-lane FYP monorepo**, not a single integrated Financial Intelligence Platform. Two runtimes coexist:

1. **Flask** (`app.py`, default `127.0.0.1:5000`) — Mid-1, Mid-2, CCAI, Cause Identification.  
2. **Next.js Enterprise** (`enterprise/`, port 3000) — ledger/transaction fraud investigation, optional static Mid-2 claim snapshot.

Correctness hardening from `CRITICAL_CORRECTNESS_FIXES.md` is already in place (zero-denominator guards, D/E = TotalLiabilities/Equity documentation, trust-vs-risk labeling, risk missing-leg renormalization, legacy POC quarantine, CCAI frozen wording). **This blueprint assumes those fixes stay.**

The research vision (A–E) maps cleanly onto existing lanes, but **runtime integration is thin**: shared navbar/optional Enterprise URL; static `enterprise/.../sys.ts` copy of Mid-2; CCAI and Causes read **frozen** research artefacts. There is **no** shared company identity service, **no** common findings schema across lanes, and **no** Financial Intelligence Dossier aggregator.

**Recommended direction:** incremental adapters + a thin “platform kernel” (identity, metric definitions, finding envelope, dossier composer) without merging detectors or inventing a single risk score.

---

## 2. Complete repository structure (active vs legacy)

### 2.1 Active application surfaces

| Path | Role | Runtime |
|---|---|---|
| `app.py` | Flask entry; mounts Mid-1/2 routes + CCAI + Causes blueprints | `:5000` |
| `templates/mid1.html`, `templates/mid2.html` | Report Trust UIs | Flask |
| `templates/ccai/app.html`, `static/ccai/` | CCAI SPA | Flask |
| `templates/causes/app.html`, `static/causes/` | Cause ID SPA | Flask |
| `mid2_web.py`, `mid2_actions.py` | Mid-2 bundle load + external PDF audit bridge | Flask |
| `finsight_mid1part/` | Mid-1 evidence store, metrics, writer, verify | Imported by Flask |
| `FinSight Final iteration/` | Mid-2 SYS pipeline (clean → metrics → claims → verify → report) | Offline + Flask readers |
| `scripts/ccai/` | CCAI read-only services + `/api/ccai` | Flask |
| `scripts/cause_identification/` | Cause ID phases + `/api/causes` | Flask |
| `data/ccai/`, `data/cause_identification/` | Frozen / derived research data | Read-only at serve time |
| `enterprise/` | Fraud/ledger Next.js app + Prisma SQLite | `:3000` |

### 2.2 Offline research producers (not live Flask callees)

| Path | Role | Status |
|---|---|---|
| `scripts/peer_anomaly/` | Peer Z / modified-Z / IQR detection | Offline → feeds CCAI corpora |
| `scripts/cross_statement/`, `scripts/evidence_explanations/` | Relationship / explanation research engines | Offline |
| `scripts/phase13` … `phase19`, `phase10_eval`, `psx_extraction/` | Research pipeline stages / PSX extraction | Offline |
| `data/raw`, `data/processed`, `data/psx_collection`, `dataset/` | Extraction & Stage artefacts | Research inputs |

### 2.3 Legacy / archive / do-not-demo-as-product

| Path | Role | Label |
|---|---|---|
| `report_generator.py`, `finance_engine.py`, `trust_score.py`, `claim_extractor.py`, `verification_engine.py`, `temporal_checker.py`, `test_pipeline.py` | Apple-style POC with **intentional ~8% revenue inflation** | **Legacy POC** (`LEGACY_POC=True`) — test-only |
| `report_generation/` (root) | Tiny duplicate POC writer | Unused by `app.py` |
| `FinSight_snapshots/`, `*.zip`, `appledataset.json` | Archives / samples | Not active runtime |
| Streamlit apps under mid1/mid2 trees | Alternate demos | Secondary to Flask |

### 2.4 Documentation of note

- `CRITICAL_CORRECTNESS_FIXES.md` — Phase 1 correctness (authoritative for fixes already done).  
- `docs/cause_identification/*` — Cause ID FYP pack + acceptance.  
- `enterprise/docs/TRUST_SCORES.md` — non-interchangeable score regimes.  
- `DEPLOYMENT.md`, `README.md` — local demo ops.  
- `docs/phase4_2_full_system_audit/`, `docs/integration_readiness/` — prior audit notes (verify against code before trusting).

---

## 3. Actual module inventory

Status vocabulary used below: **Working** | **Partial** | **Frozen/precomputed** | **Simulated** | **Legacy** | **Not implemented**.

### 3.1 Mid-1 — Report Trust (US sample / SEC / FinQA)

| Question | Answer |
|---|---|
| Purpose | Evidence-cited company report + claim verification for AAPL/MSFT/GOOGL |
| Problem | Show that generated statements can be checked against an evidence store |
| Features | Ingest/sample SEC/FinQA → `EvidenceStore` → `metrics.compute_all` → `writer.generate_report` → `verify.verify_report` |
| Fully functional | Template report path; claim support rate; demo error injection |
| Partial | Optional Anthropic LLM writer (`use_llm`); live SEC ingest needs env |
| Static/frozen | Sample companyfacts under mid1 data |
| Inputs | Ticker + source (`sample`/`sec`/`finqa`) + period |
| Processing | Deterministic ratios in `finsight_mid1part/src/metrics.py`; verification in `verify.py` |
| Algorithms | Formula ratios; claim match tolerances; temporal flags |
| Outputs | `report_text`, `verification`, `decision` JSON via `/api/mid1/...` |
| Report? | **Yes** — short prose with evidence IDs |
| UI? | **Yes** — `/mid1` |
| APIs? | `/api/mid1/companies`, `.../data`, `.../generate`, `.../verify`, `.../demo-error` |
| DB? | In-memory `_MID1_STORES` in `app.py`; file samples on disk |
| Remaining concerns | US-only demo set; LLM can drift; D/E = TotalLiabilities/Equity (documented). Preserve Phase 1 zero-denom skips. |

**Execution path:** UI → `POST /api/mid1/companies/<ticker>/generate` → `_mid1_store` → `build_store` → `generate_mid1_report` → `verify_report` → JSON.

### 3.2 Mid-2 — Report Trust (Systems Limited / PKR)

| Question | Answer |
|---|---|
| Purpose | Gold-pipeline trust demo: cleaned statements → metrics → claims → independent vs generation verification → report |
| Problem | Evidence-grounded trust for a real PSX annual-report case (SYS), including original vs restated FY2024 |
| Features | Offline `pipeline_mid2.py`; Flask bundle; external PDF audit (`mid2_actions.run_external_audit`) |
| Fully functional | Viewing gold bundle; dual-basis FY2024 ratios; claim support %; external audit against Mid-2 evidence |
| Partial | Re-running full PDF ingest pipeline (heavy; local deps) |
| Frozen | `FinSight Final iteration/data/{clean,metrics,claims,verification,reports,reference}/SYS_*` |
| Inputs | Gold JSON (UI); optional uploaded/sample PDF for audit |
| Processing | `data_processing/metrics.py` (Phase-1-hardened); claim extract; `initial_verification/verify.py`; `report_generation/agents/*` |
| Algorithms | Python formulas; verification rules (`rules.py`); agent orchestrated template/LLM compose |
| Outputs | Report TXT/JSON; verification summaries; Flask bundle JSON |
| Report? | **Yes** — `SYS_FY2025_report.txt` + highlighted HTML in UI |
| UI? | **Yes** — `/mid2` |
| APIs? | `/api/mid2/status`, `/bundle`, `/samples`, `/audit`, `/demo-error` |
| DB? | Filesystem gold artefacts |
| Remaining concerns | Single-company depth for live demo; Enterprise Claims uses **static snapshot** of this lane |

**Execution path (view):** `/mid2` → `/api/mid2/bundle` → `mid2_web.load_bundle()`.  
**Execution path (audit):** upload/sample → `mid2_actions.run_external_audit` → `external_audit` package.

### 3.3 Cause Identification — Temporal Anomaly Intelligence

| Question | Answer |
|---|---|
| Purpose | Company-specific YoY anomaly detection + contribution/relationship evidence + explanations + potential impacts |
| Problem | Unusual own-history changes need explainable, non-causal research presentation |
| Features | Phases 1–6 analytics (frozen); Phase 7 presentation |
| Fully functional | Read-only explorer for Tier A (8 companies, 15 metrics); detail panels; filters |
| Partial | Live re-detection for new companies (requires offline re-run; not UI) |
| Frozen | `data/cause_identification/phase{1–6}/` + SHA256 manifests |
| Inputs | Stage B observations (offline); Phase 7 reads frozen JSON |
| Processing | Eligibility/YoY → modified Z/MAD → accounting identities → relationships → template explanations → impact rules |
| Algorithms | Robust stats; identity contribution; association classifiers; deterministic templates (no LLM) |
| Outputs | Explanations/impacts JSON; `/api/causes/*` cards/detail |
| Report? | **Partial** — UI narrative panels + docs; no formal “PDF trust report” export |
| UI? | **Yes** — `/causes` |
| APIs? | `/api/causes/health|coverage|companies|anomalies|anomalies/<id>` (+ simulated role claim) |
| DB? | Frozen files under `data/cause_identification/` |
| Remaining concerns | Associations ≠ causation (UI discloses); impact ≠ confirmed cause; simulated RBAC; Tier A only |

**Execution path:** UI → `/api/causes/anomalies/...` → `presentation_data_service.PresentationDataService` → frozen Phase 1–6 join.

### 3.4 CCAI — Cross-Company Intelligence

| Question | Answer |
|---|---|
| Purpose | Browse cross-company / peer / unified research findings with evidence links |
| Problem | Peer-relative unusualness and multi-corpus findings for academic investigation |
| Features | Companies, findings (phase13/14/17 corpora kept separate), observations, coverage, health |
| Fully functional | Read-only SPA + API over frozen corpora |
| Partial | Live peer recompute in UI (**not** present) |
| Frozen | `data/ccai/` derived + Phase 13/14/17 CSVs; limitation banner in `service_boundary.py` |
| Inputs | Frozen research outputs from offline producers |
| Processing | `FindingsService`, `ObservationsService`, `CoverageService`, `EvidenceService` (read-only) |
| Algorithms | At serve time: none new; producers used Z/modified-Z/IQR, relationship rules offline |
| Outputs | JSON findings/observations; SPA views |
| Report? | **Partial** — research evidence reports offline (`phase14_evidence_report.py`); not a company dossier |
| UI? | **Yes** — `/ccai` |
| APIs? | `/api/ccai/companies`, `/findings`, `/observations`, `/coverage`, `/health`, … |
| DB? | Frozen files |
| Remaining concerns | Must not imply live computation; peer D/E panel definition may differ from Mid-2 TotalLiabilities/Equity (labeled); not fraud proof |

### 3.5 Enterprise — Fraud & Transaction Investigation

| Question | Answer |
|---|---|
| Purpose | Dual-pipeline ledger/doc investigation: DBSCAN + rule agents + graph + compliance + risk |
| Problem | Transaction-level suspicious patterns distinct from statement trust/anomalies |
| Features | Demo planted corpus; ledger CSV/XLSX upload; Smart Audit; analysis history (Prisma); Claims tab (SYS snapshot) |
| Fully functional | Demo analysis; ledger isolation (no silent planted fallback); risk 70/20/10 with unavailable-leg renormalization |
| Partial | Graph richness on real ledgers; real multi-user auth |
| Simulated | UI roles / RBAC (`engine/rbac.ts`) — **not** production auth |
| Static | `data/transactions.ts`, `docs.ts`, `graph.ts`; Mid-2 Claims via `data/sys.ts` |
| Inputs | Planted demo **or** uploaded ledger transactions (+ optional docs) |
| Processing | `orchestrator.runAnalysis` → `dbscan` → `analyzeGraph` / `buildGraphFromLedger` → `runAgents` → `crossValidate` → `runCompliance` → `computeRatios` → `computeRisk` |
| Algorithms | DBSCAN; rule agents (duplicates, splits, etc.); heuristic confidence; compliance tags |
| Outputs | `AnalysisResult` JSON; Smart Audit UI; optional encrypted ledger persistence |
| Report? | **Partial** — Smart Audit summary in UI; not a formal multi-module dossier |
| UI? | **Yes** — Enterprise SPA `:3000` |
| APIs? | `/api/analyze`, `/api/ledger/*`, `/api/analysis-history`, `/api/audit`, `/api/llm-context` |
| DB? | Prisma SQLite (`Company`, `LedgerUpload`, `AnalysisRun`, …) |
| Remaining concerns | Keep independent; never equate risk with Mid-2 claim support; snapshot drift guarded by `npm run test:sys-snapshot` |

### 3.6 Legacy root POC

| Question | Answer |
|---|---|
| Purpose | Early Apple trust pipeline demo with **deliberate** revenue inflation |
| Status | **Legacy** — `LEGACY_POC=True`; used by `test_pipeline.py`; **not** mounted in `app.py` |
| Do not | Present as live FinSight reporting |

---

## 4. Feature implementation status (vision ↔ reality)

| Vision capability | Status | Evidence |
|---|---|---|
| Extract financials from annual reports | **Partial** | Mid-2 PDF/pipeline; PSX offline extraction; Mid-1 SEC/sample |
| Ratio calculations | **Working** (per-lane) | Mid-1/Mid-2/Enterprise SYS formulas; Phase-1 hardened |
| Claim verification | **Working** | Mid-1 `verify_report`; Mid-2 independent/generation |
| Evidence-grounded analysis | **Working** (scoped) | Evidence IDs in Mid-1/2; Cause ID/CCAI frozen IDs |
| Temporal consistency checks | **Partial** | Mid-1 temporal; Mid-2 verification flags; root POC temporal (legacy) |
| Financial trust assessment | **Working** as **claim support %** | Not interchangeable with fraud risk |
| Own-history temporal anomalies | **Frozen/Working (Tier A)** | Cause ID Phase 2 |
| Cause identification | **Frozen/Working (Tier A)** | Phases 3–6 + `/causes` |
| Peer comparison / benchmarking | **Frozen/Working (browse)** | CCAI + offline peer_anomaly |
| Peer anomaly detection | **Frozen** | Phase 14 corpus via CCAI |
| Transaction fraud investigation | **Working (demo/ledger)** | Enterprise |
| Individual module reports | **Partial** | Mid-1/2 strong; Causes/CCAI UI; Enterprise Smart Audit |
| Consolidated Financial Intelligence Dossier | **Not implemented** | No aggregator across lanes |
| Shared company/period identity | **Not implemented** | Tickers differ by lane (AAPL vs SYS vs KOHC) |
| Shared metric definition package | **Not implemented** | Deferred in correctness audit (C13) |

---

## 5. Current-state architecture diagram

```text
                    ┌────────────────────────────────────────────┐
                    │  Brand + nav links (optional Enterprise URL)│
                    └────────────────────────────────────────────┘
           Flask :5000                                      Next :3000
 ┌──────────────────────────────┐                 ┌──────────────────────────┐
 │ /mid1  Mid-1 store/metrics/  │                 │ enterprise orchestrator  │
 │        writer/verify         │                 │ DBSCAN → agents → risk   │
 │ /mid2  mid2_web + actions ───┼── files ──┐     │ Prisma ledger history    │
 │        Final iteration gold  │           │     │ Claims ← static sys.ts ←─┼── copy
 │ /ccai  FindingsService  ←────┼─ data/ccai│     └──────────────────────────┘
 │ /causes PresentationSvc ←────┼─ data/cause_identification (frozen)
 └──────────────────────────────┘           │
        ▲ offline producers                  │
 scripts/peer_anomaly, phase13–19, psx_* ────┘

NO shared finding bus · NO dossier · NO live CCAI↔Causes merge · NO Flask↔Enterprise API
```

**What exists today:** independent analytical lanes + thin UI coupling + one static Mid-2→Enterprise copy.

---

## 6. Proposed future-state architecture diagram

```text
                 ┌─────────────────────────────────────────────┐
                 │ Platform Kernel (new, thin)                 │
                 │ - Company/period/basis identity             │
                 │ - Metric dictionary (D/E defs, units)       │
                 │ - FindingEnvelope + EvidenceRef             │
                 │ - AnalysisRun registry (optional)           │
                 └─────────────────────────────────────────────┘
        ┌────────────┬──────────────┬──────────────┬────────────┐
        ▼            ▼              ▼              ▼            ▼
  Trust Mode    Temporal Mode  Cross-Co Mode  Fraud Mode   Dossier Mode
  Mid-1/Mid-2   Cause ID       CCAI (+peer)   Enterprise   Composer only
  (keep apps)   (keep freeze)  (keep freeze)  (keep :3000) (new adapter)
        └────────────┴──────────────┴──────────────┴────────────┘
                              ▼
              Financial Intelligence Dossier
              (cite module outputs by ID; never invent)
```

**Intent:** preserve detectors and UIs; add contracts + dossier; do **not** merge trust % with fraud risk or force one algorithm.

---

## 7. Module input/output mapping

| Module | Primary inputs | Primary outputs | Consumable by others today? |
|---|---|---|---|
| Mid-1 | Sample/SEC/FinQA facts | Report text + verification JSON | **No** cross-lane consumer |
| Mid-2 | Cleaned SYS JSON / PDFs | Gold report + claims + verification | **Static copy** → Enterprise Claims only |
| Cause ID | Frozen Phase 1–6 artefacts | Anomaly/explanation/impact JSON via `/api/causes` | **No** consumer outside SPA |
| CCAI | Frozen corpora | Finding/observation JSON via `/api/ccai` | **No** consumer outside SPA |
| Enterprise | Planted or ledger txs | AnalysisResult + risk + history | **No** Flask consumer |
| Offline peer_anomaly | Ratio panels / observations | Peer findings CSVs | **Yes** → CCAI data files (offline) |

**Desired future I/O contract (not implemented):**

```text
FindingEnvelope {
  finding_id, module, company_id, period, basis, currency,
  metric?, classification, summary, evidence_refs[],
  score_regime?, limitations[]
}
```

---

## 8. Existing report-generation analysis

| Generator | Location | Source of truth | Hardcoded/static? | Evidence? |
|---|---|---|---|---|
| Mid-1 template/LLM | `finsight_mid1part/src/writer.py` | EvidenceStore facts/metrics | Template from computed facts; LLM optional | Yes `[ID]` cites |
| Mid-2 agents/writer | `FinSight Final iteration/report_generation/` | Cleaned + metrics + reference | Gold SYS focused | Yes evidence IDs / pages |
| Mid-2 Flask highlight | `mid2_web.highlight_report` | Saved report + verification status | Presentation | Status coloring |
| Legacy POC | `report_generator.py` | Sample company + **inflated** revenue | Intentional fixture | Verification demo only |
| Cause ID | Phase 5/6 templates + Phase 7 panels | Frozen analytics | Frozen | Evidence IDs |
| CCAI | Explanation fields on findings | Frozen corpora | Frozen | Evidence services |
| Enterprise Smart Audit | `orchestrator` summary text | AnalysisResult | Demo/ledger dynamic | Finding evidence refs |
| Consolidated dossier | — | — | **Not implemented** | — |

**Reuse guidance:**

- Reuse Mid-1/2 claim+evidence patterns for Trust individual reports.  
- Reuse Cause ID / CCAI explanation fields as dossier **citations**, not re-narration.  
- Reuse Enterprise Smart Audit for Fraud individual report.  
- **Replace nothing wholesale**; add a dossier composer that only includes modules with actual run artefacts.  
- Do **not** implement the dossier in this discovery phase.

---

## 9. Integration gaps

| Gap | Why it matters | Suggested class of work |
|---|---|---|
| No shared company/period/basis IDs | Cannot join SYS, Tier A, US3, ledger tenants | Adapter / foundation |
| Duplicated metric engines | Drift risk (mitigated by docs; not unified) | Shared package (Critical foundation) |
| No FindingEnvelope | Cannot build dossier safely | New contract |
| CCAI ↔ Causes separate | Correct analytically; missing navigation | UI deep-link + optional mapping table |
| Flask ↔ Enterprise only URL/static snapshot | Analysts cannot jump Trust→Fraud with context | Adapter / deep links |
| No dossier | Vision E unmet | New feature (composer) |
| Frozen vs live confusion risk | Academic honesty | UI copy + run metadata (partially done) |
| Simulated RBAC | Security honesty | Docs / no fake claims |

---

## 10. Research gaps

| Gap | Matters because | Action type |
|---|---|---|
| Multi-company live Trust beyond SYS/US3 | Generalization | Research experiment + data (optional for FYP scope) |
| Formal evaluation metrics for Causes/CCAI | Academic rigor | Research evaluation (use existing freezes/tests) |
| Explanation quality vs human analyst | FYP contribution | Evaluation study; keep templates |
| Peer D/E definition alignment | Comparability | Research decision + possible separate metric name |
| Temporal consistency across statements beyond claims | Trust depth | Medium feature / Mid-2 rules extension |
| Cause→ledger bridge | Investigation story | Integration (Phase B); not required for core research claim |
| Calibrated fraud probability | Would overclaim | **Out of scope** — keep heuristic risk |
| Production auth / multi-tenant security | Not FYP research core | **Out of scope** beyond disclosure |

---

## 11. Recommended target architecture

### 11.1 Keep as independent modes
- Trust (Mid-1/Mid-2)  
- Temporal (Cause ID)  
- Cross-company (CCAI)  
- Fraud (Enterprise)

### 11.2 Add thin shared kernel (new code, minimal)
1. **Identity registry** — map `ticker`/`company_id`/`basis`/`fy` across lanes where overlap exists; allow “unmapped”.  
2. **Metric dictionary** — single documented definitions (preserve TotalLiabilities/Equity as `debt_to_equity_total_liabilities`; optional future `debt_to_equity_interest_bearing`).  
3. **FindingEnvelope + EvidenceRef** — normalize Mid-2 verification rows, Cause explanations, CCAI findings, Enterprise findings.  
4. **Dossier composer** — inputs: list of available envelopes; output: markdown/JSON dossier; **omit missing modules**.  
5. **ScoreRegime enum** — `claim_support_mid1|mid2`, `legacy_poc_trust`, `enterprise_fraud_risk`, `none`.

### 11.3 Prefer adapters over rewrites
- Flask blueprints stay.  
- Enterprise stays on :3000.  
- Frozen Causes/CCAI stay frozen unless a research re-run is explicitly scheduled.  
- Do not merge risk weights across modules.

---

## 12. Prioritised implementation roadmap

### Phase A — Foundation
| Task | Priority | Files/folders | Dependencies | Outcome | Test completion |
|---|---|---|---|---|---|
| A1 Metric dictionary module (no silent redefs) | Critical | new `scripts/platform_kernel/metrics_dict.py` or `shared/`; wire docs to Mid-1/2 | Phase-1 fixes | One documented D/E + units | Unit tests vs Mid-1/2 gold formulas |
| A2 FindingEnvelope schema + validators | Critical | new `shared/findings_schema.*` | None | JSON schema for dossier | Schema tests |
| A3 Company identity map (SYS, Tier A, optional US3) | High | new `data/platform/company_registry.json` + loader | Manual curation | Join keys | Lookup tests; unknown→unmapped |
| A4 Analysis availability manifest | High | new manifest writer per lane | A2 | Dossier knows what exists | Manifest round-trip tests |

### Phase B — Module connections
| Task | Priority | Files | Dependencies | Outcome | Test |
|---|---|---|---|---|---|
| B1 Adapters: Mid-2 verification → Envelope | High | new adapter + read Mid-2 gold | A2 | Trust findings exportable | Compare claim counts |
| B2 Adapters: Causes API/frozen → Envelope | High | adapter over Phase 5/6 | A2–A3 | Temporal findings exportable | Tier A sample IDs |
| B3 Adapters: CCAI findings → Envelope | High | adapter over FindingsService or CSV | A2–A3 | Peer findings exportable | Corpus not merged incorrectly |
| B4 Adapters: Enterprise AnalysisResult → Envelope | Medium | enterprise export helper | A2 | Fraud leads exportable | Demo run fixture |
| B5 Deep links Mid-2/Causes/CCAI/Enterprise | Medium | templates/static + enterprise header | A3 | Navigation without data merge | Manual + link tests |

### Phase C — Analytical improvements
| Task | Priority | Notes |
|---|---|---|
| C1 Preserve frozen Causes/CCAI methodology | Critical | No “improve” by regenerating freezes for cosmetics |
| C2 Optional interest-bearing D/E as **new named metric** | Medium | Only if peer research needs it; don’t rename TotalLiabilities D/E |
| C3 Mid-2 coverage expansion | Low/Medium | More companies = data work; optional |
| C4 Enterprise graph quality on ledgers | Low | Nice-to-have; not core statement research |

### Phase D — Reporting
| Task | Priority | Outcome |
|---|---|---|
| D1 Per-module report export (JSON/MD) from envelopes | High | Individual reports |
| D2 Dossier composer (omit missing) | Critical | Vision E |
| D3 Dossier UI page under Flask (read-only) | High | Analyst view |
| D4 Do **not** auto-average scores | Critical | Academic honesty |

### Phase E — UX
| Task | Priority | Outcome |
|---|---|---|
| E1 Mode switcher: Trust / Temporal / Cross-Co / Fraud / Dossier | High | Clear mental model |
| E2 Limitations panels per mode (reuse Causes pattern) | High | Examiner clarity |
| E3 Keep Enterprise independently runnable | Critical | Vision D |

### Phase F — Evaluation
| Task | Priority | Outcome |
|---|---|---|
| F1 Regression packs per lane (existing) | Critical | Continue CI/local suites |
| F2 Dossier golden fixtures (SYS + one Tier A + optional demo fraud) | High | Reproducible FYP demo |
| F3 Examiner script / demo guide extension | Medium | Cross-module story without overclaim |
| F4 Freeze SHA256 continue | Critical | Causes/CCAI |

### Explicitly NOT recommended for FYP scope
- Production-grade auth/RBAC.  
- Single unified “FinSight Risk Score”.  
- Rewriting Enterprise into Flask or vice versa.  
- LLM-generated causal claims.  
- Regenerating frozen research to inflate anomaly counts.  
- Full industry econometric peer models.

---

## 13. Three-member work allocation

| Member | Ownership | Shared touchpoints | Avoid |
|---|---|---|---|
| **M1 — Trust & Kernel** | Mid-1/Mid-2 adapters, metric dictionary, Trust individual reports, dossier Trust sections | `shared/` schemas; registry entries for SYS | Editing Causes freezes; Enterprise risk weights |
| **M2 — Temporal & Cross-Co** | Cause ID presentation adapters, CCAI adapters, identity map for Tier A, dossier anomaly/peer sections, freeze verification | `shared/findings_schema`; deep links | Changing Mid-2 gold; Enterprise DBSCAN |
| **M3 — Fraud & Integration UX** | Enterprise envelope export, deep links from Flask, dossier Fraud section, Smart Audit export, demo orchestration script | Kernel contracts; nav | Regenerating CCAI/Causes corpora; Mid-2 formula changes |

**Shared components (all coordinate via PR review):** `shared/` or `scripts/platform_kernel/`, company registry JSON, dossier composer, score-regime docs.

**Testing:** each owns lane regression; M1+M2 own dossier fixtures; M3 owns Enterprise `npm` suites + sys-snapshot.

**Research evaluation:** M2 leads Causes/CCAI evaluation narrative; M1 Trust verification story; M3 fraud-as-separate-module story + limitations.

---

## 14. Testing and evaluation plan

| Layer | What | How |
|---|---|---|
| Unit | Metric dict vs Mid-1/2 formulas; envelope validators | pytest / node tests |
| Lane regression | Existing Mid-1, Mid-2, Causes 1–7, CCAI, Enterprise risk/sys-snapshot | Keep separating `test_pipeline.py` collections |
| Integration | Adapters produce envelopes without inventing fields | Fixture companies |
| Dossier | Given only Trust artefacts → dossier omits Causes/Fraud sections | Golden MD/JSON |
| Freeze integrity | Causes Phase 1–6 SHA256; CCAI readonly | Existing freeze tools |
| Academic demo | Scripted walkthrough: Mid-2 SYS → Causes KOHC/FCCL → CCAI peer → optional Enterprise demo → Dossier | Manual + checklist |
| Honesty checks | Grep/UI tests: no “live” on frozen; no trust=fraud | Extend existing wording checks |

---

## 15. Critical decisions before implementation

1. **Dossier primary key:** SYS-only for first milestone, or multi-ticker with sparse sections?  
2. **Interest-bearing D/E:** introduce as separate metric name, or leave peer panels labeled-as-different?  
3. **Enterprise sync:** keep `sys.ts` static + drift test, or add optional export job (still not live HTTP coupling)?  
4. **Kernel language:** Python-first (Flask dossier) vs also TypeScript types for Enterprise — recommend Python schema + JSON Schema both can validate.  
5. **Scope of “live” Trust:** remain SYS(+US3) for FYP, or expand PSX companies (high data cost)?  
6. **Group branching:** one shared `shared/` folder owned jointly — require CODEOWNERS-style review to avoid conflicts.

**Recommended defaults if no preference:**  
(1) SYS dossier spine + optional Tier A attach, (2) label-only for peer D/E until needed, (3) keep static sys.ts, (4) Python+JSON Schema kernel, (5) do not expand companies before dossier works.

---

## Appendix A — Key code references

| Item | Location |
|---|---|
| Flask entry | `app.py` |
| Mid-1 generate/verify APIs | `app.py` `/api/mid1/...` → `finsight_mid1part.src.writer|verify` |
| Mid-2 bundle/audit | `mid2_web.py`, `mid2_actions.py` |
| Mid-2 metrics (Phase-1 hardened) | `FinSight Final iteration/data_processing/metrics.py` |
| CCAI blueprint | `scripts/ccai/api/__init__.py` prefix `/api/ccai` |
| Causes blueprint | `scripts/cause_identification/api/__init__.py` prefix `/api/causes` |
| Causes presentation | `scripts/cause_identification/phase7/presentation_data_service.py` |
| Enterprise orchestrator | `enterprise/src/lib/finsight/engine/orchestrator.ts` |
| Enterprise risk | `enterprise/src/lib/finsight/engine/risk.ts` |
| Score regimes doc | `enterprise/docs/TRUST_SCORES.md` |
| Correctness audit | `CRITICAL_CORRECTNESS_FIXES.md` |

---

## Appendix B — Mapping vision modules to “preserve / improve / postpone”

| Vision | Preserve | Improve next | Postpone |
|---|---|---|---|
| A Trust | Mid-1/2 pipelines, claim support labeling | Adapters + exports | Broad multi-company live extraction |
| B Temporal | Causes freezes + `/causes` | Envelope + dossier section | Live recompute UI |
| C Cross-Co | CCAI browse + offline producers | Envelope + deep links | Live peer engine in Flask |
| D Fraud | Enterprise independence | Envelope export + links | Merge into Flask |
| E Reporting | Existing per-lane reports | Dossier composer | Fancy PDF design systems |

---

*End of discovery blueprint. No application code was modified to produce this document. Await approval before implementation.*
