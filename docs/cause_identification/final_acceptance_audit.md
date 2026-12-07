# Final Acceptance Audit — Automatic Identification of Anomaly Causes

**Audit date:** 2026-12-06  
**Scope:** Phases 1–7 (Phases 1–6 frozen; Phase 7 UI/API)  
**Mode:** Verification only — no code, threshold, CCAI, or frozen-output changes  
**Live URLs audited:** `http://127.0.0.1:5000/causes`, `http://127.0.0.1:5000/api/causes`

---

## 1. Executive summary

The Automatic Identification of Anomaly Causes feature is **functionally ready for academic FYP demonstration**. End-to-end analyst workflows work: company overview → period summary → anomaly explorer → detail (explanation, contributions, relationships, impact, evidence, source paths). API values match frozen Phase 1–6 records on sampled traces (0 field mismatches). Phase 1–6 freezes verify clean. Regressions match the prior baseline (Cause ID 1–6: 117 tests OK including Phase 7’s 9; CCAI: 81 OK).

**Final decision: PASS WITH LIMITATIONS**

| Context | Verdict |
|---|---|
| Academic FYP demonstration | **PASS WITH LIMITATIONS** — core workflows and evidence integrity succeed |
| Production multi-user financial deployment | **Not ready** — simulated RBAC only; no company ACL; no PDF viewer; development Flask server |

Eighth Tier A ticker confirmed from frozen catalogue: **SFL** (Sapphire Fibres Limited).

---

## 2. Application and API availability (Audit A)

| Check | Result |
|---|---|
| Flask process serving `:5000` | PASS (live server running) |
| `GET /causes` | **200** |
| `GET /api/causes/health` | **200** |
| `GET /api/causes/companies` (no role) | **400** (expected) |
| `GET /api/causes/companies?role=analyst` | **200** |
| Static `causes.css` / `causes-api.js` / `causes-app.js` / `style.css` | **200** |
| `GET /mid1`, `/mid2`, `/ccai` | **200** |
| Mid-1 / Mid-2 contain `/causes` nav link | PASS |
| Causes page title + assets referenced | PASS |
| Browser UI loads 8 company cards | PASS |
| Console errors on detail load (KOHC GP) | **None observed** |

No template/static 404s observed for Causes assets during audit.

---

## 3. Company-by-company coverage verification (Audit B)

Frozen catalogue tickers: FCCL, KML, KOHC, KTML, MLCF, NCL, NML, **SFL**.

| Ticker | Basis | Periods | Anomalies (P2/P5/API) | ANOMALOUS P2=API | WATCH P2=API | Expl. P5=API | Impacts P6=API | Contam. | Match |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| FCCL | separate | 2024, 2025 | 5/5/5 | 1=1 | 4=4 | 5=5 | 5=5 | 0 | PASS |
| KML | separate | 2024, 2025 | 13/13/13 | 3=3 | 10=10 | 13=13 | 13=13 | 0 | PASS |
| KOHC | separate | 2024, 2025 | 7/7/7 | 3=3 | 4=4 | 7=7 | 7=7 | 0 | PASS |
| KTML | separate | 2024, 2025 | 11/11/11 | 2=2 | 9=9 | 11=11 | 11=11 | 0 | PASS |
| MLCF | consolidated | 2024, 2025 | 12/12/12 | 3=3 | 9=9 | 12=12 | 12=12 | 0 | PASS |
| NCL | consolidated | **2025 only** | 3/3/3 | 3=3 | 0=0 | 3=3 | 3=3 | 0 | PASS |
| NML | consolidated | 2024, 2025 | 10/10/10 | 3=3 | 7=7 | 10=10 | 10=10 | 0 | PASS |
| SFL | unconsolidated | 2024, 2025 | 11/11/11 | 7=7 | 4=4 | 11=11 | 11=11 | 0 | PASS |

No company-record mixing detected (`contamination=0` for all).

---

## 4. FY2024 and FY2025 verification

| Ticker | FY2024 anomalies (P5=API) | FY2025 anomalies (P5=API) | Notes |
|---|---:|---:|---|
| FCCL | 1=1 | 4=4 | Both years present |
| KML | 8=8 | 5=5 | Both years present |
| KOHC | 3=3 | 4=4 | Both years present |
| KTML | 6=6 | 5=5 | Both years present |
| MLCF | 5=5 | 7=7 | Both years present |
| NCL | 0=0 | 3=3 | **No FY2024 priority anomalies in frozen Phase 2/5** — UI correctly omits FY2024 |
| NML | 4=4 | 6=6 | Both years present |
| SFL | 2=2 | 9=9 | Both years present |

---

## 5. Selected anomaly evidence traceability (Audit C)

API detail compared to frozen Phase 1–6 for five cases spanning ANOMALOUS/WATCH, direct/partial/associative/unsupported, and strong association.

| Case | Class | Phase 3 | Phase 5 | Phase 4 | Phase 6 impact | Value/class mismatches |
|---|---|---|---|---|---|---|
| KOHC FY2025 `gross_profit` | ANOMALOUS | DIRECT_MATHEMATICAL | MATHEMATICALLY_SUPPORTED | none | PROFITABILITY_POSITION_RELIEF | **None** |
| FCCL FY2025 `operating_cash_flow` | ANOMALOUS | NOT_SUPPORTED | UNRESOLVED | 4× UNSUPPORTED | LIQUIDITY_POSITION_RELIEF | **None** |
| FCCL FY2025 `profit_after_tax` | WATCH | PARTIAL_MATHEMATICAL | PARTIALLY_SUPPORTED | UNSUPPORTED | PROFITABILITY_POSITION_RELIEF | **None** (2 contrib rows) |
| KML FY2024 `current_assets` | WATCH | NOT_SUPPORTED | ASSOCIATION_SUPPORTED | STRONG_ASSOCIATION | LIQUIDITY_CASH_FLOW_PRESSURE | **None** |
| FCCL FY2025 `finance_cost` | WATCH | ASSOCIATIVE_ONLY | ASSOCIATION_SUPPORTED | MODERATE_ASSOCIATION | LEVERAGE_EXPOSURE_RELIEF | **None** |

Browser spot-check (KOHC gross profit detail): ANOMALOUS label, MATHEMATICALLY_SUPPORTED narrative, contribution panel, impact panel, source PDF paths present; no JS console errors captured during load.

UI/API preserve Phase 2 classifications; no independent reclassification logic found in Phase 7 frontend (filters pass classification through to API).

---

## 6. WATCH versus ANOMALOUS (Audit D)

| Check | Result |
|---|---|
| Phase 2 ANOMALOUS count | 25 |
| API `classification=ANOMALOUS` | 25; all rows labeled ANOMALOUS |
| Phase 2 WATCH count | 47 |
| API `classification=WATCH` | 47; all rows labeled WATCH |
| Company rollups match Phase 2 | PASS (table above) |
| Detail views preserve class | PASS (traces + browser) |
| Frontend recalculation of class | **Not present** |

---

## 7. Missing PDF and insufficient-evidence (Audit E)

| Check | Result |
|---|---|
| Anomalies with ≥1 frozen PDF path in API source refs | **72 / 72** |
| Fabricated PDF paths | **None observed** (paths match Phase 1/2 `source_reference` when present) |
| UI PDF handling | Paths shown as text; not invented as clickable broken URLs |
| Insufficient-evidence cases (Phase 6) | **1** — `EXP::KML::separate::FY2024::gross_profit` |
| Insufficient UI | Phase 5 `INSUFFICIENT_EVIDENCE`; impact `INSUFFICIENT_EVIDENCE`; severity `NOT_ASSIGNED`; unresolved notes present; no invented causal story |
| Empty evidence fields | Communicated via empty tables / “No component contributions…” style empty states |

---

## 8. RBAC security assessment (Audit F)

| Question | Finding |
|---|---|
| Real authentication? | **No** — simulated role claim via `?role=` or `X-FinSight-Role` |
| Server-side role required? | **Yes** for data endpoints (400 without/invalid role) |
| Health endpoint open? | Yes (by design) |
| Company-level ACL? | **No** — any claimed valid role can read all Tier A companies |
| UI-only restriction? | No — API is directly callable with a claimed role |
| Classification | **Development/demo-only** |

**Not production-ready RBAC.** Disclosure required for FYP: demo claim, not verified identity.

---

## 9. Regression test results (Audit G)

| Suite | Result | Baseline |
|---|---|---|
| Cause ID Phase 1 | 25 OK | included in 1–6 |
| Cause ID Phase 2 | 21 OK | |
| Cause ID Phase 3 | 10 OK | |
| Cause ID Phase 4 | 13 OK | |
| Cause ID Phase 5 | 28 OK | |
| Cause ID Phase 6 | 20 OK | **1–6 total 117 OK** (prior “97 OK” was 1–5; +20 Phase 6) |
| Cause ID Phase 7 E2E | **9 OK** | 9 OK |
| CCAI Phases 1–4/4.1 | **81 OK** | 81 OK |

All suites exited 0. CCAI baseline preserved.

---

## 10. SHA256 freeze verification

Compared live file digests to freeze manifests (no manifest updates performed):

| Phase | Manifest location | Files checked | Mismatches |
|---|---|---:|---|
| 1 | `data/.../phase2/phase1_freeze_manifest.json` | 5 | **0** |
| 2 | `data/.../phase3/phase2_freeze_manifest.json` | 7 | **0** |
| 3 | `data/.../phase4/phase3_freeze_manifest.json` | 7 | **0** |
| 4 | `data/.../phase5/phase4_freeze_manifest.json` | 7 | **0** |
| 5 | `data/.../phase6/phase5_freeze_manifest.json` | 12 | **0** |
| 6 | `data/.../phase7/phase6_freeze_manifest.json` | 9 | **0** |

**Freeze integrity: PASS.**

---

## 11. Issues discovered

### Critical
None.

### High
None for FYP correctness of frozen analytics ↔ UI.

### Medium / disclosure (non-blocking for FYP demo)

| ID | Severity | Issue | Reproduction | Notes |
|---|---|---|---|---|
| A1 | Medium (security) | Simulated RBAC only; any client can claim `analyst` | `GET /api/causes/companies?role=analyst` without login | Expected demo pattern; not production |
| A2 | Low | No company-level authorization | Same as A1 for any Tier A ticker | Disclose in FYP limitations |
| A3 | Low | KML display name is literal `KML` | Open `/causes` company card for KML | Cosmetic; ticker identity correct |
| A4 | Info | NCL has no FY2024 priority anomalies | Company NCL overview shows Periods: 2025 only | Matches frozen Phase 2/5 — not a bug |
| A5 | Info | Phase 6 may still emit a directional impact when Phase 5 is `UNRESOLVED` | FCCL FY2025 OCF: Phase 5 UNRESOLVED, impact `LIQUIDITY_POSITION_RELIEF` | Values consistent; implication is rule-based on metric direction, not a fabricated Phase 5 story |
| A6 | Info | No in-app PDF binary viewer | Source panel shows path text only | By Phase 7 design |
| A7 | Info | CCAI shell does not link to Causes | Open `/ccai` nav | Intentional isolation from CCAI |

No silent fixes applied during this audit.

---

## 12. Final acceptance recommendation

### Decision: **PASS WITH LIMITATIONS**

**For FYP demonstration:** Accept. Analyst can navigate all eight companies, filter ANOMALOUS/WATCH, open anomalies, inspect contributions/relationships/explanations/impacts/evidence, and see insufficient-evidence handled conservatively. Frozen Phase 1–6 digests unchanged; regressions green; CCAI unaffected.

**For production financial operations:** Do **not** accept as-is. Require real authentication/authorization, company ACL, hardened deployment (non-dev server), and explicit product decisions on PDF viewing and impact/UNRESOLVED interaction semantics.

### Distinction

| Bar | Outcome |
|---|---|
| Functional acceptance for academic FYP demo | **PASS WITH LIMITATIONS** |
| Production readiness for real multi-user financial data | **FAIL / not ready** |

---

*Audit supporting machine results retained at `data/cause_identification/phase7/_audit_results.json` (read-only verification artifact; no Phase 1–6 files modified).*
