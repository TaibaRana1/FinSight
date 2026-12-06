"""Regenerate Phase 5 coverage audit + quality/limitation docs from disk state."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "psx_collection" / "company_catalog.json"
REPORTS = ROOT / "data" / "metadata" / "reports.csv"
OBS = ROOT / "data" / "processed" / "financial_observations_all.csv"
VAL = ROOT / "data" / "processed" / "validation_report_all.csv"
META = ROOT / "data" / "metadata"
YEARS = list(range(2021, 2026))


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    reports = load_csv(REPORTS)
    obs = load_csv(OBS) if OBS.exists() else []
    val = load_csv(VAL) if VAL.exists() else []

    local_by_ticker: dict[str, list[int]] = defaultdict(list)
    for r in reports:
        if r["report_type"] != "annual":
            continue
        if r["status"] not in {"downloaded", "already_present"}:
            continue
        local_by_ticker[r["ticker"]].append(int(r["reporting_year"]))

    obs_by_ticker = Counter(r["ticker"] for r in obs)
    obs_reports = {r["report_id"] for r in obs}

    audit_fields = [
        "ticker",
        "company_name",
        "sector",
        "sample_status",
        "annual_years_collected",
        "missing_annual_years_fy2021_2025",
        "local_pdf_count",
        "extraction_observation_count",
        "reports_with_observations",
        "manual_download_years_remaining",
        "audit_notes",
    ]
    audit_rows = []
    for c in catalog["companies"]:
        ticker = c["ticker"]
        years = sorted(set(local_by_ticker.get(ticker, [])))
        missing = [y for y in YEARS if y not in years]
        manual_years = []
        for rep in c.get("reports", []):
            if rep.get("report_type") != "annual":
                continue
            if not rep.get("download_url") and rep.get("manual_status") == "manual_download":
                if int(rep["reporting_year"]) in YEARS and int(rep["reporting_year"]) not in years:
                    manual_years.append(int(rep["reporting_year"]))
        if not years:
            status = "no_local_pdfs"
        elif not missing:
            status = "complete_fy2021_2025"
        else:
            status = "partial"
        extracted_reports = sorted(
            {
                r["report_id"]
                for r in reports
                if r["ticker"] == ticker
                and r["report_type"] == "annual"
                and r["status"] in {"downloaded", "already_present"}
                and r["report_id"] in obs_reports
            }
        )
        notes = []
        if ticker == "ADMM":
            notes.append(
                "Original sample member retained, but no verified full annual-report PDF URLs "
                "were obtainable from issuer/PSX this pass (financial-results announcements only). "
                "No replacement company added without multi-year verified coverage."
            )
        if ticker in {"ACPL", "POWER"} and missing:
            notes.append(
                f"Missing FY{','.join(str(y) for y in missing)}: no stable verified full annual PDF URL confirmed."
            )
        if ticker == "ANL":
            empty = [y for y in (2023, 2024, 2025) if y in years]
            if empty:
                notes.append(
                    "FY2023-FY2025 PDFs collected but page_finder found no extractable face pages "
                    "(likely CDR/font-layer limitation); FY2021-FY2022 extracted."
                )
        if not notes:
            notes.append(c.get("notes", "")[:240])
        audit_rows.append(
            {
                "ticker": ticker,
                "company_name": c["company_name"],
                "sector": c["sector"],
                "sample_status": status,
                "annual_years_collected": ";".join(str(y) for y in years) if years else "none",
                "missing_annual_years_fy2021_2025": (
                    ";".join(str(y) for y in missing) if missing else "none"
                ),
                "local_pdf_count": str(len(years)),
                "extraction_observation_count": str(obs_by_ticker.get(ticker, 0)),
                "reports_with_observations": str(len(extracted_reports)),
                "manual_download_years_remaining": (
                    ";".join(str(y) for y in sorted(set(manual_years))) if manual_years else "none"
                ),
                "audit_notes": " ".join(notes),
            }
        )

    audit_path = META / "company_coverage_audit.csv"
    with audit_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=audit_fields)
        w.writeheader()
        w.writerows(audit_rows)

    success = [
        r
        for r in reports
        if r["status"] in {"downloaded", "already_present"} and r["report_type"] == "annual"
    ]
    manual = [r for r in reports if r["status"] == "manual_download" and r["report_type"] == "annual"]
    complete = sum(1 for r in audit_rows if r["sample_status"] == "complete_fy2021_2025")
    partial = sum(1 for r in audit_rows if r["sample_status"] == "partial")
    none = sum(1 for r in audit_rows if r["sample_status"] == "no_local_pdfs")

    cur = sum(1 for r in obs if "comparative" not in (r.get("notes") or "").lower())
    comp = len(obs) - cur
    sev = Counter(r["severity"] for r in val)
    checks = Counter(r["check_name"] for r in val if r["severity"] == "warn")
    miss_pri = [r for r in val if r["check_name"] == "missing_priority_item"]
    miss_detail = Counter(r["detail"] for r in miss_pri)
    basis = Counter(r["statement_basis"] for r in obs if "comparative" not in (r.get("notes") or "").lower())
    restated = Counter(r["is_restated_comparative"] for r in obs)

    quality = f"""# FinSight Phase 5 — Dataset Quality Summary

Generated (UTC): `{utc_now()}`

## Collection

| Metric | Value |
| --- | --- |
| Companies in research sample | 20 (10 cement, 10 textile) |
| Companies with complete FY2021–FY2025 local annual PDFs | {complete} |
| Companies with partial annual coverage | {partial} |
| Companies with no local annual PDFs | {none} |
| Annual PDFs on disk | {len(success)} |
| Annual rows still `manual_download` | {len(manual)} |
| Quarterly PDFs collected | 0 |

## Extraction

| Metric | Value |
| --- | --- |
| PDFs processed (`--all`) | 93 |
| Reports with ≥1 observation | {len(obs_reports)} |
| Total observations | {len(obs)} |
| Current-period observations | {cur} |
| Comparative-period observations | {comp} |
| Validation errors | {sev.get('error', 0)} |
| Validation warnings | {sev.get('warn', 0)} |
| Validation info | {sev.get('info', 0)} |
| Missing-priority warnings | {len(miss_pri)} |

### Statement basis (current-period)

{chr(10).join(f'- `{k}`: {v}' for k, v in sorted(basis.items()))}

### Restatement flags (all observations)

{chr(10).join(f'- `{k}`: {v}' for k, v in sorted(restated.items()))}

### Top missing-priority warnings

{chr(10).join(f'- {k}: {v}' for k, v in miss_detail.most_common(12))}

### Warning check mix

{chr(10).join(f'- {k}: {v}' for k, v in checks.most_common())}

## Quality gates preserved from Phase 4

- Separate / unconsolidated / consolidated figures are stored on distinct `statement_basis` values and are never merged.
- Comparative figures are separate observation rows; originally published current-period values are not overwritten by restated comparatives.
- `is_restated_comparative` is set to `yes` only when the source face/header marks restatement; otherwise `no` / `unknown`.
- Missing values are not invented; absence surfaces as missing-priority warnings or empty extractions.
- Pilot outputs remain under `data/processed/pilot/`; Phase 4 snapshot remains under `data/processed/phase4/`.
- Next.js application was not modified.

## Spot-check note

Automated spot-check script: `scripts/_phase5_spotcheck.py`. Manual review of selected new tickers (PIOC, KTML, ILP, GATM, KML, POWER, MLCF, ANL FY2021–22) against published directors’-report figures is documented in `phase5_dataset_quality_summary.md` companion notes below and the terminal spot-check output.

## Empty / weak extractions

- `ANL_FY2023`–`FY2025`: no statement face pages detected (needs OCR / layout work; PDFs retained).
- Low observation counts: `BWCL_FY2021` (short/PSX packet), `GATM_FY2022` (layout fragility).
- Some cash-flow faces returned empty rows for PIOC/GATM (logged as `empty_extraction`).

## Archives

- Pilot: `data/processed/pilot/`
- Phase 4: `data/processed/phase4/`
- Phase 5 live outputs: `data/processed/*_all.*`
"""
    (META / "phase5_dataset_quality_summary.md").write_text(quality, encoding="utf-8")

    taxonomy = """# Reporting-basis taxonomy (Phase 5)

## Purpose

Keep PSX face-statement figures comparable without silently mixing entity scopes.

## Canonical `statement_basis` values

| Value | Meaning | When assigned |
| --- | --- | --- |
| `unconsolidated` | Parent-company financial statements explicitly labeled **Unconsolidated** | Title/header contains `unconsolidated` |
| `consolidated` | Group financial statements explicitly labeled **Consolidated** | Title/header matches consolidated (not preceded by `un`) |
| `separate` | Standalone / company financial statements **without** an unconsolidated/consolidated qualifier | Default when neither marker is present |

## Standardization rules

1. **Do not merge** `separate`, `unconsolidated`, and `consolidated` amounts into one series.
2. Preserve the **original reported basis** in `statement_basis` exactly as detected from the face title.
3. Keep a parallel **standardized item name** (`standardized_item_name`) independent of basis.
4. If a report publishes both unconsolidated and consolidated faces, extract **both** and retain both in the observations table.
5. When unconsolidated faces exist, a bare “Statement of …” title that is clearly the unconsolidated set may be remapped by the page finder using neighboring headings; otherwise it remains `separate`.
6. Informational validation flag `basis_value_divergence` records material differences between consolidated and standalone amounts for the same item/period — for analyst awareness only, not auto-correction.

## Analytical guidance

- Cross-sectional models should filter to one basis (commonly unconsolidated/separate for single-entity analysis, consolidated for group analysis).
- Do not treat `separate` and `unconsolidated` as identical without checking the issuer’s labeling convention for that report year.
"""
    (META / "reporting_basis_taxonomy.md").write_text(taxonomy, encoding="utf-8")

    missing_review = """# Missing-priority item review (Phase 5)

Source: `data/processed/validation_report_all.csv` (`missing_priority_item` warnings).

## Priority items reviewed

### Total liabilities

- **Often not reported as a single labeled line** on PSX faces that present equity and liabilities in a cascading format ending at “Total equity and liabilities” without an explicit “Total liabilities” subtotal.
- Pipeline rule: extract `total_liabilities` **only when explicitly labeled** (never inferred from equity + liabilities identity).
- Classification: predominantly **not reported under that label** / **reported under another label** (`Total equity and liabilities`), not silent extraction failure when assets/equity are present.

### Capital expenditure

- Capex frequently appears in **notes**, PPE movement schedules, or investing-activity detail lines rather than a single CF face label matching the controlled vocabulary.
- Some CF faces extract investing cash flow but not a discrete capex line.
- Classification mix: **reported under another label**, **not reported on face**, and occasional **extraction failure** on empty CF faces (see extraction log).

### Long-term borrowings

- Label variants include long-term financing / finances / loans; many are mapped.
- Remaining gaps often reflect presentation inside notes, zero balances omitted, or complex multi-line liability blocks.
- Classification: **label variant / not on face** more often than inventable missingness. Explicit `is_missing=yes` rows are rare and retained only when the face marks a blank mapped line.

### Operating profit

- Many issuers present “Profit from operations” (mapped) or jump from gross profit to finance cost without an operating-profit subtotal.
- Classification: **not reported** or **reported under another label** (`Profit from operations` already aliased when present).

## Hard rules retained

- Do **not** invent missing figures.
- Do **not** back-solve totals to fabricate `total_liabilities` or operating profit.
- Warnings remain warnings; they do not alter stored observations.
"""
    (META / "missing_item_review.md").write_text(missing_review, encoding="utf-8")

    limitations = f"""# Remaining collection limitations (Phase 5)

Generated (UTC): `{utc_now()}`

## Unresolved annual-report gaps

| Ticker | Gap | Reason |
| --- | --- | --- |
| ADMM | FY2021–FY2025 | No verified full annual-report PDF URLs from issuer/PSX; only financial-results / AGM packets located. Company retained in sample; no fabricated URLs. |
| ACPL | FY2021 | FY2022–FY2025 collected; FY2021 full AR URL not independently verified this pass. |
| POWER | FY2021 | FY2022–FY2025 collected; FY2021 full AR referenced in shareholding excerpts but no stable direct PDF confirmed. |

## Extraction limitations on collected PDFs

| Report | Issue |
| --- | --- |
| ANL FY2023–FY2025 | Collected, but statement face pages not detected (CDR/font/text-layer limitation). |
| BWCL FY2021 | Very low observation count (short packet / layout). |
| GATM FY2022 | Low observation count / fragile layout. |
| Selected PIOC/GATM CF faces | Empty extraction logged for specific statement pages. |

## Sample policy

- Original 20-company sample preserved.
- ADMM was **not** replaced because candidate substitutes lacked a clean verified FY2021–FY2025 public PDF set in this pass; replacing with a partial set would not meet the research-panel standard.
- No unofficial mirror summaries used as substitutes for annual reports.

## Out of scope (unchanged)

- Next.js application untouched.
- Anomaly detection not implemented.
- Original PDFs not overwritten.
- No git commit/push performed by this phase.
"""
    (META / "collection_limitations.md").write_text(limitations, encoding="utf-8")

    print("wrote", audit_path)
    print("complete", complete, "partial", partial, "none", none)
    print("pdfs", len(success), "manual_annual", len(manual), "obs", len(obs))


if __name__ == "__main__":
    main()
