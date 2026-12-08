# FinSight Vision Alignment Audit

**Date:** 2026-12-08  
**Mode:** Investigation only — no implementation changes  
**Question answered:** Does FinSight today deliver one integrated Financial Intelligence Platform that generates trustworthy company reports, adds peer-relative intelligence, identifies unusual historical changes, and produces a unified evidence-grounded dossier?

**Short answer:** **No — not as a single coherent product for an arbitrary selected company.**  
FinSight is a **Flask-hosted constellation** of strong research modules with a **partial dossier synthesis layer**. Trust, temporal, and peer intelligence **do not co-exist for the same company**. CCAI and Causes dossier content is **precomputed**. Mid-1 and Mid-2 are **separate report-generation systems**. Fraud is a **working independent investigation app** (correctly not dossier-integrated).

**Realistic completion of the intended unified vision:** approximately **40–50%**.  
**Completion of delivered FYP demo scope (honest research demos + synthesis):** approximately **65–75%**.

---

## 1. Executive summary

| Intended capability | Actual state | Classification |
| --- | --- | --- |
| One analyst workflow → company → year → full dossier | Partially: company picker on `/dossier` over **9 registry companies** with **lane splits** | PARTIALLY_IMPLEMENTED |
| Meaningful financial analysis report | Mid-2 template narrative + verification for PSX; Mid-1 US template/LLM separate | COMPLETE_WITH_LIMITATIONS (paths) / NOT_INTEGRATED (unified) |
| Report Trust Intelligence in dossier | **SYS only** via Mid-2 gold adapter; other Mid-2 companies **not** in dossier | NOT_INTEGRATED (beyond SYS) |
| CCAI peer intelligence | Research UI over frozen Phase 14; dossier Tier A only | PRECOMPUTED_ONLY |
| Temporal anomaly / causes | Research UI over frozen Phases 1–6; dossier Tier A only | PRECOMPUTED_ONLY |
| Unified evidence-grounded dossier | Exists (`schema_version` 4); never Trust+Causes+CCAI on one firm | COMPLETE_WITH_LIMITATIONS |
| Fraud investigation | Independent Flask `/fraud`; live engines; in-memory history | COMPLETE_WITH_LIMITATIONS |
| Dynamic analysis for newly selected companies | Mid-2 pipeline can regenerate eligible years; CCAI/Causes **cannot** without re-running research offline | HYBRID / NOT_IMPLEMENTED (dynamic peer/temporal) |

Known statuses from platform tests remain accurate, and were **reconfirmed live** via Flask test client (`GET /api/dossier/<id>`, 2026-12-08):

| Company | mid2_trust | cause_identification | ccai | enterprise_fraud |
| --- | --- | --- | --- | --- |
| SYS | completed_with_findings (**33** findings) | not_integrated (0) | not_integrated (0) | not_integrated |
| KOHC | completed_with_findings (**31** findings, FY2025 Mid-2 bundle) | completed_with_findings | completed_with_findings | not_integrated |
| NML | completed_with_findings (Tier A Mid-2 FY2025 when artefacts exist) | completed_with_findings | completed_with_findings | not_integrated |

**Update (Phase 2 Trust generalization, 2026-12-08):** Mid-2 Trust adapter now resolves `data/companies/<T>/<P>/` (SYS FY2025 still uses curated gold). **First complete triad = KOHC.** Causes/CCAI remain precomputed; Trust remains artefact-adapted (not recomputed).

Evidence: `adapters/mid2_sys_trust.py`, `dossier/service.py`, `tests/test_mid2_trust_generalized.py`, live `/api/dossier/KOHC`.

---

## 2. Intended architecture versus actual architecture

### Intended

```text
Analyst → select company/period → live statements → ratios & narrative
        → live trust verification
        → live temporal anomalies + explanations
        → live peer comparison
        → unified Financial Intelligence Dossier
(+ separate Fraud ledger investigation)
```

### Actual

```text
Flask app.py :5000
├── /mid1          Mid-1 US SEC/FinQA/sample report generate+verify (separate stack)
├── /mid2          Mid-2 PSX Stage B + SYS curated: load gold OR run pipeline_mid2
├── /ccai          CCAI research SPA → frozen Phase 13/14/17 artefacts
├── /causes        Causes research SPA → frozen Phase 1–6 presentation JSON/CSV
├── /dossier       Platform kernel synthesises FindingEnvelopes from adapters
│                    SYS ← mid2_sys_trust (gold files)
│                    Tier A ← cause_identification + ccai_peer (frozen)
└── /fraud         Independent Python fraud engines (demo corpus or CSV ledger)
```

**Gap:** The dossier is a **read-time adapter + synthesis** over **disjoint company lanes**, not a live orchestration of Trust + Temporal + Peer for one selection.

---

## 3. Current system architecture diagram

```text
                         Browser
                            │
              ┌─────────────┴──────────────┐
              ▼                            ▼
        Research UIs                  Dossier UI
   /mid1 /mid2 /ccai /causes          /dossier
              │                            │
              ▼                            ▼
         Module APIs              /api/dossier/<id>
              │                            │
              │                   platform_kernel/
              │                   adapters → FindingEnvelope[]
              │                   assembler + synthesis
              │                            │
    ┌─────────┼──────────┬─────────────────┘
    ▼         ▼          ▼
 Mid-2     Causes      CCAI
 gold /    frozen      Phase 14 CSV
 pipeline  Ph1–6       (is_anomaly=yes)
    │
    └── independent verification (SBP/PSX snapshots) at Mid-2 load time

 Fraud /fraud ── live DBSCAN/graph/agents ── NOT wired to dossier
```

Key packages:

| Path | Role |
| --- | --- |
| `app.py` | Route registration |
| `mid2_web.py` / `mid2_actions.py` / `report_jobs.py` | Mid-2 UI + jobs |
| `FinSight Final iteration/pipeline_mid2.py` | Mid-2 generation orchestrator |
| `finsight_mid1part/` | Mid-1 generate/verify |
| `scripts/ccai/` | CCAI research service |
| `scripts/cause_identification/` | Causes research + Phase 7 presentation |
| `scripts/platform_kernel/` | Dossier kernel |
| `fraud/` | Independent fraud module |
| `data/platform/company_registry.json` | Dossier company lanes (9 firms) |

---

## 4. Actual report-generation architecture

There are **at least three** report-generation families:

| Path | Entry | Output | Backend |
| --- | --- | --- | --- |
| **Mid-2 (primary PSX)** | `pipeline_mid2.py`, `/api/reports/generate`, Mid-2 UI | Narrative TXT + claims + verification under `data/companies/<T>/<P>/` or SYS legacy gold | Stage B observations → metrics → `report_generation/writer.py` → claims → verify (+ multi_source) |
| **Mid-1 (US/demo)** | `/mid1`, `finsight_mid1part` writer | In-memory / Mid-1 store report text | SEC companyfacts / FinQA / sample → template or optional LLM |
| **Legacy Streamlit Mid-2** | `FinSight Final iteration/app/streamlit_app.py` | SYS-oriented Streamlit | Overlaps Mid-2 gold; **not** primary Flask path |
| **Legacy POC** | Root `report_generator.py` (`LEGACY_POC = True`) | Fictional/demo narrative | **Deliberate ~8% revenue inflation fixture** — not real company data |
| **Dossier projections** | `/api/dossier/<id>/reports/<type>` | JSON/HTML views | **Does not generate** financial narratives; projects adapted findings |

**Main production report generator for Pakistan PSX research:** Mid-2 `pipeline_mid2.py` + `report_generation/writer.py`.  
**Main trust/verification viewer:** Flask `/mid2` loading pre-generated bundles (jobs regenerate eligible non-legacy years; SYS FY2025 gold is read-only).  
**Dossier is not a report generator** for statements; it is a **synthesis consumer**.

Mid-2 disk evidence ([Audit Mid-1 Mid-2 report paths](b9a57bfc-d6fb-4f99-9eb5-9e0c4fc6c9f2); `eligibility_registry.json`, `generation_summary.json`):

| Metric | Count |
| --- | ---: |
| Registry company-years (33 companies) | 123 |
| Eligible Tier 1–3 company-years / companies | 85 / 27 |
| Tier split (company-years) | T1=23, T2=19, T3=43; Tier 4 unsupported=38 |
| Batch-generated non-legacy bundles | **84** (84/84 succeeded) |
| Legacy SYS FY2025 gold | 1 |

---

## 5. Mid-1 vs Mid-2 vs Legacy POC comparison

| Dimension | Mid-1 | Mid-2 | Legacy Streamlit / POC |
| --- | --- | --- | --- |
| Geography / data | US SEC CIKs (`AAPL`,`MSFT`,`GOOGL`), FinQA, samples | PSX Stage B + SYS curated AR | SYS Mid-2 gold |
| Companies | 3 SEC + FinQA list | **27 eligible** / **85** company-years (84 generated + SYS FY2025 gold); Tier 4 excluded | SYS / fictional POC |
| Generation | `writer.generate_report` template/LLM | `generate_report_bundle` deterministic template (+ optional LLM) | Same Mid-2 artefacts |
| Verification | Mid-1 evidence store claim support | Stage B + PDF re-read + independent SBP/PSX | Same |
| Dossier | **Not connected** | SYS gold only via adapter | Not connected |
| Shared backend? | **No** shared pipeline with Mid-2 | Independent FFI tree | Uses Mid-2 data |

They are **separate implementations** with similar *ideas* (evidence-linked narrative + verify), not one shared reporting architecture.

---

## 6. Financial Health & Trust audit

| Expected | Actual | Class |
| --- | --- | --- |
| Statement extraction | Stage B + PDF tools in FFI; Mid-1 SEC/FinQA | COMPLETE_WITH_LIMITATIONS |
| IS/BS/CF analysis | Metrics + narrative sections in Mid-2 | COMPLETE_WITH_LIMITATIONS |
| Ratios | Mid-2 metrics; fraud ratios separate | COMPLETE_WITH_LIMITATIONS |
| Historical analysis | Multi-year Stage B / Mid-2 years; Causes history frozen | HYBRID |
| News/announcements | Not a first-class live module in Flask dossier | NOT_IMPLEMENTED / UNVERIFIED as product feature |
| Evidence-backed claims | Mid-1 + Mid-2 | COMPLETE_WITH_LIMITATIONS |
| Multi-source verification | `multi_source.py` SBP+PSX; Mid-2 UI | COMPLETE_WITH_LIMITATIONS |
| Basis / period / definition rules | Implemented; Verified 535 / Basis Mismatch 795 etc. | COMPLETE_WITH_LIMITATIONS |
| Trust scoring | Mid-2 trust + independent factor | COMPLETE_WITH_LIMITATIONS |
| Explainable conclusions | Status reasons + methodology docs | COMPLETE_WITH_LIMITATIONS |
| **Dossier Trust section for eligible Mid-2 companies** | Generalized adapter + Tier A `mid2_trust` lanes | COMPLETE_WITH_LIMITATIONS |

**Why Trust used to be `not_integrated` for non-SYS (resolved Phase 2):**  
Previously `build_company_dossier` only called Trust adapt when `cid == "SYS"`, and the adapter read fixed SYS gold paths. **Now** `adapt_mid2_trust` resolves `data/companies/<T>/<P>/` (SYS FY2025 still uses curated gold), and Tier A registry lanes enable Trust for KOHC and peers when artefacts exist. Unsupported / missing bundles return explicit explainable states — not fabricated scores.

Mid-2 **module works independently** for many companies via `/mid2` and `/api/mid2/bundle`.

---

## 7. CCAI audit

| Question | Finding |
| --- | --- |
| Live retrieval of statements? | **No** at API time — loads frozen corpora / Phase 14 CSV |
| Live peer metrics / anomalies? | **No** in Flask path — `ccai_peer.py` docstring: does not recompute |
| Precomputed Phase 14? | **Yes** — `data/processed/phase14/peer_anomaly_results.csv` (659 rows; **177** `is_anomaly=yes`; **22** companies with anomalies) |
| Mixture? | HYBRID only if counting offline phase scripts separately; **serving path = PRECOMPUTED** |
| New company without prep? | **No** for dossier/canonical findings |
| Integrated into report generation? | **No** — parallel research UI + dossier adapter |
| Selectable in CCAI UI | **33** companies (`test_phase3_api.py`) |
| Dossier-integrated | **8 Tier A** only (`TIER_A_CCAI` in adapter / registry) |

Classification: **PRECOMPUTED_ONLY** (dossier + canonical API findings); research SPA is a **presentation + filter** layer over frozen outputs.

To become LIVE_DYNAMIC would require: peer panel construction from Stage B (or equivalent), statistical detectors from Phase 14 methodology, eligibility gates, and replacing CSV reads in `findings_service` / `adapt_ccai_peer`.

---

## 8. Temporal Anomaly Intelligence audit

| Question | Finding |
| --- | --- |
| Phases implemented as code | Phases 1–7 exist under `scripts/cause_identification/` (change detection → anomalies → contributions → relationships → explanations → interpretations → presentation) |
| Execute at report-generation time? | **No** for dossier/UI — adapter uses `PresentationDataService` on frozen JSON/CSV |
| Frozen artefacts | `data/cause_identification/phase1|2|5|6/...` required by adapter |
| Company coverage in phase2 | **8 tickers:** FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL (442 records) |
| New company? | **No** without offline re-run of phase pipeline |
| Connected to Mid-2 report? | Same PSX universe conceptually; **not** wired into Mid-2 writer; dossier links related-family metrics only when both lanes present (never with SYS trust) |
| Anomaly vs confirmed cause | Adapter limitations state association ≠ causation; `causation_asserted` false |

Classification: algorithms **exist offline**; product path = **PRECOMPUTED_ONLY** presentation/adaptation.

---

## 9. Fraud Investigation audit

| Expected | Actual | Class |
| --- | --- | --- |
| Independent runnable module | Flask `/fraud` + `/api/fraud/*` | COMPLETE_WITH_LIMITATIONS |
| CSV ledger | Client parse + server analyze; XLSX not first-class server path (CSV-focused UI) | COMPLETE_WITH_LIMITATIONS |
| DBSCAN / graph / rules / risk | Live in `fraud/engine.py` | COMPLETE_WITH_LIMITATIONS |
| History | In-memory only | COMPLETE_WITH_LIMITATIONS |
| Not auto “confirmed fraud” | Mostly honest; “multi-agent confirmed” = agent agreement | COMPLETE_WITH_LIMITATIONS |
| Dossier integration | Explicitly `not_integrated` | NOT_INTEGRATED (**by design — not a defect**) |

---

## 10. Financial Intelligence Dossier audit

### Intended 11 sections vs actual

| Intended | Actual section keys (assembler) | Status |
| --- | --- | --- |
| Company profile / period | `company_and_reporting_context`, `company_overview` | Present |
| Executive summary | `executive_summary` | Present (synthesis) |
| Financial health & performance | Partial via trust metrics / causes — **no full IS/BS narrative block for Tier A** | Partial |
| Financial ratios | Trust metrics (SYS); CCAI peer ratios (Tier A) | Partial / split |
| Report trust | `financial_trust_assessment` | SYS only |
| Temporal anomalies | `historical_behaviour_and_anomalies` (name may vary — causes sections) | Tier A |
| Cause identification | Causes findings sections | Tier A |
| Peer comparison | `cross_company_findings` | Tier A |
| Financial risk assessment | Attention findings; **no universal risk score** (documented) | Partial |
| Evidence / sources | Per-finding evidence + methodology sections | Present |
| Missing data / limitations | Limitations section + module_execution honesty | Present |

### Module execution (verified design)

| Company | Trust | Causes | CCAI | Fraud |
| --- | --- | --- | --- | --- |
| SYS | completed_with_findings (gold) | not_integrated | not_integrated | not_integrated |
| KOHC (first triad) | completed_with_findings (FY2025 Mid-2 artefacts) | completed_* from freeze | completed_* from Phase 14 | not_integrated |
| Other Tier A (7) | completed_* when Mid-2 FY2025 artefacts exist | completed_* from freeze | completed_* from Phase 14 | not_integrated |
| Other Mid-2 eligible (~19) | **No dossier entry** (registry / freeze scope) | — | CCAI UI may show; not kernel registry | — |

**Integration status:** KOHC is the validated first complete triad (Trust + Temporal + Peer). Other Tier A companies get Trust when Mid-2 FY2025 bundles exist. SYS remains Trust-only. Causes/CCAI inputs are still precomputed freezes.

---

## 11. Dynamic versus precomputed analysis inventory

| Component | Input | Runtime? | Class |
| --- | --- | --- | --- |
| Mid-2 bundle load (`load_bundle`) | On-disk gold/company JSON | Read + assemble + multi_source compare | HYBRID (live verify on stored extracts + snapshots) |
| Mid-2 pipeline regenerate | Stage B + PDFs | Offline/job subprocess | LIVE_DYNAMIC (when invoked) |
| Mid-2 independent coverage API | Snapshots + cleaned | Cached compute | HYBRID |
| Mid-1 generate/verify | Cached SEC/FinQA/sample | Live in request | LIVE_DYNAMIC / DEMO_ONLY |
| CCAI findings API | Phase 14 CSV | Filter/serve | PRECOMPUTED |
| CCAI dossier adapter | Phase 14 CSV | Adapt envelopes | PRECOMPUTED |
| Causes presentation / dossier | Phase 1–6 JSON/CSV | Adapt envelopes | PRECOMPUTED |
| Causes phase scripts | Observations | Offline batch | LIVE_DYNAMIC (offline only) |
| Dossier synthesis | FindingEnvelopes | Live deterministic | HYBRID (live synth / precomputed inputs) |
| Fraud analyze | Demo data or uploaded txs | Live | LIVE_DYNAMIC / DEMO_ONLY |
| Fraud history / audit chain | Process memory | Live ephemeral | DEMO_ONLY persistence |
| News intelligence | — | — | NOT_IMPLEMENTED |
| Universal live peer engine | — | — | NOT_IMPLEMENTED |
| Universal live temporal engine in dossier | — | — | NOT_IMPLEMENTED |

---

## 12. Company-wise data coverage (summary)

See also `FINSIGHT_MODULE_COVERAGE_MATRIX.md`.

| Cohort | Count | Mid-2 report/verify | Dossier Trust | Dossier Causes | Dossier CCAI | CCAI UI | Causes UI |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| SYS | 1 | Yes (curated gold + FY) | Yes | No | No | No | No |
| Tier A | 8 | Yes if eligible Mid-2 | No | Yes (frozen) | Yes (frozen) | Yes | Yes |
| Other Mid-2 eligible | ~18 | Yes (generated years) | No | No | No* | Often yes (33 selectable) | No |
| Phase 14 anomaly cos | 22 | Varies | No | No | Only if Tier A | Yes | No |
| Mid-1 US | 3+ FinQA | Separate | No | No | No | No | No |
| Fraud | N/A (ledger) | N/A | No | No | No | N/A | N/A |

\*Kernel registry excludes them from dossier even if Phase 14 has rows.

Measured:

- Mid-2 eligible companies: **27**; company-year entries: **85**; folders: **30** (EFERT, FFC, NATF not eligible).
- Dossier registry: **9** companies.
- Causes phase2 tickers: **8**.
- Phase 14 companies: **23**; anomaly companies: **22**.

---

## 13. End-to-end user journey results

| Step | Implemented? | Executes? | Connected? | Coverage |
| --- | --- | --- | --- | --- |
| 1 Open FinSight | Yes `/` → Mid-2 | Yes | Yes | — |
| 2 Select company | Mid-2 / dossier / CCAI / Causes pickers **differ** | Yes | **Disconnected pickers** | Different universes |
| 3 Select period | Mid-2 years; dossier periods limited | Yes | Partial | Tier A FY2024/25 focus |
| 4 Retrieve financials | Mid-2 bundle / Stage B | Yes | Mid-2 only | Eligible set |
| 5 Process statements | Pipeline or precomputed | Yes when run | — | Eligible |
| 6 Ratios / performance | Mid-2 metrics | Yes | Not always in dossier | — |
| 7 Trust intelligence | Mid-2 UI strong; dossier SYS only | Yes | **Break for non-SYS dossier** | SYS dossier; 27 Mid-2 UI |
| 8 Temporal intelligence | Causes UI / dossier Tier A | Serve freeze | No live | 8 |
| 9 CCAI peers | CCAI UI / dossier Tier A | Serve freeze | No live | 33 UI / 8 dossier |
| 10 Consolidate dossier | Yes for 9 companies | Yes | Lane-split | Never full triad |
| 11 Inspect evidence | Yes per module | Yes | Yes | — |
| 12 Missing/limitations | Honest module_execution | Yes | Yes | — |

**Break points:** (a) company not in dossier registry; (b) SYS has no peer/temporal; (c) Tier A has no Trust adapter; (d) CCAI/Causes need offline recompute for new firms; (e) Mid-1 isolated from PSX dossier.

---

## 14. Issues and missing functionality

1. No single company path with Trust + Temporal + Peer.  
2. Mid-2 multi-company trust not adapted into dossier.  
3. CCAI/Causes product paths are frozen research browsers.  
4. Three report-generation stacks (Mid-1, Mid-2, Streamlit) without shared architecture.  
5. Dossier “financial health” is not a full regenerated Mid-2 narrative for Tier A.  
6. Financial news not productized.  
7. Fraud correctly separate but persistence non-durable.  
8. Registry (9) ≪ Mid-2 eligible (27) ≪ CCAI selectable (33) — coverage confusion risk.

---

## 15. Severity classification

| ID | Issue | Severity |
| --- | --- | --- |
| V1 | Intended unified dossier triad not achievable for any company | **HIGH** |
| V2 | Report Trust not integrated for non-SYS Mid-2 companies | **HIGH** |
| V3 | CCAI/Causes presented in product UI but PRECOMPUTED-only | **HIGH** (credibility if called “live analysis”) |
| V4 | Multiple disconnected report generators | **MEDIUM** |
| V5 | Dossier company coverage only 9 vs Mid-2 27 | **MEDIUM** |
| V6 | News / full live peer-temporal engines missing | **MEDIUM** / NOT_IMPLEMENTED |
| V7 | Fraud in-memory persistence | **LOW** (demo honesty) |
| V8 | Documentation/UI still need careful “precomputed” labeling in places | **LOW–MEDIUM** |

Misleading-risk note: Calling CCAI/Causes “analysis” without “precomputed research freeze” would be a **credibility** issue even when numbers are real frozen research outputs.

---

## 16. Deployment and research readiness

| Use case | Ready? |
| --- | --- |
| Local FYP demo of Mid-2 verification + independent sources | **Yes** |
| Local demo of dossier synthesis (SYS trust **or** Tier A causes+CCAI) | **Yes**, with lane caveats |
| Local fraud ledger investigation demo | **Yes** |
| Claim: “one platform, select any company, live full intelligence dossier” | **No** |
| Public multi-user production | **No** |
| Research reproducibility of freezes | **Yes** (artefacts + hashes in CCAI/causes tests) |

---

## Final vision verdict

**Does the current implementation deliver the intended vision?**  
**Not fully.** It delivers a **credible research demonstration platform** with:

- Operational Mid-2 PSX report generation/verification (+ independent sources),  
- Operational Mid-1 US demo path,  
- Operational independent fraud module,  
- Honest dossier synthesis over **disjoint precomputed/gold lanes**.

It does **not** yet deliver **one** analyst-facing system where selecting a company yields live, complete Trust + Temporal + Peer intelligence in one evidence-grounded dossier.

**Estimated vision completion:** **~55–65%** integrated product vision after Trust generalization (triad exists); **~70–80%** of an honest multi-module FYP demonstration. Dynamic peer/temporal engines and Mid-1↔PSX unification remain open.

**Reuse (do not rebuild):** Mid-2 pipeline & verification; multi_source engine; FindingEnvelope + dossier assembler/synthesis; Causes phase algorithms (offline); CCAI Phase 14 methodology & loaders; fraud engines.  
**Build next:** Dynamic Causes/CCAI **or** clearer freeze-ops labeling; expand Trust testing beyond Tier A; unify company selection UX.

---

*Investigation only. No source or dataset modifications were made for this audit.*
