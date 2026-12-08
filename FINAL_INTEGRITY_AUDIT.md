# FINAL_INTEGRITY_AUDIT.md

**Date:** 2026-12-08  
**Scope:** PROMPT 8 — full FinSight end-to-end integrity & credibility audit  
**Mode:** Audit-and-fix only (no feature redesign, no Stage B / raw dataset changes, no commit/push)  
**Verdict:** FinSight is **suitable for local FYP demonstration** with documented limitations. It is **not** declared production-ready or fully complete as a public multi-user system.

---

## 1. Executive summary

The live platform is a **single Flask application** on `127.0.0.1:5000` (57 registered routes) serving Mid-1, Mid-2, Fraud (`/fraud`), Dossier, CCAI, and Causes. Independent multi-source verification (SBP FSA + PSX DPS) retains conservative rules: Basis Mismatch, Insufficient Evidence for incompatible definitions, FFC year-end override without forced Verify, and the existing trust formula.

Live report-scope independent coverage (85 reports, 1,611 figures) matches the post–gap-analysis baseline:

| Status | Count |
| --- | ---: |
| Verified | 535 |
| Mismatch | 59 |
| Restated | 16 |
| Basis Mismatch | 795 |
| Period Mismatch | 1 |
| Insufficient Evidence | 70 |
| Unavailable | 135 |

**Genuine issues fixed in this audit:** contradictory README/DEPLOYMENT dual-stack narrative; misleading fraud `historyPersisted` / `historyDatabaseAvailable` flags; unbounded/unsafe PDF audit upload handling (size + basename + ingest error surfacing); root `requirements.txt` missing `pypdf`; stale “FFC unmapped” wording in the independent-verification methodology doc.

**Not fixed (documented):** cold `/api/mid2/independent-coverage` cost (~45–70s first compute); in-memory fraud history/audit chain (intentional demo design); simulated RBAC; optional deps (`pandas`, `PyMuPDF`) not installed in this audit interpreter; legacy `enterprise/` tree retained as historical reference.

---

## 2. Complete audit scope

| Area | What was inspected |
| --- | --- |
| Architecture | `app.py` routes; `mid2_web` / `mid2_actions`; `fraud/*`; FFI Mid-2 pipeline; platform kernel; CCAI/Causes adapters |
| Financial correctness | Multi-source engine statuses; ratio/basis rules; FFC override; trust factor; coverage API counts |
| Trust / evidence | Evidence PDF allowlist; independence wording; publisher vs independent distinction; trust aggregation |
| Fraud / anomaly | DBSCAN, graph, agents, risk 70/20/10, cross-validation “confirmed” alerts, ledger isolation, hash chain |
| Persistence / isolation | Demo-error non-mutation of gold claims; ledger ≠ planted claims; in-memory history honesty |
| API / UI | Mid-2/Fraud pages; analyze/history/coverage/eligible/dossier health; empty ledger refusal; PDF traversal |
| Performance | Coverage cold compute; process-local stores |
| Documentation | README, DEPLOYMENT, INDEPENDENT_SOURCE_VERIFICATION |
| Tests | Integrity regressions; multi-source + external verification; Mid-2 core/dual-basis/blockers; kernel; CCAI; evaluation |

**Out of scope by instruction:** redesign, algorithm replacement without evidence, Stage B CSV/PDF edits, raw dataset edits, weakening verification, commit/push.

---

## 3. Issues discovered (by severity)

### Critical
*None confirmed in this pass.*

### High
1. **Documentation contradiction (credibility)** — `README.md` / `DEPLOYMENT.md` mixed Flask-only and dual-stack Next.js:3000 + Prisma narratives. Risk: evaluators follow the wrong stack or over-claim Enterprise persistence.

### Medium
2. **Misleading fraud persistence flags** — `smartAudit.historyPersisted` / `historyDatabaseAvailable` and API `historyPersisted: true` implied durable DB storage while history is process memory only.
3. **PDF audit upload safety gaps** — `audit_report_bytes` wrote `upload_dir / filename` without basename sanitisation, had no explicit size guard beyond Flask `MAX_CONTENT_LENGTH`, and let malformed PDFs raise unhandled ingest exceptions.
4. **Root dependency gap** — Mid-2 external PDF audit / evidence helpers need `pypdf`, but root `requirements.txt` omitted it (listed only under FFI requirements).
5. **Methodology wording drift** — Independent verification doc §2.1 still said FFC was unmapped after the reviewed year-end override landed.

### Low
6. **Cold independent-coverage latency** — first coverage compute over 85 reports ~45–70s (cached thereafter). Honest but slow for demos if cold.
7. **`datetime.utcnow()` deprecation warnings** in fraud engine/security (Python 3.12).
8. **No lock around fraud `_HISTORY` / audit `_CHAIN`** — acceptable for single-demo process; not safe under concurrent writers.
9. **Legacy Streamlit Mid-2 helper** (`mid2_data.py`) imports `pandas`; one blocker test errors when pandas is absent. Flask path does not require pandas.
10. **CCAI `/api/ccai/health` returns 400 without role header** — by design (simulated RBAC); can look like a broken health check if probed bare.

### Informational / by design
- Fraud anomalies/findings are evidence-intensity signals, not confirmed fraud.
- Analysis history and hash chain reset on Flask restart.
- Simulated roles are claimed strings, not authenticated identity.
- Consolidated vs SBP standalone → Basis Mismatch / not Verified.
- Approximate OperatingProfit/EBIT matches → Insufficient Evidence (Verified intentionally lower after gap pass).

---

## 4. Fixes implemented

| Fix | Files |
| --- | --- |
| Reconcile platform docs to Flask-only supported demo; mark `enterprise/` legacy | `README.md`, `DEPLOYMENT.md` |
| Honest history flags + API persistence object (`durable: false`) | `fraud/engine.py`, `fraud/api.py` |
| PDF upload: 32 MiB guard, basename-only write, catch ingest errors | `FinSight Final iteration/external_audit/pipeline.py`, `mid2_actions.py` |
| Declare `pypdf` in root requirements; note optional pandas | `requirements.txt` |
| Correct FFC mapping wording | `FinSight Final iteration/INDEPENDENT_SOURCE_VERIFICATION.md` |
| Regression tests for history honesty, upload size, path strip, evidence traversal | `tests/test_integrity_audit_regressions.py` |

**Not changed:** Stage B sources, raw datasets, multi-source verification thresholds, trust formula, DBSCAN/risk weights, frozen CSV/PDFs.

---

## 5. Tests executed and actual results

### Passed

| Suite | Result |
| --- | --- |
| `tests.test_integrity_audit_regressions` | **4/4 OK** |
| `FinSight Final iteration.tests.test_multi_source_verification` | **31 OK** |
| `FinSight Final iteration.tests.test_external_verification` | **36 OK** (67 total with multi-source above) |
| FFI `run_pytest_style.py` → `test_mid2_core.py` | **12 passed** |
| FFI `test_dual_basis_ratios.py` + `test_metrics_zero_denominators.py` + most of `test_mid2_blocker_fixes.py` | **49 passed** (see one error below) |
| `scripts/platform_kernel/tests` discover | **85 OK** |
| `scripts/evaluation/test_evaluation.py` | **6 OK** |
| `scripts/ccai/test_phase3_api.py` | **15 OK** |
| `scripts/ccai/test_phase1_guardrails` | **14 OK** |
| `scripts/cause_identification/tests/test_eligibility.py` | **11 OK** |
| Manual: fraud planted analyze; ledger empty → 400; ledger claims unavailable; hash-chain verify; evidence traversal blocked; demo-error does not mutate gold claims; CCAI health with role → 200 | **OK** |

### Failed / errored (environment)

| Case | Result | Why |
| --- | --- | --- |
| `test_mid2_blocker_fixes.py::test_ui_helpers_expose_independent_and_unresolved` | **ERROR** | Imports legacy `mid2_data` → `pandas` not installed in this interpreter |
| `finsight_mid1part.tests.test_pipeline` / `test_metrics` via bare unittest | **ImportError** | Modules `import pytest`; pytest not installed (use FFI stub runner pattern or install pytest) |
| Direct `python -m pytest …` | **Could not execute** | `pytest` not installed (project documents stub runner; no new deps added for the audit harness) |

### Could not fully execute / incomplete

| Item | Why |
| --- | --- |
| PyMuPDF / `fitz`-dependent Stage B extraction tests | `PyMuPDF` listed in root requirements but not installed in this audit interpreter |
| Full CCAI `test_phase2_data_layer` in one combined shell | Process hung behind PowerShell piping after evaluation OK; phase1/phase3 CCAI suites did pass separately |
| Next.js / Enterprise frontend build | Not part of supported Flask runtime; intentionally not built |
| Production load / multi-user concurrency soak | Out of scope for local FYP demo; locks not added |

**Verification rules were not weakened to make tests pass.** Independent coverage counts remain Verified **535** (not inflated).

---

## 6. Remaining unresolved issues

1. Cold independent-coverage compute remains expensive (~45–70s); warm path uses `lru_cache` but still deep-copies a large payload.
2. Fraud history + audit trail remain non-durable (documented; optional future SQLite would be a product decision).
3. Simulated RBAC is not authentication — supervisor must accept this for FYP demos.
4. Legacy `enterprise/` tree can still confuse readers who ignore README/DEPLOYMENT.
5. Optional `pandas` / `PyMuPDF` installs should be verified on evaluator machines before Streamlit/Phase-15 demos.
6. `_HISTORY` / `_CHAIN` lack concurrency locks (demo-scale only).
7. `datetime.utcnow()` deprecation cleanup deferred (non-functional).

---

## 7. Known limitations

- Local FYP demonstration only — not hardened internet-facing multi-tenant deployment.
- Independent sources are **stored snapshots**; report-time verification does not open the network.
- SBP is standalone (unconsolidated); consolidated AR figures are not Verified against it.
- PSX DPS basis/currency often require SBP agreement; otherwise Insufficient Evidence.
- OperatingProfit vs SBP EBIT is not_directly_comparable → never auto-Verified on close numeric match.
- Fraud “confirmed alerts” mean multi-agent agreement on evidence, **not** proven fraud.
- Mid-1 LLM generation accuracy is not validated as a research claim; template mode is the default trustworthy path.
- Trust scores are module-specific and non-interchangeable.

---

## 8. Security and reliability assessment

| Control | Assessment |
| --- | --- |
| Evidence PDF allowlist + `..` rejection | Working (traversal probes return no bytes / 400) |
| PDF upload size / basename | Fixed; aligned with Flask 32 MiB `MAX_CONTENT_LENGTH` |
| Malformed PDF ingest | Now returns `ok: false` with stage `pdf_ingest` instead of unhandled raise |
| Demo vs ledger isolation | Ledger mode does not attach planted claim verification; empty ledger refused |
| Demo-error | Live re-verify only; gold claims hash unchanged |
| Hash chain | `verify_chain()` valid after append; process-local |
| AuthN/AuthZ | Simulated client-selected role only — **not** production security |
| Secrets | No commitment of secrets in this audit; demo encryption key optional via env |

**Reliability:** Unhandled PDF ingest failures addressed. Coverage API cold latency is the main demo reliability friction. Background job model for Mid-2 report generation exists separately; fraud analyze is request-scoped and synchronous.

---

## 9. Performance findings

| Finding | Severity | Notes |
| --- | --- | --- |
| Independent coverage cold compute | Medium | ~45–70s over 85 reports; cached by file mtime signature afterward |
| Deep-copy of coverage payload each API call | Low | Correctness-preserving; memory proportional to coverage JSON |
| Fraud analyze on planted corpus | Low | Sub-second to few seconds in this environment |
| DBSCAN / graph on small demo ledger | Low | Fine at demo scale; large uploaded ledgers bounded client-side (8 MB / 25k rows) |

No architecture rewrite performed for performance.

---

## 10. Deployment readiness assessment

| Criterion | Status |
| --- | --- |
| Local Flask demo (`pip install -r requirements.txt` + `python app.py`) | **Ready**, with optional deps noted |
| Evaluator Mid-2 verification + independent sources | **Ready** (snapshots on disk; rules conservative) |
| Fraud dual-pipeline demo | **Ready** with honesty labels |
| Public / multi-user / internet-facing | **Not ready** |
| Durable analysis history / real SSO | **Not ready** (by design today) |
| “Fully complete research platform with proven accuracy” | **Not declared** — experimental evidence is partial and limitations apply |

**Supervisor decisions needed**

1. Accept in-memory fraud history/audit for FYP grading, or authorize durable storage work.
2. Whether to archive/remove or clearly quarantine the legacy `enterprise/` tree in the distribution evaluators receive.
3. Whether cold coverage latency needs a precompute/warmup step in the demo script.
4. Whether evaluator VMs must pre-install `pandas` / `PyMuPDF` / `pytest` beyond root requirements for optional suites.
5. Confirm that Verified **535** / Basis Mismatch **795** (lower Verified after definition strictness) is the intended research posture — **yes under current rules; do not reverse without methodology change**.

---

## 11. Follow-up from module audits (same day)

Findings from [Audit fraud/anomaly integrity](b96a7e5e-49ec-49ec-a177-38cd176ceab2), [Audit docs/UI credibility](b8808cd7-982b-4720-8f43-8e0f3114dd1d), and [Audit Flask API security](9cca4e01-8f17-4d9e-8c7b-ea3a5fd595f9) were reviewed after the primary pass. Additional **minimal** fixes applied:

| Follow-up fix | Source finding |
| --- | --- |
| Fraud API no longer escalates missing/invalid role to `admin` | API security M2 |
| Server-side ledger row/doc/body limits (25k / 200 / 100k) | Fraud medium payload bypass |
| Strip `plantedTag` from analyze responses / structured points | Fraud ground-truth leak |
| Mid-2 KPI: “Confirmed by PDF re-read (primary source)” + `pdf_confirmed_claims` field | Docs/UI high-impact mislabel |
| External panel always-visible publisher-agreement disclaimer | Docs/UI Verified overclaim |
| Fraud UI: rule-based wording; reference claim support; multi-agent confirmed labels | Fraud / credibility copy |
| PDF audit `max_pages=60` on web uploads | API security M3 DoS surface |

**Still deferred (supervisor / deploy policy):** real auth on `/api/reports/*`; binding CCAI finding/evidence IDs to company; durable fraud history; archive of legacy `enterprise/`.

---

## Files modified

- `README.md`
- `DEPLOYMENT.md`
- `requirements.txt`
- `fraud/engine.py`
- `fraud/api.py`
- `mid2_actions.py`
- `mid2_web.py`
- `templates/mid2.html`
- `templates/fraud.html`
- `static/fraud/fraud-tabs.js`
- `static/fraud/fraud-tabs2.js`
- `static/fraud/fraud-app.js`
- `FinSight Final iteration/external_audit/pipeline.py`
- `FinSight Final iteration/INDEPENDENT_SOURCE_VERIFICATION.md`
- `tests/test_integrity_audit_regressions.py` *(new)*
- `FINAL_INTEGRITY_AUDIT.md` *(this file)*

## Tests passed / failed (summary)

- **Passed:** integrity regressions **7/7** (including follow-up role/plantedTag/ledger-limit tests); multi-source + external verification 67; Mid-2 core 12; dual-basis/metrics/blocker subset 49; platform kernel 85; evaluation 6; CCAI phase1 14 + phase3 15; causes eligibility 11; manual API/isolation probes.
- **Failed/errored:** 1 Mid-2 blocker UI helper test (missing pandas); mid1 pytest modules not importable without pytest.
- **Not executed:** full pytest CLI; PyMuPDF-dependent extraction suites in this interpreter; Enterprise Next.js build.

## Remaining risks requiring supervisor decisions

Listed in §10. Primary product risk is **credibility**: keep documentation and UI honesty aligned with Flask in-memory demo reality, and do not present anomaly scores or publisher agreement as independent proof.

---

*End of audit. Correctness and transparency were prioritized over coverage inflation or architectural redesign.*
