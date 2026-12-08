# FinSight – Final Supervisor Review: addendum

Date: 2026-12-08. Follows `QUALITY_AUDIT_REPORT.md` and `IMPLEMENTATION_REPORT_multi_company.md`.
This is a targeted pass. Unchanged:
- financial figures, SYS calculations and the trust formula;
- source-quality exclusions and tiers;
- Stage B `corrected_observations.csv`, the evidence PDFs and `data.zip`.

Nothing was committed, staged, pushed, pulled, reset or discarded.

## 1. Verification and trust terminology

The trust formula is unchanged: claim support × evidence coverage, with no mathematical
defect found. Only the labels and their explanations changed.

| Where | Before | After |
|---|---|---|
| Report trust label (`trust.status_label`) | "Fully verified" / "Verified, with derived inputs" / "Partially verified" | "Fully supported by available evidence" / "… , with derived inputs" / "Partially supported by available evidence" / "Contradictions found" |
| New `trust.independence_label` | — | "Independently verified (every claim …)" only when *every* claim was checked against an independent original filing. Otherwise "Partially verified against independent filings: 2/2 claim(s) independently verified; 15/15 checked against cited evidence (limited-independence verification)", or "Limited-independence verification only …", or "Generation closed-loop check only (circular) …" |
| New `trust.same_source_caveat` (shown under the trust panel) | — | "Limited-independence (same-source) checks … confirm the report is consistent with the cited evidence; they do not independently establish that the original financial figure is correct." |
| Header verification status | "2 against an independent prior-year filing; 15 with limited independence (same filing as the report data)" | "2 independently verified against a prior-year original filing; 15 checked against cited evidence (limited independence: same filing as the report data)" |
| Per-claim Mode column (3 tables) | raw `independent` / `limited_independence` / `generation` | "Independently verified (prior-year original filing)" / "Limited independence (same-source check)" / "Generation closed loop (circular)" |
| Visual report verdict | "Every number checked out" / "Mostly verified, a few need a look" / "Every claim checked out, but …" | "Every figure matches the cited evidence" / "Mostly supported by the cited evidence, …" / "Every claim matches the cited evidence, but some checks could not be run" |
| Visual report pill | "✔ 17 verified" | "✔ 17 supported", plus the independence label and the same-source caveat |
| Trust methodology text | "… prevent the 'Fully verified' label" | Also states that the score measures support by the available evidence, not independent verification |
| `mid2_web.py` docstring, README | "independent verification (primary)" | "reference verification (primary; each claim is `independent` or `limited_independence`)" |

The independent and limited-independence counts are preserved; they come from the same
per-claim `verification_mode`.

**Limitation (unchanged):** in every two-period report, only the 2 prior-year claims are checked against
an independent filing. The other ~15 claims confirm consistency with the cited Stage B
observation, not the correctness of the figure.

## 2. Source-evidence grades in the UI

The Data quality & provenance table's "Text match" column (Yes/No) is replaced by
**Source evidence**:

- **Strong:** figure, line-item label, statement title and year found together, with label
  and figure on one extracted line.
- **Moderate:** figure and label found on the cited page, but PDF text extraction split them
  across lines.
- **Derived:** no single page; the formula is shown.
- **Manually curated (not machine-audited):** SYS FY2025.
- **Not checked:** no source check is recorded for the figure (e.g. an optional field).

Each grade has a tooltip with the full definition (`evidence_grade_text`). Under the grade, a
unit note says one of:
- "Unit confirmed on page (thousand)";
- "Unit not machine-confirmed: full rupees, no thousand/million scale declared on page";
- "Unit not confirmed: no unit declaration detected on page";
- "Unit conflict" (never shown for eligible reports, since conflicting rows are withheld).

The table legend explains the grades and states that not every figure has equally strong
evidence. The Verification-levels panel shows grade counts, `unit_not_confirmed` and
`machine_audited`. The audit results are unchanged: 1,445 observations, 900 strong,
545 moderate, 0 weak, 0 none.

The manual sample (below) found that the unit detector recognises only thousand and million
scale declarations. Pages in full rupees ("Rupees" column headers) therefore always show as
"no unit detected". The UI now labels that case precisely instead of implying a missing
declaration.

## 3. Expanded manual evidence sample (24 observations, actually inspected)

Command:

```
python data_ingestion/audit_pdf_evidence.py --manual-sample 24
```

The output is in `data/companies/pdf_evidence_manual_sample.json`.

**Selection.** The sample is deterministic and stratified, with no randomness. The strata
are:
- grade (strong or moderate);
- statement type;
- whether the page declares a detectable scale.

Within each stratum, rows are taken round-robin across companies.

**Coverage.**
- 12 companies: ANL, ACPL, ATRL, BWCL, DGKC, FML, KML, KOHC, LUCK, NCL, SFL, SYS (FY2023 Stage B).
- 4 sectors: textile, cement, refinery, technology.
- Statement types: financial position and profit or loss, the only types the reports use.
- Grades: 12 strong and 12 moderate.
- Scale: 12 pages declare "thousand"; 12 pages carry no detectable thousand/million declaration (full-rupee statements).
- Metrics: Revenue, CostOfRevenue, OperatingProfit, NetIncome, CurrentAssets, CurrentLiabilities, TotalAssets, TotalLiabilities and TotalEquity.

**Checks performed** for each observation, by reading the extracted page text:
- the printed value occurs as a whole number;
- the page is the expected statement;
- the label (or its position in the statement) matches the metric;
- the value sits in the correct column (current or comparative);
- the page's unit is consistent with the Stage B unit.

**Results.**
- **Strong (12/12) confirmed.** Label and value are on the same line, the first column is the current year, and the unit is consistent (e.g. ACPL "Total liabilities 24,698,754 21,752,743"; DGKC "Revenue 32 62,259,476 49,074,877").
- **Moderate (10/12) confirmed** by position or arithmetic:
  - ACPL, KML, ATRL and KOHC current totals are the subtotal directly after the last current item.
  - In ANL FY2020 net income and operating profit, the comparative value follows the current-year value on the label line.
  - LUCK revenue comes directly after "Revenue / 31.1".
  - BWCL FY2022 revenue/cost: 72,370,531 − 49,377,451 = 22,993,080, the gross profit printed next to them.
  - SYS FY2023 revenue: 53,435,483,177 − 39,778,797,390 = 13,656,685,787.
- **Moderate (2/12) present but not confirmable** from extracted text alone: ANL FY2021 total current assets and BWCL FY2022 total current assets. The value is on the correct statement page, but text extraction separated it from its label and no arithmetic tie-out was available. No contradiction was found. The PDF pages were not viewed visually.
- **Units:** all 12 "thousand" pages declare thousand, matching Stage B. All 12 undetected pages are full-rupee statements: values in full rupees, and "Rupees" column headers where the page head was captured.
- **No sampled observation contradicted its page.**

## 4. SYS evidence disclosure

SYS FY2025 page references come from the curated reference dataset and were not checked by
`audit_pdf_evidence.py`. They now show as **"Manually curated (not machine-audited)"**
(`evidence_grade = manually_curated`). They never receive a strong or moderate grade, and
`verification_levels.source.machine_audited` is false. The note reads "SYS FY2025 page
references were curated manually … not machine-audited … carry no automated strong/moderate
grade". SYS values, calculations and outputs are unchanged: the regression passes.

## 5. PyMuPDF dependency

`PyMuPDF>=1.23` was added to the repository-root `requirements.txt`. That file covers the
root `scripts/` tree, where `phase15`, `psx_extraction` and `phase12a` import `fitz`. It was
not added to `FinSight Final iteration/requirements.txt`, because the FFI pipeline uses
pypdf. No other dependency was changed.

**Clean-environment check.** I created a fresh venv and installed only
`-r requirements.txt -r "FinSight Final iteration/requirements.txt"`. `import fitz` works
(PyMuPDF 2.2), and the Phase 15 tests pass: 22 passed.

PyMuPDF 2.2 warns that the `fitz` import name is deprecated in favour of `import pymupdf`. The
Phase 15 code was not changed, so this is a future-compatibility limitation.

## 6. Legacy Streamlit vs primary Flask interface

- `FinSight Final iteration/app/streamlit_app.py`:
  - module docstring, page title and on-page `st.warning` now say "legacy SYS-only reference interface";
  - the warning points users to Flask `http://127.0.0.1:5000/mid2`.
- `FinSight Final iteration/app/mid2_data.py`: docstring now says it is the legacy SYS-only loader and names `mid2_web.py` as the multi-company loader.
- `README.md`: `/mid2` is described as the primary multi-company Mid-2 UI, and Streamlit as legacy SYS-only.
- Navigation: no Flask page or link points to Streamlit. The research page and dashboard link to `/mid2`.
- The Streamlit app was neither deleted nor refactored.

## 7. Deterministic generation disclosure

`mid2_web` derives `report.generation_mode_label` from the report's own metadata
(`generation_mode`, `llm_available`, `mode_note`). Every current report shows
**"Generation mode: Deterministic template (LLM unavailable)"** in three places:
- the header ("Report writer");
- the report meta line, together with the writer's own note "This is NOT an LLM-generated report";
- the visual report hero.

An LLM label appears only if a report's mode actually records an LLM writer.

The report body still carries the writer's internal line "Generation mode:
multi_agent_deterministic". Changing writer output would alter the SYS reference report and
break the regression baseline, so it was left alone.

**Live LLM generation remains untested.** `ANTHROPIC_API_KEY` is unset, no `.env` exists, and
the `anthropic` package is not installed. The fallback was kept, and no LLM output was mocked.

## 8. Files changed in this pass

| File | Why |
|---|---|
| `mid2_web.py` | Support and independence labels; same-source caveat; `evidence_grade`, `unit_confirmed` and `unit_status` per figure; `manually_curated` SYS grade; source-level `machine_audited` and `unit_not_confirmed`; generation-mode label; docstring. |
| `static/mid2.js` | Source-evidence column, mode labels, independence and caveat display, generation mode in the header and report meta. |
| `static/mid2_report.js` | Verdict and pill wording, independence and generation-mode lines. |
| `static/mid2.css` | Grade badge styles (existing `--hairline` token). |
| `templates/mid2.html` | Column header, legend, "Report writer" header row, independence and caveat elements. |
| `FinSight Final iteration/data_ingestion/audit_pdf_evidence.py` | `--manual-sample N` stratified sample with page excerpts. |
| `FinSight Final iteration/tests/test_multi_company.py` | 2 label assertions updated; 4 new tests (`FinalReviewTests`). |
| `FinSight Final iteration/app/streamlit_app.py`, `app/mid2_data.py` | Legacy SYS-only labelling only (text). |
| `requirements.txt` | `PyMuPDF>=1.23`. |
| `README.md` | Primary vs legacy interface, verification terminology, generation mode, PyMuPDF. |
| `FinSight Final iteration/data/companies/pdf_evidence_audit.json`, `pdf_evidence_manual_sample.json` | Regenerated / new audit outputs. |

## 9. Tests actually executed

All tests ran in a **clean venv** built only from the declared requirements files, plus the
optional `cryptography`.

| Suite | Result |
|---|---|
| `FinSight Final iteration/tests` (Mid-2, multi-company, pandas test) | 97 passed |
| `finsight_mid1part/tests` | 35 passed |
| `scripts/platform_kernel/tests` (incl. milestone-7 reporting/navigation) | 85 passed |
| `scripts/cause_identification` | 126 passed |
| `scripts/evaluation` | 6 passed |
| `scripts/phase13` / `14` / `15` / `18` / `19` | 8 / 6 / 22 / 8 / 6 passed |
| `test_pipeline.py` | 6 passed |
| `scripts/ccai` | 81 passed, 16 subtests (these tests rewrite 4 tracked files in `data/ccai/derived/` with LF line endings and identical content; converted back to CRLF afterwards) |
| SYS regression (fresh `pipeline_mid2.py --skip-pdf-ingest` vs pre-change baseline) | PASS: baseline values identical |
| `git diff --check` | clean |

**Browser** (`/mid2`, local Flask, server restarted):

| Company-year | Result |
|---|---|
| SYS FY2025 | "Fully supported by available evidence, with derived inputs"; 14 figures "Manually curated (not machine-audited)", 2 Derived |
| NML FY2025 | "Fully supported by available evidence"; 14 Strong / 6 Moderate, units confirmed |
| FCCL FY2025 | Strong 10 / Moderate 8 / Derived 2 |
| BWCL FY2021 | Excluded: API 422 with the truncation reason; coverage notice on the page |
| EFERT FY2024 | Excluded: API 422 with the unit-conflict reason |

All five show the independence label, the caveat and "Generation mode: Deterministic template
(LLM unavailable)". The only console errors are the two intended 422 responses for the
excluded BWCL FY2021 request.

**Unrelated modules.** Compared with the working tree at the start of this pass, the only
newly modified tracked files are `streamlit_app.py`, `mid2_data.py`, `README.md` and
`requirements.txt`. There are no changes in CCAI, Fraud, DBSCAN, graph, Cause Identification,
Mid-1, auth or config code.

## 10. Remaining limitations

- Most claims are limited-independence (same-source) checks.
- 545 moderate observations rely on layout. In the manual sample, 2 of 12 moderate rows could not be tied to their label from the extracted text; the PDFs were not viewed visually.
- The unit detector cannot positively confirm full-rupee statements.
- SYS page references are manually curated and not machine-audited.
- The six excluded company-years stay excluded until Stage B is remediated upstream.
- Live LLM generation is untested.
- PyMuPDF's `fitz` import name is deprecated.
- The Streamlit interface remains SYS-only by design.

## 11. Demo readiness

Ready for the final local FYP demonstration. The `/mid2` interface:
- states how independent each check is;
- shows per-figure evidence strength and the SYS manual-curation status;
- discloses deterministic generation;
- keeps the known-bad company-years excluded, with reasons.

Run with `pip install -r requirements.txt` and `python app.py`, then open
`http://127.0.0.1:5000/mid2`.
