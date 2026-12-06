# Verified Functionality

## Frontend surfaces — VERIFIED

| Route | Implementation | Evidence |
|---|---|---|
| `/ccai` dashboard | `static/ccai/ccai-app.js` `renderDashboard` | Live KPI text via browser CDP earlier session; Flask `GET /ccai` → 200 |
| `/ccai/companies` | `renderCompanies` | Live table 33 issuers; API `count=33` |
| `/ccai/companies/<ticker>` | `renderCompany` | Calls `CcaiApi.company` + findings |
| `/ccai/findings` | `renderFindings` | Filters/sort/pager wired to query params |
| `/ccai/findings/<id>` | `renderFinding` | Handles `AMBIGUOUS_FINDING_ID` |
| `/ccai/evidence/<id>` | `renderEvidence` | `CcaiApi.evidence` |
| `/ccai/observations` | `renderObservations` | Filters + pager; `fmtNum` → missing not zero |
| `/ccai/compare` | `renderCompare` / `fillCompareResults` | Shared year/basis alignment |
| `/ccai/coverage` | `renderCoverage` | Live coverage summary |
| `/ccai/limitations` | `renderLimitations` | Static Phase 1/2 themes + API keys |

Shell assets: `templates/ccai/app.html`, `static/ccai/ccai.css`, `static/ccai/ccai-api.js`, `static/ccai/ccai-app.js`.

## Eight API endpoints — VERIFIED wired

Client: `static/ccai/ccai-api.js` (`CcaiApi.*`).

| Endpoint | Client method | Called from |
|---|---|---|
| `GET /api/ccai/health` | `health` | Dashboard |
| `GET /api/ccai/coverage` | `coverage` | Dashboard, Coverage, Limitations |
| `GET /api/ccai/companies` | `companies` | Dashboard, Companies, Compare |
| `GET /api/ccai/companies/<ticker>` | `company` | Company detail, Compare |
| `GET /api/ccai/findings` | `findings` | Dashboard, Findings, Company, Compare |
| `GET /api/ccai/findings/<id>` | `finding` | Finding detail |
| `GET /api/ccai/evidence/<id>` | `evidence` | Evidence detail |
| `GET /api/ccai/observations` | `observations` | Observations, Compare |

Audit probe (`app.test_client`, role `analyst`): all return `success: true` with expected corpus totals. POST to `/api/ccai/companies` remains disallowed (Phase 3/4 tests).

## Response-field mappings — VERIFIED (with notes)

| UI field | API field | Status |
|---|---|---|
| Selectable count | `coverage.data.ccai_selectable_count` | VERIFIED |
| Corpus counts | `finding_counts_by_corpus.*` | VERIFIED |
| Observations | `observation_count` | VERIFIED |
| Company years/bases | `available_years`, `available_reporting_bases` | VERIFIED (`routes._company_public`) |
| Finding year/basis | `reporting_year`, `reporting_basis` | VERIFIED (`_finding_public`) |
| Experimental | `experimental` + corpus pill | VERIFIED (P17 all `True`) |
| Evidence PDF (detail endpoint) | `source_pdf_reference` | VERIFIED remap in `routes.evidence_detail` |
| Evidence PDF (embedded in finding) | `pdf_relative_path` | VERIFIED; UI accepts either (`ccai-app.js` finding evidence table) |
| Observation value | `analysis_value_pkr` | VERIFIED; null → **missing** |

## Hardcoded / mock check — VERIFIED clean for KPI data

- No `313` / `177` / `52` / `8154` / `33` literals in `ccai-app.js` / `ccai-api.js` (grep).  
- API may return `reference_expectations` for validation; **UI does not render those as live KPIs**.  
- Comparison hardcodes metric name `"revenue"` (`fillCompareResults`) — not a fake number; see bugs report (**MEDIUM**).

## UX states — VERIFIED partial

| State | Present? | Evidence |
|---|---|---|
| Loading | YES | `setLoading`, compare “Building…” |
| Empty | YES | findings/companies/observations/evidence empty blocks |
| API error | YES | top-level `render()` catch → status + empty panel |
| Ambiguous finding | YES | dedicated branch on `AMBIGUOUS_FINDING_ID` |
| Malformed JSON | YES | `CcaiApi` `INVALID_JSON` |
| Network failure | YES | `NETWORK_ERROR` |
| Partial field absence | WEAK | Missing KPI keys become empty/`0` via `\|\| 0` in bar chart only |

## Filters / sort / pagination — VERIFIED

Findings: ticker, industry, year, basis, corpus, finding_type, severity, experimental, sort_by, sort_order, page — serialized to API (`renderFindings`).  
Observations: ticker, metric, year, basis, page.  
Companies: industry/year/basis/finding_availability via API; name/ticker `q` client-side.

## Experimental labelling — VERIFIED

- Corpus pill `Phase 17 — Experimental` (`CORPUS_LABELS`, `corpusPill`).  
- Data: 52/52 Phase 17 rows `experimental=True`; 0 non-17 rows marked experimental (service probe).
