# Independent source verification (2026-12-08)

## 1. Architecture

FinSight's Mid-2 report still uses the annual-report PDF (and Stage B extraction) as the **primary** source. Separately, the independent-source layer compares those figures with **stored snapshots** from publishers that are not FinSight's extraction pipeline.

| Layer | Module | Role |
|---|---|---|
| PSX Data Portal snapshots | `initial_verification/external_sources.py` | Parse/store Capital Stake tables on `dps.psx.com.pk` (Sales, PAT, EPS; 4 years) |
| SBP Financial Statements Analysis | `initial_verification/sbp_fsa.py` | Parse/store SBP Excel editions (line items; FY20–FY25 and FY19–FY24) |
| Multi-source engine | `initial_verification/multi_source.py` | Match company/year/period/basis; normalise units; compare; aggregate; coverage |
| Bundle + trust | `mid2_web.py` | Attach `external_verification` to each report; adjust trust; coverage API |
| UI | `templates/mid2.html`, `static/mid2.js`, `static/mid2.css` | Independent Source Verification panel |

Report-time verification **never** opens the network. Only the snapshot CLI commands retrieve remote files.

Reusable components kept as-is: Stage B loader, PDF re-read, claim verification, PSX snapshot store, eligibility registry, report generation.

## 2. Independent sources integrated

### 2.1 State Bank of Pakistan — Financial Statements Analysis of Non-Financial Listed Companies

| Field | Detail |
|---|---|
| Provider | State Bank of Pakistan, Statistics and Data Services Department |
| Website / landing | https://www.sbp.org.pk/our-operations/publications/financial-statements-analysis-non-financial-companies-listed-on-pakistan-stock-exchange/428 |
| Workbooks (tested) | FY20–FY25 (Feb 2026), FY19–FY24 (Oct 2025); archive editions exist back toward 2005 |
| Coverage | Non-financial PSX-listed companies; **33 of 33** FinSight registry tickers mapped (FFC via reviewed year-end override: SBP December retained; Stage B June labels unchanged — see §6) |
| Years | Per company: typically FY20–FY25 in the newest edition; older edition adds FY19 |
| Metrics | Full unconsolidated income statement, balance sheet and cash-flow line items used by the engine (see §4) |
| Basis | **Stated:** un-consolidated accounts |
| Currency / unit | **Stated:** Amount in Rs. '000 |
| Period | **Stated:** FYyy = year-ends Jul yy−1–Jun yy; company year-end month on the sheet |
| Update frequency | Annual publication |
| Access | Public `.xlsx` download; no API; no key |
| Independence | Independently published central-bank statistical compilation (originates from issuer accounts, compiled by SBP) |
| Snapshots | `data/independent_sources/sbp_fsa/<edition>/<TICKER>.json` + `company_map.json` |

### 2.2 PSX Data Portal (Capital Stake) — retained

| Field | Detail |
|---|---|
| Provider | Pakistan Stock Exchange Data Portal; data by Capital Stake |
| Website | https://dps.psx.com.pk/company/\<TICKER\> |
| Coverage | All 33 registry companies |
| Years | Latest 4 annual columns |
| Metrics | Sales, Profit after Taxation, EPS |
| Basis / currency | **Not stated**; established per company-year only when the figure also agrees with SBP's stated un-consolidated Rs. value |
| Access | Public HTML; Capital Stake REST API returns HTTP 403 without a paid key |
| Independence | Third-party republished / standardised vendor data |
| Snapshots | `data/independent_sources/psx_dps/<TICKER>.json` |

### 2.3 Investigated but not integrated

| Source | Why not used |
|---|---|
| PSX announcements / issuer IR PDFs | Same underlying annual-report source as Stage B |
| StockAnalysis.com (S&P Global) | Terms bar scripts / bulk collection |
| Sarmaaya, other retail portals | Republish or unclear provenance; not tested as independent |
| Capital Stake paid API | HTTP 403 without credentials; not fabricated |
| Company investor-relations pages | Company-provided; not independent of the annual report |
| SBP pages that only deep-link the same Excel | Same underlying publication (not a second source) |

**Independence rule:** two websites that republish the same issuer annual report (or the same Capital Stake feed) are **not** two independent sources. The engine's republication check flags providers that also agree where both differ from the annual report.

## 3. Data acquisition

```text
python initial_verification/sbp_fsa.py fetch          # downloads Excel editions → per-company snapshots
python initial_verification/external_sources.py fetch NML …   # PSX HTML snapshots
```

Each snapshot stores: retrieval timestamp, source URL, content hash, provider / edition, reporting metadata. Report load and tests read only these files.

## 4. Metric coverage

| Metric | SBP | PSX | Classification |
|---|---|---|---|
| Revenue / Sales | direct | direct | Directly available |
| Cost of Sales | direct | — | Directly available |
| Gross Profit | direct | — | Directly available |
| Operating Profit / EBIT | direct (EBIT; definition note) | — | Directly available (definition may differ) |
| Profit Before Tax | direct | — | Directly available |
| Profit After Tax | direct | direct | Directly available |
| EPS | — | direct | Independent value only (no Stage B EPS figure) |
| Total Assets / Equity / Current Assets / Current Liabilities | direct | — | Directly available |
| Total Liabilities | sum of NCL + CL | — | Calculated from independently sourced figures |
| Cash & bank | direct (definition note vs cash equivalents) | — | Directly available |
| Long / short borrowings | direct | — | Directly available |
| Total Borrowings | sum of long + short | — | Calculated from independently sourced figures |
| Operating / Investing / Financing cash flow | direct | — | Directly available |
| Net change in cash | sum of three CF lines | — | Calculated from independently sourced figures |
| Gross / Net margin, Current ratio, D/E, ROA, ROE | — | — | Independently verified **only** when every input is Verified |

Never label a ratio independently verified if an input is not independently verified.

## 5. Historical coverage

- **SBP:** up to six fiscal columns in the newest edition (FY20–FY25) plus FY19 from the prior edition; period ends derived from published FY definition + year-end month (e.g. Jun → `YYYY-06-30`, Dec → `(YY−1)-12-31`).
- **PSX:** four latest calendar year labels only.
- Missing company/year/metric → **Unavailable** (value stays `null`, never `0`).
- Invented historical figures are forbidden.

## 6. Consolidated vs standalone

- Every comparison carries company, fiscal year, period end, basis, currency, unit scale, restatement status and source document id.
- SBP is compared as **standalone** (its stated basis).
- Consolidated report figures are **not** Verified against SBP standalone values (`Unavailable` / `Basis Mismatch` as appropriate).
- Supplementary rows still show the annual report's other-basis figure when Stage B has it.
- If SBP's labelled standalone value equals only the consolidated AR figure, status is **Basis Mismatch** (stated basis contradicted).
- A `basis_differ` row (consolidated figure, standalone source), an **Unavailable** row and an **Insufficient Evidence** row never show an independent value, difference or percentage: the source record stays in the provider evidence for traceability, but the figures were not compared like for like (`compared: false`). Only Verified, Mismatch, Restated, Period Mismatch and `source_basis_contradicted` rows show a value.
- PSX basis/currency/period are **Insufficient Evidence** unless established through SBP agreement for that company-year.
- **FFC** is mapped with a reviewed year-end override (SBP December retained; Stage B June labels unchanged). Period alignment uses SBP period ends only.

## 7. Verification methodology and statuses

1. Match ticker → provider records  
2. Match fiscal year / period end  
3. Match accounting basis  
4. Require stated (or SBP-established) currency and unit scale; convert to PKR  
5. Apply rounding tolerance (SBP: ±2 published units per cell; PSX: ±1)  
6. Detect restatements (other AR version or older SBP edition)  
7. Compare; store discrepancy + explanation + evidence ids  
8. Aggregate **one status per report figure** across providers (no double-counting)

Statuses: **Verified**, **Mismatch**, **Unavailable**, **Insufficient Evidence**, **Period Mismatch**, **Basis Mismatch**, **Restated**.

A mismatch is a discrepancy to review, not proof of fraud or manipulation.

## 8. Trust-score methodology

Base Mid-2 trust (PDF re-read / limited independence × evidence coverage) is computed first. Independent sources then multiply by:

```text
1 − 0.5 × (unexplained Mismatches / report figures that are Verified + Mismatch + Restated)
```

- One status per figure across providers (no double-counting SBP + PSX).
- Verified confirms the score.
- Unexplained Mismatch lowers it.
- Restated, Basis Mismatch, Period Mismatch, Insufficient Evidence, Unavailable, and mismatches explained by restatement / definition notes / provider disagreement are listed and **not** penalised.
- Missing external data does **not** mean poor reliability.

## 9. Updated verification statistics

### After gap-analysis improvements (basis_differ + definition comparability + FFC map)

Across **85** generated company-year reports (**1,611** report-scope figures):

| Status | Before gap pass | After gap pass |
|---|---:|---:|
| Verified | 559 | **535** |
| Mismatch | 100 | **59** |
| Restated | 17 | **16** |
| Basis Mismatch | 134 | **795** |
| Period Mismatch | 1 | **1** |
| Insufficient Evidence | 11 | **70** |
| Unavailable | 789 | **135** |

Why Verified fell (24): OperatingProfit (SBP EBIT) is `not_directly_comparable`. Close numeric agreement is no longer labelled Verified — it is Insufficient Evidence. That is intentional under the definition-alignment rule.

Why Basis Mismatch rose / Unavailable fell: consolidated report figures vs SBP standalone are now `Basis Mismatch` (`basis_differ`), not “missing source”.

By basis: virtually all **Verified** rows remain standalone; consolidated report figures are never Verified against SBP.

Previous PSX-only baseline (328 report figures): 83 Verified / 96 Insufficient / 148 Unavailable / 1 Mismatch.

See `MISMATCH_INVESTIGATION.md` for the 100-mismatch review.

### FFC mapping

FFC is mapped to SBP `360019 - Fauji Fertilizer Co. Ltd.` with a reviewed year-end override: SBP **Dec**, Stage B dataset **Jun**. Snapshots stored under `sbp_fsa/*/FFC.json`. Stage B CSV/PDFs unchanged. FFC Mid-2 reports remain ineligible (unit conflicts); June Stage B period ends do not Verify against SBP December period ends.

## 10. UI

Verification Results → **Independent source verification** shows:

- Provider reliability cards (independence class, basis/currency policy, snapshot hash)
- Coverage cards and status chips (including Basis Mismatch and Restated)
- Metric table with basis, per-provider chips, dual evidence trails
- Ratios (independent only when inputs are)
- Metric classification table
- Cross-company coverage via `GET /api/mid2/independent-coverage` ("Load coverage summary"): totals and status tables by company, year, metric, basis and provider, plus a historical-coverage table of the years each provider publishes per company (Unavailable with the reason when a provider has nothing)
- Trust line naming the figures that lowered the score and the mismatches that were explained and not penalised
- A ratio is shown as Verified only when classified "Calculated from independently verified figures"; "Partially independent" ratios are never shown as Verified

Unavailable values render as "—", never as zero.

## 11. Tests

| Suite | Result |
|---|---|
| `tests.test_multi_source_verification` | 41 tests — mocked SBP/PSX snapshots only |
| `tests.test_external_verification` | 36 tests — PSX regression + trust integration |

Covered: multiple providers, duplicate sources (two editions of one provider count once; other annual-report copies are never independent evidence), republication signal, all metrics, consolidated vs standalone (no cross-basis difference shown), currency (foreign or unstated currency is never converted or verified), units, historical years, restatements, missing data, provenance, trust effect, incorrect company matching (wrong ticker, ambiguous name, year-end conflict, uncorroborated alias, snapshot for another organisation), tampered/unavailable sources, no network at verify time, PSX parser regression.

## 12. Files

| Path | Change |
|---|---|
| `initial_verification/sbp_fsa.py` | New SBP provider |
| `initial_verification/multi_source.py` | New multi-source engine |
| `initial_verification/external_sources.py` | Retained PSX provider |
| `data/independent_sources/sbp_fsa/**` | Snapshots + company map |
| `data/independent_sources/psx_dps/**` | Existing PSX snapshots |
| `tests/test_multi_source_verification.py` | New |
| `tests/test_external_verification.py` | Bundle assertions updated for multi-source |
| `mid2_web.py` | Multi-source bundle, trust effect, coverage helper |
| `app.py` | `/api/mid2/independent-coverage` |
| `templates/mid2.html`, `static/mid2.js`, `static/mid2.css` | Multi-provider panel |

Not changed: generated report values, Stage B numbers, PDF pipeline, unrelated modules.

## 13. Remaining limitations

- SBP covers **un-consolidated** accounts only; most FinSight reports are consolidated → those report figures stay unverified against SBP.
- Some SBP line items differ by definition from annual-report labels: Operating profit vs SBP EBIT is Insufficient Evidence (`definitions_not_aligned`), and cash & bank or equity with revaluation surplus give Mismatch with a definition note (listed, not penalised).
- A few companies show systematic standalone discrepancies (e.g. FCCL) that remain flagged for review.
- FFC is mapped with a reviewed year-end override (SBP December), but its Stage B period ends say June, so its figures do not verify against SBP until the dataset's year-end is reconciled; Stage B is not altered.
- PSX remains a corroborating republisher, not a fully stated-basis source on its own.
- Agreement with SBP/PSX confirms FinSight's extraction against a separate publisher; it does not audit the issuer's accounting.

**Success criterion:** evidence is independent, traceable and comparable — not merely a higher verification count.
