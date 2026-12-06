# Research Validity Assessment

## Statistical findings ≠ proven fraud — VERIFIED

| Control | Location | Status |
|---|---|---|
| Global banner | `templates/ccai/app.html` `#ccai-banner` | VERIFIED |
| Finding disclaimer | API `_finding_public` + detail payload | VERIFIED |
| Limitations page | `/ccai/limitations` + Phase 1/2 themes | VERIFIED |
| API limitation keys | `scripts/ccai/api/responses.py` `RESEARCH_LIMITATIONS` | VERIFIED |
| Severity framing | Limitations + experimental indicators | VERIFIED (“not fraud probability”) |
| Lane isolation note | Sidebar | VERIFIED (no transaction fraud / Report Trust verdicts) |

No UI label presents CCAI outputs as a fraud verdict system.

## Cross-company comparison rules

| Rule (Phase 4 brief / Phase 1) | UI behaviour | Status |
|---|---|---|
| Align reporting periods | Shared-year intersection | VERIFIED |
| Respect reporting bases | Shared-basis intersection; warn if empty | VERIFIED |
| Respect peer-group / industry | **Not enforced** | **HIGH (H1)** |
| Missing data visible | `fmtNum` / empty states | VERIFIED |
| No invented normalization | Raw `analysis_value_pkr` | VERIFIED |
| Show n / small-sample caution | Copy + selected count | VERIFIED |
| No new detection | Read-only API | VERIFIED |

**Insufficient samples:** Industries with n=1 (food_consumer, pharmaceuticals, oil_gas_marketing, technology) cannot support meaningful peer cells if compared only within industry — compare UI does not block cross-industry picks (**H1**).

**Reporting-basis risk:** Some issuers expose both `separate` and `unconsolidated` (ACPL, GATM, ILP). Compare picks `sharedBases[0]` alphabetically/insertion order — may mix labels users think are equivalent (**related to M3/basis taxonomy**; already disclosed on limitations page).

## Evidence vs explanation — PARTIAL

| Corpus | evidence_available | Implication |
|---|---:|---|
| Phase 13 | 313/313 | Explanation typically linked to evidence rows |
| Phase 14 | 56/177 | Majority lack evidence_available in index — **H3** |
| Phase 17 | 52/52 | Evidence present; still experimental overlay |

Evidence checks remain **not** a visual PDF audit (disclaimer on evidence endpoint + limitations). Phase 4 correctly does not stream PDFs.

Empty explanations in Phase 13: **0** (probe).

## Exclusions / quarantine / experimental distinction — VERIFIED

Coverage page lists exclusions table and quarantine KPI separately; experimental corpus labelled; limitations page states statuses are not interchangeable.
