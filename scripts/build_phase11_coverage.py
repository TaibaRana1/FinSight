#!/usr/bin/env python3
"""
Phase 11A — Build company coverage metadata from actual observations.

Read-only over Phase 4–10 experimental outputs and financial values.
Writes only under data/processed/phase11/.
"""
from __future__ import annotations

import csv
import hashlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASE6 = ROOT / "data" / "processed" / "phase6"
PHASE7 = ROOT / "data" / "processed" / "phase7"
PHASE8 = ROOT / "data" / "processed" / "phase8"
OUT = ROOT / "data" / "processed" / "phase11"
RAW = ROOT / "data" / "raw" / "psx"

TARGET_YEARS = (2021, 2022, 2023, 2024, 2025)

INCOME_METRICS = frozenset(
    {
        "revenue",
        "cost_of_sales",
        "gross_profit",
        "operating_profit",
        "profit_after_tax",
        "finance_cost",
    }
)
BALANCE_METRICS = frozenset(
    {
        "total_assets",
        "total_liabilities",
        "equity",
        "current_assets",
        "current_liabilities",
        "inventory",
        "trade_receivables",
        "short_term_borrowings",
        "long_term_borrowings",
        "cash_and_cash_equivalents",
    }
)
CASHFLOW_METRICS = frozenset(
    {
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditure",
        "net_change_in_cash",
    }
)
# Core set for cross-statement research foundation at company-year level
CORE_CROSS_METRICS = frozenset(
    {
        "revenue",
        "profit_after_tax",
        "operating_cash_flow",
        "total_assets",
        "equity",
    }
)

INTEGRITY_TARGETS = [
    "data/processed/phase6/companies.csv",
    "data/processed/phase6/financial_observations.csv",
    "data/processed/phase6/financial_ratios.csv",
    "data/processed/phase6/peer_groups.csv",
    "data/processed/phase7/peer_anomaly_results.csv",
    "data/processed/phase8/cross_statement_results.csv",
    "data/processed/phase9/unified_findings.csv",
    "data/processed/phase9/explanations.csv",
    "data/processed/phase10/phase7_stability_results.csv",
    "data/processed/phase10/phase10_summary_metrics.csv",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(row)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_integrity(path: Path) -> None:
    rows = []
    for rel in INTEGRITY_TARGETS:
        p = ROOT / rel
        rows.append(
            {
                "path": rel,
                "sha256": sha256(p),
                "bytes": str(p.stat().st_size),
                "captured_utc": utc_now(),
                "note": "pre_phase11_build_read_only",
            }
        )
    write_csv(path, rows)


def list_annual_pdfs(company_id: str, sector: str) -> dict[int, Path]:
    """Map FY -> PDF path under data/raw/psx/<sector>/<ticker>/annual/."""
    found: dict[int, Path] = {}
    base = RAW / sector / company_id / "annual"
    if not base.is_dir():
        # try peer sector folder names
        for alt in ("cement", "textile"):
            base = RAW / alt / company_id / "annual"
            if base.is_dir():
                break
    if not base.is_dir():
        return found
    for pdf in base.glob("*.pdf"):
        name = pdf.stem.upper()
        for y in TARGET_YEARS:
            if f"FY{y}" in name or f"_{y}" in name or name.endswith(str(y)):
                found[y] = pdf
                break
    return found


def years_set(text: str) -> set[int]:
    out: set[int] = set()
    for part in (text or "").replace(",", ";").split(";"):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


def fmt_years(years: set[int] | list[int]) -> str:
    return ";".join(str(y) for y in sorted(years))


def max_peer_bucket_size(
    company_id: str, ratios: list[dict[str, str]]
) -> int:
    buckets: dict[tuple[str, str, str, str], set[str]] = defaultdict(set)
    for r in ratios:
        if r.get("calculation_status") != "available":
            continue
        if r.get("period_designation") != "current":
            continue
        if r.get("currency") != "PKR":
            continue
        key = (
            r.get("peer_sector", ""),
            str(r.get("financial_year", "")),
            r.get("reporting_basis", ""),
            r.get("ratio_name", ""),
        )
        buckets[key].add(r["company_id"])
    sizes = [len(members) for members in buckets.values() if company_id in members]
    return max(sizes) if sizes else 0


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write_integrity(OUT / "pre_phase11_source_integrity_hashes.csv")

    companies = read_csv(PHASE6 / "companies.csv")
    observations = read_csv(PHASE6 / "financial_observations.csv")
    ratios = read_csv(PHASE6 / "financial_ratios.csv")
    p7 = read_csv(PHASE7 / "peer_anomaly_results.csv")
    p8 = read_csv(PHASE8 / "cross_statement_results.csv")

    p7_companies = sorted({r["company_id"] for r in p7})
    p7_company_years = {
        (r["company_id"], int(r["financial_year"])) for r in p7
    }
    p8_companies = sorted({r["company_id"] for r in p8})

    # Index observations
    obs_by_co: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in observations:
        obs_by_co[r["company_id"]].append(r)

    ratios_by_co: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in ratios:
        ratios_by_co[r["company_id"]].append(r)

    company_rows: list[dict[str, str]] = []
    year_rows: list[dict[str, str]] = []

    for co in sorted(companies, key=lambda x: x["company_id"]):
        cid = co["company_id"]
        sector = co.get("sector", "")
        peer_sector = co.get("peer_sector", "")
        pdfs = list_annual_pdfs(cid, sector)
        report_count = len(pdfs)
        # catalog local_pdf_count as secondary
        catalog_pdf = int(co.get("local_pdf_count") or 0)
        if report_count == 0 and catalog_pdf:
            report_count = catalog_pdf  # filesystem layout may differ; prefer disk then catalog

        obs_rows = obs_by_co.get(cid, [])
        current_obs = [r for r in obs_rows if r.get("period_designation") == "current"]
        available_obs = [
            r for r in current_obs if r.get("availability_status") == "available"
        ]
        obs_years = {int(r["financial_year"]) for r in current_obs if r.get("financial_year")}
        avail_years = {
            int(r["financial_year"]) for r in available_obs if r.get("financial_year")
        }

        # processed years = years with any observation rows
        processed_years = obs_years
        processed_report_count = len(processed_years)

        missing_in_target = [y for y in TARGET_YEARS if y not in obs_years]
        # Observation presence for each target year (may still be unit_unknown-only).
        has_obs_each_target_year = all(y in obs_years for y in TARGET_YEARS)
        # Research-usable completeness: each target year has ≥1 absolute-PKR available obs.
        # unit_unknown-only years do NOT count as complete coverage for CCAI capabilities.
        complete_fy = (
            "yes"
            if all(y in avail_years for y in TARGET_YEARS)
            else "no"
        )
        missing_available_pkr_years = [y for y in TARGET_YEARS if y not in avail_years]

        ratio_rows = ratios_by_co.get(cid, [])
        avail_ratios = [
            r
            for r in ratio_rows
            if r.get("calculation_status") == "available"
            and r.get("period_designation") == "current"
        ]
        avail_ratio_years = {
            int(r["financial_year"]) for r in avail_ratios if r.get("financial_year")
        }

        max_bucket = max_peer_bucket_size(cid, ratios)
        primary_p7 = cid in p7_companies

        # Exclusion / eligibility reason (document current state; do not reassign basis/units)
        exclusion = ""
        peer_eligible = "no"
        if not obs_rows:
            exclusion = "no_financial_observations"
            catalog_status = "catalog_only_no_observations"
        elif not avail_ratios:
            exclusion = "zero_available_ratios"
            catalog_status = "observations_present_no_available_ratios"
            if all(
                r.get("availability_status") == "unit_unknown"
                for r in current_obs
                if r.get("availability_status")
            ) and current_obs:
                exclusion = "zero_available_ratios_unit_unknown_dominant"
        elif max_bucket < 4:
            exclusion = (
                f"peer_group_size_insufficient_max_comparable_bucket={max_bucket}"
                f"_reporting_bases="
                + ",".join(
                    sorted(
                        {
                            r.get("reporting_basis", "")
                            for r in avail_ratios
                            if r.get("reporting_basis")
                        }
                    )
                )
            )
            catalog_status = "ratios_available_not_peer_eligible_n4"
        else:
            peer_eligible = "yes"
            catalog_status = "peer_eligible_under_n4_rule"
            if not primary_p7:
                exclusion = "peer_eligible_by_bucket_size_but_absent_from_stored_phase7_results"
            else:
                exclusion = ""

        if cid == "ADMM":
            catalog_status = "no_local_pdfs"
            exclusion = "no_local_pdfs_no_observations"
            peer_eligible = "no"
            complete_fy = "no"

        # Statement coverage across all years (company-level summary)
        avail_metrics = {r["metric_name"] for r in available_obs}
        income_cov = "yes" if avail_metrics & INCOME_METRICS else "no"
        balance_cov = "yes" if avail_metrics & BALANCE_METRICS else "no"
        cash_cov = "yes" if avail_metrics & CASHFLOW_METRICS else "no"

        first_y = min(obs_years) if obs_years else ""
        last_y = max(obs_years) if obs_years else ""

        # Usable metric count = distinct available current metrics
        usable_metric_count = len(avail_metrics)

        # Phase8 participation (has any result rows)
        phase8_participant = "yes" if cid in p8_companies else "no"

        # Legacy misleading status from phase6 companies.csv (preserved for audit)
        legacy_status = co.get("sample_status", "")

        company_rows.append(
            {
                "company_id": cid,
                "company_name": co.get("company_name", ""),
                "ticker": co.get("ticker", cid),
                "sector": sector,
                "peer_sector": peer_sector,
                "catalog_status": catalog_status,
                "legacy_phase6_sample_status": legacy_status,
                "report_count": str(report_count if report_count else catalog_pdf),
                "processed_report_count": str(processed_report_count),
                "available_financial_years": fmt_years(obs_years),
                "available_absolute_pkr_years": fmt_years(avail_years),
                "missing_financial_years": fmt_years(set(missing_in_target)),
                "missing_available_pkr_years": fmt_years(set(missing_available_pkr_years)),
                "has_current_observation_each_target_year": (
                    "yes" if has_obs_each_target_year else "no"
                ),
                "first_financial_year": str(first_y),
                "last_financial_year": str(last_y),
                "complete_fy2021_2025": complete_fy,
                "complete_fy2021_2025_definition": (
                    "yes_only_if_each_of_2021_2025_has_at_least_one_current_period_"
                    "observation_with_availability_status_available_absolute_pkr; "
                    "unit_unknown_only_years_do_not_count; first_last_span_alone_insufficient"
                ),
                "observation_count_total": str(len(obs_rows)),
                "observation_count_current": str(len(current_obs)),
                "observation_count_available_pkr": str(len(available_obs)),
                "usable_metric_count_available_pkr": str(usable_metric_count),
                "income_statement_coverage": income_cov,
                "balance_sheet_coverage": balance_cov,
                "cash_flow_coverage": cash_cov,
                "available_ratio_count": str(len(avail_ratios)),
                "available_ratio_years": fmt_years(avail_ratio_years),
                "max_comparable_peer_bucket_size": str(max_bucket),
                "peer_eligible": peer_eligible,
                "primary_phase7_participant": "yes" if primary_p7 else "no",
                "phase8_result_rows_present": phase8_participant,
                "exclusion_reason": exclusion,
                "reporting_bases_observed": ";".join(
                    sorted(
                        {
                            r.get("reporting_basis", "")
                            for r in current_obs
                            if r.get("reporting_basis")
                        }
                    )
                ),
                "metadata_source": (
                    "phase6_observations+phase6_ratios+phase7_results+raw_pdf_inventory"
                ),
                "verification_status": "computed_from_source_records",
                "metadata_generated_utc": utc_now(),
            }
        )

        # Per company-year rows for target window
        for y in TARGET_YEARS:
            y_obs = [r for r in current_obs if int(r.get("financial_year") or 0) == y]
            y_avail = [
                r for r in y_obs if r.get("availability_status") == "available"
            ]
            y_metrics = {r["metric_name"] for r in y_avail}
            y_ratios = [
                r
                for r in avail_ratios
                if int(r.get("financial_year") or 0) == y
            ]
            pdf = pdfs.get(y)
            annual_report_available = "yes" if (pdf or y in years_set(co.get("annual_years_collected", ""))) else "no"
            if cid == "ADMM":
                annual_report_available = "no"

            # If catalog says collected but no disk pdf found, trust catalog years_collected
            collected_years = years_set(co.get("annual_years_collected", ""))
            if y in collected_years:
                annual_report_available = "yes"

            report_processed = "yes" if y_obs else "no"
            observations_available = "yes" if y_obs else "no"
            income_ok = "yes" if y_metrics & INCOME_METRICS else "no"
            balance_ok = "yes" if y_metrics & BALANCE_METRICS else "no"
            cash_ok = "yes" if y_metrics & CASHFLOW_METRICS else "no"
            core_ok = "yes" if CORE_CROSS_METRICS.issubset(y_metrics) else "no"
            ratios_ok = "yes" if y_ratios else "no"

            # Peer eligibility at company-year: in stored P7 OR has available ratio
            # in a bucket that would be size>=4 — approximate: has available ratio
            # and company-level peer_eligible, and year has ratio
            cy_peer = "no"
            if (cid, y) in p7_company_years:
                cy_peer = "yes"
            elif peer_eligible == "yes" and y_ratios:
                cy_peer = "potentially_yes_has_ratio_not_in_stored_phase7_cell"

            # Coverage status
            if annual_report_available == "no" and not y_obs:
                coverage_status = "missing_report"
            elif annual_report_available == "yes" and not y_obs:
                coverage_status = "missing_observations"
            elif y_obs and not y_avail and not y_ratios:
                coverage_status = "insufficient_metrics"
            elif y_obs and core_ok == "no":
                coverage_status = "partial"
            elif y_ratios and cy_peer == "no" and peer_eligible == "no":
                coverage_status = "not_peer_eligible"
            elif y_avail and core_ok == "yes" and ratios_ok == "yes":
                coverage_status = "complete"
            elif y_obs:
                coverage_status = "partial"
            else:
                coverage_status = "not_evaluated"

            # Source report filename if known
            source_report = ""
            if y_obs:
                source_report = y_obs[0].get("source_report_filename", "")
            elif pdf:
                source_report = pdf.name

            year_rows.append(
                {
                    "company_id": cid,
                    "ticker": co.get("ticker", cid),
                    "sector": sector,
                    "peer_sector": peer_sector,
                    "financial_year": str(y),
                    "annual_report_available": annual_report_available,
                    "report_processed": report_processed,
                    "observations_available": observations_available,
                    "observation_count_current": str(len(y_obs)),
                    "available_pkr_observation_count": str(len(y_avail)),
                    "income_statement_available": income_ok,
                    "balance_sheet_available": balance_ok,
                    "cash_flow_statement_available": cash_ok,
                    "required_core_metrics_complete": core_ok,
                    "required_core_metrics_definition": "revenue+profit_after_tax+operating_cash_flow+total_assets+equity",
                    "available_metric_names": ";".join(sorted(y_metrics)),
                    "ratios_available": ratios_ok,
                    "available_ratio_count": str(len(y_ratios)),
                    "peer_eligible": cy_peer,
                    "in_primary_phase7_results": (
                        "yes" if (cid, y) in p7_company_years else "no"
                    ),
                    "source_report": source_report,
                    "reporting_bases_observed": ";".join(
                        sorted(
                            {
                                r.get("reporting_basis", "")
                                for r in y_obs
                                if r.get("reporting_basis")
                            }
                        )
                    ),
                    "coverage_status": coverage_status,
                    "metadata_generated_utc": utc_now(),
                }
            )

    write_csv(OUT / "company_coverage_metadata.csv", company_rows)
    write_csv(OUT / "company_year_coverage.csv", year_rows)

    # Summary sidecar for reports
    summary = {
        "catalog_companies": len(company_rows),
        "with_observations": sum(
            1 for r in company_rows if int(r["observation_count_total"]) > 0
        ),
        "complete_fy2021_2025": sum(
            1 for r in company_rows if r["complete_fy2021_2025"] == "yes"
        ),
        "phase7_participants": sum(
            1 for r in company_rows if r["primary_phase7_participant"] == "yes"
        ),
        "peer_eligible": sum(1 for r in company_rows if r["peer_eligible"] == "yes"),
        "anl_complete_flag": next(
            r["complete_fy2021_2025"]
            for r in company_rows
            if r["company_id"] == "ANL"
        ),
        "anl_years": next(
            r["available_financial_years"]
            for r in company_rows
            if r["company_id"] == "ANL"
        ),
    }
    (OUT / "coverage_build_summary.txt").write_text(
        "\n".join(f"{k}={v}" for k, v in summary.items()) + "\n", encoding="utf-8"
    )
    print("Phase 11A coverage build complete:", OUT)
    for k, v in summary.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    build()
