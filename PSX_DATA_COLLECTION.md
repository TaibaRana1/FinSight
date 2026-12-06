# PSX Financial Report Data Collection

## Dataset purpose

This dataset supports FinSight’s planned **Cross-Statement Inconsistency Detection** research capability.

It provides a traceable collection of **original** Pakistan Stock Exchange (PSX)–listed company financial report PDFs so later phases can study relationships across:

- Statement of Profit or Loss
- Statement of Financial Position
- Statement of Cash Flows
- Statement of Changes in Equity
- Notes to the Financial Statements

This phase **collects, organises, and catalogues** reports only. It does **not** extract figures, compute ratios, detect anomalies, or run ML/AI explanations.

## Company selection criteria

Initial scope:

- About **20** PSX-listed companies
- Two industries only: **cement** and **textile**
- Prefer issuers with multi-year public annual reports (target **FY2021–FY2025**)
- Prefer consistent historical reporting and official investor-relations repositories
- **Do not mix** banks, insurance, and manufacturing outside cement/textile in this initial set

If fewer than 20 issuers have fully automatable direct PDF URLs, the inventory still lists the company and marks missing years as `manual_download` rather than inventing URLs or fabricating download records.

## Official data sources (priority order)

1. Pakistan Stock Exchange portals  
   - https://www.psx.com.pk/  
   - https://dps.psx.com.pk/  
   - https://financials.psx.com.pk/
2. Official company websites / investor relations pages
3. Official company annual-report repositories
4. Other authoritative filings only when official report PDFs are unavailable

Unofficial financial summaries are **not** accepted as substitutes for original reports.

## Collection methodology

1. Build a company inventory in `data/psx_collection/company_catalog.json`.
2. Record verified direct PDF URLs only when independently confirmed.
3. Run `scripts/collect_psx_reports.py` to:
   - download PDFs with polite delays and a research User-Agent
   - validate `%PDF-` magic header and readable page count via `pypdf`
   - compute SHA-256 checksums
   - skip duplicate checksums
   - resume from already-present local files
   - write `data/metadata/companies.csv`, `reports.csv`, `collection_summary.md`
4. When a direct URL cannot be verified, keep the official source/IR URL and mark status `manual_download`.

### Status vocabulary

| Status | Meaning |
| --- | --- |
| `downloaded` | Fresh successful download + PDF validation |
| `already_present` | Valid local PDF reused (resume) |
| `manual_download` | Report believed available at source page; automation lacks verified direct URL |
| `not_found` | Verified URL attempted; HTTP 404 |
| `access_restricted` | HTTP 401/403 or equivalent access block |
| `invalid_pdf` | Payload not a readable PDF |
| `download_failed` | Network/HTTP failure after retries |
| `duplicate_checksum_skipped` | Same bytes already stored under another path |

## Directory structure

```text
data/
  psx_collection/
    company_catalog.json          # inventory + verified URLs
  raw/
    psx/
      cement/
        TICKER/
          annual/FY2021.pdf ...
          quarterly/FY2025_Q1.pdf ...
          README.md
      textile/
        TICKER/
          annual/
          quarterly/
  metadata/
    companies.csv
    reports.csv
    collection_summary.md
    collection_state.json         # resume / checksum index
scripts/
  collect_psx_reports.py
logs/
  psx_collection/
PSX_DATA_COLLECTION.md            # this document
```

Existing FinSight modules under `enterprise/`, Mid-1/Mid-2 pipelines, authentication, schemas, and lockfiles are **not** modified by this collection work.

## Metadata fields

### `companies.csv`

- company_name, ticker, sector
- official_website, investor_relations_url, psx_company_url
- annual_reports_available, quarterly_reports_available
- earliest_available_year, latest_available_year
- data_collection_status, notes

### `reports.csv`

- report_id, company_name, ticker, sector
- reporting_year, reporting_period, report_type
- publication_date (`unavailable` when unknown)
- original_source_url, final_download_url
- local_relative_path, download_date
- file_size_bytes, sha256, pdf_page_count
- status
- consolidated_or_standalone (`unknown` unless later analysed)
- comparative_figures_included (`unknown` unless later analysed)
- searchable_or_scanned (heuristic from text extraction sample)
- complete_and_readable
- error_message

Missing values are recorded as `unknown` or `unavailable`. They are never guessed.

## Fiscal year convention

`FYYYYY` denotes the calendar year in which the issuer’s fiscal year ends.

Most selected cement and textile issuers use a **1 July – 30 June** year. Example: **FY2025** ≈ year ended **30 June 2025**.

Issuers may differ; original report titles and periods inside each PDF remain authoritative. Quarterly and annual reports are stored separately and never combined.

## How to run the collection script

From the FinSight repository root:

```bash
# Full catalog run
python scripts/collect_psx_reports.py

# Limit to tickers
python scripts/collect_psx_reports.py --ticker DGKC,NML,FCCL

# Plan only (no downloads)
python scripts/collect_psx_reports.py --dry-run

# Rebuild CSV/summary from catalog + on-disk PDFs
python scripts/collect_psx_reports.py --rebuild-metadata

# Adjust politeness delay (seconds)
python scripts/collect_psx_reports.py --delay 2.0
```

Dependencies already used by FinSight root `requirements.txt`: `requests`, `pypdf`.

## Manual download instructions

1. Open the `original_source_url` / IR URL listed for the report in `reports.csv` (status `manual_download`).
2. Download the **complete original** annual or quarterly PDF from the issuer or PSX.
3. Place it at the expected path, for example:  
   `data/raw/psx/cement/LUCK/annual/FY2024.pdf`
4. Re-run:

```bash
python scripts/collect_psx_reports.py --rebuild-metadata
```

or:

```bash
python scripts/collect_psx_reports.py --ticker LUCK
```

The script will detect the local file, validate it, compute checksum/page count, and update metadata. Do **not** overwrite an existing PDF with a different document without checking checksums.

## Data limitations

- Many issuers publish reports behind IR portals, JS-rendered tables, or PSX announcement links that are not stable direct URLs.
- Automated collection therefore covers a **verified subset** of FY2021–FY2025 reports; remaining rows are intentionally marked `manual_download`.
- Quarterly report automation is limited in this first pass; IR pages confirm availability for several issuers, but direct PDF URLs were not all verified.
- Consolidation vs standalone and comparative-figure flags are left `unknown` until a future extraction phase inspects statement headings.
- Currency/units are preserved inside original PDFs and are not normalised here.
- Website robots/terms and rate limits are respected; CAPTCHA/auth walls are not bypassed.
- Large PDFs may be inconvenient for git; treat `data/raw/psx/**` as research artefacts and sync carefully.

## Research integrity notes for later phases

- Preserve original reporting periods and page numbering.
- Keep consolidated and standalone statements distinct.
- Do not merge quarterly into annual series.
- Do not assume identical fiscal year-ends across companies.
- Restated/comparative figures inside original reports must remain intact.

## Related files

- Live collection results: `data/metadata/collection_summary.md`
- Machine-readable inventory: `data/psx_collection/company_catalog.json`
- Collector: `scripts/collect_psx_reports.py`
