# FinSight — Complete System Architecture Audit

**Status:** Read-only investigation (no code/data/freeze modifications during audit)  
**Scope:** Original report generation + current platform (M1–M6 components)  
**Method:** Repository inspection + Flask test-client runtime checks  
**Date of verification evidence:** 2026-12-07 (local test client)

---

## 1. Executive summary

FinSight today is **not one report generator**. It contains **three distinct narrative/report-writing lineages** plus a separate **dossier intelligence assembler**:

| Surface | What it is | Live UI? | Data nature |
|---|---|---|---|
| Legacy POC (`report_generator.py`) | Template report with intentional ~8% revenue inflation | **No** (test-only) | Fictional hardcoded companies |
| Mid-1 (`finsight_mid1part/src/writer.py`) | Short template/optional-LLM report | **Yes** `/mid1` | US sample/SEC/FinQA (AAPL/MSFT/GOOGL) |
| Mid-2 SYS (`FinSight Final iteration/report_generation/`) | Multi-agent evidence-grounded FY2025 report | **View only** `/mid2` | PSX SYS gold from filings (precomputed) |
| Dossier (`scripts/platform_kernel/`) | FindingEnvelope synthesis + report *projections* | **Yes** `/dossier` | Adapts Mid-2 gold + Causes + CCAI freezes |

**Confirmed:** The original interactive “generate report” path used by evaluators for Mid-1 is **limited sample/US data**, not KOHC/Tier A PSX research. Mid-2’s full narrative gold report remains **SYS-focused** and precomputed; the dossier Trust adapter now generalizes Mid-2 company artefacts beyond SYS (KOHC FY2025 included). The dossier does **not** regenerate Mid-1/Mid-2 narrative reports; it adapts Mid-2 Trust artefacts + Causes/CCAI freezes.

**KOHC** is the first complete triad in the dossier: Trust + Causes + CCAI `completed_with_findings` (Trust from Mid-2 FY2025 company artefacts; Causes/CCAI still frozen). **SYS** has Mid-2 Trust + dossier Trust projection; Causes/CCAI remain `not_integrated`.

---

## 2. Original report-generation audit

### 2.1 Inventory of implementations

#### A. Legacy root POC (not served)

| Item | Detail |
|---|---|
| Files | `report_generator.py` (`generate_report`), `finance_engine.py`, `claim_extractor.py`, `verification_engine.py`, `temporal_checker.py`, `trust_score.py`, `test_pipeline.py` |
| Entry | `test_pipeline.py` → `_run_company` only |
| API/UI | **None** — not imported by `app.py` |
| Markers | `LEGACY_POC = True`, `INTENTIONAL_REVENUE_INFLATION = True`, `POC_INFLATION_FACTOR = 1.08` |
| Classification | Deterministic template over fictional data + controlled error injection |

**Execution path**

```text
pytest test_pipeline.py
  → data/sample_data.get_company / list_companies
  → finance_engine.compute_all_metrics
  → report_generator.generate_report  (inflates revenue ×1.08)
  → claim_extractor.extract_claims
  → verification_engine.verify_all
  → temporal_checker / trust_score.compute_trust_score
```

#### B. Mid-1 report generation (interactive)

| Item | Detail |
|---|---|
| Writer | `finsight_mid1part/src/writer.py` — `generate_report`, `template_report` |
| LLM | `finsight_mid1part/src/llm.py` — optional Anthropic |
| Metrics | `finsight_mid1part/src/metrics.py` — `compute_all` |
| Store | `finsight_mid1part/src/pipeline.py` — `build_store` |
| Flask | `app.py` — `api_mid1_generate` → `POST /api/mid1/companies/<ticker>/generate` |
| UI | `/mid1` + `static/mid1.js` (`generateReport`) |
| Companies hard-limit | `app.py` `_MID1_COMPANIES`: AAPL, MSFT, GOOGL |

**Execution path (confirmed)**

```text
User /mid1 → select ticker/source/period → POST /api/mid1/companies/AAPL/generate
  {source, period, use_llm}
  → app._mid1_store(ticker, source) → pipeline.build_store
  → writer.generate_report(store, ticker, period, use_llm=…)
       → if use_llm and llm.available(): llm.complete(SYSTEM, evidence JSON)
       → else template_report(store, …)
  → verify.verify_report(report_text, store, ticker)
  → JSON {report_text, generation_mode, verification, decision}
```

Runtime check: `POST .../AAPL/generate` with `use_llm:false` → **200**, mode `template`.  
`POST .../KOHC/generate` → **422** `Unsupported company: KOHC`.

#### C. Mid-2 SYS report generation (offline gold; Flask serves)

| Item | Detail |
|---|---|
| Canonical writer | `FinSight Final iteration/report_generation/writer.py` — `generate_report_bundle`, `run_writer` |
| Agents | `report_generation/agents/{orchestrator,retriever,reasoning,consistency,writer_agent}.py` |
| Metrics | `FinSight Final iteration/data_processing/metrics.py` |
| Pipeline | `FinSight Final iteration/pipeline_mid2.py` |
| Root shim | `report_generation/writer.py` re-exports Final iteration |
| Gold output | `FinSight Final iteration/data/reports/generated/SYS_FY2025_report.{txt,json}` |
| Flask | `GET /api/mid2/bundle` → `mid2_web.load_bundle` (**read-only**, no `run_writer`) |
| UI | `/mid2` + `static/mid2.js` + `static/mid2_report.js` (visualises gold) |

**Offline generation path**

```text
pipeline_mid2.run_pipeline / report_generation.main
  → clean + metrics (Python formulas)
  → writer.run_writer / generate_with_agents
       → compose_structured_report (default) OR compose_llm_report if use_llm + API key
  → save_report_bundle → SYS_FY2025_report.txt/json
  → claim extract + verification + optional refine
```

**Flask path (no regeneration)**

```text
User /mid2 → GET /api/mid2/bundle → mid2_web.load_bundle → disk gold → browser
```

Committed gold `generation_mode`: **`multi_agent_deterministic`**.

#### D. Not original report writers (related surfaces)

| Surface | Role |
|---|---|
| `POST /api/mid2/audit` | Audits **external** PDF/text against Mid-2 evidence — does not write SYS report |
| `scripts/platform_kernel/dossier/reports.py` | JSON **projections** of dossier sections — does not call Mid-1/Mid-2 writers |
| Enterprise `runAnalysis` | Fraud/ledger analysis — not financial narrative generation |

---

## 3. Data-source and coverage inventory

### 3.1 Coverage table

| Data source | Companies | Financial years | Metrics / content | Records (approx.) | Used by |
|---|---|---|---|---|---|
| `data/sample_data.py` | 2 fictional (ALPR, MRFC) | Quarters 2024-Q2…2025-Q2 | Statement + market + news | Hardcoded dict | Legacy POC only |
| `finsight_mid1part/data/raw/sample/AAPL_companyfacts.json` | AAPL | Sample FY periods | SEC-like companyfacts | File-backed | Mid-1 `source=sample` |
| Mid-1 SEC live | AAPL/MSFT/GOOGL if allowed | Live SEC | companyfacts API | Dynamic | Mid-1 `source=sec` (needs `SEC_USER_AGENT`) |
| Mid-1 FinQA raw | Subset with FinQA tables | FinQA periods | Tables→facts | File-backed | Mid-1 `source=finqa` |
| `FinSight Final iteration/data/raw/SYS/SYS_annual.json` + extracts | **SYS only** | FY2024–FY2025 (working) | Statement fields | Curated + PDF extract | Mid-2 clean/metrics/writer |
| `.../data/clean/SYS_cleaned.json` | SYS | FY2024, FY2025 | Cleaned facts + evidence IDs | Gold | Mid-2 + Trust adapter |
| `.../data/metrics/SYS_metrics.json` | SYS | FY2024, FY2025 | Ratios + dual-basis FY2024 | Gold | Mid-2 + Trust adapter + `/mid2` |
| `.../data/reports/generated/SYS_FY2025_report.*` | SYS | FY2025 vs FY2024 | Narrative + claim ledger | 1 gold bundle | `/mid2` bundle; Trust adapter excerpt |
| `data/cause_identification/phase2/anomaly_results.csv` | Tier A (8) | Multi-year freezes | YoY classifications | 442 rows | Causes adapter / temporal eval |
| `data/processed/phase14/peer_anomaly_results.csv` | CCAI peer set | Multi-year | Peer ratios + flags | 659 scored / 177 anomalies | CCAI adapter |
| `data/platform/company_registry.json` | SYS + Tier A | FY2024–FY2025 labels | Lanes | 9 companies | Platform kernel / dossier only |

### 3.2 Coverage conclusions (confirmed)

- **Original Mid-1 generator** does **not** cover KOHC/FCCL/… and does **not** use PSX annual-report gold.
- **Mid-2 narrative report** is **SYS-only**, FY2024–FY2025 working set.
- **Tier A PSX research** (Causes/CCAI) is **not** an input to Mid-1/Mid-2 writers.
- Multiple “truths” exist by design lanes: fictional POC, US Mid-1 sample, SYS Mid-2 gold, PSX research freezes.

### 3.3 Issues observed in data layer

- Inconsistent company ID spaces: `alpine-robotics` vs `AAPL` vs `SYS`/`KOHC`.
- Mid-1 currency USD billions formatting vs Mid-2 PKR billions.
- Dual-basis FY2024 restatements on SYS (documented; metrics vs independent reference can differ).
- Missing years for narrative generators outside their prepared windows.

---

## 4. Financial calculation audit

### 4.1 Legacy POC (`finance_engine.py`)

| Metric | Formula | Missing/zero handling |
|---|---|---|
| Gross margin % | `(rev-cogs)/rev*100` | `None` if rev falsy |
| Net margin % | `ni/rev*100` | `None` if rev falsy |
| ROE/ROA % | `ni/equity`, `ni/assets` | `None` if denom falsy |
| Current ratio | `CA/CL` | `None` if CL falsy |
| Debt-to-equity | `TL/equity` | `None` if equity falsy |
| EPS | `ni/shares` | `None` if shares falsy |
| Growth | QoQ / YoY via `_pct` | `None` if undefined |

**Extra:** report generator multiplies revenue by **1.08** before narrative (fixture).

### 4.2 Mid-1 (`finsight_mid1part/src/metrics.py`)

| Metric | Formula | Notes |
|---|---|---|
| RevenueGrowth | YoY % with abs(prev) style growth helper | Deterministic |
| GrossMargin | GP/Rev or (Rev−Cost)/Rev | Deterministic |
| NetMargin | NI/Rev | Deterministic |
| DebtToEquity | Total liabilities / equity | Same accounting family as Mid-2 |
| CurrentRatio | CA/CL | Raises/guards via `_div` |

Writer/LLM **must not** recompute (prompt + template use store facts only).

### 4.3 Mid-2 (`FinSight Final iteration/data_processing/metrics.py`)

| Metric | Formula | Notes |
|---|---|---|
| RevenueGrowth | `(cur-prev)/abs(prev)*100` | Documented |
| GrossProfitMargin | `GrossProfit/Revenue*100` | Dual-basis FY2024 |
| NetProfitMargin | `NetIncome/Revenue*100` | |
| DebtToEquity | **`TotalLiabilities/TotalEquity`** | Explicitly **not** interest-bearing D/E |
| CurrentRatio | `CurrentAssets/CurrentLiabilities` | Dual-basis FY2024 |

`calculation_method`: `python_formula`. Unavailable ratios recorded without fabrication.

### 4.4 CCAI peer metrics (research; not Mid-2 writer)

Peer D/E prefers interest-bearing borrowings / equity with fallback — **namespaced separately** in platform adapter (`peer_debt_to_equity_interest_bearing_or_fallback`). Must not be equated to Mid-2 TotalLiabilities/Equity.

### 4.5 Runtime vs precomputed

| Lane | When calculated |
|---|---|
| Mid-1 | Runtime in `build_store` / `compute_all` |
| Mid-2 Flask demo | **Precomputed** metrics JSON loaded |
| Mid-2 offline pipeline | Runtime then saved to gold |
| Dossier | Does not recompute; adapts stored values |

---

## 5. LLM and narrative audit

| Pipeline | LLM? | Model | Constraint | Validation |
|---|---|---|---|---|
| Legacy POC | No | — | Template only | Verification against inflated fixture |
| Mid-1 | Optional | `FINSIGHT_MODEL` or Claude via `llm.py` | Prompt: use only JSON facts; cite `[ID]` | `verify_report` after generate |
| Mid-2 | Optional offline | Anthropic if key + `--use-llm` | Agents + structured compose prefer facts | Claim verify + refine loop |
| Mid-2 committed gold | No (deterministic agents) | — | `multi_agent_deterministic` | Gold verification JSONs |
| Dossier synthesis | No | — | Deterministic relationships | Checklist / envelope validation |

**Classification**

1. Legacy POC → deterministic analytical template (+ intentional error).  
2. Mid-1 default → deterministic template over prepared facts; optional LLM narrative.  
3. Mid-2 default demo → **hybrid offline**: retrieval/reasoning/consistency agents + structured writer; LLM optional; Flask serves frozen output.  
4. Dossier → **not** an LLM report; structured intelligence assembly.

**Hallucination risk:** Highest when Mid-1/Mid-2 `use_llm=True` and verification is skipped or ignored; mitigated by post-generate verification and “numbers only from store” prompts — not eliminated.

---

## 6. Current architecture (component-by-component)

### A. Original report generation
Covered in §2–5. Independently runnable offline (POC/Mid-1/Mid-2 pipeline). Connected to platform only via **navigation** and Mid-2 gold **reuse** by Trust adapter.

### B. Report Trust Intelligence
- **Purpose:** Verify claims/metrics for SYS Mid-2 gold.  
- **Inputs:** Mid-2 cleaned, metrics, claims, independent/generation verification JSONs.  
- **Processing:** `scripts/platform_kernel/adapters/mid2_sys_trust.py` → FindingEnvelope.  
- **Output:** Trust sections in dossier; `/mid2` UI.  
- **Runtime:** Adapter reads gold; does not run writer.

### C. Temporal Intelligence / Causes
- **Purpose:** Own-history anomalies + suggested explanations (Tier A).  
- **Inputs:** Frozen `data/cause_identification/phase1–6`.  
- **Processing:** `adapters/cause_identification.py`.  
- **States:** `not_integrated` for SYS; completed_* for Tier A.  
- **Precomputed.**

### D. Cross-Company Intelligence
- **Purpose:** Peer-relative anomalies.  
- **Inputs:** Phase 14 CSV (+ independent `/ccai` browse of broader corpus).  
- **Processing:** `adapters/ccai_peer.py` (`is_anomaly=yes` only).  
- **Precomputed;** Phase 17 excluded from dossier.

### E. Platform Kernel
- **Purpose:** Shared identity, FindingEnvelope, validation, dossier assembly.  
- **Files:** `scripts/platform_kernel/{identity,finding_envelope,validation,metrics_dictionary,dossier/*,adapters/*,api/*}`.  
- **Registry:** `data/platform/company_registry.json` (SYS + Tier A) — **not** used by Mid-1 `_MID1_COMPANIES`.

### F. Dossier generation
- **Purpose:** Synthesise available modules into one company dossier.  
- **Files:** `dossier/service.py`, `assembler.py`, `synthesis.py`, `reports.py`.  
- **API:** `/api/dossier/<id>`, `/reports/<type>`.  
- **UI:** `/dossier`.  
- **Does not** call Mid-1/Mid-2 writers.

### G. Fraud & Transaction Intelligence
- **Purpose:** Ledger/fraud investigation.  
- **Stack:** `enterprise/` Next.js :3000.  
- **Independently runnable;** dossier marks `enterprise_fraud: not_integrated`.  
- May embed static SYS snapshot (`sys.ts`) for claims demo — separate from dossier synthesis.

### H. Evaluation framework
- **Purpose:** Research metrics without fabricating labels.  
- **Files:** `scripts/evaluation/*`.  
- **Outputs:** `data/evaluation/milestone5/*`, M5 report.  
- Read-only reuse of freezes/gold.

---

## 7. Actual data-flow diagram

```mermaid
flowchart TB
  subgraph POC["Legacy POC - test only"]
    SD[data/sample_data.py fictional]
    FE[finance_engine.py]
    RG[report_generator.py + 8pct inflate]
    SD --> FE --> RG
  end

  subgraph MID1["Mid-1 interactive report"]
    S1[sample/SEC/FinQA facts]
    M1[metrics.compute_all]
    W1[writer.generate_report]
    V1[verify_report]
    UI1["/mid1 POST generate"]
    S1 --> M1 --> W1 --> V1
    UI1 --> W1
  end

  subgraph MID2["Mid-2 SYS gold"]
    PDF[SYS PDFs / annual JSON]
    CL[SYS_cleaned.json]
    MT[SYS_metrics.json]
    WR[report_generation agents]
    REP[SYS_FY2025_report.txt/json]
    PDF --> CL --> MT --> WR --> REP
    UI2["/mid2 GET bundle"] --> REP
  end

  subgraph RES["PSX research freezes"]
    CA[Causes phase1-6]
    CC[CCAI phase14]
  end

  subgraph KERNEL["Platform kernel / dossier"]
    REG[company_registry.json]
    A2[mid2_sys_trust adapter]
    A3[cause_identification adapter]
    A4[ccai_peer adapter]
    SYN[synthesis.py]
    DOS[assembler / reports projections]
    UID["/dossier"]
    REG --> DOS
    REP --> A2 --> DOS
    CA --> A3 --> DOS
    CC --> A4 --> DOS
    DOS --> SYN
    DOS --> UID
  end

  subgraph ENT["Enterprise :3000"]
    FR[Fraud / ledger engines]
  end

  MID1 -.->|navigation only| UID
  MID2 -->|gold reuse| A2
  ENT -.->|separate; not mixed scores| UID
```

---

## 8. Integration status

| Question | Answer (confirmed) |
|---|---|
| Same data as Report Trust? | Mid-1 **No**. Mid-2 writer gold **Yes** (Trust reads same gold). POC **No**. |
| Same company registry? | Mid-1 **No** (`_MID1_COMPANIES`). Dossier/Causes/CCAI **Yes** (platform registry). |
| Shared metric definitions? | Mid-1/Mid-2 D/E both TL/Equity family; CCAI peer D/E **different**. Names/units differ (GrossMargin vs GrossProfitMargin). |
| Uses platform kernel? | Mid-1/Mid-2 writers **No**. Dossier **Yes**. |
| Uses FindingEnvelope? | Writers **No**. Dossier adapters **Yes**. |
| Retrieves Causes/CCAI? | Writers **No**. Dossier **Yes** (when lane enabled). |
| Uses dossier synthesis? | Writers **No**. |
| Multiple financial truths? | **Yes** — POC / Mid-1 US / Mid-2 SYS / CCAI peer panels. |
| Same values calculated differently? | Risk between Mid-2 TL/Equity vs CCAI interest-bearing D/E; dual-basis FY2024 restatement diffs on SYS. |
| Genuinely integrated | Dossier ← Mid-2 gold Trust + Causes + CCAI adapters + synthesis |
| Navigation-only links | Mid-1 ↔ dossier; `/ccai`/`/causes` research SPAs ↔ dossier; Enterprise ↔ dossier |
| Company selection carry-through | **No shared session.** Each UI has its own picker; URL `?company=` only on dossier. |

---

## 9. Runtime verification results

| Check | Result |
|---|---|
| Mid-1 AAPL generate (`use_llm:false`) | 200, template mode, USD narrative with evidence IDs |
| Mid-1 KOHC generate | 422 Unsupported company |
| Mid-2 bundle | 200, loads gold SYS artefacts |
| Dossier SYS | Trust `completed_with_findings`; Causes/CCAI `not_integrated`; 33 findings |
| Dossier KOHC | Trust + Causes + CCAI completed; ~61 findings; synthesis relationships present (first triad) |
| KOHC Mid-2 Trust artefacts | Available under Mid-2 company path (FY2025); dossier adapts them — not a live Mid-1 regenerate |

---

## 10. Problems and severity

| ID | Issue | Severity | Effect |
|---|---|---|---|
| P1 | Mid-1 “report generation” uses limited US sample/SEC/FinQA, not PSX Tier A | **Critical** | Evaluators can mistake Mid-1 for the research companies’ report engine |
| P2 | Mid-2 full narrative gold remains SYS-focused; Flask does not regenerate (Trust adapter is now multi-company) | **High** | “Generate report” expectation vs view-gold reality |
| P3 | Multiple competing financial-truth lanes without a single source-of-truth router | **High** | Confused metric/company identity across demos |
| P4 | Mid-2 D/E ≠ CCAI peer D/E if compared naively | **High** | False cross-module confirmation risk (mitigated in dossier synthesis, not in Mid-1/Mid-2 UIs) |
| P5 | No shared company/period session across `/mid1`, `/mid2`, `/dossier`, `/ccai`, `/causes` | **Medium** | Manual re-selection; easy to compare wrong entities |
| P6 | Legacy POC inflation still in repo | **Medium** | Misuse risk if presented as live reporting (documented as test-only) |
| P7 | Optional LLM paths can invent narrative phrasing | **Medium** | Hallucination risk if verification ignored |
| P8 | Dossier “reports” named like generators but are projections | **Medium** | Terminology confusion |
| P9 | Enterprise fraud separate but nav-linked | **Low** | Acceptable separation; needs clear verbal framing |
| P10 | Period filter on dossier is client-side only | **Low** | API still returns full company payload |

---

## 11. Recommended target architecture (no implementation)

1. **Keep Mid-1** as a **teaching/demo Trust pipeline** for US sample data — clearly labeled “not PSX research”.  
2. **Keep Mid-2 writer** as the **SYS gold narrative producer** (offline); Flask remains a gold viewer unless a controlled regenerate action is added later.  
3. **Do not merge** Mid-1 writer into dossier; instead make dossier the **PSX multi-module intelligence report**.  
4. **Verified financial facts** for SYS and Tier A Trust should continue to flow from Mid-2 cleaned/metrics artefacts; Causes/CCAI remain freeze-adapted — never from Mid-1 sample.  
5. **Unified company/period selection** should be a shared platform concept (registry-driven) with deep links into each UI.  
6. **Shared metric dictionary** already started in `metrics_dictionary.py` — extend carefully; never collapse CCAI peer D/E into Mid-2 D/E.  
7. **Original Mid-1/Mid-2 narrative** = prose over prepared facts; **dossier** = structured multi-perspective intelligence with synthesis — complementary, not duplicates.  
8. **Evidence IDs** should remain first-class in any future narrative layer (as Mid-2/Mid-1 already attempt).  
9. **Fraud module** stays independent; dossier continues `not_integrated` unless a deliberate investigation link is designed.  
10. **Coverage honesty** (already partially done): unavailable modules must never look like empty successful runs.

### Suggested future milestones (proposal only)

1. Labeling & IA: rename/clarify “Generate report” vs “View gold report” vs “Dossier”.  
2. Shared registry deep-linking across UIs.  
3. Optional “narrative section” in dossier that cites FindingEnvelopes only (no new research).  
4. Metric dictionary expansion + UI warnings for incompatible definitions.  
5. Deprecate or quarantine POC from demo scripts if still confusing.

---

## 12. Suggested implementation milestones

| Milestone | Goal |
|---|---|
| A | Demo script + UI labels clarifying Mid-1 sample vs Mid-2 SYS gold vs dossier |
| B | Cross-app company deep links via platform registry |
| C | Dossier narrative appendix grounded only in FindingEnvelope |
| D | Metric-compatibility warnings in Mid-2/CCAI UIs |
| E | CI check that Mid-1 cannot be called with Tier A tickers (already 422) documented in evaluator guide |

---

## Appendix — Key file index

| Path | Role |
|---|---|
| `report_generator.py` | Legacy POC writer |
| `data/sample_data.py` | Fictional POC data |
| `finsight_mid1part/src/writer.py` | Mid-1 writer |
| `app.py` (`api_mid1_generate`) | Mid-1 generate API |
| `FinSight Final iteration/report_generation/` | Mid-2 writer agents |
| `FinSight Final iteration/data/reports/generated/SYS_FY2025_report.*` | Mid-2 gold narrative |
| `mid2_web.py` | Mid-2 gold loader |
| `scripts/platform_kernel/dossier/` | Dossier assemble/synthesis/projections |
| `scripts/platform_kernel/adapters/*` | Trust/Causes/CCAI adapters |
| `data/platform/company_registry.json` | Kernel registry |

---

*End of audit. All severity judgments are based on confirmed repository behaviour and runtime checks cited above; unresolved external API behaviours (live SEC without credentials) were not exercised.*
