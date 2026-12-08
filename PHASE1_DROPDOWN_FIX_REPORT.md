# FinSight — Phase 1 Dropdown Fix Report

**Status:** PASS  
**Date:** 2026-03-08  
**Related:** `PHASE1_TRUST_ONLY_INTEGRATION_REPORT.md`

---

## Root cause

The Phase 1 registry expansion was correct. `/api/dossier/companies` already returned **17** companies.

The live UI on **port 5000** was served by a **stale Flask process** started before the generalized Mid-2 Trust adapter / Phase 1 catalog fields were loaded into memory (`Debug mode: off` → no auto-reload).

On that stale process:

| Field | Original 9 | Phase 1 Trust-only 8 |
|---|---|---|
| Present in API catalog | yes | yes |
| `mid2_trust_available` | SYS only (legacy gold) | **false** (old adapter could not resolve `data/companies/<T>/<FY>/`) |
| Causes / CCAI lanes | true for Tier A | false |
| `dossier_supported` | **true** (via Causes/CCAI or SYS) | **false** |

The frontend correctly filters:

```js
catalog.filter(c => c.dossier_supported !== false)
```

So the API returned 17, but the dropdown rendered **only the 9** with `dossier_supported !== false`.

This was **not** a hardcoded frontend list of 9, not a wrong endpoint, and not a coverage_class exclusion. It was stale server eligibility flags + the legitimate `dossier_supported` filter.

Port **5055** (newer process with generalized Mid-2) already returned all 17 as supported, confirming the current codebase was fine once loaded.

---

## Fix applied (smallest responsible layers)

1. **Restarted** Flask on ports 5000 and 5055 so they load current `dossier_catalog` + Mid-2 artefact resolution.
2. **Server-render** eligible picker options from `dossier_catalog()` in `app.py` → `templates/dossier/app.html`, so the HTML select matches the canonical catalog on each page request.
3. **Hardened** `static/dossier/dossier-app.js`:
   - Explicitly use `body.catalog.companies` (not raw `body.companies`).
   - Keep filtering on `dossier_supported !== false`.
   - Derive `[Trust-only]` from `coverage_class` (with lane-based fallback).
   - Record `data-catalog-count` for diagnostics.

No research engines, frozen artefacts, FindingEnvelopes, or scoring changes.

---

## Before / after company counts

| Surface | Before (stale :5000) | After (restarted :5000/:5055) |
|---|---|---|
| API catalog rows | 17 | 17 |
| API `dossier_supported=true` | 9 | **17** |
| Rendered `<select>` options | **9** | **17** |
| Trust-only labels on Phase 1 eight | absent / filtered out | **`[Trust-only]`** |

Rendered option list (verified via browser CDP on `http://127.0.0.1:5000/dossier?company=LUCK`):

1. SYS [Trust-only]  
2. FCCL (Trust, Causes, CCAI)  
3. KML (Trust, Causes, CCAI)  
4. KOHC (Trust, Causes, CCAI)  
5. KTML (Trust, Causes, CCAI)  
6. MLCF (Trust, Causes, CCAI)  
7. NCL (Trust, Causes, CCAI)  
8. NML (Trust, Causes, CCAI)  
9. SFL (Trust, Causes, CCAI)  
10. HCAR [Trust-only]  
11. HUBC [Trust-only]  
12. ILP [Trust-only]  
13. INDU [Trust-only]  
14. KAPCO [Trust-only]  
15. LUCK [Trust-only]  
16. PRL [Trust-only]  
17. SEARL [Trust-only]

---

## API response validation

After restart, both ports:

- `catalog.companies` length = **17**
- unsupported list = **[]**
- `coverage_class` ∈ `{trust_only, complete}`
- Phase 1 eight: `dossier_supported=true`, `coverage_class=trust_only`, Trust artefacts available

LUCK smoke load: `ok=true`, 16 findings, `trust_only=true`, Causes/CCAI `not_integrated`.

---

## Actual UI verification

Browser automation against live `http://127.0.0.1:5000/dossier?company=LUCK`:

- Dropdown option count = **17**
- Selected = **LUCK — Lucky Cement Limited [Trust-only]**
- Trust-only labeled IDs = SYS + HCAR, HUBC, ILP, INDU, KAPCO, LUCK, PRL, SEARL
- KOHC remains multi-module label `(Trust, Causes, CCAI)`

---

## Files changed

| File | Change |
|---|---|
| `app.py` | Pass server-rendered picker rows from `dossier_catalog()` |
| `templates/dossier/app.html` | Render all eligible `<option>`s from catalog |
| `static/dossier/dossier-app.js` | Catalog path clarity + Trust-only label fallback + `data-catalog-count` |
| `scripts/platform_kernel/tests/test_phase1_trust_only_integration.py` | API + rendered-dropdown regression tests |
| `PHASE1_DROPDOWN_FIX_REPORT.md` | This report |

---

## Test results

| Suite | Result |
|---|---|
| Prior baseline after Phase 1 | 183/183 |
| New dropdown tests | +2 |
| Full `scripts/platform_kernel/tests` | **185/185** |

New coverage:

1. `/api/dossier/companies` returns 17 supported companies with coverage classes  
2. `/dossier` HTML select contains all 17 IDs, Trust-only labels, no duplicates  
3. JS still binds to `/api/dossier/companies` + `body.catalog`  
4. Existing Phase 1 load/select tests for the 8 companies retained  
5. SYS / KOHC catalog classifications unchanged  

---

## Remaining risks

- **Stale Flask workers** without debug reload can again diverge from on-disk registry/adapter code. Prefer restarting `app.py` after registry or adapter changes, or run with a reloader in local debug.
- Browser HTTP cache of `dossier-app.js` is unlikely to reintroduce the 9-company bug (that was server-side `dossier_supported`), but hard-refresh if labels look stale.
- Do not “fix” future gaps by dropping the `dossier_supported` filter; investigate Mid-2 artefact availability first.

---

## Acceptance

- [x] Dropdown uses canonical dossier catalog  
- [x] All 17 eligible companies visible in rendered UI  
- [x] `[Trust-only]` labels on Phase 1 eight (+ SYS)  
- [x] Selecting LUCK loads correct Trust-only dossier  
- [x] SYS / KOHC behaviour preserved  
- [x] 185/185 tests passing  
- [x] No research-engine / frozen-artefact changes  
