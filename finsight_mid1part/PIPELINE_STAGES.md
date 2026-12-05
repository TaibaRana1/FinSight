# FinSight Mid Evaluation 1 — What happens in the pipeline

End-to-end order. Nothing is skipped. The LLM never calculates numbers and never decides the final report verdict.

```
Raw company data
    → 1. Data collection
    → 2. Data cleaning
    → 3. Alignment & validation
    → 4. Python financial metrics
    → 5. Report writing (template or LLM)
    → 6. Claim extraction
    → 7. Verification (numbers, evidence, time, units, calculations)
    → 8. Claim Support Rate + overall report verdict
    → 9. UI (highlights, ledger, deliberate-error demo)
```

---

## Stage 1 — Data collection

**Code:** `src/ingest.py`  
**Output:** Untouched company-facts JSON under `data/raw/`

What happens:

1. Choose a company ticker (e.g. AAPL) and a source (`sample`, `sec`, or `finqa`).
2. Load or download the raw SEC-style Company Facts JSON.
3. Save the raw file without modifying figures (demo day must not depend on a live network if cached/sample exists).
4. Hand the raw dict to the cleaning stage.

---

## Stage 2 — Data cleaning

**Code:** `src/clean.py` → `parse_companyfacts()`  
**Output:** Typed `Fact` records (still not validated as a set)

What happens:

1. Read `facts.us-gaap` from the company-facts JSON.
2. Map messy US-GAAP tags to FinSight metrics (priority order), e.g.:
   - Revenue ← `RevenueFromContractWithCustomerExcludingAssessedTax`, `Revenues`, …
   - NetIncome ← `NetIncomeLoss`
   - EPS ← `EarningsPerShareBasic`
   - Balance-sheet lines ← Assets, Liabilities, StockholdersEquity, CurrentAssets, CurrentLiabilities, …
3. Keep only compatible units (`USD`, `USD/shares`); drop other unit keys.
4. Classify each entry as **annual** (10-K, ~365-day window) or **quarter** (10-Q, ~90-day window); drop forms that do not fit.
5. Attach a reporting period label:
   - Annual → `FY{year}` (year of period end)
   - Quarter → `Q1`–`Q3-{fiscal year}` using fiscal year-end dates
6. Standardise units:
   - Money → `USD_millions` (divide by 1,000,000)
   - EPS → keep as `USD` per share
7. Resolve duplicates: for each (metric, period), keep the best tag and the latest filing date.
8. Give every fact a stable evidence ID, e.g. `AAPL-FY2024-Revenue`.
9. Missing tags are skipped (no invented numbers).

---

## Stage 3 — Alignment and validation

**Code:** `src/align.py`  
**Output:** Deduped, sorted facts + errors/warnings

What happens:

1. Deduplicate by evidence ID (last wins).
2. Sort facts deterministically by `period_end` then metric (identical re-runs).
3. Hard errors (pipeline stops):
   - Duplicate IDs after align
   - Missing period / unit / source on any fact
   - Non-positive Revenue
   - Mixed units for the same metric
4. Soft warnings (pipeline continues, shown in UI):
   - Balance sheet: Assets ≠ Liabilities + Equity (beyond tolerance)
   - Gaps in continuous FY years
5. Only after validation passes does the evidence store get built.

---

## Stage 4 — Python financial metrics

**Code:** `src/metrics.py` → `compute_all()`  
**Output:** Computed `Fact`s with `source="computed"` and `inputs` linking to base facts

What happens (for each Revenue period):

| Metric | Formula |
|--------|---------|
| Revenue growth | (Current − Previous) / \|Previous\| × 100 |
| Gross profit margin | Gross profit / Revenue × 100 |
| Net profit margin | Net income / Revenue × 100 |
| Debt-to-equity | Total liabilities / Shareholders’ equity |
| Current ratio | Current assets / Current liabilities |

Also available from filings (not recalculated): **EPS**.

Extra rules:

1. Zero or missing denominators raise errors — no invalid ratios.
2. Each computed metric gets an evidence ID, e.g. `AAPL-FY2024-RevenueGrowth`.
3. Hand-tested formulas live in `tests/test_metrics.py`.

Clean facts + computed metrics are saved to `data/clean/{TICKER}.json` when `save=True`.

---

## Stage 5 — Report writing

**Code:** `src/writer.py`  
**Output:** Short report text (3–4 paragraphs) with evidence IDs after every number

What happens:

1. Build a JSON payload of facts/metrics for the chosen period (and prior year where needed).
2. If `ANTHROPIC_API_KEY` is set and LLM mode is on → LLM writes the prose.
3. Otherwise → deterministic template writer (offline demo).
4. Writer rules (enforced in the prompt / template):
   - Use only provided numbers — never calculate or invent
   - Cite `[Evidence-ID]` after every number
   - Name the reporting period in sentences with numbers
5. Report is ready for claim extraction.

---

## Stage 6 — Claim extraction

**Code:** `src/extract.py`  
**Output:** List of atomic numeric `Claim`s

What happens:

1. Split the report into sentences.
2. Find numbers, periods, and metric keywords (rule-based; optional LLM assist).
3. For each number, build a structured claim: entity, metric, period, value, unit, text span, cited evidence IDs.
4. Normalise values into the same units as the evidence store (e.g. billions → USD millions).
5. Numeric claims only for Mid-Eval 1 (no qualitative “strong outlook” verification yet).

---

## Stage 7 — Verification

**Code:** `src/verify.py`, `src/temporal.py`  
**Output:** Per-claim results with status, expected value, evidence ID, issues

Checks run in Python (not by the LLM):

1. **Numerical accuracy** — claim value vs evidence / computed metric within rounding tolerance → Supported or Contradicted.
2. **Evidence support** — matching Fact exists; citation IDs must resolve and link → else EVIDENCE issues / Unverifiable.
3. **Temporal consistency** — stated period vs evidence period; Q3-as-FY style mismatches get a TEMPORAL flag (and Unverifiable if no evidence for the claimed period).
4. **Calculation consistency** — ratio/growth claims checked against Python formulas (`CALCULATION:` issue when wrong).
5. **Unit consistency** — claim unit must match evidence unit after normalisation (`UNIT:` issue if not).

Claim-level statuses:

- **Supported** — matches evidence within tolerance  
- **Contradicted** — reliable evidence conflicts  
- **Unverifiable** — missing / insufficient evidence (or period-only mismatch without annual evidence)

---

## Stage 8 — Scores and overall verdict

**Code:** `src/verify.py` → `verify_report()`, `decision_verdict()`

What happens:

1. Count Supported / Contradicted / Unverifiable (and temporal / evidence / unit / calculation flags).
2. **Claim Support Rate** = Supported ÷ all claims checked × 100  
   (transparent Mid-Eval heuristic — not a scientifically validated “trust score”).
3. Contradicted and Unverifiable claims stay visible; they are not hidden.
4. **Overall report verdict** (rule-based):
   - **VERIFIED** — material claims Supported, no temporal mismatches  
   - **VERIFIED WITH WARNINGS** — no material contradiction, but unverifiable / citation issues remain  
   - **NOT RELIABLE** — material contradiction or temporal error remains  
   - **INSUFFICIENT EVIDENCE** — too little could be checked  

---

## Stage 9 — Interface and demo

**Code:** Flask `/mid1` (`templates/mid1.html`, `static/mid1.js`) and Streamlit `app/streamlit_app.py`

What the user sees:

1. Company / source / period selection  
2. Python metrics panel (values from Stage 4)  
3. Generate report → highlighted claims (green / red / grey)  
4. Claim Support Rate, counts, overall verdict  
5. Expandable claim ledger (expected value, evidence ID, reason)  
6. Evidence store table  
7. **Inject wrong number** / **Swap Q3 for annual** → re-verify live  

---

## Quick file map

| Stage | File |
|-------|------|
| Collect | `src/ingest.py` |
| Clean | `src/clean.py` |
| Align / validate | `src/align.py` |
| Metrics | `src/metrics.py` |
| Glue 1–4 | `src/pipeline.py` |
| Writer | `src/writer.py` |
| Extract | `src/extract.py` |
| Verify + verdict | `src/verify.py`, `src/temporal.py` |
| Error injection | `src/demo_tools.py` |
| UI | `app/streamlit_app.py`, root `app.py` + `/mid1` |

---

*This document describes the implemented Mid Evaluation 1 pipeline as of the FinSight POC.*
