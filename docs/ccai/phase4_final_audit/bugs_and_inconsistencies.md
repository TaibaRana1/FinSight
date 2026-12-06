# Bugs and Inconsistencies

Audit-only. **No fixes applied.**

## HIGH

### H1 — Company comparison does not enforce industry / peer-sector alignment

- **Where:** `static/ccai/ccai-app.js` `fillCompareResults`  
- **Behaviour:** Allows any 2–4 CCAI tickers; aligns only on shared years/bases. Does **not** check `industry` or `peer_sector`.  
- **Why it matters:** Phase 1 disclosures require peer cells not to mix unrelated industries (`docs/ccai/phase1/research_limitations_disclosure.md`). UI can juxtapose e.g. cement vs technology.  
- **Mitigation present:** Copy warns “research exploration” / small samples; does not invent anomaly scores.  
- **Classification:** HIGH (research-validity UX)

### H2 — Simulated RBAC can be mistaken for real auth

- **Where:** `scripts/ccai/api/auth.py`; `static/ccai/ccai-api.js` sends `X-FinSight-Role`; shell role `<select>`  
- **Behaviour:** Any client can claim `admin|analyst|auditor`. All three roles can read all CCAI GETs.  
- **Disclosure:** Shell text “Demo RBAC claim — not a verified login.” (`templates/ccai/app.html`)  
- **Classification:** HIGH (security posture for anything beyond demo)

### H3 — Phase 14 evidence availability is sparse vs UI “supporting evidence” expectations

- **Where:** Data layer / findings list `evidence_available`  
- **Evidence:** Probe — Phase 13 **313/313** evidence_available; Phase 14 **56/177**; Phase 17 **52/52**.  
- **UI:** Correctly shows `unavailable` pill when false; detail may show empty evidence table.  
- **Risk:** Users may over-trust Phase 14 peer anomalies without noticing many lack evidence rows.  
- **Classification:** HIGH (research presentation), not a frontend wiring bug

## MEDIUM

### M1 — Mid-1 / Mid-2 “Open Enterprise” still hardcodes `http://localhost:3000/`

- **Where:** `templates/mid1.html`, `templates/mid2.html`  
- **Contrast:** CCAI shell uses `FINSIGHT_ENTERPRISE_ORIGIN`; Enterprise uses `NEXT_PUBLIC_CCAI_ORIGIN`.  
- **Classification:** MEDIUM (integration / deploy hygiene; pre-existing pattern, still present after Phase 4)

### M2 — Observations with `analysis_value_pkr=null` and `is_missing=false`

- **Evidence:** Default API page shows ACPL CF rows with `analysis_value_pkr: null`, `is_missing: false`. KOHC revenue CUR/CMP can be non-null.  
- **UI:** `fmtNum` renders **missing** for null — correct anti-zero rule — but does not explain CMP/empty numeric semantics.  
- **Classification:** MEDIUM (data semantics / UX clarity)

### M3 — Comparison observation metric hardcoded to `"revenue"`

- **Where:** `fillCompareResults` `var metric = "revenue"`  
- **Impact:** Not fake data (API returns real revenue rows; 346 revenue observations exist), but users cannot choose metric; empty if no shared revenue row.  
- **Classification:** MEDIUM

### M4 — Frontend automated tests do not exercise browser empty/error paths end-to-end

- **Where:** `scripts/ccai/test_phase4_frontend.py` (Flask HTML + static contract + API regression)  
- **Gap:** No Playwright/Selenium asserting DOM after forced 500/empty filter. Loading/empty strings are contract-checked in JS source only.  
- **Classification:** MEDIUM (test coverage)

### M5 — Stale Flask process / port collision risk on Windows

- **Evidence:** During Phase 4 delivery, two PIDs listened on `:5000`; old process served 404 for `/ccai` until killed. Audit netstat: single listener PID 6812 on `:5000`, Enterprise `:3000` also up.  
- **Classification:** MEDIUM (ops / demo reliability)

## LOW

### L1 — Dead loop in dashboard industry prep

- **Where:** `renderDashboard` iterates `d.company_coverage` with empty body before fetching companies.  
- **Classification:** LOW (code smell)

### L2 — Bar chart uses `counts.* \|\| 0`

- **Where:** Dashboard / company corpus bars  
- **Impact:** If a corpus key were omitted, chart would show 0 rather than “missing”. Live API always returns all three keys today.  
- **Classification:** LOW

### L3 — Dual evidence field shapes (list-in-finding vs `/evidence/<id>`)

- **Finding embed keys:** `pdf_relative_path`, no `pdf_access` / `source_pdf_reference` (`service_boundary.finding_detail`).  
- **Dedicated endpoint:** remaps to `source_pdf_reference`, sets `pdf_access`.  
- **UI:** Accepts either path field.  
- **Classification:** LOW (contract inconsistency)

### L4 — No PDF streaming / viewer

- **By design** Phase 4. References + pages only.  
- **Classification:** LOW / deferred (not a defect vs Phase 4 brief)

## CRITICAL

None identified that break correctness of live KPI display or corrupt frozen research files.
