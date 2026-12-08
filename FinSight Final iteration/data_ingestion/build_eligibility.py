"""Build the company/year eligibility registry for multi-company report generation.

    python data_ingestion/build_eligibility.py            # full build with PDF text checks
    python data_ingestion/build_eligibility.py --no-text  # page-count checks only (faster)

For every (ticker, reporting year) in Stage B it builds the curated document with
``stage_b_loader.build_company_year`` and assigns a support tier:

Each company-year is described on three separate axes, and the tier is derived from them:

* ``completeness``: are the 8 required fields available for the periods in the report?
  ``complete_reported`` (all reported directly), ``complete_with_derived`` (all available,
  at least one computed from other reported figures), ``partial`` (some missing or
  withheld) or ``insufficient`` (current Revenue or NetIncome unavailable).
* ``history``: ``two_period`` when the annual report's own comparative column gives a
  usable prior year, else ``single_period``. This counts periods *inside one report*, not
  how many report-years the company has in the registry.
* ``temporal_verification``: whether year-over-year checks can run, and whether an
  independent original prior-year filing exists for a cross-check.

* Tier 1: complete_reported and two_period.
* Tier 2: complete_with_derived and two_period.
* Tier 3: partial, or single_period (even when the single period is complete).
* Tier 4: unsupported and excluded. Current Revenue or NetIncome is unavailable or
  withheld, the evidence PDF is missing, or a cited page is out of range.

Source-quality flags: before tiering, every observation a company-year would use is
checked against its cited PDF page. A row is withheld (never corrected) when the page
declares a different unit from the one Stage B used (e.g. Stage B "million", page
"thousand", a 1000x error) or when the printed figure does not occur on the page as a
whole number (e.g. "6,864,324" extracted from "56,864,324"). Flags are written to
``data/companies/source_quality_flags.json``. The Stage B CSV is not modified.

SYS FY2025 is registered from the curated ``data/raw/SYS/SYS_annual.json`` (legacy
reference run); it is not rebuilt from Stage B.

The registry is a derived index, written to ``data/companies/eligibility_registry.json``.
It does not copy any PDF or any Stage B row.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from data_ingestion import pdf_evidence  # noqa: E402
from data_ingestion import stage_b_loader as loader  # noqa: E402
from data_ingestion.audit_pdf_evidence import audit_observation  # noqa: E402

CORE_FIELDS = ("Revenue", "NetIncome")


def _assess(raw: dict, period: str, prior: str | None) -> tuple[int, list[str]]:
    reasons: list[str] = []
    cur_fields = raw["periods"][period]["fields"]
    for core in CORE_FIELDS:
        field = cur_fields.get(core) or {}
        if field.get("value") is None:
            why = field.get("missing_reason") or ""
            reasons.append(f"{period} {core} unavailable"
                           + (f" ({why})" if why.startswith("withheld") else ""))
    if reasons:
        return 4, reasons

    def complete(block: dict) -> tuple[bool, bool]:
        fields = block.get("fields") or {}
        all_present = all((fields.get(m) or {}).get("value") is not None
                          for m in loader.REQUIRED_FIELDS)
        any_derived = any((fields.get(m) or {}).get("derived") for m in loader.REQUIRED_FIELDS)
        return all_present, any_derived

    cur_ok, cur_derived = complete(raw["periods"][period])
    if prior is None:
        return 3, ["no usable prior-period comparative: single-year report, no temporal checks"]
    prior_ok, prior_derived = complete(raw["periods"][prior])
    if not (cur_ok and prior_ok):
        missing = [f"{p} {m}" for p in (period, prior)
                   for m in loader.REQUIRED_FIELDS
                   if (raw["periods"][p]["fields"].get(m) or {}).get("value") is None]
        return 3, ["missing or inconsistent required fields: " + ", ".join(missing)]
    if cur_derived or prior_derived:
        return 2, ["complete, with derived TotalLiabilities = TotalAssets - TotalEquity"]
    return 1, ["complete: all required fields reported for both periods"]


def _evidence_checks(raw: dict, cache: pdf_evidence.PdfTextCache,
                     page_counts: dict[str, int | None], text_checks: bool,
                     by_obs: dict[str, dict] | None = None) -> dict:
    observations = loader.used_observations(raw)
    pdfs: dict[str, str | None] = {}
    rows = []
    for obs in observations:
        rel = obs.get("pdf_path")
        if rel not in pdfs:
            pdfs[rel] = pdf_evidence.locate(rel) if rel else None
        location = pdfs[rel]
        page = obs.get("pdf_page")
        status = {"observation_id": obs["observation_id"], "period": obs["period"],
                  "metric": obs["metric"], "pdf_path": rel, "pdf_page": page,
                  "role": obs.get("role", "working"), "pdf_location": location}
        if location is None:
            status["page_valid"] = None
            status["text_match"] = None
            rows.append(status)
            continue
        if rel not in page_counts:
            page_counts[rel] = cache.page_count(rel)
        count = page_counts[rel]
        status["page_count"] = count
        status["page_valid"] = bool(page and count and 1 <= page <= count)
        status["text_match"] = None
        if text_checks and status["page_valid"]:
            page_text = cache.page_text(rel, page)
            # Legacy check: the figure's digits occur somewhere on the page.
            status["text_match"] = pdf_evidence.value_text_on_page(
                obs.get("original_value_text"), page_text)
            # Strict source check: value as a whole figure, label, statement, unit, year.
            row = (by_obs or {}).get(obs["observation_id"])
            if row is not None:
                strict = audit_observation(row, page_text)
                status["source_check"] = {k: strict[k] for k in (
                    "value_token", "label_on_page", "label_value_same_line",
                    "statement_on_page", "unit_on_page", "year_on_page", "grade")}
                status["declared_unit"] = pdf_evidence.declared_unit(page_text)
                status["stage_b_unit"] = loader.effective_unit(row)
        rows.append(status)
    checked = [r for r in rows if r["text_match"] is not None]
    matched = [r for r in checked if r["text_match"]]
    grades: dict[str, int] = {}
    for r in rows:
        grade = (r.get("source_check") or {}).get("grade")
        if grade:
            grades[grade] = grades.get(grade, 0) + 1
    return {
        "source_grades": grades,
        "observations": rows,
        "pdfs": {k: v for k, v in pdfs.items()},
        "pdf_available": bool(pdfs) and all(v is not None for v in pdfs.values()),
        "invalid_pages": [r["observation_id"] for r in rows if r["page_valid"] is False],
        "text_checked": len(checked),
        "text_matched": len(matched),
        "text_match_rate": round(len(matched) / len(checked), 4) if checked else None,
    }


def compute_source_flags(rows: tuple, pairs: list, cache: pdf_evidence.PdfTextCache,
                         page_counts: dict) -> list[dict]:
    """Withhold Stage B rows that contradict their own cited PDF page (see module docstring).

    Iterates because withholding one row can make the loader pick a different row.
    """
    by_obs = {r["observation_id"]: r for r in rows}
    flags: dict[str, dict] = {}
    for _round in range(4):
        loader.FLAGS_OVERRIDE = dict(flags)
        new = 0
        for ticker, period in pairs:
            try:
                raw = loader.build_company_year(ticker, period, rows=rows)["raw"]
            except loader.CompanyDataError:
                continue
            for obs in loader.used_observations(raw):
                oid = obs["observation_id"]
                row = by_obs.get(oid)
                rel, page = obs.get("pdf_path"), obs.get("pdf_page")
                if oid in flags or row is None or not rel or not page:
                    continue
                if pdf_evidence.locate(rel) is None:
                    continue
                if rel not in page_counts:
                    page_counts[rel] = cache.page_count(rel)
                if not page_counts[rel] or not 1 <= page <= page_counts[rel]:
                    continue
                text = cache.page_text(rel, page)
                declared = pdf_evidence.declared_unit(text)
                used_unit = loader.effective_unit(row)
                if declared and used_unit in {"thousand", "million", "absolute"} and declared != used_unit:
                    flags[oid] = {
                        "observation_id": oid, "ticker": ticker, "report": period,
                        "code": "source_unit_conflict",
                        "reason": f"Stage B unit '{used_unit}' but cited page {page} declares "
                                  f"amounts in {declared}",
                        "pdf_path": rel, "pdf_page": page,
                        "value_text": row.get("original_value_text"),
                    }
                    new += 1
                elif pdf_evidence.value_token_on_page(row.get("original_value_text"), text) is False:
                    flags[oid] = {
                        "observation_id": oid, "ticker": ticker, "report": period,
                        "code": "source_value_not_on_page",
                        "reason": f"printed value '{row.get('original_value_text')}' does not occur "
                                  f"as a whole figure on cited page {page} (possible extraction "
                                  "truncation)",
                        "pdf_path": rel, "pdf_page": page,
                        "value_text": row.get("original_value_text"),
                    }
                    new += 1
        if not new:
            break
    loader.FLAGS_OVERRIDE = None
    return sorted(flags.values(), key=lambda f: (f["ticker"], f["report"], f["observation_id"]))


def _dimensions(raw: dict, period: str, prior: str | None, has_original: bool) -> dict:
    periods = [period] + ([prior] if prior else [])
    available = derived = 0
    for p in periods:
        fields = raw["periods"][p]["fields"]
        for m in loader.REQUIRED_FIELDS:
            field = fields.get(m) or {}
            if field.get("value") is not None:
                available += 1
                derived += bool(field.get("derived"))
    cur_fields = raw["periods"][period]["fields"]
    if any((cur_fields.get(c) or {}).get("value") is None for c in CORE_FIELDS):
        completeness = "insufficient"
    elif available < len(loader.REQUIRED_FIELDS) * len(periods):
        completeness = "partial"
    else:
        completeness = "complete_with_derived" if derived else "complete_reported"
    return {
        "completeness": completeness,
        "periods_in_report": periods,
        "history": "two_period" if prior else "single_period",
        "temporal_verification": {
            "available": prior is not None,
            "comparative_source": f"{period} annual report, comparative column" if prior else None,
            "independent_prior_filing": bool(prior and has_original),
        },
    }


def build_registry(*, text_checks: bool = True, out_path: Path | None = None) -> dict:
    rows = loader.load_rows()
    pairs = sorted({(r["ticker"], r["reporting_period"]) for r in rows})
    cache = pdf_evidence.PdfTextCache()
    page_counts: dict[str, int | None] = {}
    by_obs = {r["observation_id"]: r for r in rows}
    flags = compute_source_flags(rows, pairs, cache, page_counts) if text_checks else []
    if text_checks:
        loader.SOURCE_FLAGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        loader.SOURCE_FLAGS_PATH.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stage_b_sha256": loader.stage_b_sha256(),
            "note": "Stage B rows withheld because they contradict their own cited PDF page. "
                    "Stage B itself is unchanged; these rows need remediation upstream.",
            "counts": {code: sum(1 for f in flags if f["code"] == code)
                       for code in ("source_unit_conflict", "source_value_not_on_page")},
            "flags": flags,
        }, indent=2) + "\n", encoding="utf-8")
    loader.FLAGS_OVERRIDE = {f["observation_id"]: f for f in flags} if text_checks else None
    entries = []
    for ticker, period in pairs:
        built = loader.build_company_year(ticker, period, rows=rows)
        raw, diag = built["raw"], built["diagnostics"]
        prior = diag["prior_period"]
        tier, reasons = _assess(raw, period, prior)
        dims = _dimensions(raw, period, prior, diag["has_original_prior_filing"])
        own_flags = [f for f in flags if f["ticker"] == ticker and f["report"] == period]
        if tier == 4 and own_flags and not any("withheld" in r for r in reasons):
            codes = sorted({f["code"] for f in own_flags})
            reasons.append(f"{len(own_flags)} Stage B observation(s) withheld by PDF source "
                           f"checks ({', '.join(codes)}), e.g. {own_flags[0]['reason']}")
        evidence = _evidence_checks(raw, cache, page_counts, text_checks, by_obs)
        if tier < 4 and not evidence["pdf_available"]:
            tier, reasons = 4, ["evidence PDF not found in data/raw or data.zip"]
        if tier < 4 and evidence["invalid_pages"]:
            tier, reasons = 4, ["cited PDF page out of range: " + ", ".join(evidence["invalid_pages"])]
        entries.append({
            "ticker": ticker,
            "name": raw["name"],
            "sector": raw.get("sector"),
            "period": period,
            "prior_period": prior,
            "basis": raw["basis"],
            "fiscal_year_end": raw["periods"][period].get("period_end"),
            "tier": tier,
            "eligible": tier <= 3,
            **dims,
            "temporal_checks": prior is not None,
            "independent_prior_filing": dims["temporal_verification"]["independent_prior_filing"],
            "source_flags": [f for f in flags if f["ticker"] == ticker and f["report"] == period],
            "reasons": reasons,
            "field_status": loader.field_status_counts(raw),
            "derived_fields": sorted({f"{p} {m}" for p, b in raw["periods"].items()
                                      for m, f in b["fields"].items() if f.get("derived")}),
            "inconsistent_fields": sorted({f"{p} {m}" for p, b in raw["periods"].items()
                                           for m, f in b["fields"].items()
                                           if f.get("provenance") == "inconsistent"}),
            "data_source": "stage_b_corrected_observations",
            "evidence": {k: v for k, v in evidence.items() if k != "observations"},
            "evidence_observations": evidence["observations"],
            "loader_notes": diag["notes"],
        })
    loader.FLAGS_OVERRIDE = None

    # SYS FY2025: curated legacy reference dataset (AR2025 + AR2024), not Stage B.
    entries = [e for e in entries if not (e["ticker"] == "SYS" and e["period"] == "FY2025")]
    entries.append({
        "ticker": "SYS",
        "name": "Systems Limited",
        "sector": "technology",
        "period": "FY2025",
        "prior_period": "FY2024",
        "basis": "consolidated",
        "fiscal_year_end": "2025-12-31",
        # TotalLiabilities in the curated SYS file is the sum of the reported non-current and
        # current liabilities (field "derivation"), so by the tier definitions this is Tier 2.
        "tier": 2,
        "eligible": True,
        "completeness": "complete_with_derived",
        "periods_in_report": ["FY2025", "FY2024"],
        "history": "two_period",
        "temporal_verification": {"available": True,
                                  "comparative_source": "AR2025 comparative column",
                                  "independent_prior_filing": True},
        "temporal_checks": True,
        "independent_prior_filing": True,
        "source_flags": [],
        "reasons": ["curated reference dataset (data/raw/SYS/SYS_annual.json), "
                    "FY2025 from AR2025, FY2024 restated comparative cross-checked to AR2024; "
                    "TotalLiabilities = non-current liabilities + current liabilities"],
        "field_status": {"FY2025": {"reported": 7, "derived": 1, "missing": 0, "inconsistent": 0},
                         "FY2024": {"reported": 7, "derived": 1, "missing": 0, "inconsistent": 0}},
        "derived_fields": ["FY2024 TotalLiabilities", "FY2025 TotalLiabilities"],
        "inconsistent_fields": [],
        "data_source": "curated_sys_reference",
        "evidence": {"pdf_available": None, "note": "SYS evidence PDFs are the AR2024/AR2025 "
                     "files listed in SYS_annual.json; page numbers were curated manually."},
        "evidence_observations": [],
        "loader_notes": [],
        "legacy_reference": True,
    })
    entries.sort(key=lambda e: (e["ticker"], e["period"]))

    companies: dict[str, dict] = {}
    for entry in entries:
        company = companies.setdefault(entry["ticker"], {
            "ticker": entry["ticker"], "name": entry["name"], "sector": entry["sector"],
            "years": [], "excluded_years": [],
        })
        target = company["years"] if entry["eligible"] else company["excluded_years"]
        target.append({"period": entry["period"], "tier": entry["tier"],
                       "basis": entry["basis"], "reasons": entry["reasons"],
                       "completeness": entry.get("completeness"),
                       "history": entry.get("history"),
                       "periods_in_report": entry.get("periods_in_report"),
                       "temporal_verification": entry.get("temporal_verification")})
    for company in companies.values():
        company["best_tier"] = min((y["tier"] for y in company["years"]), default=4)
        # How many annual reports the company has in the registry (distinct from the
        # number of periods inside any one report).
        company["eligible_report_years"] = len(company["years"])
        company["eligible"] = bool(company["years"])

    registry = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stage_b_csv": str(loader.STAGE_B_CSV.relative_to(loader.REPO_ROOT)).replace("\\", "/"),
        "stage_b_sha256": loader.stage_b_sha256(),
        "evidence_archive": "data.zip" if pdf_evidence.ARCHIVE_PATH.exists() else None,
        "text_checks": text_checks,
        "tier_definitions": {
            "1": "Complete, directly reported: all 8 required fields reported for both periods "
                 "in the report (the current year and the comparative year printed in the same "
                 "annual report)",
            "2": "Complete with derived figures: as Tier 1, but at least one required field is "
                 "computed from other reported figures (TotalLiabilities = TotalAssets - "
                 "TotalEquity; for the SYS reference, non-current + current liabilities)",
            "3": "Partial or single-period: some required fields missing or withheld, or the "
                 "report has no usable comparative year (no temporal checks)",
            "4": "Unsupported: current Revenue or NetIncome unavailable or withheld, evidence "
                 "PDF missing, or a cited page out of range; excluded from generation",
        },
        "dimension_definitions": {
            "completeness": "complete_reported | complete_with_derived | partial | insufficient "
                            "(over the periods in the report)",
            "history": "two_period | single_period: periods inside one annual report, not the "
                       "number of report-years the company has",
            "temporal_verification": "year-over-year checks available; comparative source; "
                                     "whether an independent original prior-year filing exists",
            "eligible_report_years": "number of eligible annual reports for the company",
        },
        "source_flag_counts": {code: sum(1 for f in flags if f["code"] == code)
                               for code in ("source_unit_conflict", "source_value_not_on_page")},
        "counts": {
            "company_years": len(entries),
            "by_tier": {str(t): sum(1 for e in entries if e["tier"] == t) for t in (1, 2, 3, 4)},
            "eligible_companies": sum(1 for c in companies.values() if c["eligible"]),
            "companies_total": len(companies),
        },
        "companies": sorted(companies.values(), key=lambda c: c["ticker"]),
        "entries": entries,
    }
    out = out_path or loader.REGISTRY_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    registry["_output_path"] = str(out)
    return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-text", action="store_true", help="skip value-on-page text checks")
    args = parser.parse_args(argv)
    registry = build_registry(text_checks=not args.no_text)
    print(f"Wrote {registry['_output_path']}")
    print(json.dumps(registry["counts"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
