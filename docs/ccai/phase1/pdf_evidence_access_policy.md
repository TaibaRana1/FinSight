# PDF & Evidence Access Policy

**Status:** COMPLETE (policy only — no PDF viewer implemented)  
**Constraint:** CCAI must not expose arbitrary filesystem paths or unrestricted file access.

---

## 1. PDF storage inventory (verified)

| Root | Role | PDF count (verified) |
| --- | --- | ---: |
| `data/raw/psx/{sector}/{TICKER}/annual/` | Baseline cement/textile (+ some later placements) | **93** |
| `data/raw/company_expansion/{industry}/{TICKER}/annual/` | Phase 12A expansion issuers | **34** |
| **Total** | | **127** |

Filename convention: `FY{financial_year}.pdf` (e.g. `FY2022.pdf`).

---

## 2. Which PDFs belong where

### Research universe (CCAI)

Eligible for CCAI evidence presentation **only if**:

1. Path appears on a Stage B observation or Phase 13/17/18 evidence row for a company in the research universe, **and**
2. Company is not shell-only (ADMM), **and**
3. Observation/evidence is not quarantined without a verified rebind.

Typical path pattern from evidence:

`data/raw/psx/cement/KOHC/annual/FY2022.pdf`

### Metadata catalogue only

`data/metadata/reports.csv` covers the original **20** tickers. Expansion issuers are **not** in that ledger; they use `expansion_company_catalog.json` + disk paths.

Membership in the metadata catalogue alone does **not** grant CCAI PDF access beyond research eligibility rules.

### Catalogue-only / excluded

| Case | Detail | CCAI access |
| --- | --- | --- |
| **PSO** | PDFs on disk under `company_expansion/oil_gas_marketing/PSO/`; not in expanded 34; observations not merged | **Deny** for analytic evidence endpoints; may appear only in collection diagnostics if ever needed |
| **ADMM** | In 34 shell; **0** local annual PDFs | **Deny** (nothing to serve) |
| Manual / unavailable rows in `reports.csv` | e.g. ACPL FY2021, POWER FY2021 marked unavailable / manual_download | **Deny** unless a verified local path exists on an observation row |

---

## 3. Mapping strategy

| Dimension | Mapping source |
| --- | --- |
| Company | Path segment `{TICKER}` = `company_id` |
| Year | Filename `FY{year}.pdf` ↔ `financial_year` / `reporting_period` |
| Reporting basis | **Not** in filename — on observation / evidence rows (`reporting_basis`) |
| Page | `source_pdf_page_number` / `pdf_page` on observation/evidence |
| Report id | `{TICKER}_FY{year}_ANNUAL` (metadata `reports.csv`; also on observations) |

---

## 4. Evidence record fields (page & document refs)

| Store | Path fields | Page fields |
| --- | --- | --- |
| Stage B observations | `source_pdf_relative_path`, `source_report_filename` | `source_pdf_page_number` |
| Phase 13 finding evidence | `pdf_relative_path`, `report_filename` | `pdf_page` |
| Phase 15 correction evidence | `pdf_path` | `source_page` |
| Phase 17 experimental evidence | same pattern as Phase 13 | yes |
| Phase 18 lineage | `source_pdf_relative_path` | `source_pdf_page_number`, `pdf_file_exists` |

---

## 5. Allowlist strategy (required for future PDF serving)

### Principle

Serve by **opaque evidence / document IDs** resolved server-side to an allowlisted relative path. Never accept client-supplied absolute paths or `../` traversal.

### Proposed allowlist construction (Phase 2+)

1. Build set `A` of normalized relative paths from:
   - `corrected_observations.source_pdf_relative_path` for companies with `ccai_available`
   - `phase13/finding_evidence.pdf_relative_path`
   - `phase17/.../experimental_finding_evidence` (+ Phase 18 mappings)
2. Normalize to repo-relative POSIX-style paths under `data/raw/psx/` or `data/raw/company_expansion/` only.
3. Exclude paths for PSO (catalogue-only) and any path outside those two roots.
4. Optionally intersect with filesystem existence checks (Phase 18 style).
5. Persist allowlist as **derived** artefact under `data/ccai/derived/pdf_allowlist_v1.json` — never rewrite research CSVs.

### Request validation (future API)

```
GET /api/ccai/documents/<doc_id>
  → resolve doc_id → relative_path ∈ allowlist
  → open file read-only
  → stream application/pdf
```

Reject if path not in allowlist, file missing, or company not CCAI-eligible.

---

## 6. Security requirements

1. Read-only file opens (`"rb"`).
2. Path canonicalization + prefix check under allowed roots.
3. No directory listing API for `data/raw/**`.
4. No symlink escape (resolve real path before prefix check).
5. AuthZ when Enterprise-hosted: at least authenticated session / role; research artefacts are not public dumps.
6. Do not embed absolute server filesystem paths in API responses — return `doc_id`, ticker, year, page.

---

## 7. Phase 1 non-implementation

- No PDF viewer.
- No document streaming API.
- Guardrail module records allowed roots and rejects write attempts under `data/raw/` and frozen `data/processed/phase*`.
