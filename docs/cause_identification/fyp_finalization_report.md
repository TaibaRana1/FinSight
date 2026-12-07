# FYP Finalization Report — Automatic Identification of Anomaly Causes

**Date:** 2026-12-07  
**Prior acceptance:** PASS WITH LIMITATIONS (`final_acceptance_audit.md`)  
**Mode:** Documentation + minimal UI wording only — no analytical regeneration

---

## 1. Documentation created or updated

| Document | Path | Action |
|---|---|---|
| Feature overview | `docs/cause_identification/feature_overview.md` | Created |
| Methodology | `docs/cause_identification/methodology.md` | Created |
| Evaluation and limitations | `docs/cause_identification/evaluation_and_limitations.md` | Created |
| Demo guide | `docs/cause_identification/demo_guide.md` | Created |
| Doc index | `docs/cause_identification/README.md` | Created |
| This report | `docs/cause_identification/fyp_finalization_report.md` | Created |
| Acceptance audit | `docs/cause_identification/final_acceptance_audit.md` | Left as authoritative record (unchanged analytically) |

Authoritative verification record remains `final_acceptance_audit.md` and `data/cause_identification/phase7/_audit_results.json`.

---

## 2. UI wording changes (presentation only)

| File | Change |
|---|---|
| `templates/causes/app.html` | Banner: Phase 5 explanations are separate from Phase 6 potential impacts; impacts are not confirmed causes; role access is simulated. Role hint: simulated claim — not real authentication or production RBAC. |
| `static/causes/causes-app.js` | Explanation panel: “Evidence-grounded explanation (Phase 5)”. Impact panel: “Potential financial impact” with explicit “Not a confirmed cause” note when Phase 5 is UNRESOLVED / INSUFFICIENT_EVIDENCE. Limitations list: impact ≠ cause; simulated RBAC. |

No Phase 1–6 algorithms, frozen datasets, explanation text in data files, impact classifications, or API JSON field contracts were modified.

---

## 3. Regression results by suite

| Suite | Result |
|---|---|
| Cause ID Phase 1 (`cause_identification/tests`) | **25 OK** |
| Cause ID Phase 2 | **21 OK** |
| Cause ID Phase 3 | **10 OK** |
| Cause ID Phase 4 | **13 OK** |
| Cause ID Phase 5 | **28 OK** |
| Cause ID Phase 6 | **20 OK** |
| Cause ID Phase 7 | **9 OK** |
| CCAI (`ccai.test_phase1_guardrails` … `ccai.test_phase4_frontend`) | **81 OK** |

Cause Identification Phases 1–7 total: **126 OK**. CCAI: **81 OK**. No failures.

---

## 4. SHA256 verification results

Rechecked against existing freeze manifests (no regeneration):

| Upstream freeze | Manifest | Result |
|---|---|---|
| Phase 1 | `data/.../phase2/phase1_freeze_manifest.json` | **PASS** (5 files, 0 mismatches) |
| Phase 2 | `data/.../phase3/phase2_freeze_manifest.json` | **PASS** (7 files, 0 mismatches) |
| Phase 3 | `data/.../phase4/phase3_freeze_manifest.json` | **PASS** (7 files, 0 mismatches) |
| Phase 4 | `data/.../phase5/phase4_freeze_manifest.json` | **PASS** (7 files, 0 mismatches) |
| Phase 5 | `data/.../phase6/phase5_freeze_manifest.json` | **PASS** (12 files, 0 mismatches) |
| Phase 6 | `data/.../phase7/phase6_freeze_manifest.json` | **PASS** (9 files, 0 mismatches) |

**FREEZES: PASS** — no frozen hash drift.

Helper used for this recheck (read-only): `scripts/cause_identification/_verify_finalization.py`.

---

## 5. Confirmation that CCAI was not modified

- `git status` / `git diff` show **no changes** under `scripts/ccai` or `data/ccai`.
- CCAI regression suite: **81 OK**.
- `/ccai` returns **200**.
- Cause Identification remains a separate lane (`/causes`, `/api/causes`).

---

## 6. Page and contract smoke checks

| Check | Result |
|---|---|
| `GET /causes` | **200** |
| `GET /api/causes/health` | **200** |
| `GET /mid1`, `/mid2`, `/ccai` | **200** |
| Banner / RBAC / impact wording present in served HTML/JS | **OK** |
| Analytical outputs / API contracts intentionally unchanged | **Confirmed** (UI copy only; freezes intact) |

---

## 7. Remaining limitations (unchanged scope)

- Associations do not establish causation.
- Phase 6 potential impact is not a confirmed anomaly cause (especially when Phase 5 is UNRESOLVED / INSUFFICIENT_EVIDENCE).
- Access control is a **simulated** request role claim — not production authentication or multi-user RBAC.
- No company ACL; no embedded PDF viewer; development Flask server.
- Tier A research set only (8 companies / 15 metrics); not a production multi-tenant product.
- KML display-name and NCL FY2025-only coverage disclosures from acceptance audit still apply.

---

## 8. Final FYP demo-readiness verdict

**READY FOR FAST-NUCES FYP DEMONSTRATION — WITH LIMITATIONS**

The feature is finalized for demo: documentation pack complete, presentation wording clarifies explanation vs potential impact and simulated RBAC, Phases 1–6 freezes verify, Cause ID and CCAI regressions pass, and CCAI is untouched. Do not expand analytical scope further for the demonstration.
