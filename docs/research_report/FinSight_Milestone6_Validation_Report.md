# FinSight Milestone 6 — End-to-End Validation & Deployment Readiness

**Verdict:** COMPLETE (local FYP demonstration readiness)  
**Generated from live Flask test-client + browser checks against running `python app.py`.**

---

## 1. Application inventory

| Feature | Route / entry | Backend | Status | Known issues |
|---|---|---|---|---|
| Landing | `/` → `/mid2` | Flask | OK | Defaults to Mid-2, not dossier (documented) |
| Mid-1 Trust UI | `/mid1`, `/api/mid1/*` | Mid-1 package | OK | Optional LLM/SEC; separate from dossier |
| Mid-2 Trust UI | `/mid2`, `/api/mid2/*` | mid2_web/actions | OK | SYS gold artefacts |
| CCAI research browser | `/ccai`, `/api/ccai/*` | scripts/ccai | OK | Simulated role required on most APIs |
| Causes research browser | `/causes`, `/api/causes/*` | scripts/cause_identification | OK | Simulated role; not production auth |
| Unified dossier UI | `/dossier` | templates + static/dossier | OK after M6 UX fix | Period filter is client-side |
| Dossier API | `/api/dossier/*` | platform_kernel | OK | Read-only adapt of frozen/gold data |
| Report projections | `/api/dossier/<id>/reports/*` | dossier/reports.py | OK | fraud projection explicitly unavailable |
| Evaluation harness | `scripts/evaluation/run_evaluation.py` | Milestone 5 | OK | Research metrics ≠ unit tests |
| Enterprise fraud | `:3000` | enterprise/ | Separate | Not mixed into dossier scores |

**Disconnected / duplicate notes**

- Mid-1 (US sample) vs Mid-2 (SYS) vs dossier Trust lane — related but not identical UIs.
- CCAI/Causes independent SPAs remain available beside dossier synthesis (intentional).
- Legacy root POC revenue inflation remains test-only (README).

---

## 2. End-to-end workflow results

| Workflow | Result |
|---|---|
| A. KOHC | PASS — Causes+CCAI findings, 35 relationships, executive summary, attention list, distinct concepts |
| B. SYS | PASS — Trust findings; Causes/CCAI `not_integrated`; no fabricated peer findings |
| C. Unsupported `NOTREALCO` | PASS — HTTP 404 `unknown_company` with clear message |
| D. Invalid report id | PASS — HTTP 404 `unknown_report` |
| D. Missing role on CCAI/Causes list APIs | PASS — HTTP 400 role required (simulated auth) |
| Determinism | PASS — repeated KOHC finding IDs + relationship counts stable |

---

## 3. Frontend audit

**Browser:** live `/dossier?company=KOHC` and SYS switch on `127.0.0.1:5000`.

| Check | Result |
|---|---|
| Navigation Mid-2 / CCAI / Causes / Dossier | OK after adding Dossier+Causes links on CCAI; Dossier on Causes |
| Company + period + report controls | OK |
| Executive summary / modules / relationships | OK |
| Unavailable vs empty findings | **Fixed in M6** — SYS no longer shows “No CCAI peer findings” as if analysis ran |
| Loading state | Present (“Loading … dossier”) |
| Terminology | Distinguishes Trust / temporal / peer / explanations / limitations |

Targeted UX only — no full redesign.

---

## 4. Backend / API audit

| Case | Status | Notes |
|---|---|---|
| `/api/dossier/KOHC` | 200 | Schema v4 |
| `/api/dossier/SYS` | 200 | Trust-only honesty |
| Unknown company | 404 | Clear error |
| Unknown report | 404 | Lists valid ids |
| SYS cross_company report | 200 + `available:false` | `not_integrated` |
| Read-only research routes | OK | Adapters do not write freezes |
| Company ID whitespace/case | Normalized via `strip().upper()` | Intentional |

Regression tests: `scripts/platform_kernel/tests/test_e2e_workflows.py`.

---

## 5. Security findings

| Topic | Finding |
|---|---|
| Flask `debug` | `False` in `app.py` main |
| Bind host | Default `127.0.0.1` |
| Secrets | Optional `ANTHROPIC_API_KEY` / SEC agent via env; not required for dossier demo |
| Auth on CCAI/Causes | **Simulated role claim** (`?role=` / header) — **not** production login |
| Dossier API | No auth (local demo) — acceptable for localhost FYP; risk if exposed publicly |
| Uploads | `MAX_CONTENT_LENGTH` 32MB |
| CORS | Not broadly opened for dossier |
| Enterprise | Separate `.env`; never commit secrets |

Unresolved: no production auth for dossier; do not advertise as secure multi-user SaaS.

---

## 6. Performance measurements

**Environment:** Windows 10, local Flask test client / `python app.py`, Python 3.10, host `127.0.0.1:5000`.

| Operation | Observed |
|---|---|
| `/api/dossier/companies` | ~9 ms |
| `/api/dossier/SYS` | ~45 ms |
| `/api/dossier/KOHC` (cold-ish) | ~300 ms |
| `/api/dossier/KOHC/reports/consolidated` | ~100 ms |
| `/api/ccai/health?role=analyst` | ~1 s (first load / index warm) |
| UI page `/dossier` | ~6 ms HTML; JS then fetches JSON |

KOHC is slower because Causes+CCAI adapters load frozen CSVs into envelopes + synthesis. Results are **retrieved/adapted**, not live peer recomputation. Budget regression: KOHC &lt; 5 s.

---

## 7. Deployment instructions

See [`DEPLOYMENT.md`](../../DEPLOYMENT.md) and demo quickstart [`DEMO_GUIDE.md`](../../DEMO_GUIDE.md).

Minimum dossier demo:

```bash
pip install -r requirements.txt
python app.py
# http://127.0.0.1:5000/dossier
```

Required datasets on disk: Mid-2 gold, Causes freezes, Phase 14 peer CSV (unchanged).  
No new containers/databases required for Flask dossier demo.

---

## 8. Files changed (Milestone 6)

- `static/dossier/dossier-app.js` — honest unavailable-module rendering
- `templates/dossier/app.html`, `templates/ccai/app.html`, `templates/causes/app.html` — nav + eyebrow
- `app.py` — stale docstring fixes
- `scripts/platform_kernel/tests/test_e2e_workflows.py` — E2E regressions
- `DEMO_GUIDE.md`, this validation report
- Doc pointers in README / kernel doc as needed

---

## 9–10. Tests / freeze verification

Recorded in completion summary (kernel + e2e + Mid-2 + Causes + CCAI + evaluation + freeze verify).  
Frozen corpora not modified; Mid-2 reference stamp restored if pytest rewrote `generated_at`.

---

## 11. Remaining blockers / limitations

- Not production multi-user hardened.
- Simulated RBAC only on research APIs.
- Period filtering is UI-side (API returns full company dossier).
- Enterprise fraud remains a separate process/port.
- No PDF export for dossier.

---

## 12. Demonstration guide

[`DEMO_GUIDE.md`](../../DEMO_GUIDE.md)
