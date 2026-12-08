# Independent source verification: audit report (2026-12-08)

## 1. What was wrong

Every layer described as "independent" read the issuer's own annual report, or data extracted from it:

| Layer | What it actually compares | Independent source? |
|---|---|---|
| Numerical verification against the reference store | Claim vs the Stage B observation that was extracted from the same annual-report PDF | No: same data |
| "Independently Verified (PDF)" (`pdf_verify.py`) | Claim vs a second read of the same annual-report PDF page | No: re-extraction from the primary source |
| Temporal / prior-year check | Comparative column vs the same issuer's previous annual report (via Stage B) | No: same issuer, same extraction |
| Generation closed loop | Claim vs the evidence store the report was written from | No: circular |

These layers are still useful, because they show the report copies the annual report correctly. None of them compares a figure with a separately published source. The trust panel's text "Independently verified: every claim confirmed against the original annual-report PDF" overstated this, so it was relabelled. The internal keys are unchanged.

## 2. Independent sources integrated

These sources were checked:
- the local dataset (`data.zip` contains annual-report PDFs only; the `quarterly/` folders are empty);
- `data/metadata/reports.csv` (download URLs of the same PDFs);
- the live PSX Data Portal.

| Priority | Source | Used? | Why |
|---|---|---|---|
| 1 | **PSX Data Portal** company page, Financials section, `https://dps.psx.com.pk/company/<TICKER>` (published by PSX, data by Capital Stake) | **Yes** | Exchange-published and not derived from FinSight's extraction. Covers all 33 registry companies |
| 1 | PSX announcements ("Financial Results for the year ended ...") | No | They are linked from the same page, but they are issuer PDFs: another copy of the issuer's figures, and not in the dataset |
| 2 | Company statements and announcements | No | Issuer documents, which is the same underlying source |
| 3 | Commercial data providers | No | No access or API key in the project; none invented |

## 3. Live vs dataset-based

- **Snapshots:** the PSX page is retrieved live **only** by the snapshot command:

  ```
  python initial_verification/external_sources.py fetch NML KML ...
  ```

  It stores the page's Financials section, the SHA-256 of the section and of the full page, the URL and the retrieval time in `data/independent_sources/psx_dps/<TICKER>.json`. All 33 were retrieved on 2026-12-08T08:47Z.
- **Report time:** report loading and all tests read only the stored snapshots, with no network access. Every snapshot is re-validated against its hash and re-parsed on load, so a tampered or corrupt snapshot is reported as Unavailable.
- **UI wording:** the UI says "Stored snapshot retrieved ... (not a live check)".

## 4. Metrics that can be verified

- **Compared:**
  - Revenue ("Sales");
  - Net income ("Profit after Taxation");
  - annual only, the latest 4 years the portal publishes (2023–2026; 2022–2025 for EFERT, FATIMA, FFC and SYS).
- **Not compared:** EPS is published, but FinSight has no EPS figure to compare with.
- **Units:** amounts are scaled from the stated unit ("All numbers in thousands (000's) except EPS"); EPS is not scaled.
- **Currency:** PKR is inferred, because the page quotes prices in "Rs." and the table states no currency. This is shown on every result.
- **Basis:** consolidated or standalone is not stated by the source. It is inferred only from exact agreement with the annual report's figures (see 7).

Results across all 84 generated company-year reports (328 report figures) (excluding the SYS FY2025 reference):

| Status | Report figures |
|---|---|
| Verified (within ±1,000 PKR, the source's rounding) | 83 |
| Insufficient Evidence | 96 (93 consolidated figures where the source reports the standalone figure; 1 with the basis inferred from the other metric; 2 basis unknown) |
| Unavailable | 148 (142 years the source does not publish; 6 without a report value) |
| Mismatch | 1 (PIOC FY2024 profit: the source has the original AR2024 figure, the report uses the AR2025 comparative, a 2,000 PKR restatement; explained and not penalised) |
| Period Mismatch | 0 |

A further 93 *supplementary* rows compare the annual report's other-basis figure with the source: 93 Verified, 1 Mismatch. The Mismatch is GATM's FY2025 standalone revenue, 8.68% above the portal's figure; it is shown for review and not counted in trust.

## 5. Metrics still lacking an independent source

- **No independent source:**
  - Cost of revenue, gross profit and operating profit;
  - current assets and current liabilities;
  - total assets, total liabilities and total equity;
  - all ratios built from them;
  - every year before the portal's 4-year window (FY2021–FY2022 for most companies).
- **Consolidated figures:** for 93 figures the portal publishes only the standalone figure. In those cases the standalone figure is verified, but the consolidated figure the report uses is not.

## 6. Files changed

| File | Change |
|---|---|
| `FinSight Final iteration/initial_verification/external_sources.py` | **New.** Parser, snapshot store, validation, the comparison with the 5 statuses, basis/period/restatement/unit handling, and the snapshot CLI. Standard library only |
| `FinSight Final iteration/data/independent_sources/psx_dps/*.json` | **New.** 33 snapshots (276 KB) |
| `FinSight Final iteration/tests/test_external_verification.py` | **New.** 36 tests, mock pages only |
| `mid2_web.py` | Bundle key `external_verification` (computed at load time; a failure is shown as Unavailable and never breaks the report); trust integration; cache key includes the snapshot; relabelled the PDF re-read |
| `static/mid2.js`, `static/mid2.css`, `templates/mid2.html` | New "Independent source verification" panel on the Verification Results tab; label wording |

**Not changed:**
- the PDF verification, Stage B, the annual-report PDFs, any generated report file, `report_jobs.py`, the pipeline, and `app.py`;
- existing API fields, which are unchanged. New fields are additive.

## 7. Comparison rules and trust

### Comparison rules

1. If the source agrees within one unit of its precision, the figure is **Verified**.
2. If the source instead agrees with the annual report's **other basis** for the same year, the report figure gets **Insufficient Evidence**, and the other-basis figure is compared as a supplementary row.
3. If another metric of the same year shows which basis the source reports, a difference on the report's basis follows that basis:
   - other basis: **Insufficient Evidence**;
   - same basis: **Mismatch**.
4. If the source agrees with the **original filing** or a **later comparative** for the same year, the result is **Mismatch** with a restatement explanation. The report's value is never replaced.
5. If the figure equals the source's **neighbouring year**, the result is **Period Mismatch**.
6. If the source does not publish the metric or the year, or the snapshot is missing or invalid, the result is **Unavailable**.
7. If the unit or currency is unknown, the result is **Insufficient Evidence**.

### Traceability

Each result carries:
- the original evidence ID and the annual-report PDF and page;
- the independent evidence ID (`PSXDPS:<T>:annual:<year>:<row>:<sha>`), the URL with its table column and row, the retrieval date and the snapshot hash;
- the original and comparison values, the difference, the percentage difference, the tolerance, the status and an explanation.

### Trust

The existing score is calculated first. It is then multiplied by:

```
1 - 0.5 × (unexplained Mismatches / report figures compared)
```

- **Verified:** keeps the score.
- **Unavailable, Insufficient Evidence and Period Mismatch:** leave the score unchanged and are listed, not counted as failures.
- **Restatement mismatches and supplementary rows:** never change the score.
- **Display:** the UI shows trust before and after this layer.
- **Current effect:** none of the current reports has an unexplained Mismatch, so no trust score changed.

## 8. Tests and browser verification

The tests ran in a clean `git archive` export with the changed files copied in, so the tracked data was not regenerated:

| Run | Result |
|---|---|
| `pytest tests` | 183 tests: 147 existing + 36 new |
| `run_pytest_style.py` | 76 passed |
| Audit A | PASS |
| Audit B | PASS |
| New tests | Cover the brief's 10 cases, plus parsing, inferred basis, no network access during verification (`urlopen` patched to fail) and a bundle that survives a broken layer |

**Intermittent job-test failures:** in 2 of 4 full runs, one *background-job* test failed: `test_persistent_lock_blocks_new_runs_until_restored`, then `test_same_company_year_is_refused_while_running`. The other two full runs passed with all 183 tests. Those tests use a fake pipeline and their own validator, and never reach the code changed here. The failing test passed 5/5 when run alone. This looks like a timing race in `report_jobs.py` under load and needs its own fix.

**Browser** (`/mid2?company=GATM&period=FY2025`, Verification Results tab):
- the panel lists the PSX URL, the retrieval time and hash, the per-status counts, and trust before and after;
- each row shows both values, the difference, a status chip and both evidence trails;
- the annual-report evidence link returned the PDF (HTTP 200, `application/pdf`, page 119).

## 9. Remaining limitations

- **Not fully independent:** the portal's figures come from the issuer's filings via Capital Stake, which warns they "might have been standardized". Agreement confirms FinSight's extraction against a separate publisher, not the issuer's accounting.
- **Coverage:**
  - two metrics only;
  - four years only;
  - mostly the standalone basis, so most consolidated reports get **Insufficient Evidence** rather than **Verified**.
- **Inferred, not stated:** the basis, the currency and the year alignment (portal year `Y` = `FY{Y}`) are inferred, not published. Each inference is stated in the result.
- **Snapshot age:** snapshots are point-in-time. Re-run the fetch command to refresh them. The portal shows no publication date for its table.
- **Most report figures remain unchecked** against any independent source (section 5).

**Independent verification is therefore not complete.** It covers 83 of the 328 report figures checked.
