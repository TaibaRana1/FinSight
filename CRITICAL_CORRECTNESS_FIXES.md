# CRITICAL_CORRECTNESS_FIXES.md

**Phase:** Critical Correctness Audit & Fixes  
**Date:** 2026-12-07  
**Mode:** Verified fixes only — no module merges, no frozen research corpus regeneration

---

## 1. Confirmed critical issues (after independent re-verification)

| # | Issue | Severity | Disposition |
|---|---|---|---|
| C1 | Mid-2 margin / D/E / current-ratio helpers could divide by zero; `calculate_metrics` lacked revenue=0 guards for margins | Critical | **Fixed** |
| C2 | Mid-1 `compute_all` could raise mid-pipeline on zero equity / liabilities / revenue | Critical | **Fixed** |
| C3 | Debt-to-equity definition inconsistently described as “debt” vs total liabilities | High | **Fixed** (documented; formulas already TotalLiabilities/Equity in Mid-1/2/Enterprise SYS) |
| C4 | Enterprise risk treated empty compliance check lists as rawScore 0 with full 20% weight (missing checks looked “clean”) | Critical | **Fixed** |
| C5 | Score / trust labeling confusion (Mid-2 audit KPI, Enterprise Claims empty state, orchestrator summary, overview copy) | High | **Fixed** |
| C6 | CCAI UI said “Live overview/coverage” for frozen corpora | High | **Fixed** |
| C7 | Enterprise DBSCAN copy claimed it “catches fraud” | High | **Fixed** |
| C8 | Legacy root POC (`report_generator.py`) intentional ~8% inflation could be mistaken for live reporting | High | **Fixed** (markers + README; tests preserved) |
| C9 | Peer-anomaly D/E label did not warn panel definition may differ from Mid-2 | Medium | **Fixed** (label/docs only; frozen peer values untouched) |
| C10 | Enterprise SYS snapshot drift | Already guarded | **Verified** (`npm run test:sys-snapshot` PASS); Claims UI already shows stamp |
| C11 | Cause ID impact-vs-cause / simulated RBAC | Already addressed in FYP finalization | **Verified present**; no analytical change |
| C12 | Cross-company peer statistics / frozen CCAI corpora | No live formula bug found in active API path | **Documented**; frozen data preserved |
| C13 | Unify all metric engines into one package | Design | **Deferred** to Phase 2 (integration) |
| C14 | Bridge statement anomalies ↔ Enterprise ledger investigation | Design | **Deferred** to Phase 2 |

---

## 2. Fixes implemented

### C1 — Mid-2 zero denominators
- **Wrong:** `gross_profit_margin` / `net_profit_margin` / `debt_to_equity` / `current_ratio` / `revenue_growth` divided without guarding zero denominators; `calculate_metrics` called margins whenever `rev is not None` (including 0).
- **Change:** Helpers raise `ValueError` on zero denominators; `calculate_metrics` and dual-basis path skip / mark unavailable; revenue growth uses `abs(previous)` and documents the formula.
- **Files:** `FinSight Final iteration/data_processing/metrics.py`
- **Tests:** `FinSight Final iteration/tests/test_metrics_zero_denominators.py`

### C2 — Mid-1 pipeline skips
- **Wrong:** Zero equity/current liabilities/revenue could raise inside `compute_all` during report generation.
- **Change:** Skip emitting ratios when denominators are zero; document TotalLiabilities/Equity definition.
- **Files:** `finsight_mid1part/src/metrics.py`
- **Tests:** `finsight_mid1part/tests/test_metrics.py`

### C3 — D/E definition honesty
- **Wrong:** Enterprise plain language said “cents of debt” while formula is total liabilities/equity.
- **Change:** Plain language + `SYS_FORMULAS.DebtToEquity` note; Mid-2/Mid-1 docstrings; peer explain label.
- **Files:** `enterprise/.../orchestrator.ts`, `sys.ts`, Mid-1/2 metrics, `scripts/peer_anomaly/explain.py`

### C4 — Risk missing-leg renormalization
- **Wrong:** No applicable compliance checks ⇒ complianceRaw 0 with weight 0.20 understated risk.
- **Change:** Empty applicable compliance ⇒ unavailable leg; renormalize active weights (same pattern as unavailable ratios).
- **Files:** `enterprise/src/lib/finsight/engine/risk.ts`, `enterprise/docs/TRUST_SCORES.md`
- **Tests:** `enterprise/scripts/test-risk-scoring.mjs` (new unavailableCompliance case; defaults use mildCompliance)

### C5 — Trust vs risk labels
- Mid-2 external audit KPI: “Trust score” → “Claim support rate”
- Enterprise Claims empty header → “Independent claim support rate”
- Orchestrator summary explicitly “Independent claim support rate … (not fraud risk)”
- Overview: not calibrated fraud probability; missing legs renormalized

### C6 — CCAI frozen wording
- “Live overview/coverage” → read-only / frozen corpus wording in `static/ccai/ccai-app.js`

### C7 — DBSCAN overclaim
- Structured tab: density outliers are investigation leads, not confirmed fraud

### C8 — Legacy POC quarantine
- `LEGACY_POC` / `INTENTIONAL_REVENUE_INFLATION` markers on root modules; README warning; `test_pipeline.py` asserts markers; inflation behaviour preserved for demos

---

## 3. Files changed

- `FinSight Final iteration/data_processing/metrics.py`
- `FinSight Final iteration/tests/test_metrics_zero_denominators.py` *(new)*
- `finsight_mid1part/src/metrics.py`
- `finsight_mid1part/tests/test_metrics.py`
- `report_generator.py`
- `finance_engine.py`
- `test_pipeline.py`
- `README.md`
- `templates/mid2.html`
- `static/ccai/ccai-app.js`
- `scripts/peer_anomaly/explain.py`
- `enterprise/src/lib/finsight/engine/risk.ts`
- `enterprise/src/lib/finsight/engine/orchestrator.ts`
- `enterprise/src/lib/finsight/data/sys.ts`
- `enterprise/src/components/finsight/structured.tsx`
- `enterprise/src/components/finsight/overview.tsx`
- `enterprise/src/components/finsight/claims.tsx`
- `enterprise/scripts/test-risk-scoring.mjs`
- `enterprise/docs/TRUST_SCORES.md`
- `CRITICAL_CORRECTNESS_FIXES.md` *(this file)*

**Not modified:** Cause Identification Phase 1–6 frozen datasets/hashes, CCAI frozen corpora, Mid-2 gold SYS JSON (except code that reads it).

---

## 4. Tests added

- Mid-2 zero-denominator + D/E definition + growth abs(previous)
- Mid-1 compute_all skip + D/E definition
- Legacy POC marker assertions
- Enterprise risk: empty compliance redistribution

---

## 5. Tests executed and results

| Suite | Result |
|---|---|
| `pytest test_pipeline.py` | **6 passed** |
| `pytest finsight_mid1part/tests/test_metrics.py` (+ flask integration) | **18 passed** |
| `pytest "FinSight Final iteration/tests/"` | **55 passed** |
| Cause ID phase1 + phase2 unittest | **25 + 21 OK** |
| Cause ID phase5 / phase6 / phase7 | **28 + 20 + 9 OK** |
| CCAI `test_phase4_frontend` + `test_phase1_guardrails` (from `scripts/`) | **31 OK** |
| `npm run test:risk` | **PASS** (incl. unavailableCompliance) |
| `npm run test:sys-snapshot` | **PASS** |
| `npm run test:ratios-mode` | **PASS** |

Note: collecting root `test_pipeline.py` together with `finsight_mid1part/tests/test_pipeline.py` causes a pytest basename clash (pre-existing); run them separately.

---

## 6. Remaining issues / manual verification

1. **Shared metrics package** across Mid-1/Mid-2/Enterprise/Cause ID still duplicated — intentional deferral (Phase 2).
2. **Peer panel D/E numeric definition** in frozen Phase 6 panels not rewritten; only labeling clarified. Manual check if peer panel debt uses borrowings-only.
3. **Enterprise Claims** remains a static Mid-2 snapshot by design; drift test must stay green after Mid-2 regenerations.
4. **Simulated RBAC** remains demo-only (documented; not production auth).
5. **Optional LLM writers** (Mid-1/Mid-2) can still drift if prompts are ignored — template paths remain the offline ground truth.
6. Manual UI spot-check recommended: `/mid2` audit KPI label, `/ccai` overview copy, Enterprise Claims + Risk tabs.

---

## 7. Issues requiring design decisions (not guessed)

- Whether FinSight should ever compute **interest-bearing D/E** as a separate named metric alongside TotalLiabilities/Equity.
- Whether Enterprise should live-sync Mid-2 JSON instead of embedding `sys.ts` (kept static to preserve standalone Enterprise).
- Consolidated Financial Intelligence Dossier (Phase 2+).

---

## 8. Counts

| Metric | Count |
|---|---|
| Critical/high issues confirmed | **12 tracked** (C1–C12) |
| Fixed in this phase | **9** (C1–C9) |
| Verified already correct / guarded | **2** (C10–C11) |
| Deferred / no safe code change | **3** (C12 partial docs, C13–C14) |
