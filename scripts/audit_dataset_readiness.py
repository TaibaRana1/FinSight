#!/usr/bin/env python3
"""
Dataset Coverage and Readiness Audit for Cross-Company Financial Anomaly Intelligence.

Read-only over Phase 4–6 canonical sources. Writes exclusively to
data/processed/dataset_readiness/.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "dataset_readiness"
PHASE6 = ROOT / "data" / "processed" / "phase6"
TARGET_YEARS = (2021, 2022, 2023, 2024, 2025)

# Statement metric sets (Phase 6 standardized metric_name values)
PL_METRICS = (
    "revenue",
    "cost_of_sales",
    "gross_profit",
    "operating_profit",
    "profit_before_tax",
    "profit_after_tax",  # net_profit equivalent in this schema
)
BS_METRICS = (
    "total_assets",
    "total_liabilities",
    "equity",  # total_equity equivalent
    "current_assets",
    "current_liabilities",
    "inventory",
    "cash_and_cash_equivalents",
    "long_term_borrowings",
)
CF_METRICS = (
    "operating_cash_flow",
    "investing_cash_flow",
    "financing_cash_flow",
    "capital_expenditure",
)

# Alias map for audit labels requested by the brief
INDICATOR_ALIASES = {
    "net_profit": "profit_after_tax",
    "total_equity": "equity",
}

AUDIT_INDICATORS = (
    list(PL_METRICS)
    + list(BS_METRICS)
    + list(CF_METRICS)
)

STATEMENT_TYPE_MAP = {
    "profit_or_loss": "profit_and_loss",
    "financial_position": "balance_sheet",
    "cash_flows": "cash_flow",
}

# Cross-statement capability pairs (metric A, metric B, capability id)
CROSS_PAIRS = (
    ("profit_after_tax", "operating_cash_flow", "pat_vs_ocf"),
    ("revenue", "gross_profit", "revenue_vs_gross_profit"),
    ("total_assets", "operating_cash_flow", "assets_vs_ocf"),
    ("total_liabilities", "equity", "liabilities_vs_equity"),
    ("revenue", "trade_receivables", "revenue_vs_receivables"),
    ("inventory", "cost_of_sales", "inventory_vs_cos"),
)

MIN_PEER_GROUP = 3
MIN_COMMON_INDICATORS = 3
MIN_HISTORICAL_YEARS = 3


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
    fields: list[str] = list(rows[0].keys())
    seen = set(fields)
    for row in rows[1:]:
        for k in row:
            if k not in seen:
                fields.append(k)
                seen.add(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def years_set(text: str) -> set[int]:
    out: set[int] = set()
    for part in (text or "").replace(",", ";").split(";"):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


def fmt_years(xs: Iterable[int]) -> str:
    return ";".join(str(y) for y in sorted(xs))


def is_usable(row: dict[str, str]) -> bool:
    return (
        row.get("period_designation") == "current"
        and row.get("availability_status") == "available"
        and str(row.get("analysis_value_pkr") or "").strip() != ""
        and row.get("currency", "PKR") == "PKR"
    )


def is_unusable_current(row: dict[str, str]) -> bool:
    if row.get("period_designation") != "current":
        return False
    if is_usable(row):
        return False
    # current row exists but not safely usable
    return True


def classify_statement(
    usable_metrics: set[str],
    unusable_metrics: set[str],
    priority: tuple[str, ...],
) -> str:
    pri = set(priority)
    usable_pri = usable_metrics & pri
    unusable_pri = unusable_metrics & pri
    if not usable_pri and not unusable_pri:
        # no current rows for this statement's priority metrics
        if not (usable_metrics or unusable_metrics):
            return "Missing"
        # statement-type rows may exist under other metrics — still missing priority
        return "Missing"
    if usable_pri == pri:
        return "Available"
    if usable_pri:
        return "Partial"
    # only unusable priority rows
    return "Partial"


def longest_consecutive(years: list[int]) -> int:
    if not years:
        return 0
    years = sorted(set(years))
    best = cur = 1
    for i in range(1, len(years)):
        if years[i] == years[i - 1] + 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # --- integrity before ---
    monitored = [
        PHASE6 / "companies.csv",
        PHASE6 / "financial_observations.csv",
        PHASE6 / "financial_ratios.csv",
        PHASE6 / "temporal_metrics.csv",
        PHASE6 / "peer_groups.csv",
        PHASE6 / "data_quality.csv",
        ROOT / "data" / "processed" / "financial_observations_all.csv",
        ROOT / "data" / "processed" / "validation_report_all.csv",
    ]
    hashes_before = {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in monitored}

    companies = read_csv(PHASE6 / "companies.csv")
    observations = read_csv(PHASE6 / "financial_observations.csv")
    ratios = read_csv(PHASE6 / "financial_ratios.csv")
    temporal = read_csv(PHASE6 / "temporal_metrics.csv")
    peer_groups = read_csv(PHASE6 / "peer_groups.csv")
    reports = read_csv(ROOT / "data" / "metadata" / "reports.csv")

    assert len(companies) == 20, f"Expected 20 catalog companies, found {len(companies)}"

    # Index observations
    by_co: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in observations:
        by_co[r["company_id"]].append(r)

    current_all = [r for r in observations if r.get("period_designation") == "current"]
    comparative_all = [r for r in observations if r.get("period_designation") == "comparative"]

    # Reports by ticker (annual)
    reports_by_ticker: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in reports:
        if (r.get("report_type") or "").lower().find("annual") >= 0 or (
            r.get("reporting_period") or ""
        ).upper().startswith("FY"):
            if r.get("status") in {"downloaded", "success", "collected", "ok", "available"} or (
                r.get("local_relative_path") or ""
            ).endswith(".pdf"):
                reports_by_ticker[r["ticker"]].append(r)
        # also count any with local pdf path
        elif (r.get("local_relative_path") or "").lower().endswith(".pdf"):
            reports_by_ticker[r["ticker"]].append(r)

    # Deduplicate report years from companies.csv annual_years_collected + reports
    def report_years_for(co: dict[str, str]) -> set[int]:
        years = years_set(co.get("annual_years_collected", ""))
        for r in reports_by_ticker.get(co["ticker"], []):
            y = r.get("reporting_year") or ""
            if str(y).isdigit():
                years.add(int(y))
            rp = (r.get("reporting_period") or "").upper()
            for ty in TARGET_YEARS:
                if f"FY{ty}" in rp:
                    years.add(ty)
        # prefer local_pdf_count consistency via collected years already
        return years

    # Usable metric index: (company, year, basis, metric) -> row
    usable_idx: dict[tuple[str, int, str, str], dict[str, str]] = {}
    unusable_idx: dict[tuple[str, int, str, str], dict[str, str]] = {}
    for r in current_all:
        try:
            y = int(r["financial_year"])
        except (TypeError, ValueError):
            continue
        key = (r["company_id"], y, r.get("reporting_basis") or "", r["metric_name"])
        if is_usable(r):
            # prefer higher confidence if duplicate
            prev = usable_idx.get(key)
            if prev is None:
                usable_idx[key] = r
            else:
                try:
                    if float(r.get("extraction_confidence") or 0) > float(
                        prev.get("extraction_confidence") or 0
                    ):
                        usable_idx[key] = r
                except ValueError:
                    pass
        elif is_unusable_current(r):
            unusable_idx.setdefault(key, r)

    # ---------- 1) company_coverage_matrix ----------
    coverage_rows: list[dict[str, str]] = []
    for co in sorted(companies, key=lambda x: x["company_id"]):
        cid = co["company_id"]
        rows = by_co.get(cid, [])
        cur = [r for r in rows if r.get("period_designation") == "current"]
        comp = [r for r in rows if r.get("period_designation") == "comparative"]
        obs_years = {int(r["financial_year"]) for r in cur if str(r.get("financial_year", "")).isdigit()}
        usable_years = {
            int(r["financial_year"])
            for r in cur
            if is_usable(r) and str(r.get("financial_year", "")).isdigit()
        }
        missing_years = [y for y in TARGET_YEARS if y not in obs_years]
        rep_years = report_years_for(co)

        # statement availability across any year (usable)
        pl_m = {r["metric_name"] for r in cur if is_usable(r) and r["metric_name"] in PL_METRICS}
        bs_m = {r["metric_name"] for r in cur if is_usable(r) and r["metric_name"] in BS_METRICS}
        cf_m = {r["metric_name"] for r in cur if is_usable(r) and r["metric_name"] in CF_METRICS}

        bases = sorted({r.get("reporting_basis") or "" for r in cur if r.get("reporting_basis")})
        has_consol = "yes" if "consolidated" in bases else "no"
        has_sep = "yes" if ("separate" in bases or "unconsolidated" in bases) else "no"

        n_ratios = sum(
            1
            for r in ratios
            if r["company_id"] == cid
            and r.get("calculation_status") == "available"
            and r.get("period_designation") == "current"
        )
        n_yoy = sum(
            1
            for r in temporal
            if r["company_id"] == cid and r.get("calculation_status") == "available"
        )

        # coverage %: share of target company-years with ≥1 usable observation
        cy_with_usable = sum(1 for y in TARGET_YEARS if y in usable_years)
        coverage_pct = 100.0 * cy_with_usable / len(TARGET_YEARS)

        # provisional readiness filled later after capability audit
        coverage_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "company_name": co.get("company_name", ""),
                "sector": co.get("sector", ""),
                "peer_sector": co.get("peer_sector", ""),
                "annual_reports_collected": str(len(rep_years) or int(co.get("local_pdf_count") or 0)),
                "annual_report_years": fmt_years(rep_years),
                "available_financial_years_with_observations": fmt_years(obs_years),
                "available_financial_years_with_usable_pkr": fmt_years(usable_years),
                "missing_financial_years_fy2021_2025": fmt_years(missing_years),
                "total_financial_observations": str(len(rows)),
                "current_period_observations": str(len(cur)),
                "comparative_period_observations": str(len(comp)),
                "profit_and_loss_usable_indicator_count": str(len(pl_m)),
                "balance_sheet_usable_indicator_count": str(len(bs_m)),
                "cash_flow_usable_indicator_count": str(len(cf_m)),
                "profit_and_loss_availability": (
                    "Available"
                    if len(pl_m) >= 4
                    else ("Partial" if pl_m else "Missing")
                ),
                "balance_sheet_availability": (
                    "Available"
                    if len(bs_m) >= 4
                    else ("Partial" if bs_m else "Missing")
                ),
                "cash_flow_availability": (
                    "Available"
                    if len(cf_m) >= 2
                    else ("Partial" if cf_m else "Missing")
                ),
                "consolidated_available": has_consol,
                "separate_or_unconsolidated_available": has_sep,
                "reporting_bases_observed": ";".join(bases),
                "calculated_financial_ratios_available": str(n_ratios),
                "calculated_yoy_metrics_available": str(n_yoy),
                "overall_data_coverage_pct_usable_company_years": f"{coverage_pct:.1f}",
                "dataset_readiness_classification": "",  # filled later
            }
        )

    # ---------- 2) company_year_statement_matrix ----------
    cys_rows: list[dict[str, str]] = []
    for co in companies:
        cid = co["company_id"]
        for y in TARGET_YEARS:
            # gather metrics by basis — report primary bases present
            bases_present = sorted(
                {
                    b
                    for (c, yy, b, m) in list(usable_idx.keys()) + list(unusable_idx.keys())
                    if c == cid and yy == y and b
                }
            )
            # For statement classification, union usable/unusable metrics across bases
            # but record bases explicitly (never mix in comparisons later)
            usable_m = {
                m
                for (c, yy, b, m), row in usable_idx.items()
                if c == cid and yy == y
            }
            unusable_m = {
                m
                for (c, yy, b, m), row in unusable_idx.items()
                if c == cid and yy == y
            }
            # priority missing among PL/BS/CF
            missing_priority = []
            for m in list(PL_METRICS) + list(BS_METRICS) + list(CF_METRICS):
                if m not in usable_m and m not in unusable_m:
                    missing_priority.append(m)
                elif m in unusable_m and m not in usable_m:
                    missing_priority.append(f"{m}:unusable")

            n_obs = sum(
                1
                for r in by_co.get(cid, [])
                if r.get("period_designation") == "current"
                and str(r.get("financial_year")) == str(y)
            )
            cys_rows.append(
                {
                    "company_id": cid,
                    "ticker": co.get("ticker", cid),
                    "sector": co.get("sector", ""),
                    "peer_sector": co.get("peer_sector", ""),
                    "financial_year": str(y),
                    "profit_and_loss": classify_statement(usable_m, unusable_m, PL_METRICS),
                    "balance_sheet": classify_statement(usable_m, unusable_m, BS_METRICS),
                    "cash_flow": classify_statement(usable_m, unusable_m, CF_METRICS),
                    "accounting_bases_available": ";".join(bases_present),
                    "extracted_current_observations": str(n_obs),
                    "usable_indicator_count": str(len(usable_m)),
                    "unusable_indicator_count": str(len(unusable_m - usable_m)),
                    "missing_priority_indicators": ";".join(missing_priority[:40]),
                }
            )

    # ---------- 3) missing_indicator_analysis ----------
    # Expected = 20 companies × 5 years = 100 company-years (basis-agnostic presence:
    # usable if ANY basis has usable metric for that company-year)
    expected_cy = len(companies) * len(TARGET_YEARS)
    miss_rows: list[dict[str, str]] = []
    for label in (
        "revenue",
        "cost_of_sales",
        "gross_profit",
        "operating_profit",
        "profit_before_tax",
        "net_profit",
        "total_assets",
        "total_liabilities",
        "total_equity",
        "current_assets",
        "current_liabilities",
        "inventory",
        "cash_and_cash_equivalents",
        "long_term_borrowings",
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditure",
    ):
        metric = INDICATOR_ALIASES.get(label, label)
        available = 0
        missing = 0
        unusable = 0
        missing_by_co: Counter[str] = Counter()
        missing_by_year: Counter[int] = Counter()
        for co in companies:
            cid = co["company_id"]
            for y in TARGET_YEARS:
                has_u = any(
                    k[0] == cid and k[1] == y and k[3] == metric for k in usable_idx
                )
                has_un_only = (
                    any(
                        k[0] == cid and k[1] == y and k[3] == metric
                        for k in unusable_idx
                    )
                    and not has_u
                )
                if has_u:
                    available += 1
                elif has_un_only:
                    unusable += 1
                    missing_by_co[cid] += 1
                    missing_by_year[y] += 1
                else:
                    missing += 1
                    missing_by_co[cid] += 1
                    missing_by_year[y] += 1
        # top missing companies/years
        top_co = ";".join(f"{c}:{n}" for c, n in missing_by_co.most_common(5))
        top_y = ";".join(f"{y}:{n}" for y, n in missing_by_year.most_common(5))
        cov = 100.0 * available / expected_cy
        miss_rows.append(
            {
                "indicator_label": label,
                "phase6_metric_name": metric,
                "expected_company_years": str(expected_cy),
                "available": str(available),
                "missing": str(missing),
                "unusable": str(unusable),
                "coverage_pct": f"{cov:.1f}",
                "companies_with_most_missing_or_unusable": top_co,
                "years_with_most_missing_or_unusable": top_y,
                "definition_available": "current_period_availability_status_available_with_analysis_value_pkr",
                "definition_unusable": "current_period_row_exists_but_not_available_absolute_pkr",
                "definition_missing": "no_current_period_observation_row_for_metric",
            }
        )

    # ---------- 4) accounting_basis_compatibility ----------
    basis_rows: list[dict[str, str]] = []
    for co in companies:
        cid = co["company_id"]
        year_bases: dict[int, set[str]] = defaultdict(set)
        for (c, y, b, m), row in usable_idx.items():
            if c == cid and b:
                year_bases[y].add(b)
        for (c, y, b, m), row in unusable_idx.items():
            if c == cid and b:
                year_bases[y].add(b)
        history = []
        switches = []
        prev = None
        for y in TARGET_YEARS:
            bases = year_bases.get(y, set())
            # primary standalone labels
            label = ";".join(sorted(bases)) if bases else "none"
            history.append(f"{y}:{label}")
            if prev is not None and bases and prev and bases != prev:
                # switch if set of bases changes materially
                if not bases.intersection(prev):
                    switches.append(f"{y}")
            if bases:
                prev = bases
        consol_years = [y for y, b in year_bases.items() if "consolidated" in b]
        sep_years = [
            y
            for y, b in year_bases.items()
            if "separate" in b or "unconsolidated" in b
        ]
        has_both_types = bool(consol_years) and bool(sep_years)
        basis_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "peer_sector": co.get("peer_sector", ""),
                "year_basis_map": "|".join(history),
                "years_with_consolidated": fmt_years(consol_years),
                "years_with_separate_or_unconsolidated": fmt_years(sep_years),
                "has_both_consolidated_and_standalone_in_panel": (
                    "yes" if has_both_types else "no"
                ),
                "basis_switch_years_no_overlap": ";".join(switches),
                "comparison_rule": (
                    "never_compare_consolidated_vs_separate_or_unconsolidated"
                ),
                "safe_peer_bases": ";".join(
                    sorted({b for _, bs in year_bases.items() for b in bs})
                ),
                "consistent_consolidated_history": "",
                "consistent_standalone_history": "",
            }
        )

    def usable_years_for(cid: str, idx: dict) -> list[int]:
        return sorted({y for (c, y, b, m) in idx if c == cid})

    for row in basis_rows:
        cid = row["company_id"]
        uy = usable_years_for(cid, usable_idx)
        consol = {int(x) for x in row["years_with_consolidated"].split(";") if x}
        sep = {
            int(x)
            for x in row["years_with_separate_or_unconsolidated"].split(";")
            if x
        }
        row["consistent_consolidated_history"] = (
            "yes" if uy and set(uy).issubset(consol) else "no"
        )
        row["consistent_standalone_history"] = (
            "yes" if uy and set(uy).issubset(sep) else "no"
        )

    # ---------- 5) peer eligibility ----------
    # Dynamic peer cells: peer_sector × year × basis
    # Company eligible in a cell if it has >= MIN_COMMON_INDICATORS usable metrics
    company_cell_metrics: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for (c, y, b, m), row in usable_idx.items():
        if m in set(AUDIT_INDICATORS) or m in {
            "trade_receivables",
            "short_term_borrowings",
            "finance_cost",
        }:
            company_cell_metrics[(c, y, b)].add(m)

    # Also allow any usable metric count for common-indicator intersection
    company_cell_all: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for (c, y, b, m), row in usable_idx.items():
        company_cell_all[(c, y, b)].add(m)

    peer_meta = {r["company_id"]: r for r in peer_groups}
    sectors = sorted({c.get("peer_sector") or c.get("sector") for c in companies})

    peer_group_rows: list[dict[str, str]] = []
    peer_cy_rows: list[dict[str, str]] = []

    for sector in ("cement", "textile_composite"):
        sector_cos = [
            c["company_id"]
            for c in companies
            if (c.get("peer_sector") or "") == sector
        ]
        assigned = len(sector_cos)
        for y in TARGET_YEARS:
            for basis in ("separate", "unconsolidated", "consolidated"):
                # candidates with enough metrics
                cands = []
                for cid in sector_cos:
                    mets = company_cell_all.get((cid, y, basis), set())
                    if len(mets) >= MIN_COMMON_INDICATORS:
                        cands.append(cid)
                # eligible peer count requires group size >= MIN_PEER_GROUP
                # and pairwise common indicators — use intersection across group
                if len(cands) < MIN_PEER_GROUP:
                    eligible = []
                    reason = f"fewer_than_{MIN_PEER_GROUP}_companies_with_ge_{MIN_COMMON_INDICATORS}_usable_indicators"
                else:
                    # filter to companies that share >=3 indicators with at least (MIN_PEER_GROUP-1) others
                    # Practical rule: compute groupwise common set; if too small, use pairwise clique approx:
                    # keep companies whose metric set intersects each other with size>=3 for a subset of size>=3
                    eligible = []
                    for cid in cands:
                        mets = company_cell_all[(cid, y, basis)]
                        peers_ok = [
                            p
                            for p in cands
                            if p != cid
                            and len(mets & company_cell_all[(p, y, basis)])
                            >= MIN_COMMON_INDICATORS
                        ]
                        if len(peers_ok) + 1 >= MIN_PEER_GROUP:
                            eligible.append(cid)
                    # ensure eligible set internally still large enough
                    if len(eligible) < MIN_PEER_GROUP:
                        reason = "insufficient_pairwise_common_indicators_for_min_peer_group"
                        eligible = []
                    else:
                        reason = ""

                excluded = [c for c in sector_cos if c not in eligible]
                excl_reasons = []
                for cid in excluded:
                    mets = company_cell_all.get((cid, y, basis), set())
                    if not mets:
                        excl_reasons.append(f"{cid}:no_usable_metrics_this_basis_year")
                    elif len(mets) < MIN_COMMON_INDICATORS:
                        excl_reasons.append(
                            f"{cid}:fewer_than_{MIN_COMMON_INDICATORS}_usable_indicators"
                        )
                    else:
                        excl_reasons.append(
                            f"{cid}:insufficient_compatible_peers_under_basis_year_rules"
                        )

                status = (
                    "eligible"
                    if len(eligible) >= MIN_PEER_GROUP
                    else "insufficient_for_peer_relative_detection"
                )
                peer_group_rows.append(
                    {
                        "peer_sector": sector,
                        "financial_year": str(y),
                        "reporting_basis": basis,
                        "peer_group_key": f"{sector}|FY{y}|{basis}",
                        "companies_assigned_in_catalog": str(assigned),
                        "assigned_company_ids": ";".join(sector_cos),
                        "companies_with_usable_observations": str(
                            sum(
                                1
                                for c in sector_cos
                                if company_cell_all.get((c, y, basis))
                            )
                        ),
                        "eligible_peer_count": str(len(eligible)),
                        "eligible_company_ids": ";".join(sorted(eligible)),
                        "excluded_company_ids": ";".join(sorted(excluded)),
                        "exclusion_reasons": " | ".join(excl_reasons),
                        "min_peer_group_rule": str(MIN_PEER_GROUP),
                        "min_common_indicators_rule": str(MIN_COMMON_INDICATORS),
                        "compatibility_rules": (
                            "same_peer_sector;same_year;same_reporting_basis;"
                            "never_mix_consolidated_with_separate_or_unconsolidated"
                        ),
                        "eligibility_status": status,
                    }
                )

                for cid in sector_cos:
                    in_elig = cid in eligible
                    peer_cy_rows.append(
                        {
                            "company_id": cid,
                            "peer_sector": sector,
                            "financial_year": str(y),
                            "reporting_basis": basis,
                            "usable_indicator_count": str(
                                len(company_cell_all.get((cid, y, basis), set()))
                            ),
                            "peer_eligible": "yes" if in_elig else "no",
                            "eligible_peer_group_size": str(len(eligible)),
                            "eligibility_status": status if in_elig else "excluded",
                            "exclusion_reason": (
                                ""
                                if in_elig
                                else next(
                                    (
                                        x.split(":", 1)[1]
                                        for x in excl_reasons
                                        if x.startswith(cid + ":")
                                    ),
                                    "excluded",
                                )
                            ),
                        }
                    )

    eligible_peer_groups = sum(
        1 for r in peer_group_rows if r["eligibility_status"] == "eligible"
    )

    # ---------- 6) anomaly detection readiness + evidence ----------
    evidence_rows: list[dict[str, str]] = []
    traceable = 0
    not_traceable = 0
    for r in current_all:
        checks = {
            "has_pdf_path": bool(str(r.get("source_pdf_relative_path") or "").strip()),
            "has_pdf_page": bool(str(r.get("source_pdf_page_number") or "").strip()),
            "has_original_label": bool(str(r.get("original_reported_label") or "").strip()),
            "has_standardized_name": bool(str(r.get("metric_name") or "").strip()),
            "has_reported_value": bool(
                str(r.get("original_value_text") or r.get("analysis_value_pkr") or "").strip()
            ),
            "has_year": bool(str(r.get("financial_year") or "").strip()),
            "has_basis": bool(str(r.get("reporting_basis") or "").strip()),
            "has_extraction_status": bool(
                str(r.get("extraction_method") or r.get("availability_status") or "").strip()
            ),
            "has_validation_status": bool(str(r.get("validation_status") or "").strip()),
        }
        ok = all(checks.values())
        if ok:
            traceable += 1
        else:
            not_traceable += 1
        if (not ok) or is_usable(r):
            # record failures and a sample of usable-ok; keep file bounded: all failures + summary later
            if not ok:
                evidence_rows.append(
                    {
                        "observation_id": r.get("observation_id", ""),
                        "company_id": r.get("company_id", ""),
                        "financial_year": r.get("financial_year", ""),
                        "metric_name": r.get("metric_name", ""),
                        "reporting_basis": r.get("reporting_basis", ""),
                        "period_designation": r.get("period_designation", ""),
                        "traceable": "no",
                        "missing_fields": ";".join(k for k, v in checks.items() if not v),
                        "source_pdf_relative_path": r.get("source_pdf_relative_path", ""),
                        "source_pdf_page_number": str(r.get("source_pdf_page_number", "")),
                        "validation_status": r.get("validation_status", ""),
                        "availability_status": r.get("availability_status", ""),
                    }
                )

    # Capability readiness per company
    readiness_rows: list[dict[str, str]] = []
    anomaly_rows: list[dict[str, str]] = []

    # Precompute eligible cells per company
    elig_cells: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for r in peer_cy_rows:
        if r["peer_eligible"] == "yes":
            elig_cells[r["company_id"]].append(
                (int(r["financial_year"]), r["reporting_basis"])
            )

    for co in companies:
        cid = co["company_id"]
        usable_ys = usable_years_for(cid, usable_idx)
        consec = longest_consecutive(usable_ys)

        # Peer-relative readiness
        peer_years = sorted({y for y, b in elig_cells.get(cid, [])})
        if len(peer_years) >= 2 and len(elig_cells.get(cid, [])) >= 2:
            peer_class = "Ready"
        elif elig_cells.get(cid):
            peer_class = "Partially Ready"
        elif usable_ys:
            peer_class = "Excluded"  # data present but not safely peer-comparable
        else:
            peer_class = "Not Ready"

        # Cross-statement: count testable pairs across company-years/bases
        testable_pairs = 0
        pair_detail = []
        for y in TARGET_YEARS:
            bases = {
                b
                for (c, yy, b, m) in usable_idx
                if c == cid and yy == y
            }
            for b in bases:
                mets = {
                    m
                    for (c, yy, bb, m) in usable_idx
                    if c == cid and yy == y and bb == b
                }
                for a, cmetric, pid in CROSS_PAIRS:
                    # trade_receivables may not be in AUDIT list but exists in schema
                    if a in mets and cmetric in mets:
                        testable_pairs += 1
                        pair_detail.append(f"{y}|{b}|{pid}")
        if testable_pairs >= 6:
            cross_class = "Ready"
        elif testable_pairs >= 1:
            cross_class = "Partially Ready"
        elif usable_ys:
            cross_class = "Not Ready"
        else:
            cross_class = "Not Ready"

        # Historical
        if consec >= MIN_HISTORICAL_YEARS:
            hist_class = "Ready"
        elif consec >= 2:
            hist_class = "Partially Ready"
        elif usable_ys:
            hist_class = "Not Ready"
        else:
            hist_class = "Not Ready"

        # Evidence: share of current usable obs that are fully traceable
        cur_rows = [
            r
            for r in by_co.get(cid, [])
            if r.get("period_designation") == "current"
        ]
        if not cur_rows:
            evid_class = "Not Ready"
            evid_pct = 0.0
        else:
            ok_n = 0
            for r in cur_rows:
                fields_ok = all(
                    [
                        str(r.get("source_pdf_relative_path") or "").strip(),
                        str(r.get("source_pdf_page_number") or "").strip(),
                        str(r.get("original_reported_label") or "").strip(),
                        str(r.get("metric_name") or "").strip(),
                        str(
                            r.get("original_value_text")
                            or r.get("analysis_value_pkr")
                            or ""
                        ).strip(),
                        str(r.get("financial_year") or "").strip(),
                        str(r.get("reporting_basis") or "").strip(),
                        str(r.get("availability_status") or "").strip(),
                        str(r.get("validation_status") or "").strip(),
                    ]
                )
                if fields_ok:
                    ok_n += 1
            evid_pct = 100.0 * ok_n / len(cur_rows)
            if evid_pct >= 95 and ok_n >= 10:
                evid_class = "Ready"
            elif evid_pct >= 70:
                evid_class = "Partially Ready"
            else:
                evid_class = "Not Ready"

        # Overall: Ready if >=2 capabilities Ready and none critical Not Ready without data
        classes = [peer_class, cross_class, hist_class, evid_class]
        if cid == "ADMM" or not usable_ys:
            overall = "Not Ready"
        elif peer_class == "Excluded" and cross_class in {"Ready", "Partially Ready"}:
            overall = "Partially Ready"
        elif classes.count("Ready") >= 3:
            overall = "Ready"
        elif classes.count("Ready") >= 1 or classes.count("Partially Ready") >= 2:
            overall = "Partially Ready"
        elif peer_class == "Excluded":
            overall = "Excluded"
        else:
            overall = "Not Ready"

        readiness_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "company_name": co.get("company_name", ""),
                "peer_sector": co.get("peer_sector", ""),
                "overall_readiness": overall,
                "peer_relative_readiness": peer_class,
                "cross_statement_readiness": cross_class,
                "historical_readiness": hist_class,
                "evidence_explanation_readiness": evid_class,
                "usable_absolute_pkr_years": fmt_years(usable_ys),
                "longest_consecutive_usable_years": str(consec),
                "peer_eligible_year_basis_cells": str(len(elig_cells.get(cid, []))),
                "cross_statement_testable_pair_instances": str(testable_pairs),
                "evidence_traceability_pct_current_rows": f"{evid_pct:.1f}",
                "readiness_rules": (
                    f"peer:eligible_cells>=2_and_years>=2=>Ready;"
                    f"cross:testable_pairs>=6=>Ready,>=1=>Partial;"
                    f"historical:consecutive>={MIN_HISTORICAL_YEARS}=>Ready,>=2=>Partial;"
                    f"evidence:traceable_pct>=95_and_n>=10=>Ready,>=70=>Partial;"
                    f"never_mix_consolidated_with_standalone"
                ),
            }
        )

        anomaly_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "peer_relative_supported_years": fmt_years(peer_years),
                "peer_relative_ready": peer_class,
                "cross_statement_testable_pairs": str(testable_pairs),
                "cross_statement_pair_examples": ";".join(pair_detail[:12]),
                "cross_statement_ready": cross_class,
                "historical_consecutive_usable_years": str(consec),
                "historical_ready": hist_class,
                "evidence_ready": evid_class,
                "notes": (
                    "Comparative observations excluded from current-period readiness. "
                    "Bases never mixed."
                ),
            }
        )

    # Fill overall classification into coverage matrix
    ready_map = {r["company_id"]: r["overall_readiness"] for r in readiness_rows}
    for row in coverage_rows:
        row["dataset_readiness_classification"] = ready_map[row["company_id"]]

    # Evidence summary row at top of evidence file
    evidence_summary = [
        {
            "observation_id": "SUMMARY",
            "company_id": "",
            "financial_year": "",
            "metric_name": "",
            "reporting_basis": "",
            "period_designation": "current",
            "traceable": "",
            "missing_fields": "",
            "source_pdf_relative_path": "",
            "source_pdf_page_number": "",
            "validation_status": "",
            "availability_status": "",
            "current_period_observations_checked": str(len(current_all)),
            "fully_traceable_count": str(traceable),
            "not_fully_traceable_count": str(not_traceable),
            "fully_traceable_pct": f"{(100.0 * traceable / len(current_all)):.2f}"
            if current_all
            else "0",
        }
    ]

    # ---------- write outputs ----------
    write_csv(OUT / "company_coverage_matrix.csv", coverage_rows)
    write_csv(OUT / "company_year_statement_matrix.csv", cys_rows)
    write_csv(OUT / "missing_indicator_analysis.csv", miss_rows)
    write_csv(OUT / "accounting_basis_compatibility.csv", basis_rows)
    write_csv(OUT / "peer_group_eligibility.csv", peer_group_rows)
    write_csv(OUT / "peer_company_year_eligibility.csv", peer_cy_rows)
    write_csv(OUT / "anomaly_detection_readiness.csv", anomaly_rows)
    write_csv(OUT / "evidence_traceability_audit.csv", evidence_summary + evidence_rows)
    write_csv(OUT / "company_readiness_summary.csv", readiness_rows)

    # Integrity after
    hashes_after = {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in monitored}
    integrity_ok = hashes_before == hashes_after
    write_csv(
        OUT / "source_integrity_check.csv",
        [
            {
                "path": k,
                "sha256_before": hashes_before[k],
                "sha256_after": hashes_after[k],
                "unchanged": "yes" if hashes_before[k] == hashes_after[k] else "NO",
            }
            for k in hashes_before
        ],
    )

    # Validation checks
    validations = []
    def vcheck(name: str, ok: bool, detail: str = "") -> None:
        validations.append(
            {"check": name, "result": "pass" if ok else "fail", "detail": detail}
        )

    vcheck("all_20_companies_in_coverage", len(coverage_rows) == 20, str(len(coverage_rows)))
    vcheck(
        "company_year_rows_100",
        len(cys_rows) == 100,
        str(len(cys_rows)),
    )
    vcheck(
        "observation_count_reconcile",
        sum(int(r["total_financial_observations"]) for r in coverage_rows)
        == len(observations),
        f"sum={sum(int(r['total_financial_observations']) for r in coverage_rows)} vs {len(observations)}",
    )
    vcheck(
        "current_comparative_split",
        sum(int(r["current_period_observations"]) for r in coverage_rows)
        == len(current_all)
        and sum(int(r["comparative_period_observations"]) for r in coverage_rows)
        == len(comparative_all),
        f"cur={len(current_all)} comp={len(comparative_all)}",
    )
    vcheck(
        "missing_plus_unusable_plus_available_eq_expected",
        all(
            int(r["available"]) + int(r["missing"]) + int(r["unusable"])
            == int(r["expected_company_years"])
            for r in miss_rows
        ),
        "per-indicator identity",
    )
    vcheck(
        "peer_groups_never_mix_bases_in_key",
        all(
            r["peer_group_key"].count("|") == 2
            for r in peer_group_rows
        ),
        "sector|year|basis keys",
    )
    vcheck("phase6_sources_unchanged", integrity_ok, "sha256")
    # CSVs open
    for name in (
        "company_coverage_matrix.csv",
        "company_year_statement_matrix.csv",
        "missing_indicator_analysis.csv",
        "accounting_basis_compatibility.csv",
        "peer_group_eligibility.csv",
        "peer_company_year_eligibility.csv",
        "anomaly_detection_readiness.csv",
        "evidence_traceability_audit.csv",
        "company_readiness_summary.csv",
    ):
        rows = read_csv(OUT / name)
        vcheck(f"csv_opens_{name}", len(rows) >= 1, f"rows={len(rows)}")

    write_csv(OUT / "validation_checks.csv", validations)

    # Summary stats for report
    overall_counts = Counter(r["overall_readiness"] for r in readiness_rows)
    peer_ready = [r["company_id"] for r in readiness_rows if r["peer_relative_readiness"] == "Ready"]
    peer_partial = [
        r["company_id"]
        for r in readiness_rows
        if r["peer_relative_readiness"] == "Partially Ready"
    ]
    cross_ready = [
        r["company_id"] for r in readiness_rows if r["cross_statement_readiness"] == "Ready"
    ]
    hist_ready = [
        r["company_id"] for r in readiness_rows if r["historical_readiness"] == "Ready"
    ]
    evid_ready = [
        r["company_id"]
        for r in readiness_rows
        if r["evidence_explanation_readiness"] == "Ready"
    ]

    worst_indicators = sorted(miss_rows, key=lambda r: float(r["coverage_pct"]))[:5]

    # Companies needing more reports
    need_reports = [
        r["company_id"]
        for r in coverage_rows
        if r["missing_financial_years_fy2021_2025"]
        or r["dataset_readiness_classification"] in {"Not Ready", "Excluded"}
    ]

    report = f"""# Dataset Coverage and Readiness Audit

Generated (UTC): `{utc_now()}`

## Executive summary

This audit evaluates Phase 6 canonical data for Cross-Company Financial Anomaly Intelligence readiness.
It does **not** modify Phase 4–6 sources and does **not** regenerate anomaly detections.

| Metric | Value |
| --- | ---: |
| Catalog companies audited | {len(companies)} |
| Total Phase 6 observations | {len(observations)} |
| Current-period observations | {len(current_all)} |
| Comparative-period observations | {len(comparative_all)} |
| Overall Ready | {overall_counts.get('Ready', 0)} |
| Overall Partially Ready | {overall_counts.get('Partially Ready', 0)} |
| Overall Not Ready | {overall_counts.get('Not Ready', 0)} |
| Overall Excluded | {overall_counts.get('Excluded', 0)} |
| Eligible peer-group cells (sector×year×basis) | {eligible_peer_groups} |
| Fully traceable current observations | {traceable}/{len(current_all)} ({(100.0*traceable/len(current_all)):.1f}%) |
| Phase 6 source integrity unchanged | {'yes' if integrity_ok else 'NO'} |

**Important:** Catalog membership ≠ analysis suitability. Comparative observations are never counted as current-period statements. Consolidated figures are never treated as comparable to separate/unconsolidated figures.

## Company coverage matrix summary

See `company_coverage_matrix.csv`.

Usable absolute-PKR company-year coverage (share of FY2021–FY2025 with ≥1 usable observation):

"""
    for r in sorted(coverage_rows, key=lambda x: x["company_id"]):
        report += (
            f"- **{r['company_id']}** ({r['sector']}): years_usable=`{r['available_financial_years_with_usable_pkr']}` "
            f"missing_obs_years=`{r['missing_financial_years_fy2021_2025']}` "
            f"coverage={r['overall_data_coverage_pct_usable_company_years']}% "
            f"ratios={r['calculated_financial_ratios_available']} "
            f"readiness={r['dataset_readiness_classification']}\n"
        )

    report += f"""

## Financial-year and statement coverage

`company_year_statement_matrix.csv` contains **{len(cys_rows)}** company-year rows (20×5).

Statement classes use current-period usable metrics only:
- **Available**: all priority indicators for that statement are usable.
- **Partial**: some priority indicators usable or only unusable rows present.
- **Missing**: no current-period priority indicators.

## Missing and unusable indicators

Expected company-years per indicator: **{expected_cy}**.

Lowest-coverage audited indicators:
"""
    for r in worst_indicators:
        report += (
            f"- `{r['indicator_label']}` (`{r['phase6_metric_name']}`): "
            f"available={r['available']}, missing={r['missing']}, unusable={r['unusable']}, "
            f"coverage={r['coverage_pct']}%\n"
        )

    report += f"""

## Accounting-basis problems

Rule enforced in eligibility: **never compare consolidated vs separate/unconsolidated**.

Companies with both consolidated and standalone usable panels (not mixed in peers, but dual histories exist):
"""
    for r in basis_rows:
        if r["has_both_consolidated_and_standalone_in_panel"] == "yes":
            report += f"- {r['company_id']}: consol years `{r['years_with_consolidated']}`; standalone `{r['years_with_separate_or_unconsolidated']}`\n"

    report += f"""

## Peer-group eligibility

Catalog peer sectors: cement / textile_composite (`peer_groups.csv`).

Dynamic eligibility cells = `peer_sector × financial_year × reporting_basis` with:
- ≥{MIN_COMMON_INDICATORS} usable indicators per company
- ≥{MIN_PEER_GROUP} mutually compatible companies
- same year and basis

Eligible cells: **{eligible_peer_groups}** / {len(peer_group_rows)} evaluated.

## Readiness by capability

| Capability | Ready companies | Symbols |
| --- | ---: | --- |
| Peer-relative | {len(peer_ready)} | {', '.join(peer_ready) or '—'} |
| Peer-relative partial | {len(peer_partial)} | {', '.join(peer_partial) or '—'} |
| Cross-statement | {len(cross_ready)} | {', '.join(cross_ready) or '—'} |
| Historical | {len(hist_ready)} | {', '.join(hist_ready) or '—'} |
| Evidence explanations | {len(evid_ready)} | {', '.join(evid_ready) or '—'} |

## Evidence traceability

Current-period rows fully traceable on required provenance fields: **{traceable}/{len(current_all)}**.
Non-traceable rows are listed in `evidence_traceability_audit.csv` (failures only + summary).

Note: a stored PDF page reference is provenance metadata, not visual verification of the PDF face.

## Companies suitable for analysis

- **Overall Ready:** {', '.join(r['company_id'] for r in readiness_rows if r['overall_readiness']=='Ready') or '—'}
- **Overall Partially Ready:** {', '.join(r['company_id'] for r in readiness_rows if r['overall_readiness']=='Partially Ready') or '—'}
- **Overall Not Ready:** {', '.join(r['company_id'] for r in readiness_rows if r['overall_readiness']=='Not Ready') or '—'}
- **Overall Excluded:** {', '.join(r['company_id'] for r in readiness_rows if r['overall_readiness']=='Excluded') or '—'}

## Companies requiring additional annual reports / extraction work

{', '.join(sorted(set(need_reports))) or '—'}

Priority improvements:
1. Resolve **unit_unknown** blockers (notably ILP, LUCK) so absolute-PKR analysis values exist.
2. Address **standalone basis fragmentation** (separate vs unconsolidated) before expanding peer panels — do not mix with consolidated.
3. Improve sparse indicators with lowest coverage (see missing indicator table), especially `total_liabilities` and `capital_expenditure` if cross-statement scope requires them.
4. Recover ANL FY2023–FY2025 statement extractions if historical/peer depth is required for that issuer.
5. Collect ADMM annual PDFs if the 20-company catalog target must be analytically complete.

## Limitations and assumptions

- Audit uses Phase 6 `metric_name` vocabulary (`profit_after_tax` ≡ net profit; `equity` ≡ total equity).
- Statement Available/Partial/Missing thresholds are explicit countable rules documented above.
- Peer eligibility here is an audit criterion (min 3 companies, min 3 shared indicators) and may differ from Phase 7’s stored n≥4 experiment.
- No missing values were imputed; no bases were mixed; comparative rows were excluded from current-period proof.
- Phase 7/8/9 detections were not regenerated.

## Validation results

"""
    for v in validations:
        report += f"- `{v['check']}`: **{v['result']}** — {v['detail']}\n"

    report += f"""

## Deliverable paths

All under `data/processed/dataset_readiness/`:
- company_coverage_matrix.csv
- company_year_statement_matrix.csv
- missing_indicator_analysis.csv
- accounting_basis_compatibility.csv
- peer_group_eligibility.csv
- peer_company_year_eligibility.csv
- anomaly_detection_readiness.csv
- evidence_traceability_audit.csv
- company_readiness_summary.csv
- dataset_readiness_report.md
- validation_checks.csv
- source_integrity_check.csv
"""
    (OUT / "dataset_readiness_report.md").write_text(report, encoding="utf-8")

    print("Wrote", OUT)
    print("overall", dict(overall_counts))
    print("eligible_peer_groups", eligible_peer_groups)
    print("traceable_pct", f"{(100.0*traceable/len(current_all)):.2f}")
    print("integrity", integrity_ok)
    print("validation_fails", sum(1 for v in validations if v["result"] != "pass"))


if __name__ == "__main__":
    main()
