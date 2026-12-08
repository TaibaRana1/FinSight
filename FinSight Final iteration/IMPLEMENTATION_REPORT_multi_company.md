# FinSight FYP: Multi-Company Financial Intelligence & Report Verification
## Implementation report

Date: 2026-12-08. Everything is local and uncommitted. Nothing was staged, committed or pushed, and no PR was opened.

---

### 1. Summary

`/mid2` is no longer a single pre-generated SYS page. It now works for **any eligible company-year** from Stage B:

* The user picks a company and a financial year from dropdowns driven by the eligibility registry.
* **Generate report** runs the existing Mid-2 pipeline for that ticker and period, unchanged in structure.
* The page then shows a fully company-specific report: figures, ratios, PDF-page evidence, independent verification, temporal checks (only when a comparative year exists), data quality and provenance, and a coverage-adjusted trust score.

Two things are unchanged:

* **SYS FY2025** is still the curated reference report. The regression check against a pre-change baseline passes; the only differences are 4 additive keys.
* **Cross-Company Anomaly Detection (CCAI)**, fraud, DBSCAN, graph, causes, the dossier, nav/design and auth are untouched. Their test suites pass.

### 2. Counts

| | Count |
|---|---|
| Companies in Stage B | 33 |
| Companies with ≥1 eligible year | **30** |
| Company-years assessed | 123 |
| Tier 1 (full) | 25 (24 Stage B + SYS FY2025 curated reference) |
| Tier 2 (derived TL = TA − Equity) | 18 |
| Tier 3 (partial / single year) | 48 |
| Tier 4 (unsupported, excluded) | 32 |
| Eligible company-years (Tier 1–3) | **91** (90 Stage B + SYS FY2025 reference) |
| Reports generated | 90 / 90 succeeded (`data/companies/generation_summary.json`) |
| Claims verified across the 90 reports | 1,353: **1,350 Supported, 0 Contradicted, 3 Unverifiable** |
| PDF evidence text match (registry check) | 100 % of checked observations |

The 3 Unverifiable claims (BWCL FY2022, DGKC FY2023, MLCF FY2022) are revenue-growth claims whose prior-year revenue differs between the original prior-year filing and the current filing's comparative column. The verifier reports both values and refuses to guess a basis. This is intended behaviour.

### 3. Company and year inventory

`T` = tier. Excluded years are Tier 4.

| Ticker | Sector | Eligible years | Excluded years |
|---|---|---|---|
| ACPL | cement | FY2023 (T3) | FY2022, FY2024, FY2025 |
| ANL | textile | FY2021 (T3), FY2022 (T3) | – |
| ATRL | refinery | FY2022–FY2024 (T3) | – |
| BWCL | cement | FY2021–FY2025 (T3) | – |
| CHCC | cement | **none** | FY2021–FY2025 (Revenue/NetIncome unavailable) |
| DGKC | cement | FY2022, FY2023, FY2025 (T2) | FY2021, FY2024 |
| EFERT | fertilizer | FY2024 (T1) | – |
| FATIMA | fertilizer | FY2023–FY2025 (T3) | – |
| FCCL | cement | FY2022 (T3), FY2023–FY2025 (T2) | FY2021 |
| FFC | fertilizer | FY2023, FY2024 (T3) | – |
| FML | textile | FY2025 (T2) | FY2021–FY2024 |
| GATM | textile | FY2023, FY2025 (T3) | FY2021, FY2022, FY2024 |
| HCAR | automobile | FY2023 (T3), FY2024 (T2) | – |
| HUBC | power | FY2024 (T3) | – |
| ILP | textile | FY2021, FY2023, FY2025 (T2), FY2022 (T3) | FY2024 |
| INDU | automobile | FY2024 (T3) | – |
| KAPCO | power | FY2022 (T3), FY2023 (T2) | FY2021, FY2024 |
| KML | textile | FY2022 (T1), FY2021, FY2023–FY2025 (T3) | – |
| KOHC | cement | FY2021–FY2023, FY2025 (T2), FY2024 (T3) | – |
| KTML | textile | FY2021–FY2025 (T1) | – |
| LUCK | cement | FY2021–FY2024 (T3) | FY2025 |
| MLCF | cement | FY2024, FY2025 (T2), FY2021–FY2023 (T3) | – |
| NATF | food | FY2024, FY2025 (T3) | – |
| NCL | textile | FY2021–FY2025 (T1) | – |
| NML | textile | FY2021–FY2025 (T1) | – |
| NRL | refinery | **none** | FY2021–FY2024 (Revenue unavailable) |
| PIOC | cement | FY2022 (T1), FY2023–FY2025 (T3) | FY2021 |
| POWER | cement | FY2022–FY2024 (T3) | FY2025 |
| PRL | refinery | FY2024 (T3) | FY2023 |
| SEARL | pharma | FY2023 (T1), FY2024 (T3) | FY2025 |
| SFL | textile | FY2021–FY2025 (T1) | – |
| SNGP | oil & gas | **none** | FY2023, FY2024 (Revenue unavailable) |
| SYS | technology | FY2025 (curated reference), FY2023, FY2024 (T3, Stage B) | – |

The full machine-readable version, with per-year reasons, evidence observations, page validity and text match, is in `data/companies/eligibility_registry.json`.

### 4. Tier definitions

* **Tier 1 (full):** both periods, all 8 required fields reported (Revenue, CostOfRevenue, GrossProfit, NetIncome, CurrentAssets, CurrentLiabilities, TotalLiabilities, TotalEquity), and the PDF evidence is available and in range.
* **Tier 2 (derived):** complete, but TotalLiabilities is not reported and is derived as `TotalAssets − TotalEquity`.
  * Labelled `provenance: "derived"` with its formula and components.
  * Sanity check: where Stage B reports TL, TA − E = TL in 64 of 64 cases.
* **Tier 3 (partial):** some fields are missing or inconsistent, or there is a single year.
  * Ratios needing a missing input are reported as unavailable, never estimated.
  * Temporal checks run only when a prior period exists.
* **Tier 4 (unsupported):** current-year Revenue or NetIncome is unavailable, or the PDF is missing or the page is out of range.
  * Generation is refused (HTTP 422, or CLI exit code 3).

### 5. Architecture

```
Stage B corrected_observations.csv  (read-only, sha256 recorded in every run manifest)
        │
        ▼
data_ingestion/stage_b_loader.py ── build_company_year(ticker, period)
        │   curated raw JSON per company-year (same schema as the SYS curated file)
        │   + provenance: observation_id, pdf_path, pdf_page, original_value_text, unit scale
        ▼
run_context.py ── RunContext(ticker, period, prior, basis, tier) in a ContextVar
        │   every pipeline module reads labels and paths from the active context
        ▼
pipeline_mid2.py --company T --period P
   clean → validate → metrics → independent reference → writer (multi-agent)
   → claim extraction → generation + independent verification → refine
        │
        ▼
data/companies/<T>/<P>/<T>_<P>_*.json|txt + run_manifest.json  (isolated per company-year)
        │
        ▼
mid2_web.load_bundle(company, period) ── entity/period assertion, provenance, trust
report_jobs.generate()               ── subprocess per run, per-key lock
app.py routes ── /mid2, /api/companies/eligible, /api/reports/generate,
                 /api/mid2/bundle, /api/mid2/status, /api/mid2/demo-error, /api/evidence/pdf
        │
        ▼
templates/mid2.html + static/mid2.js + static/mid2_report.js (data-driven visual report)
```

PDF evidence is read from `data/raw/...` when that file exists on disk. Otherwise it is read **in memory** from `data.zip`. The archive is never extracted or copied, and the app runs without it: the PDF link then returns 404 and nothing else changes. The Stage B CSV and the PDFs are never modified.

### 6. Files created

| File | Purpose |
|---|---|
| `FFI/run_context.py` | RunContext dataclass and ContextVar: company/period labels and all output paths. The SYS context keeps the legacy paths. |
| `FFI/data_ingestion/stage_b_loader.py` | Centralised Stage B loader. Value selection (remediated, then analysed), exclusion of quarantined and failed-crosscheck rows, basis choice, comparatives, prior-filing originals, sign normalisation, derived TL, GP and subtotal consistency checks, conflict withholding. Never falls back to SYS and never uses zero for a blank. |
| `FFI/data_ingestion/pdf_evidence.py` | PDF path allow-listing and normalisation, disk-or-zip in-memory reads, page text cache, value-text matching. |
| `FFI/data_ingestion/build_eligibility.py` | Builds `eligibility_registry.json`: tiers, reasons, per-observation page validity and text match. |
| `FFI/generate_company_reports.py` | Batch generation of every eligible company-year, one subprocess each, writing `generation_summary.json`. |
| `report_jobs.py` (repo root) | Web-triggered single-run generation: per-(ticker, period) lock and subprocess isolation. SYS FY2025 is never regenerated. |
| `FFI/tests/test_multi_company.py` | New unittest suite (29 tests, phased). |
| `FFI/tests/sys_regression.py` | SYS baseline-vs-current tree comparison. |
| `FFI/tests/run_pytest_style.py` | Stdlib runner so the existing pytest-style tests can run without installing pytest. |
| `FFI/data/companies/**` | Generated outputs, registry and generation summary (≈32 MB). |
| `FFI/IMPLEMENTATION_REPORT_multi_company.md` | This report. |

### 7. Files modified

**Pipeline (FFI):**

* `pipeline_mid2.py`:
  * `--company` and `--period` CLI flags; `resolve_context` with registry eligibility checks; `IneligibleCompanyError` maps to exit code 3.
  * The company path builds the curated raw input from Stage B.
  * Writes `run_manifest.json` with `report_type: company_report`, the Stage B sha256, observation IDs and output hashes.
  * The legacy SYS path is unchanged.
* `data_processing/clean.py`, `validate.py`, `metrics.py`:
  * Context-driven periods and paths.
  * Provenance fields carried through.
  * Declared-missing fields become warnings, not errors; current Revenue and NetIncome stay mandatory.
  * Scale-aware GP tolerance.
  * Single-period support.
  * SYS benchmarks apply only to SYS.
  * New `extended_metrics_by_period` (operating margin, ROA, ROE) and `metrics_unavailable`.
* `data_ingestion/reference_store.py`:
  * Context-driven.
  * Per-metric original PDF page.
  * Data-driven dual-basis NetProfitMargin and RevenueGrowth when prior-year inputs differ between filings.
* `report_generation/writer.py` and `agents/{retriever,reasoning,consistency,writer_agent}.py`:
  * All FY literals, entity names and basis wording come from the context and data.
  * Single-year fallbacks; limitations list derived, missing and unavailable figures.
  * Investment-stance wording needs data support.
* `claim_extraction/extract.py`:
  * Context paths.
  * Negative numbers extracted correctly. This fixes a pre-existing bug where "−2.51 %" was read as 2.51.
* `initial_verification/{verify,rules,logical,independent,refine}.py`:
  * Context-driven.
  * Basis checks use the company's basis.
  * Basis-sensitive growth is Unverifiable rather than guessed.
  * Scale-aware tolerances.

**Web layer (repo root):**

* `mid2_web.py`: company-aware `load_bundle(company, period)`, with:
  * a cache keyed by file mtimes;
  * an entity/period assertion (`BundleMismatch` → 409);
  * header, data-quality, extended-metric and coverage-adjusted trust blocks;
  * a `figures` block for the visual report;
  * evidence rows with PDF links;
  * `apply_verification` for demos and `read_evidence_pdf`.
* `mid2_actions.py`:
  * `run_demo_error(action, company, period)` works for any generated company-year.
  * Verification runs under that company's context, with the same claim filter and logical checks as the pipeline.
  * Nothing on disk is written.
* `app.py`:
  * New routes `/api/companies/eligible`, `/api/reports/generate`, `/api/evidence/pdf`.
  * `/api/mid2/bundle` and `/api/mid2/status` take `company` and `period`.
  * `/mid2` builds its context from the registry (shared `reporting_nav` is used unchanged for SYS).
  * The demo route passes company and period.
* `templates/mid2.html`, `static/mid2.js`, `static/mid2.css`:
  * Company and year pickers, Generate and View buttons, status line.
  * Report header, trust panel, extended ratios, data-quality and provenance table, PDF page links.
  * Stale-response guard; URL kept in sync; no SYS-specific static text.
* `static/mid2_report.js`, `static/mid2_report.css`:
  * The visual report is rewritten to be fully data-driven: periods from the bundle, and direction words ("grew", "fell", "narrowed") computed from data.
  * Unavailable figures are shown as unavailable.
  * Single-year reports omit comparisons.
  * Losses are handled.

**Earlier in this session:** `templates/partials/finsight_nav.html`, `templates/dashboard.html` (Financial Dossier label) and `.claude/launch.json`.

**Regenerated data:**
* The SYS outputs under `FFI/data/{claims,metrics,reference,reports,verification,ingestion}` were rerun by the reference pipeline.
* Against the pre-change baseline they are identical apart from timestamps and 4 additive metric keys.
* Against git HEAD they also differ in the growth-formula wording `abs(...)`. That change was already in the committed code; the committed outputs were stale.

**Line counts:** about 2,395 insertions and 544 deletions across 26 tracked source files, compared with HEAD. This includes edits that were already uncommitted before this task. The new files total about 2,120 lines.

### 8. Files intentionally unchanged

* CCAI: `scripts/ccai/**` and `data/ccai/**`.
* Causes, fraud and dossier: `scripts/cause_identification/**`, `scripts/fraud/**`, `scripts/platform_kernel/**`, including `reporting_nav.py`.
* Mid-1: `finsight_mid1part/**`.
* Auth and config.
* The Stage B dataset and all PDFs.

`git status` shows no changes under these paths.

### 9. Pipeline behaviour per company-year

1. **Resolve.** The ticker and period are checked against the registry; Tier 4 or unknown is refused.
2. **Load.** Stage B rows are loaded for (ticker, report year).
   * Current figures come from the current-year rows.
   * The comparative year comes from the same report's comparative column, but only when its label is Y−1.
   * Originals come from the prior-year report, for the independent cross-check.
3. **Normalise.**
   * Value: the remediated PKR value, else the analysed one. A unit of `unknown` means no value.
   * Cost of sales is sign-normalised to `abs()` and flagged.
   * Conflicting duplicates are withheld.
   * A failed GP identity withholds COGS and GP as `inconsistent`.
   * CA > TA or CL > TL withholds the subtotal.
4. **Run.** The existing pipeline runs under the company's RunContext and writes only to `data/companies/<T>/<P>/`.
5. **Record.** The manifest records the Stage B sha256, every observation ID used and output hashes.

### 10. Metrics (Python-computed, formulas stored with every value)

| Metric | Formula |
|---|---|
| Revenue growth | (Revenue_t − Revenue_t−1) / abs(Revenue_t−1) × 100. Only with a comparative year. |
| Gross profit margin | GrossProfit / Revenue × 100 |
| Operating margin | OperatingProfit / Revenue × 100 (when operating profit is reported) |
| Net profit margin | NetIncome / Revenue × 100 |
| Current ratio | CurrentAssets / CurrentLiabilities |
| Debt-to-equity | TotalLiabilities / TotalEquity (labelled when TL is derived) |
| ROA | NetIncome / TotalAssets × 100 |
| ROE | NetIncome / TotalEquity × 100 |

A missing input makes the ratio unavailable, with a reason (`metrics_unavailable`). Zero denominators are refused.

### 11. Verification behaviour

* **Generation verification:** each claim is checked against the same evidence store the writer used.
* **Independent verification:** each claim is checked against a reference store built from the prior-year original filing where Stage B has one. This is labelled per field.
* **Dual basis:** a prior-year figure that differs between the original filing and the restated comparative is verified per basis. A claim without a basis is Unverifiable, not Supported.
* **Temporal:** checks run only when a comparative period exists. Otherwise they are listed under "checks not performed".
* **Rejected cases:**
  * evidence-ID period ≠ claim period;
  * another company's evidence ID;
  * a missing figure (never Supported);
  * a wrong number (Contradicted).

  All four are covered by the fixture tests.

### 12. Trust behaviour

The original claim-support methodology (supported ÷ total claims) is kept. The trust score shown to users multiplies it by **evidence coverage**: required figures available across both periods ÷ 16.

* A missing comparative year counts as 8 unavailable figures.
* Derived figures count as available but are labelled and listed.
* `checks_not_performed` lists every skipped check: temporal checks, growth, independent prior filing, and missing or inconsistent figures.

| Example | Claim support | Coverage | Trust |
|---|---|---|---|
| SYS FY2025 / NML FY2025 | 100 % | 100 % | **100** |
| GATM FY2025 (single year, 2 missing) | 100 % | 37.5 % | **37.5** |

Tested invariant: trust ≤ claim support for every report, and ≤ 50 for every single-year report. So skipping checks can never raise trust.

### 13. Report header (UI)

The header shows:
* company name, ticker and sector;
* financial year and year-end date, with basis;
* the comparison (or "FY only, no comparative year");
* the data source (Stage B corrected observations plus annual-report PDFs, or "curated reference");
* the coverage tier;
* verification status, e.g. "17/17 claims supported (independent reference)";
* evidence coverage, with the PDF text-match rate;
* derived figures and missing or inconsistent figures;
* the checks not performed.

All of it comes from the loaded bundle. No SYS text remains on the page for other companies, and the tests assert that no other company's report mentions "Systems Limited" or a `SYS-` evidence ID.

### 14. Storage isolation

* Outputs go to `data/companies/<TICKER>/<PERIOD>/`, one folder per company-year. Every file name is prefixed `<TICKER>_<PERIOD>_`.
* The manifest stores ticker, period, `report_type: company_report`, the Stage B sha256 and the observation IDs used.
* The web cache key is (ticker, period, mtimes of every file), so no cross-company entries are possible.
* Bundles are checked to belong to the requested entity and period; a mismatch returns 409.
* The live-generation test checks that a run changes no other company's files and no SYS reference files.

### 15. Tests and results

**New tests (unittest):** `python -m unittest "FinSight Final iteration/tests/test_multi_company.py"` → **29 / 29 OK**.

| Phase | What it checks |
|---|---|
| Loader integrity (5) | More than 1,000 reported values round-trip to their exact Stage B row: value, ticker, page, PDF path and original text. Derived TL reconciles. Missing or inconsistent fields are never zero. No company mixing. An unknown ticker is refused. |
| Registry (3) | Tier counts are consistent. Tier 4 is never eligible. Eligible evidence pages are valid. |
| Output isolation (4) | All 90 generated. Entity, period and evidence IDs per company. Manifest Stage B hash is current. No stale SYS text. No growth claims without a comparative year. |
| Verification fixtures (6) | Baseline supported. A wrong number is Contradicted. A wrong period or another company's evidence is not Supported. A missing figure is Unverifiable. The context is restored. Production files are byte-identical afterwards. |
| Web / API (11) | Eligible listing matches the registry. Bundles are company-specific. 400 / 404 / 409 / 422 paths. Generation refuses ineligible requests. SYS is not regenerated. The PDF allowlist blocks traversal (400) and uncited files (403). Demo error is company-aware and leaves files untouched. Header and data-quality contract. Trust invariants. A live generation through the API touches only its own folder. CCAI (with role header), causes, dossier, fraud and mid1 pages respond. |

**SYS regression:** `python tests/sys_regression.py <baseline> .` → **PASS**. All 11 SYS files are identical after normalisation; the only differences are the additive metric keys `current_period`, `prior_period`, `extended_metrics_by_period` and `metrics_unavailable`.

**Existing suites:**

| Suite | Result |
|---|---|
| FFI pytest-style tests (via `tests/run_pytest_style.py`) | 54 passed, **1 error**: `test_ui_helpers_expose_independent_and_unresolved` imports `FFI/app/mid2_data.py`, which needs **pandas**, and pandas is not installed. This is an environment gap in an untouched module. |
| CCAI phases 1, 2, 3, 4.1 and 4 (unittest) | 14 + 24 + 15 + 11 + 17 = **81 OK** |
| Cause identification, all phases (unittest discover) | **126 OK** |
| Evaluation | **6 OK** |
| Mid-1 (pytest-style, via the runner) | **35 passed** |

About the test runner:
* pytest is not installed, and I did not install it.
* `run_pytest_style.py` is a deliberately small stand-in: fixtures, parametrize, skipif, raises, approx, tmp_path and a minimal monkeypatch.
* It is not pytest. A test that needed another pytest feature would show as ERROR, not pass.
* Before counting these results as final, the suites should be confirmed under real pytest.

**Browser checks** (in-app browser, live Flask server):
* SYS reference, NML Tier 1 (revenue fall shown as "▼ 2.5 % less than FY2024"), GATM single year, and FCCL Tier 2 (derived TL, PDF link to p.246).
* Live Generate, and the numeric demo for SYS.
* Four rapid company switches, which landed on the final selection.
* No console errors.

### 16. CCAI and other preserved modules

* No files under `scripts/ccai`, `scripts/cause_identification`, `scripts/fraud`, `scripts/platform_kernel` or `data/ccai` are modified.
* Running the CCAI phase-2 test suite rewrites `data/ccai/derived/*.json` with LF line endings; the content is identical. I restored the original CRLF bytes, and `git status` shows no CCAI changes.
* All 81 CCAI tests pass. The CCAI role guardrail still applies: requests without a role get 400, and requests with `X-FinSight-Role` get 200.

### 17. Limitations, known issues and incomplete work

1. **BWCL FY2021 original revenue** looks about 10× off in Stage B: a likely unit issue in the source dataset. It is not corrected, because figures are never altered. It affects the BWCL FY2022 growth cross-check, which is correctly Unverifiable.
2. **Derived figures count as fully available in coverage.** A stricter variant could weight them below 1. This is a methodology choice, documented in the trust block.
3. **Generation is synchronous.** `/api/reports/generate` waits for the subprocess. That takes about 0.6 s per company-year in template mode, but an LLM-mode run would be slower and would need a background job queue.
4. **LLM writer mode was not exercised.** All runs used the deterministic template writer, the default. The LLM payload and prompt were extended but not tested against a live model.
5. **`refined/` attempt files accumulate** on every regeneration, the same behaviour SYS already had. The 90 company-years take about 32 MB.
6. **`report_type` exists only in the manifest.** There is one company report type, so the path is ticker/period only.
7. **pandas and pytest are not installed.** One existing test can't import its module (see §15). The other pytest-style suites ran through the stand-in runner, not real pytest.
8. **Documented, not modified (unrelated modules):**
   * `scripts/platform_kernel/reporting_nav.py::mid2_coverage` and the dossier still describe Mid-2 as "SYS-only, pre-generated on disk". The dossier's "Mid-2 Reference Report" link therefore advertises SYS only.
   * `FFI/app/mid2_data.py` is a stale pandas-based loader.
   * These should be updated by whoever owns those modules.
9. **Status-code mapping is message-based.** The 400-vs-422 choice for `BundleRequestError` relies on the error text. Separate exception subclasses would be cleaner.
10. **`data.zip` holds the evidence PDFs.** Only SYS PDFs exist on disk, so PDF links serve from the archive in memory. Without the archive, the links return 404 and everything else keeps working.

### 18. How to run and demo

```powershell
# 1. Start the app (from the repository root)
python app.py
# open http://127.0.0.1:5000/mid2

# 2. (Optional) rebuild the eligibility registry from Stage B + PDFs
cd "FinSight Final iteration"
python data_ingestion/build_eligibility.py

# 3. (Optional) regenerate every eligible company-year (~1 min)
python generate_company_reports.py --workers 4

# 4. Generate one company-year from the CLI
python pipeline_mid2.py --company NML --period FY2025

# 5. SYS reference run + regression check against a baseline copy
python pipeline_mid2.py --skip-pdf-ingest
python tests/sys_regression.py <baseline_FFI_dir> .

# 6. Tests
cd ..
python -m unittest "FinSight Final iteration/tests/test_multi_company.py" -v
python "FinSight Final iteration/tests/run_pytest_style.py"
```

**Demo script:**
1. Open `/mid2`. SYS FY2025 loads as the curated reference with trust 100.
2. Pick **NML → FY2025**. The header shows Tier 1 and 16/16 figures. The visual report shows revenue down 2.5 % and profit down 54.9 %, with PDF page tags.
3. Pick **FCCL → FY2025**. Total liabilities are shown as **derived** (TA − Equity) in the header and the data-quality table. Click a page link to open the annual-report PDF at that page.
4. Pick **GATM → FY2025**. It is single-year, so trust is 37.5 % despite 100 % claim support, and the skipped checks are listed.
5. Click **Regenerate report**. The pipeline reruns live, and the status line shows the elapsed time.
6. Go to **Verification Results** and click **Inject wrong number** or **Inject temporal error**. The altered claim turns Contradicted or Unverifiable. **Reset** restores it, and nothing on disk changes.
7. Try `/mid2?company=CHCC&period=FY2025`. It is refused, with the Tier 4 reason.
