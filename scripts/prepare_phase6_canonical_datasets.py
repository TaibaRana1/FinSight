#!/usr/bin/env python3
"""
FinSight Phase 6 — Canonical financial dataset preparation.

Reads Phase 5 outputs and metadata; writes analysis-ready CSVs under
data/processed/phase6/ without modifying Phase 4/5/pilot files or the app.

Authoritative inputs:
  - data/processed/financial_observations_all.csv
  - data/processed/validation_report_all.csv
  - data/psx_collection/company_catalog.json
  - data/metadata/reports.csv
  - data/metadata/company_coverage_audit.csv
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "phase6"

OBS_SRC = ROOT / "data" / "processed" / "financial_observations_all.csv"
VAL_SRC = ROOT / "data" / "processed" / "validation_report_all.csv"
CATALOG = ROOT / "data" / "psx_collection" / "company_catalog.json"
REPORTS = ROOT / "data" / "metadata" / "reports.csv"
COVERAGE = ROOT / "data" / "metadata" / "company_coverage_audit.csv"

YEARS = list(range(2021, 2026))

RATIO_SPECS: list[dict[str, Any]] = [
    {
        "ratio_name": "gross_profit_margin",
        "formula": "gross_profit / revenue",
        "numerator": "gross_profit",
        "denominator": "revenue",
        "requires": ("gross_profit", "revenue"),
    },
    {
        "ratio_name": "operating_profit_margin",
        "formula": "operating_profit / revenue",
        "numerator": "operating_profit",
        "denominator": "revenue",
        "requires": ("operating_profit", "revenue"),
    },
    {
        "ratio_name": "net_profit_margin",
        "formula": "profit_after_tax / revenue",
        "numerator": "profit_after_tax",
        "denominator": "revenue",
        "requires": ("profit_after_tax", "revenue"),
    },
    {
        "ratio_name": "current_ratio",
        "formula": "current_assets / current_liabilities",
        "numerator": "current_assets",
        "denominator": "current_liabilities",
        "requires": ("current_assets", "current_liabilities"),
    },
    {
        "ratio_name": "quick_ratio",
        "formula": "(current_assets - inventory) / current_liabilities",
        "numerator": "current_assets_minus_inventory",
        "denominator": "current_liabilities",
        "requires": ("current_assets", "inventory", "current_liabilities"),
    },
    {
        "ratio_name": "debt_to_equity",
        "formula": "total_interest_bearing_debt / equity  "
        "(total_interest_bearing_debt = long_term_borrowings + short_term_borrowings; "
        "falls back to total_liabilities / equity when both borrowing lines absent "
        "but total_liabilities present)",
        "numerator": "debt",
        "denominator": "equity",
        "requires": ("equity",),  # plus debt components handled specially
    },
    {
        "ratio_name": "asset_turnover",
        "formula": "revenue / total_assets",
        "numerator": "revenue",
        "denominator": "total_assets",
        "requires": ("revenue", "total_assets"),
    },
    {
        "ratio_name": "operating_cash_flow_to_net_profit",
        "formula": "operating_cash_flow / profit_after_tax",
        "numerator": "operating_cash_flow",
        "denominator": "profit_after_tax",
        "requires": ("operating_cash_flow", "profit_after_tax"),
    },
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            out = {k: row.get(k, "") for k in fieldnames}
            w.writerow(out)


def is_comparative(row: dict[str, str]) -> bool:
    notes = (row.get("notes") or "").lower()
    if "comparative_column_from_same_statement_page" in notes:
        return True
    if "comparative" in notes and "current" not in notes.split("comparative")[0][-20:]:
        # keep simple: Phase 5 marks comparatives via notes
        return "comparative_column" in notes or notes.startswith("comparative")
    return "comparative_column" in notes


def period_designation(row: dict[str, str]) -> str:
    return "comparative" if is_comparative(row) else "current"


def parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def analysis_value(row: dict[str, str]) -> tuple[float | None, str]:
    """
    Prefer normalized_value (absolute PKR). Else scale original_value_numeric
    when unit_scale_factor is known. Never invent values.
    Returns (value, value_basis_note).
    """
    if (row.get("is_missing") or "").lower() == "yes":
        return None, "missing"
    norm = parse_float(row.get("normalized_value"))
    if norm is not None:
        return norm, "normalized_value"
    raw = parse_float(row.get("original_value_numeric"))
    scale = parse_float(row.get("unit_scale_factor"))
    unit = (row.get("unit") or "").lower()
    if raw is not None and scale is not None and scale > 0:
        return raw * scale, "scaled_original"
    if raw is not None and unit == "absolute":
        return raw, "original_absolute"
    if raw is not None and unit == "unknown":
        return None, "unit_unknown_unscaled"
    if raw is not None:
        return None, "scale_unavailable"
    return None, "unparseable"


def availability_status(row: dict[str, str], value_note: str) -> str:
    if (row.get("is_missing") or "").lower() == "yes":
        return "missing"
    if value_note == "unit_unknown_unscaled":
        return "unit_unknown"
    if value_note in {"scale_unavailable", "unparseable"}:
        return "unavailable_for_analysis"
    if (row.get("validation_status") or "") == "needs_review":
        return "needs_review"
    return "available"


def build_companies(
    catalog: dict[str, Any],
    coverage: list[dict[str, str]],
    reports: list[dict[str, str]],
    obs: list[dict[str, str]],
) -> list[dict[str, Any]]:
    cov = {r["ticker"]: r for r in coverage}
    pdf_years: dict[str, set[int]] = defaultdict(set)
    for r in reports:
        if r.get("report_type") != "annual":
            continue
        if r.get("status") not in {"downloaded", "already_present"}:
            continue
        pdf_years[r["ticker"]].add(int(r["reporting_year"]))
    obs_years: dict[str, set[int]] = defaultdict(set)
    for r in obs:
        if period_designation(r) == "current":
            obs_years[r["ticker"]].add(int(r["reporting_year"]))

    rows = []
    for c in catalog["companies"]:
        ticker = c["ticker"]
        years = sorted(pdf_years.get(ticker, []))
        missing = [y for y in YEARS if y not in years]
        status = cov.get(ticker, {}).get("sample_status")
        if not status:
            if not years:
                status = "no_local_pdfs"
            elif not missing:
                status = "complete_fy2021_2025"
            else:
                status = "partial"
        rows.append(
            {
                "company_id": ticker,
                "ticker": ticker,
                "company_name": c["company_name"],
                "sector": c["sector"],
                "peer_sector": "cement" if c["sector"] == "cement" else "textile_composite",
                "official_website": c.get("official_website", ""),
                "psx_company_url": c.get("psx_company_url", ""),
                "sample_status": status,
                "annual_years_collected": ";".join(str(y) for y in years) if years else "",
                "missing_annual_years": ";".join(str(y) for y in missing) if missing else "",
                "local_pdf_count": len(years),
                "years_with_observations": ";".join(
                    str(y) for y in sorted(obs_years.get(ticker, []))
                ),
                "observation_count": sum(1 for r in obs if r["ticker"] == ticker),
                "notes": c.get("notes", ""),
            }
        )
    return rows


def build_observations(obs: list[dict[str, str]]) -> list[dict[str, Any]]:
    out = []
    for r in obs:
        designation = period_designation(r)
        value, value_note = analysis_value(r)
        avail = availability_status(r, value_note)
        out.append(
            {
                "observation_id": r["extraction_id"],
                "company_id": r["ticker"],
                "ticker": r["ticker"],
                "company_name": r["company_name"],
                "sector": r["sector"],
                "peer_sector": "cement" if r["sector"] == "cement" else "textile_composite",
                "financial_year": int(r["reporting_year"]),
                "reporting_period": r["reporting_period"],
                "report_frequency": r["report_frequency"],
                "fiscal_year_end_date": r.get("fiscal_year_end_date", ""),
                "metric_name": r["standardized_item_name"],
                "standardized_metric_name": r["standardized_item_name"],
                "original_reported_label": r["original_item_label"],
                "original_value_text": r["original_value_text"],
                "original_value_numeric": r["original_value_numeric"],
                "normalized_value_pkr": r.get("normalized_value", ""),
                "analysis_value_pkr": "" if value is None else f"{value:.6f}".rstrip("0").rstrip("."),
                "analysis_value_source": value_note,
                "availability_status": avail,
                "unit": r["unit"],
                "unit_scale_factor": r.get("unit_scale_factor", ""),
                "currency": r["currency"],
                "value_sign_convention": r.get("value_sign_convention", ""),
                "statement_type": r["statement_type"],
                "reporting_basis": r["statement_basis"],
                "period_designation": designation,
                "comparative_period_label": r.get("comparative_period_label", ""),
                "is_restated_comparative": r.get("is_restated_comparative", ""),
                "is_missing": r.get("is_missing", ""),
                "is_zero": r.get("is_zero", ""),
                "report_id": r["report_id"],
                "source_report_filename": r["source_pdf_filename"],
                "source_pdf_relative_path": r["source_pdf_relative_path"],
                "source_pdf_page_number": r["source_pdf_page_number"],
                "printed_page_label": r.get("printed_page_label", ""),
                "extraction_method": r.get("extraction_method", ""),
                "extraction_confidence": r.get("extraction_confidence", ""),
                "validation_status": r.get("validation_status", ""),
                "notes": r.get("notes", ""),
                "phase5_extraction_id": r["extraction_id"],
            }
        )
    return out


def pick_metric(
    bucket: dict[str, dict[str, Any]], metric: str
) -> tuple[float | None, str]:
    row = bucket.get(metric)
    if not row:
        return None, "unavailable"
    if row["availability_status"] != "available":
        return None, row["availability_status"]
    val = parse_float(row["analysis_value_pkr"])
    if val is None:
        return None, "unavailable_for_analysis"
    return val, "available"


def debt_components(
    bucket: dict[str, dict[str, Any]],
) -> tuple[float | None, str, str]:
    """Return (debt_value, status, method)."""
    lt, lt_s = pick_metric(bucket, "long_term_borrowings")
    st, st_s = pick_metric(bucket, "short_term_borrowings")
    if lt_s == "available" and st_s == "available":
        return (lt or 0.0) + (st or 0.0), "available", "lt_plus_st_borrowings"
    if lt_s == "available" and st_s != "available":
        return lt, "available", "long_term_borrowings_only"
    if st_s == "available" and lt_s != "available":
        return st, "available", "short_term_borrowings_only"
    tl, tl_s = pick_metric(bucket, "total_liabilities")
    if tl_s == "available":
        return tl, "available", "total_liabilities_fallback"
    return None, "unavailable", "insufficient_debt_inputs"


def build_ratios(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # current-period only, keyed by company/year/basis/currency
    current = [r for r in observations if r["period_designation"] == "current"]
    groups: dict[tuple, dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in current:
        key = (
            r["company_id"],
            r["financial_year"],
            r["reporting_basis"],
            r["currency"],
        )
        # Prefer available rows; if duplicate metric, keep higher confidence / first available
        existing = groups[key].get(r["metric_name"])
        if existing is None:
            groups[key][r["metric_name"]] = r
        else:
            # Prefer available over non-available; else higher confidence
            if existing["availability_status"] != "available" and r["availability_status"] == "available":
                groups[key][r["metric_name"]] = r
            elif existing["availability_status"] == r["availability_status"]:
                try:
                    if float(r["extraction_confidence"] or 0) > float(
                        existing["extraction_confidence"] or 0
                    ):
                        groups[key][r["metric_name"]] = r
                except ValueError:
                    pass

    rows: list[dict[str, Any]] = []
    for (company_id, year, basis, currency), bucket in sorted(groups.items()):
        sample = next(iter(bucket.values()))
        for spec in RATIO_SPECS:
            ratio_name = spec["ratio_name"]
            status = "available"
            detail = ""
            num_v = den_v = None
            method = ""

            if ratio_name == "debt_to_equity":
                debt, debt_s, method = debt_components(bucket)
                equity, eq_s = pick_metric(bucket, "equity")
                if debt_s != "available":
                    status = "unavailable"
                    detail = "missing_debt_inputs"
                elif eq_s != "available":
                    status = "unavailable"
                    detail = "missing_equity"
                elif equity == 0:
                    status = "invalid_denominator"
                    detail = "equity_zero"
                else:
                    num_v, den_v = debt, equity
            elif ratio_name == "quick_ratio":
                ca, ca_s = pick_metric(bucket, "current_assets")
                inv, inv_s = pick_metric(bucket, "inventory")
                cl, cl_s = pick_metric(bucket, "current_liabilities")
                if ca_s != "available" or inv_s != "available" or cl_s != "available":
                    status = "unavailable"
                    missing = []
                    if ca_s != "available":
                        missing.append("current_assets")
                    if inv_s != "available":
                        missing.append("inventory")
                    if cl_s != "available":
                        missing.append("current_liabilities")
                    detail = "missing:" + ",".join(missing)
                elif cl == 0:
                    status = "invalid_denominator"
                    detail = "current_liabilities_zero"
                else:
                    num_v, den_v = (ca - inv), cl
                    method = "current_assets_minus_inventory"
            else:
                num_name = spec["numerator"]
                den_name = spec["denominator"]
                num_v, num_s = pick_metric(bucket, num_name)
                den_v, den_s = pick_metric(bucket, den_name)
                if num_s != "available" or den_s != "available":
                    status = "unavailable"
                    missing = []
                    if num_s != "available":
                        missing.append(num_name)
                    if den_s != "available":
                        missing.append(den_name)
                    detail = "missing:" + ",".join(missing)
                elif den_v == 0:
                    status = "invalid_denominator"
                    detail = f"{den_name}_zero"
                else:
                    method = f"{num_name}_over_{den_name}"

            ratio_value = ""
            if status == "available" and num_v is not None and den_v not in (None, 0):
                ratio_value = f"{(num_v / den_v):.8f}".rstrip("0").rstrip(".")

            rows.append(
                {
                    "ratio_id": f"{company_id}_{year}_{basis}_{ratio_name}",
                    "company_id": company_id,
                    "ticker": company_id,
                    "company_name": sample["company_name"],
                    "sector": sample["sector"],
                    "peer_sector": sample["peer_sector"],
                    "financial_year": year,
                    "reporting_basis": basis,
                    "currency": currency,
                    "period_designation": "current",
                    "ratio_name": ratio_name,
                    "formula": spec["formula"],
                    "numerator_metric": spec["numerator"],
                    "denominator_metric": spec["denominator"],
                    "numerator_value_pkr": "" if num_v is None else f"{num_v:.6f}".rstrip("0").rstrip("."),
                    "denominator_value_pkr": "" if den_v is None else f"{den_v:.6f}".rstrip("0").rstrip("."),
                    "ratio_value": ratio_value,
                    "calculation_status": status,
                    "calculation_method": method,
                    "limitation_detail": detail,
                    "unit_note": "ratio_dimensionless_using_absolute_PKR_inputs",
                }
            )
    return rows


def build_temporal(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    current = [
        r
        for r in observations
        if r["period_designation"] == "current" and r["availability_status"] == "available"
    ]
    # key: company, metric, basis, currency -> year -> row
    series: dict[tuple, dict[int, dict[str, Any]]] = defaultdict(dict)
    for r in current:
        key = (r["company_id"], r["metric_name"], r["reporting_basis"], r["currency"])
        year = int(r["financial_year"])
        prev = series[key].get(year)
        if prev is None:
            series[key][year] = r
        else:
            try:
                if float(r["extraction_confidence"] or 0) > float(prev["extraction_confidence"] or 0):
                    series[key][year] = r
            except ValueError:
                pass

    rows: list[dict[str, Any]] = []
    for (company_id, metric, basis, currency), by_year in sorted(series.items()):
        years = sorted(by_year)
        for year in years:
            prev_year = year - 1
            cur = by_year[year]
            if prev_year not in by_year:
                rows.append(
                    {
                        "temporal_id": f"{company_id}_{year}_{basis}_{metric}_yoy",
                        "company_id": company_id,
                        "ticker": company_id,
                        "company_name": cur["company_name"],
                        "sector": cur["sector"],
                        "peer_sector": cur["peer_sector"],
                        "metric_name": metric,
                        "reporting_basis": basis,
                        "currency": currency,
                        "financial_year": year,
                        "prior_financial_year": prev_year,
                        "current_value_pkr": cur["analysis_value_pkr"],
                        "prior_value_pkr": "",
                        "absolute_change_pkr": "",
                        "percent_change": "",
                        "calculation_status": "unavailable",
                        "limitation_detail": "missing_prior_year_observation",
                        "current_observation_id": cur["observation_id"],
                        "prior_observation_id": "",
                    }
                )
                continue
            prior = by_year[prev_year]
            # basis/currency already matched by key
            cur_v = parse_float(cur["analysis_value_pkr"])
            pri_v = parse_float(prior["analysis_value_pkr"])
            if cur_v is None or pri_v is None:
                status = "unavailable"
                detail = "unparseable_value"
                abs_chg = pct = ""
            elif pri_v == 0:
                status = "invalid_denominator"
                detail = "prior_value_zero"
                abs_chg = f"{(cur_v - pri_v):.6f}".rstrip("0").rstrip(".")
                pct = ""
            else:
                status = "available"
                detail = ""
                abs_chg = f"{(cur_v - pri_v):.6f}".rstrip("0").rstrip(".")
                pct = f"{((cur_v - pri_v) / abs(pri_v)):.8f}".rstrip("0").rstrip(".")
            rows.append(
                {
                    "temporal_id": f"{company_id}_{year}_{basis}_{metric}_yoy",
                    "company_id": company_id,
                    "ticker": company_id,
                    "company_name": cur["company_name"],
                    "sector": cur["sector"],
                    "peer_sector": cur["peer_sector"],
                    "metric_name": metric,
                    "reporting_basis": basis,
                    "currency": currency,
                    "financial_year": year,
                    "prior_financial_year": prev_year,
                    "current_value_pkr": cur["analysis_value_pkr"],
                    "prior_value_pkr": prior["analysis_value_pkr"],
                    "absolute_change_pkr": abs_chg,
                    "percent_change": pct,
                    "calculation_status": status,
                    "limitation_detail": detail,
                    "current_observation_id": cur["observation_id"],
                    "prior_observation_id": prior["observation_id"],
                }
            )
    return rows


def build_peer_groups(companies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    cement = [c for c in companies if c["peer_sector"] == "cement"]
    textile = [c for c in companies if c["peer_sector"] == "textile_composite"]
    for group_id, group_name, members, sector in [
        ("peer_cement", "PSX Cement sample", cement, "cement"),
        ("peer_textile_composite", "PSX Textile Composite sample", textile, "textile_composite"),
    ]:
        for c in members:
            rows.append(
                {
                    "peer_group_id": group_id,
                    "peer_group_name": group_name,
                    "peer_sector": sector,
                    "company_id": c["company_id"],
                    "ticker": c["ticker"],
                    "company_name": c["company_name"],
                    "sample_status": c["sample_status"],
                    "comparison_rules": (
                        "Compare only within same peer_group_id, financial_year, "
                        "reporting_basis, currency=PKR, and analysis_value_pkr availability; "
                        "do not mix separate/unconsolidated/consolidated; "
                        "do not mix current with comparative; "
                        "exclude companies with sample_status=no_local_pdfs from active peer panels."
                    ),
                    "active_for_peer_panel": (
                        "yes" if c["sample_status"] != "no_local_pdfs" and int(c["local_pdf_count"]) > 0 else "no"
                    ),
                }
            )
    return rows


def build_data_quality(
    companies: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    ratios: list[dict[str, Any]],
    temporal: list[dict[str, Any]],
    val_src: list[dict[str, str]],
    reports: list[dict[str, str]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(check: str, severity: str, detail: str, count: Any = "", related: str = "") -> None:
        rows.append(
            {
                "check_id": f"P6_{len(rows)+1:04d}_{check}",
                "check_name": check,
                "severity": severity,
                "detail": detail,
                "count": count,
                "related_ids": related,
            }
        )

    add("source_observation_row_count", "info", "Phase 5 observation rows ingested", len(observations))
    add(
        "phase5_source_row_count_match",
        "info" if len(observations) == 6209 else "warn",
        f"Expected Phase 5 count 6209; got {len(observations)}",
        len(observations),
    )

    # Duplicates on observation_id
    ids = [r["observation_id"] for r in observations]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    add(
        "duplicate_observation_ids",
        "error" if dup else "info",
        "Duplicate observation_id values" if dup else "No duplicate observation_id values",
        len(dup),
        ";".join(dup[:20]),
    )

    # Duplicate logical keys among current available
    logical = []
    for r in observations:
        if r["period_designation"] != "current":
            continue
        logical.append(
            (
                r["company_id"],
                r["financial_year"],
                r["reporting_basis"],
                r["metric_name"],
                r["period_designation"],
                r["currency"],
            )
        )
    logical_dups = [k for k, c in Counter(logical).items() if c > 1]
    add(
        "duplicate_current_metric_keys",
        "warn" if logical_dups else "info",
        "Same company/year/basis/metric appears more than once in current period "
        "(ratios builder prefers higher confidence / available)",
        len(logical_dups),
    )

    avail = Counter(r["availability_status"] for r in observations)
    for k, v in sorted(avail.items()):
        add("availability_status_count", "info", k, v)

    period = Counter(r["period_designation"] for r in observations)
    add("current_period_count", "info", "current observations", period.get("current", 0))
    add("comparative_period_count", "info", "comparative observations", period.get("comparative", 0))

    basis = Counter(r["reporting_basis"] for r in observations)
    for k, v in sorted(basis.items()):
        add("reporting_basis_count", "info", k, v)

    # Provenance completeness
    missing_page = sum(1 for r in observations if not str(r.get("source_pdf_page_number") or "").strip())
    missing_file = sum(1 for r in observations if not str(r.get("source_report_filename") or "").strip())
    add("missing_source_page", "error" if missing_page else "info", "Rows lacking source_pdf_page_number", missing_page)
    add("missing_source_filename", "error" if missing_file else "info", "Rows lacking source_report_filename", missing_file)

    # Company mapping
    company_ids = {c["company_id"] for c in companies}
    orphan = sorted({r["company_id"] for r in observations if r["company_id"] not in company_ids})
    add("orphan_observation_companies", "error" if orphan else "info", "Observation tickers not in companies.csv", len(orphan), ";".join(orphan))

    # Sector mapping consistency
    sector_mismatch = [
        r["observation_id"]
        for r in observations
        if (r["sector"] == "cement" and r["peer_sector"] != "cement")
        or (r["sector"] == "textile" and r["peer_sector"] != "textile_composite")
    ]
    add("sector_peer_mapping_mismatch", "error" if sector_mismatch else "info", "sector vs peer_sector inconsistency", len(sector_mismatch))

    # Ratio / temporal statuses
    for name, dataset in [("ratio", ratios), ("temporal", temporal)]:
        st = Counter(r["calculation_status"] for r in dataset)
        for k, v in sorted(st.items()):
            add(f"{name}_calculation_status", "info", k, v)

    # Restated comparative preserved
    restated = sum(1 for r in observations if r.get("is_restated_comparative") == "yes")
    add("restated_comparative_rows_preserved", "info", "is_restated_comparative=yes", restated)

    # Reports with PDFs but no observations
    success_reports = [
        r
        for r in reports
        if r.get("report_type") == "annual" and r.get("status") in {"downloaded", "already_present"}
    ]
    obs_reports = {r["report_id"] for r in observations}
    empty = [r["report_id"] for r in success_reports if r["report_id"] not in obs_reports]
    add(
        "pdfs_without_observations",
        "warn" if empty else "info",
        "Collected annual PDFs with zero Phase 5 observations (extraction failure / no faces)",
        len(empty),
        ";".join(empty),
    )

    # Carry forward Phase 5 validation warning counts
    sev = Counter(r.get("severity") for r in val_src)
    add("phase5_validation_errors", "info", "from validation_report_all.csv", sev.get("error", 0))
    add("phase5_validation_warnings", "info", "from validation_report_all.csv", sev.get("warn", 0))
    add("phase5_validation_info", "info", "from validation_report_all.csv", sev.get("info", 0))

    # Finite ratio values
    bad_ratios = [
        r["ratio_id"]
        for r in ratios
        if r["calculation_status"] == "available"
        and (r["ratio_value"] == "" or not math.isfinite(float(r["ratio_value"])))
    ]
    add("non_finite_available_ratios", "error" if bad_ratios else "info", "Available ratios with non-finite values", len(bad_ratios))

    return rows


def write_quality_report(
    companies: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    ratios: list[dict[str, Any]],
    temporal: list[dict[str, Any]],
    peers: list[dict[str, Any]],
    quality: list[dict[str, Any]],
) -> None:
    err = sum(1 for r in quality if r["severity"] == "error")
    warn = sum(1 for r in quality if r["severity"] == "warn")
    ratio_ok = sum(1 for r in ratios if r["calculation_status"] == "available")
    temp_ok = sum(1 for r in temporal if r["calculation_status"] == "available")
    lines = [
        "# FinSight Phase 6 — Canonical Dataset Quality Report",
        "",
        f"Generated (UTC): `{utc_now()}`",
        "",
        "## Authoritative inputs",
        "",
        "- `data/processed/financial_observations_all.csv` (Phase 5)",
        "- `data/processed/validation_report_all.csv`",
        "- `data/psx_collection/company_catalog.json`",
        "- `data/metadata/reports.csv`",
        "- `data/metadata/company_coverage_audit.csv`",
        "- `data/metadata/reporting_basis_taxonomy.md`",
        "",
        "## Output directory",
        "",
        "`data/processed/phase6/`",
        "",
        "## Row counts",
        "",
        f"| Dataset | Rows |",
        f"| --- | ---: |",
        f"| companies.csv | {len(companies)} |",
        f"| financial_observations.csv | {len(observations)} |",
        f"| financial_ratios.csv | {len(ratios)} |",
        f"| temporal_metrics.csv | {len(temporal)} |",
        f"| peer_groups.csv | {len(peers)} |",
        f"| data_quality.csv | {len(quality)} |",
        "",
        "## Validation summary",
        "",
        f"- Phase 6 quality errors: **{err}**",
        f"- Phase 6 quality warnings: **{warn}**",
        f"- Ratios calculated successfully: **{ratio_ok}** / {len(ratios)}",
        f"- Temporal YoY calculated successfully: **{temp_ok}** / {len(temporal)}",
        f"- Current / comparative observations: "
        f"**{sum(1 for r in observations if r['period_designation']=='current')}** / "
        f"**{sum(1 for r in observations if r['period_designation']=='comparative')}**",
        "",
        "## Schema notes",
        "",
        "- Observations preserve original labels, units, values, PDF path/page, extraction and validation status.",
        "- `analysis_value_pkr` is derived only when unit scaling is known; originals remain untouched.",
        "- `reporting_basis` retains separate / unconsolidated / consolidated distinctions.",
        "- Comparative and restated comparative rows are retained; current values are not replaced.",
        "- Ratios and temporal metrics use current-period rows only and never cross reporting bases.",
        "",
        "## Ratio formulas",
        "",
    ]
    for spec in RATIO_SPECS:
        lines.append(f"- **{spec['ratio_name']}**: `{spec['formula']}`")
    lines.extend(
        [
            "",
            "## Unresolved limitations",
            "",
            "- ADMM has no local annual PDFs / observations.",
            "- ACPL and POWER lack FY2021 PDFs.",
            "- ANL FY2023–FY2025 PDFs produced no Phase 5 observations (extraction failure).",
            "- Observations with `unit=unknown` lack `analysis_value_pkr` and are excluded from ratios/YoY.",
            "- Quick ratio requires inventory; debt-to-equity may fall back to total_liabilities when borrowings absent.",
            "- Peer panels must still filter by reporting_basis and year at analysis time.",
            "- Anomaly detection is intentionally not implemented in Phase 6.",
            "",
            "## Restrictions honored",
            "",
            "- Phase 4 / Phase 5 / pilot outputs not overwritten.",
            "- Next.js application not modified.",
            "- No fabricated financial values.",
            "- No git commit/push performed by this script.",
            "",
        ]
    )
    (OUT / "phase6_quality_report.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "ratio_formulas.md").write_text(
        "\n".join(
            [
                "# Phase 6 ratio formulas",
                "",
                *[f"- **{s['ratio_name']}**: `{s['formula']}`" for s in RATIO_SPECS],
                "",
                "## Missing-input policy",
                "",
                "- If any required input lacks an available absolute-PKR analysis value, "
                "`calculation_status=unavailable` and `ratio_value` is left blank.",
                "- Zero denominators yield `invalid_denominator`.",
                "- No imputed or invented inputs.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def main() -> None:
    assert OBS_SRC.exists(), f"Missing Phase 5 observations: {OBS_SRC}"
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    coverage = read_csv(COVERAGE) if COVERAGE.exists() else []
    reports = read_csv(REPORTS)
    obs_src = read_csv(OBS_SRC)
    val_src = read_csv(VAL_SRC) if VAL_SRC.exists() else []

    # Guard: do not touch phase4/pilot/phase5 source files (read-only usage)
    companies = build_companies(catalog, coverage, reports, obs_src)
    observations = build_observations(obs_src)
    ratios = build_ratios(observations)
    temporal = build_temporal(observations)
    peers = build_peer_groups(companies)
    quality = build_data_quality(companies, observations, ratios, temporal, val_src, reports)

    OUT.mkdir(parents=True, exist_ok=True)

    write_csv(
        OUT / "companies.csv",
        companies,
        [
            "company_id",
            "ticker",
            "company_name",
            "sector",
            "peer_sector",
            "official_website",
            "psx_company_url",
            "sample_status",
            "annual_years_collected",
            "missing_annual_years",
            "local_pdf_count",
            "years_with_observations",
            "observation_count",
            "notes",
        ],
    )
    write_csv(
        OUT / "financial_observations.csv",
        observations,
        [
            "observation_id",
            "company_id",
            "ticker",
            "company_name",
            "sector",
            "peer_sector",
            "financial_year",
            "reporting_period",
            "report_frequency",
            "fiscal_year_end_date",
            "metric_name",
            "standardized_metric_name",
            "original_reported_label",
            "original_value_text",
            "original_value_numeric",
            "normalized_value_pkr",
            "analysis_value_pkr",
            "analysis_value_source",
            "availability_status",
            "unit",
            "unit_scale_factor",
            "currency",
            "value_sign_convention",
            "statement_type",
            "reporting_basis",
            "period_designation",
            "comparative_period_label",
            "is_restated_comparative",
            "is_missing",
            "is_zero",
            "report_id",
            "source_report_filename",
            "source_pdf_relative_path",
            "source_pdf_page_number",
            "printed_page_label",
            "extraction_method",
            "extraction_confidence",
            "validation_status",
            "notes",
            "phase5_extraction_id",
        ],
    )
    write_csv(
        OUT / "financial_ratios.csv",
        ratios,
        [
            "ratio_id",
            "company_id",
            "ticker",
            "company_name",
            "sector",
            "peer_sector",
            "financial_year",
            "reporting_basis",
            "currency",
            "period_designation",
            "ratio_name",
            "formula",
            "numerator_metric",
            "denominator_metric",
            "numerator_value_pkr",
            "denominator_value_pkr",
            "ratio_value",
            "calculation_status",
            "calculation_method",
            "limitation_detail",
            "unit_note",
        ],
    )
    write_csv(
        OUT / "temporal_metrics.csv",
        temporal,
        [
            "temporal_id",
            "company_id",
            "ticker",
            "company_name",
            "sector",
            "peer_sector",
            "metric_name",
            "reporting_basis",
            "currency",
            "financial_year",
            "prior_financial_year",
            "current_value_pkr",
            "prior_value_pkr",
            "absolute_change_pkr",
            "percent_change",
            "calculation_status",
            "limitation_detail",
            "current_observation_id",
            "prior_observation_id",
        ],
    )
    write_csv(
        OUT / "peer_groups.csv",
        peers,
        [
            "peer_group_id",
            "peer_group_name",
            "peer_sector",
            "company_id",
            "ticker",
            "company_name",
            "sample_status",
            "comparison_rules",
            "active_for_peer_panel",
        ],
    )
    write_csv(
        OUT / "data_quality.csv",
        quality,
        ["check_id", "check_name", "severity", "detail", "count", "related_ids"],
    )
    write_quality_report(companies, observations, ratios, temporal, peers, quality)

    print(f"Wrote Phase 6 datasets to {OUT}")
    print(
        "counts",
        {
            "companies": len(companies),
            "observations": len(observations),
            "ratios": len(ratios),
            "temporal": len(temporal),
            "peers": len(peers),
            "quality": len(quality),
            "errors": sum(1 for r in quality if r["severity"] == "error"),
            "warnings": sum(1 for r in quality if r["severity"] == "warn"),
            "ratios_available": sum(1 for r in ratios if r["calculation_status"] == "available"),
            "temporal_available": sum(1 for r in temporal if r["calculation_status"] == "available"),
        },
    )


if __name__ == "__main__":
    main()
