# FinSight Remaining Work Roadmap

**Date:** 2026-12-08  
**Basis:** `FINSIGHT_VISION_ALIGNMENT_AUDIT.md` (investigation only; this file is a plan, not an implementation log)  
**Constraint:** Keep Fraud as an independently runnable Enterprise/Flask investigation module — do **not** force dossier integration.

---

## Guiding principles

1. Prefer **adapters over rewrites** for Mid-2, Causes, and CCAI.  
2. Do not weaken verification/trust rules to improve coverage cosmetics.  
3. Label PRECOMPUTED vs LIVE explicitly in UI until dynamic engines ship.  
4. Do not merge Mid-1 and Mid-2 blindly — different geographies and evidence models.  
5. Expand dossier lanes only when artefacts or live adapters exist — never fabricate findings.

---

## Phase 1 — Core Report Generation

**Goal:** One clear primary PSX report path; Mid-1 remains optional US demo.

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1.1 Document Mid-2 as primary PSX generator; Mid-1 as US demo | High | Docs partial | Evaluator-facing single narrative | `README.md`, `DEPLOYMENT.md`, `DEMO_GUIDE.md` | None | Docs name one primary path; Mid-1 marked optional | Low |
| P1.2 Inventory eligible vs generated vs excluded company-years | High | Data exists | Operator matrix published | `mid2_web.eligible_companies`, `data/companies/`, eligibility registry | None | Matrix matches disk; exclusions reasoned | Low |
| P1.3 Harden on-demand `/api/reports/*` regeneration UX | Medium | Jobs exist | Clear status for ineligible Tier 4; progress honesty | `report_jobs.py`, `pipeline_mid2.py`, Mid-2 UI | Eligibility registry | Analyst can regenerate eligible year; SYS FY2025 protected | Medium |
| P1.4 Decide Streamlit Mid-2 fate (archive vs maintain) | Low | Legacy present | Avoid dual UI confusion | `FinSight Final iteration/app/streamlit_app.py` | P1.1 | Documented as legacy or removed from demo path | Low |
| P1.4b Quarantine root `report_generator.py` POC | High | Present with deliberate inflation | Evaluator confusion / fictional figures | `report_generator.py` (`LEGACY_POC`) | P1.1 | Marked non-demo or excluded from DEMO_GUIDE; never presented as real-company report | Low |
| P1.5 Do **not** unify Mid-1/Mid-2 backends yet | — | Separate by design | Shared abstraction only if needed later | `finsight_mid1part/`, FFI `report_generation/` | Product decision | Written ADR: keep separate | Low |

**What works today:** Mid-2 `pipeline_mid2.py` + writer for eligible Stage B years; Flask `/mid2` viewing; Mid-1 template generate/verify for SEC/FinQA/sample.  
**What is missing:** Single analyst mental model; dossier-linked narrative for non-SYS; optional news.

---

## Phase 2 — Report Trust Integration

**Goal:** Connect existing Mid-2 trust/verification into the dossier beyond SYS **without** inventing data.

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P2.1 Generalize Mid-2 trust adapter to `data/companies/<T>/<P>/` | **Critical** | **Done** (2026-12-08) | — | `adapters/mid2_sys_trust.py`, `dossier/service.py` | Generated Mid-2 bundles | KOHC dossier `mid2_trust=completed_with_findings` | High |
| P2.2 Extend `company_registry.json` lanes `mid2_trust` for Mid-2-eligible firms | High | **Done** for Tier A (+ SYS) | Optional: non–Tier-A Mid-2 firms not yet in dossier registry | `data/platform/company_registry.json` | P2.1 | Tier A `mid2_trust: true` | Medium |
| P2.3 Period-aware dossier trust (`?period=` query) | High | Default FY2025 via `default_trust_period` | API query param not yet wired | `api/routes.py`, adapter | P2.1 | `?period=` selects bundle; invalid period errors | Medium |
| P2.4 Surface SBP/PSX multi-source summary in dossier trust | Medium | Mid-2 UI has it; adapter surfaces Mid-2 independent/PDF coverage fields | Full multi_source status counts not yet in FindingEnvelope summaries | adapter + `mid2_web` | P2.1 | Dossier shows publisher Verified/Mismatch/Basis Mismatch with caveats | Medium |
| P2.5 Keep SYS curated gold path as regression baseline | High | **Done** | — | `tests/test_mid2_adapter.py`, `test_mid2_trust_generalized.py` | P2.1 | SYS still 33 findings / 100% support rates | Medium |

**How to expand beyond SYS safely:** Only enable trust lane when `cleaned`+`claims`+`verification` (and preferably metrics) exist for that ticker/period; mark `integrated_not_run` if missing — never empty “100% trusted”.

---

## Phase 3 — Dynamic CCAI

**Goal:** Move from frozen Phase 14 CSV serving toward on-demand peer anomalies **or** institutionalize freeze refresh.

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3.1 Product labeling: “Precomputed Phase 14” on CCAI + dossier | High | Partial | Always-visible freeze badge | CCAI UI, dossier sections, `reports.py` | None | No screen implies live peer math | Low |
| P3.2 Expand dossier CCAI lane to all Phase 14 anomaly companies (still precomputed) | Medium | Tier A only (8) | Registry + adapter allowlist | `ccai_peer.py` `TIER_A_CCAI`, registry | Freeze file | Dossier can show peer findings for e.g. DGKC if desired | Medium |
| P3.3 Extract Phase 14 detection into callable library | High (for dynamic) | Scripts/offline | Pure functions: peer panel → flags | `scripts/ccai/` phase code, processed builders | Stage B / observation panel | Unit tests reproduce CSV rows for sample cos | High |
| P3.4 Runtime peer anomaly endpoint | High (for dynamic) | NOT_IMPLEMENTED | Live compute path beside CSV | New service + API | P3.3, Stage B | New eligible company gets peer flags without editing CSV | High |
| P3.5 Replace adapter CSV-only read with optional live backend | Medium | PRECOMPUTED | Feature flag LIVE vs FREEZE | `adapt_ccai_peer`, `findings_service` | P3.4 | Freeze mode bit-identical; live mode documented limits | High |

**Already reusable:** Phase 14 methodology, `peer_anomaly_results.csv` schema, CCAI loaders, metric namespacing (D/E non-equivalence), FindingEnvelope mapping.  
**Should not rebuild:** Entire CCAI SPA; eligibility guardrails; Phase 17 exclusion rules.

---

## Phase 4 — Dynamic Temporal Intelligence

**Goal:** Causes algorithms runnable for new companies, or freeze refresh pipeline with clear ops.

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P4.1 Label Causes UI/dossier as frozen Phases 1–6 | High | Partial | Consistent wording | Causes SPA, adapter `COMMON_LIMITATIONS` | None | “Suggested explanation ≠ confirmed cause” visible | Low |
| P4.2 Package Phase 1–6 as batch CLI for one ticker | High | Code exists scattered | One entrypoint `run_causes --ticker X` | `scripts/cause_identification/` | Observation inputs | New ticker artefacts land under `data/cause_identification/` | High |
| P4.3 Wire presentation service to refreshed artefacts | Medium | Presentation reads freeze | Reload/cache clear | Phase 7 `PresentationDataService` | P4.2 | UI shows new company after batch | Medium |
| P4.4 Optional runtime adapt without full Phase 7 UI | Medium | Adapter only | Direct compute → FindingEnvelope | New thin runner + adapter | P4.2 | Dossier causes for company outside today’s 8 | High |
| P4.5 Preserve causation safeguards | Critical | Present | No regression | Phase 5/6 classifiers, adapter | Any dynamic path | `causation_asserted` remains false; tests green | Medium |

**Reusable:** Phase 2 robust stats/anomaly classification; Phase 3–6 explanation stack; presentation API.  
**Do not rebuild:** Claim that explanations are confirmed causes.

---

## Phase 5 — Unified Dossier

**Goal:** One company selection can combine available modules with honest gaps.

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P5.1 Unified company picker spanning Mid-2 ∩ Causes ∩ CCAI capabilities | High | Divergent pickers | Capability matrix in API | `reporting_nav.py`, dossier UI, Mid-2 UI | Registry expansion | Picker shows Trust/Causes/CCAI badges | Medium |
| P5.2 Enable Trust+Causes+CCAI overlap companies | **Critical** | **Done** for KOHC / Tier A | Expand registry beyond Tier A if needed | P2 + registry | P2.1 | KOHC shows all three `completed_with_findings` | High |
| P5.3 Financial health section from Mid-2 narrative/metrics for non-SYS | High | Weak for Tier A | Pull headline metrics into dossier | Adapter summaries, assembler sections | P2.1 | Section not empty when trust integrated | Medium |
| P5.4 Evidence traceability across modules | Medium | Related-family synth exists | Stronger UX for links | `synthesis.py`, dossier UI | Overlap companies | Relationships listed with non-equivalence caveats | Medium |
| P5.5 Unavailable modules remain `not_integrated` / `integrated_not_run` | High | Works | Keep honesty | `assembler.py` | All phases | Never fabricate zero-risk peer findings | Low |
| P5.6 Fraud stays out of dossier scores | High | Works | Keep separate CTA to `/fraud` only | `reports.py` fraud projection | None | Fraud report_id remains unavailable | Low |

---

## Phase 6 — Validation and Deployment

| Task | Priority | Status | Missing functionality | Files / components | Dependencies | Acceptance criteria | Complexity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P6.1 E2E journey test: select Tier A firm → dossier triad (after P5.2) | High | Partial e2e today | Triad assertion | `platform_kernel/tests/` | P5.2 | Automated test for overlap company | Medium |
| P6.2 Regression: verification counts / trust formula unchanged | Critical | Suites exist | Gate in CI | Multi-source tests, Mid-2 tests | Any trust change | Verified rules not loosened | Medium |
| P6.3 Freeze hash / reproducibility checks | High | CCAI has hashes | Causes artefact digests | `scripts/ccai/paths.py`, causes tests | Freeze updates | Documented refresh procedure | Medium |
| P6.4 Performance: independent-coverage cold start | Medium | Slow (~45–70s) | Warmup or precompute | `mid2_web.independent_source_coverage` | None | Demo path <5s warm | Medium |
| P6.5 Evaluator docs: vision vs demo honesty | High | Partial | Align DEMO_GUIDE with this audit | `DEMO_GUIDE.md`, vision audit | This audit | No “live peer analysis” claims | Low |
| P6.6 Deployment boundary localhost + no auth | Medium | Documented | Keep unless productizing | `DEPLOYMENT.md` | Policy | Explicit non-production | Low |

---

## Suggested sequencing

```text
P1.1–P1.2 (clarity)
    → P2.1–P2.3 (Trust into dossier for Mid-2 firms)
        → P5.1–P5.2 (first triad company)
            → P3.1 / P4.1 (honest precomputed labels) in parallel
                → P3.3–P3.4 / P4.2–P4.4 (true dynamic) only if required for thesis claims
                    → P6.* validation
```

Fraud: maintain independently; optional polish (durable history) is **out of band** from dossier phases.

---

## What can be reused vs should not be rebuilt

| Reuse | Do not rebuild |
| --- | --- |
| Mid-2 pipeline, writer, verification, multi_source | A third narrative generator from scratch |
| FindingEnvelope + assembler + synthesis | LLM-only dossier fusion |
| Causes phase algorithms | “Confirmed cause” engine |
| CCAI Phase 14 methodology & loaders | Peer = fraud scoring |
| Fraud engines | Mixing fraud risk into statement trust |
| Platform registry pattern | Silent cross-basis verification |

---

## Complexity rollup

| Phase | Dominant complexity | Blocks vision most? |
| --- | --- | --- |
| 1 Report generation | Low–Medium | Clarity |
| 2 Trust integration | **High** | **Yes** |
| 3 Dynamic CCAI | **High** | Yes for “live peers” claim |
| 4 Dynamic temporal | **High** | Yes for “live causes” claim |
| 5 Unified dossier | Medium–High | **Yes** |
| 6 Validation | Medium | Demo credibility |
