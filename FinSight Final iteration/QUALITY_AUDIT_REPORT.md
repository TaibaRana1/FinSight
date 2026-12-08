# FinSight – Supervisor Review and Final Quality Audit: before / after

Date: 2026-12-08. Scope: targeted fixes to the multi-company Mid-2 work. Nothing was
committed, staged or pushed. Stage B (`corrected_observations.csv`) and the evidence PDFs were
not modified.

## 1. Issues confirmed and corrected

| # | Issue (before) | Evidence | Correction (after) |
|---|---|---|---|
| 1 | **Tier wording conflated two ideas.** "both periods" meant the comparative column inside one annual report, but it read like "the company has two report-years". | Tier definitions in the registry; dropdown showed only `Tier N`. | Registry now has separate fields. `completeness` is `complete_reported`, `complete_with_derived`, `partial` or `insufficient`. `history` is `two_period` or `single_period` (periods *inside* one report). `periods_in_report` lists those periods. `temporal_verification` records `available`, `comparative_source` and `independent_prior_filing`. `eligible_report_years` sits on each company (number of eligible annual reports). Tiers follow mechanically from these fields. Tier 1 = complete_reported + two_period; Tier 2 = complete_with_derived + two_period; Tier 3 = partial or single_period. The same fields drive `/api/companies/eligible`, `/api/mid2/status`, the dropdown and the report header. A test asserts the mapping for every entry. |
| 2 | **SYS reference labelled Tier 1 although TotalLiabilities is computed.** The UI showed it as "reported". | `data/raw/SYS/SYS_annual.json`: TotalLiabilities carries `derivation`/`components` = non-current + current liabilities. | SYS FY2025 is now `complete_with_derived`, Tier 2. TL shows as **derived** with its formula. Trust label: "Verified, with derived inputs". SYS figures and calculations are unchanged; the regression check below confirms this. |
| 3 | **"(independent reference)" was claimed for every claim.** Most claims are not independent. | Per-claim `verification_mode`: in every two-period report, 2 claims use `independent` (prior-year original filing) and 15 use `limited_independence` (same Stage B observation that generated the report). Generation verification is closed-loop (circular). | Header now states the split, e.g. "17/17 supported — 2 against an independent prior-year filing; 15 with limited independence (same filing as the report data)". The generation-only state says "circular, not independent". KPI and section titles changed from "Independent" to "Reference". |
| 4 | **Verification methodology not separated.** | — | New **Verification levels** panel and `verification_levels` in the bundle. **1. Source:** each reported input graded against its cited PDF page, plus unit stated-vs-used. **2. Calculation:** every ratio and growth figure is recomputed independently from the cleaned inputs and compared with the stored metric. Results are `match`, `mismatch` or `not_computable`. **3. Claim:** counts by mode, each with a plain-language description of what it does and does not prove. |
| 5 | **PDF "100% text match" overstated.** It only proved the digits occur somewhere on the page; its fallback ignored spaces and commas, so it could match inside a longer number. | New strict audit `data_ingestion/audit_pdf_evidence.py` checks whole-number token, label, label-and-value on one line, statement title, unit and year. | Each observation now carries a `source_check` grade. The header says "figure digits found on cited page", not "text match". Current audit of the 1,445 observations used by eligible reports: **900 strong, 545 moderate, 0 weak, 0 none**. Moderate means label and value are on the page but pypdf split them across lines (table layout). Manual sample (`--sample 12`) across sectors and statement types: values, labels, statements and years matched the pages. |
| 6 | **1000× unit errors in Stage B passed verification.** Verification was circular, so the error was invisible. | Stage B says "million" (`passthrough_frozen`, unvalidated) while the cited page declares "Rupees in thousand". EFERT FY2024 revenue came out as PKR 1.867×10¹⁴. Affected: EFERT FY2024, FFC FY2023, FFC FY2024, NATF FY2024, NATF FY2025 (125 rows). ILP and LUCK (`unknown` remediated to thousand) are consistent. | **Withheld, not corrected.** Flagged rows are written to `data/companies/source_quality_flags.json` (code `source_unit_conflict`); the loader excludes them; Stage B is untouched. The affected company-years drop to Tier 4 with the reason shown. |
| 7 | **BWCL FY2021 ~10× revenue discrepancy.** | Not a unit issue but **extraction truncation**. Stage B has `6,864,324`; page 22 prints "Net turnover 56,864,324 37,128,726". Three more FY2021 values on page 21 are also truncated. | 4 rows flagged `source_value_not_on_page` and withheld. BWCL FY2021 drops to Tier 4: "Revenue unavailable (withheld: printed value '6,864,324' does not occur as a whole figure on cited page 22 …)". BWCL FY2022–FY2025 are unaffected. |
| 8 | **Trust could read 100% / "verified" for weaker reports.** | Trust = claim support × coverage; derived inputs were invisible; no status label. | Kept the documented multiplicative formula (no arbitrary derived penalty). Added `direct_evidence_coverage_pct` and `derived_coverage_pct`, a list of missing/withheld figures and unresolved claims, and a stricter `status_label`. "Fully verified" requires no contradictions, no unresolved claims, no skipped checks, no missing figures and no derived inputs. Single-period and partial reports therefore can't look fully verified because they generated fewer claims; a test asserts this. Skipped checks still lower coverage and never raise trust. |
| 9 | **Outdated "SYS only" descriptions.** | `reporting_nav.py` Mid-2 labels and `mid2_coverage`; dossier link text; `/research` and dashboard copy. | Coverage now comes from the eligibility registry. KOHC FY2025 is now correctly *supported*; NRL, with no eligible years, is not. The SYS reference wording is kept. The Trust adapter is genuinely SYS-only, so that text was left as is. `FFI/app/mid2_data.py` is still used by the Streamlit app and `test_mid2_blocker_fixes.py`, so it was kept. |
| 10 | **`/api/mid2/status` lost `supported_periods`** in the previous change, breaking a milestone-7 test. | KeyError in `test_milestone7_reporting_nav`. | Restored as the periods in the report, plus `eligible_report_years`, `completeness`, `history` and `temporal_verification`. |
| 11 | **pandas test error.** | `FFI/app/mid2_data.py` imports pandas; the system Python has no pandas or pytest. | Environment only, not a code fault. Under real pytest with `FFI/requirements.txt` installed, the test passes. |

### Registry: before → after

| | Tier 1 | Tier 2 | Tier 3 | Tier 4 | Eligible companies |
|---|---|---|---|---|---|
| Before | 25 | 18 | 48 | 32 | 30 / 33 |
| After | 23 | 19 | 43 | 38 | 27 / 33 |

Changes: SYS FY2025 1→2, EFERT FY2024 1→4, BWCL FY2021 3→4, FFC FY2023 3→4, FFC FY2024 3→4,
NATF FY2024 3→4, NATF FY2025 3→4. EFERT, FFC and NATF now have no eligible year. All 84
eligible Stage B company-years were regenerated (84/84). The six stale output folders for the
newly excluded years were moved, not deleted, to the session scratchpad.

## 2. Files changed in this audit

- `FinSight Final iteration/data_ingestion/pdf_evidence.py`: `declared_unit`, `value_token_on_page`.
- `FinSight Final iteration/data_ingestion/stage_b_loader.py`: source-flag exclusion, `effective_unit`, withheld → `inconsistent`.
- `FinSight Final iteration/data_ingestion/build_eligibility.py`: dimensions, `compute_source_flags`, per-observation source grades, SYS Tier 2, new definitions.
- `FinSight Final iteration/data_ingestion/audit_pdf_evidence.py` (new): strict audit and manual sample.
- `mid2_web.py`: `_provenance`, direct/derived coverage, trust label, `verification_levels` (source / calculation / claim), honest status line, extra dropdown fields.
- `app.py`: `/api/mid2/status` fields.
- `static/mid2.js`, `static/mid2.css`, `templates/mid2.html`: dimensions, levels panel, trust label, wording.
- `scripts/platform_kernel/reporting_nav.py`, `static/dossier/dossier-app.js`, `templates/research.html`, `templates/dashboard.html`: coverage text.
- Tests: `FinSight Final iteration/tests/test_multi_company.py` (+9 tests); `scripts/platform_kernel/tests/test_milestone7_reporting_nav.py` (4 assertions that pinned the old SYS-only claims now assert current behaviour, with comments).
- Data (generated): `data/companies/eligibility_registry.json`, `source_quality_flags.json`, `pdf_evidence_audit.json`, regenerated per-company outputs.

Not touched: CCAI, Fraud, DBSCAN, graph, Cause Identification, Mid-1, auth, config, design
system, SYS calculations.

## 3. Tests actually executed

Real pytest 9.2 in a scratch venv (Python 3.12, deps from `requirements.txt` +
`FinSight Final iteration/requirements.txt`; PyMuPDF added for phase15):

| Suite | Result |
|---|---|
| `FinSight Final iteration/tests` (incl. 38 multi-company tests, pandas test) | 93 passed |
| `finsight_mid1part/tests` | 35 passed |
| `scripts/platform_kernel/tests` | 85 passed |
| `scripts/ccai` | 81 passed, 16 subtests |
| `scripts/cause_identification` | 126 passed |
| `scripts/evaluation` | 6 passed |
| `scripts/phase13`/`14`/`15`/`18`/`19` | 8 / 6 / 22 / 8 / 6 passed |
| `test_pipeline.py` | 6 passed |
| SYS regression (fresh `pipeline_mid2.py --skip-pdf-ingest` vs pre-change baseline) | PASS. All baseline values identical; 4 additive keys in `SYS_metrics.json`. |

The CCAI tests rewrite four tracked files under `data/ccai/derived/` with LF line endings (same
content). They were converted back to CRLF; `git status` is identical before and after the test
runs.

**Companies exercised (registry and bundle):**
- SYS: FY2025 Tier 2, 17/17 supported, "Verified, with derived inputs"; FY2023 and FY2024 Tier 3.
- NML: FY2021–FY2025 Tier 1, 17/17 supported. FY2021 is "Partially verified" because no FY2020 original filing exists.
- BWCL: FY2021 Tier 4 (truncation); FY2022–FY2025 Tier 3.
- EFERT: FY2024 Tier 4 (unit conflict).
- FCCL: FY2021 Tier 4; FY2022 Tier 3; FY2023–FY2025 Tier 2.
- Calculation verification: 0 mismatches across all five.

**Evidence availability:** tested with the PDFs present, and with `data.zip` and the PDF folder
missing (paths patched in the test; the real archive was not moved). With them missing,
`locate`, `read_pdf_bytes` and `page_text` all return `None`; nothing crashes.

**Browser (`/mid2`, local Flask):** FCCL FY2025 and SYS FY2025 render the dimensions, three
verification levels, trust label and derived TotalLiabilities. No console errors.

**Live LLM mode: not tested.** No provider credentials are configured (`ANTHROPIC_API_KEY`
unset, no `.env`), and the `anthropic` package is not installed. The writer uses its
documented deterministic fallback (`writer_agent.llm_available()` is False).

## 4. Remaining limitations

- `limited_independence` claims (most current-year claims) confirm transcription, not the
  correctness of the source figure. True independence exists only for prior-year claims that
  have an original prior filing.
- 545 observations grade "moderate" (layout split label and value). 89 pages carry no unit word
  of the kind Stage B recorded. Neither is a contradiction, but neither is fully machine-proven.
- The SYS reference page citations were curated manually and are not machine-audited
  (`not_audited`).
- The 125 unit-conflict rows and 4 truncated rows need remediation upstream in Stage B; until
  then the six affected company-years stay excluded.
- `FFI/app/mid2_data.py` (Streamlit) is still SYS-only by design.
- PyMuPDF is required by `scripts/phase15` tests but not listed in any requirements file.

## 5. FYP demo readiness

Ready for a local demo. Every page and API checked responds. All suites listed above pass. The
UI no longer overstates independence or completeness. Known data problems are shown as
exclusions with reasons rather than hidden. Run with:

```
python app.py   # then open http://localhost:5000/mid2
```
