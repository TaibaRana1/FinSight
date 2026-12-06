#!/usr/bin/env python3
"""
FinSight Phase 12B — Capability readiness for the expanded 34-company dataset.

Establishes which companies can genuinely participate in each research capability
BEFORE detection engines are implemented/re-run on the expanded set.

Read-only over:
  - data/processed/expanded/*
  - data/processed/phase6/* (integrity only)

Writes exclusively to:
  - data/processed/phase12b/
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
EXPANDED = ROOT / "data" / "processed" / "expanded"
PHASE6 = ROOT / "data" / "processed" / "phase6"
OUT = ROOT / "data" / "processed" / "phase12b"

TARGET_YEARS = (2021, 2022, 2023, 2024, 2025)

PL_METRICS = (
    "revenue",
    "cost_of_sales",
    "gross_profit",
    "operating_profit",
    "profit_before_tax",
    "profit_after_tax",
)
BS_METRICS = (
    "total_assets",
    "total_liabilities",
    "equity",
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
AUDIT_INDICATORS = list(PL_METRICS) + list(BS_METRICS) + list(CF_METRICS)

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

# Industry-specific non-applicable indicators (do not treat as missing for readiness)
NON_APPLICABLE: dict[str, set[str]] = {
    "banking": {"gross_profit", "inventory", "cost_of_sales"},
    "power_generation": {"inventory"},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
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


def fmt_years(xs: Iterable[int]) -> str:
    return ";".join(str(y) for y in sorted(xs))


def longest_consecutive(years: list[int] | set[int]) -> int:
    if not years:
        return 0
    years_l = sorted(set(years))
    best = cur = 1
    for i in range(1, len(years_l)):
        if years_l[i] == years_l[i - 1] + 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def is_usable(row: dict[str, str]) -> bool:
    return (
        row.get("period_designation") == "current"
        and row.get("availability_status") == "available"
        and str(row.get("analysis_value_pkr") or "").strip() != ""
        and (row.get("currency") or "PKR") == "PKR"
    )


def peer_key(co: dict[str, str]) -> str:
    """Industry peer bucket. Never mixes cement with textile or across industries."""
    sector = (co.get("sector") or "").strip()
    peer = (co.get("peer_sector") or "").strip()
    if sector == "textile" or peer == "textile_composite":
        return "textile"
    if sector == "cement" or peer == "cement":
        return "cement"
    return sector or peer or "unknown"


def normalize_basis(basis: str) -> str:
    b = (basis or "").strip().lower()
    if b in {"separate", "standalone", "unconsolidated"}:
        # keep original token for matching, but treat separate/unconsolidated as distinct
        # (never mix with consolidated). Return as-is for cell keys.
        return basis.strip()
    return basis.strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # Integrity of Phase 6 (must remain untouched)
    p6_files = [
        PHASE6 / "companies.csv",
        PHASE6 / "financial_observations.csv",
        PHASE6 / "financial_ratios.csv",
    ]
    hashes = {p.name: sha256(p) for p in p6_files}
    prior = EXPANDED / "phase6_integrity_hashes.json"
    if prior.exists():
        prev = json.loads(prior.read_text(encoding="utf-8")).get("hashes", {})
        for name, h in hashes.items():
            if prev.get(name) and prev[name] != h:
                raise SystemExit(f"Phase 6 integrity failure: {name}")

    companies = read_csv(EXPANDED / "companies.csv")
    observations = read_csv(EXPANDED / "financial_observations.csv")
    ratios = read_csv(EXPANDED / "financial_ratios.csv")
    temporal = read_csv(EXPANDED / "temporal_metrics.csv")

    if len(companies) != 34:
        raise SystemExit(f"Expected 34 expanded companies, found {len(companies)}")

    for co in companies:
        co["_peer_key"] = peer_key(co)

    by_co: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in observations:
        by_co[r.get("company_id") or r.get("ticker") or ""].append(r)

    usable_idx: dict[tuple[str, int, str, str], dict[str, str]] = {}
    for r in observations:
        if not is_usable(r):
            continue
        try:
            y = int(r["financial_year"])
        except (TypeError, ValueError):
            continue
        cid = r.get("company_id") or r.get("ticker") or ""
        metric = r.get("metric_name") or r.get("standardized_metric_name") or ""
        basis = normalize_basis(r.get("reporting_basis") or "")
        key = (cid, y, basis, metric)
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

    company_cell_all: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for (c, y, b, m), _row in usable_idx.items():
        company_cell_all[(c, y, b)].add(m)

    # ---------- coverage matrix ----------
    coverage_rows: list[dict[str, str]] = []
    for co in sorted(companies, key=lambda x: x["company_id"]):
        cid = co["company_id"]
        rows = by_co.get(cid, [])
        cur = [r for r in rows if r.get("period_designation") == "current"]
        usable_years = {
            int(r["financial_year"])
            for r in cur
            if is_usable(r) and str(r.get("financial_year", "")).isdigit()
        }
        obs_years = {
            int(r["financial_year"])
            for r in cur
            if str(r.get("financial_year", "")).isdigit()
        }
        pl_m = {r.get("metric_name") for r in cur if is_usable(r) and r.get("metric_name") in PL_METRICS}
        bs_m = {r.get("metric_name") for r in cur if is_usable(r) and r.get("metric_name") in BS_METRICS}
        cf_m = {r.get("metric_name") for r in cur if is_usable(r) and r.get("metric_name") in CF_METRICS}
        bases = sorted({(r.get("reporting_basis") or "") for r in cur if r.get("reporting_basis")})
        n_ratios = sum(1 for r in ratios if (r.get("company_id") or r.get("ticker")) == cid)
        n_yoy = sum(1 for r in temporal if (r.get("ticker") or r.get("company_id")) == cid)
        cy_usable = sum(1 for y in TARGET_YEARS if y in usable_years)
        coverage_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "company_name": co.get("company_name", ""),
                "sector": co.get("sector", ""),
                "peer_key": co["_peer_key"],
                "dataset_source": co.get("dataset_source", ""),
                "years_with_any_current_obs": fmt_years(obs_years),
                "years_with_usable_absolute_pkr": fmt_years(usable_years),
                "missing_target_years_no_usable": fmt_years(
                    [y for y in TARGET_YEARS if y not in usable_years]
                ),
                "usable_year_coverage_pct": f"{100.0 * cy_usable / len(TARGET_YEARS):.1f}",
                "longest_consecutive_usable_years": str(longest_consecutive(usable_years)),
                "pl_usable_metrics": ";".join(sorted(pl_m)),
                "bs_usable_metrics": ";".join(sorted(bs_m)),
                "cf_usable_metrics": ";".join(sorted(cf_m)),
                "reporting_bases_present": ";".join(bases),
                "ratio_rows": str(n_ratios),
                "temporal_rows": str(n_yoy),
                "current_observation_count": str(len(cur)),
                "usable_current_observation_count": str(sum(1 for r in cur if is_usable(r))),
            }
        )

    # ---------- peer eligibility by industry × year × basis ----------
    peer_group_rows: list[dict[str, str]] = []
    peer_cy_rows: list[dict[str, str]] = []
    sectors = sorted({c["_peer_key"] for c in companies})
    bases_seen = sorted(
        {
            normalize_basis(b)
            for (_c, _y, b) in company_cell_all.keys()
            if b
        }
    )

    for sector in sectors:
        sector_cos = [c["company_id"] for c in companies if c["_peer_key"] == sector]
        assigned = len(sector_cos)
        for y in TARGET_YEARS:
            for basis in bases_seen:
                cands = [
                    cid
                    for cid in sector_cos
                    if len(company_cell_all.get((cid, y, basis), set())) >= MIN_COMMON_INDICATORS
                ]
                eligible: list[str] = []
                reason = ""
                if assigned < MIN_PEER_GROUP:
                    reason = (
                        f"industry_has_only_{assigned}_companies_"
                        f"(need>={MIN_PEER_GROUP}_for_peer_relative)"
                    )
                elif len(cands) < MIN_PEER_GROUP:
                    reason = (
                        f"fewer_than_{MIN_PEER_GROUP}_companies_with_ge_"
                        f"{MIN_COMMON_INDICATORS}_usable_indicators"
                    )
                else:
                    for cid in cands:
                        mets = company_cell_all[(cid, y, basis)]
                        peers_ok = [
                            p
                            for p in cands
                            if p != cid
                            and len(mets & company_cell_all[(p, y, basis)]) >= MIN_COMMON_INDICATORS
                        ]
                        if len(peers_ok) + 1 >= MIN_PEER_GROUP:
                            eligible.append(cid)
                    if len(eligible) < MIN_PEER_GROUP:
                        eligible = []
                        reason = "insufficient_pairwise_common_indicators_for_min_peer_group"

                excluded = [c for c in sector_cos if c not in eligible]
                excl_reasons = []
                for cid in excluded:
                    mets = company_cell_all.get((cid, y, basis), set())
                    if assigned < MIN_PEER_GROUP:
                        excl_reasons.append(f"{cid}:industry_peer_pool_too_small")
                    elif not mets:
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
                        "peer_industry": sector,
                        "financial_year": str(y),
                        "reporting_basis": basis,
                        "peer_group_key": f"{sector}|FY{y}|{basis}",
                        "companies_in_industry": str(assigned),
                        "assigned_company_ids": ";".join(sector_cos),
                        "companies_with_usable_observations": str(
                            sum(1 for c in sector_cos if company_cell_all.get((c, y, basis)))
                        ),
                        "eligible_peer_count": str(len(eligible)),
                        "eligible_company_ids": ";".join(sorted(eligible)),
                        "excluded_company_ids": ";".join(sorted(excluded)),
                        "exclusion_reasons": " | ".join(excl_reasons),
                        "min_peer_group_rule": str(MIN_PEER_GROUP),
                        "min_common_indicators_rule": str(MIN_COMMON_INDICATORS),
                        "compatibility_rules": (
                            "same_industry;same_year;same_reporting_basis;"
                            "never_mix_consolidated_with_separate_or_unconsolidated;"
                            "never_compare_cement_vs_textile_or_across_industries"
                        ),
                        "eligibility_status": status,
                        "insufficiency_reason": reason,
                    }
                )
                for cid in sector_cos:
                    in_elig = cid in eligible
                    peer_cy_rows.append(
                        {
                            "company_id": cid,
                            "peer_industry": sector,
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

    eligible_peer_cells = sum(
        1 for r in peer_group_rows if r["eligibility_status"] == "eligible"
    )

    elig_cells: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for r in peer_cy_rows:
        if r["peer_eligible"] == "yes":
            elig_cells[r["company_id"]].append(
                (int(r["financial_year"]), r["reporting_basis"])
            )

    # ---------- capability readiness ----------
    readiness_rows: list[dict[str, str]] = []
    capability_detail_rows: list[dict[str, str]] = []

    for co in sorted(companies, key=lambda x: x["company_id"]):
        cid = co["company_id"]
        industry = co["_peer_key"]
        na = NON_APPLICABLE.get(industry, set())
        usable_ys = {
            y
            for (c, y, _b, _m) in usable_idx
            if c == cid
        }
        consec = longest_consecutive(usable_ys)

        peer_years = sorted({y for y, _b in elig_cells.get(cid, [])})
        industry_size = sum(1 for c in companies if c["_peer_key"] == industry)
        if len(peer_years) >= 2 and len(elig_cells.get(cid, [])) >= 2:
            peer_class = "Ready"
            peer_note = "eligible_peer_cells_present"
        elif elig_cells.get(cid):
            peer_class = "Partially Ready"
            peer_note = "eligible_peer_cells_present"
        elif usable_ys and industry_size < MIN_PEER_GROUP:
            peer_class = "Excluded"
            peer_note = "industry_peer_pool_below_minimum"
        elif usable_ys:
            peer_class = "Excluded"
            peer_note = "data_present_but_not_safely_peer_comparable"
        else:
            peer_class = "Not Ready"
            peer_note = "no_usable_absolute_pkr_observations"

        # Cross-statement
        testable_pairs = 0
        pair_detail: list[str] = []
        for y in TARGET_YEARS:
            bases = {b for (c, yy, b, _m) in usable_idx if c == cid and yy == y}
            for b in bases:
                mets = {m for (c, yy, bb, m) in usable_idx if c == cid and yy == y and bb == b}
                for a, cmetric, pid in CROSS_PAIRS:
                    # skip pairs involving non-applicable indicators for industry
                    if a in na or cmetric in na:
                        continue
                    if a in mets and cmetric in mets:
                        testable_pairs += 1
                        pair_detail.append(f"{y}|{b}|{pid}")
        if testable_pairs >= 6:
            cross_class = "Ready"
        elif testable_pairs >= 1:
            cross_class = "Partially Ready"
        else:
            cross_class = "Not Ready"

        if consec >= MIN_HISTORICAL_YEARS:
            hist_class = "Ready"
        elif consec >= 2:
            hist_class = "Partially Ready"
        elif usable_ys:
            hist_class = "Not Ready"
        else:
            hist_class = "Not Ready"

        cur_rows = [
            r
            for r in by_co.get(cid, [])
            if r.get("period_designation") == "current"
        ]
        if not cur_rows:
            evid_class = "Not Ready"
            evid_pct = 0.0
            ok_n = 0
        else:
            ok_n = 0
            for r in cur_rows:
                fields_ok = all(
                    [
                        str(r.get("source_pdf_relative_path") or "").strip(),
                        str(r.get("source_pdf_page_number") or "").strip(),
                        str(
                            r.get("original_reported_label")
                            or r.get("original_item_label")
                            or ""
                        ).strip(),
                        str(r.get("metric_name") or r.get("standardized_metric_name") or "").strip(),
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

        classes = [peer_class, cross_class, hist_class, evid_class]
        if not usable_ys:
            overall = "Not Ready"
        elif peer_class == "Excluded" and cross_class in {"Ready", "Partially Ready"}:
            overall = "Partially Ready"
        elif classes.count("Ready") >= 3:
            overall = "Ready"
        elif classes.count("Ready") >= 1 or classes.count("Partially Ready") >= 2:
            overall = "Partially Ready"
        elif peer_class == "Excluded" and not usable_ys:
            overall = "Not Ready"
        elif peer_class == "Excluded" and classes.count("Ready") == 0:
            overall = "Excluded" if not usable_ys else "Partially Ready"
        else:
            overall = "Not Ready"

        # Detection-engine participation flags (pre-implementation gate)
        can_peer = peer_class in {"Ready", "Partially Ready"}
        can_cross = cross_class in {"Ready", "Partially Ready"}
        can_hist = hist_class in {"Ready", "Partially Ready"}
        can_evidence = evid_class in {"Ready", "Partially Ready"}

        readiness_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker", cid),
                "company_name": co.get("company_name", ""),
                "industry": industry,
                "dataset_source": co.get("dataset_source", ""),
                "overall_readiness": overall,
                "peer_relative_readiness": peer_class,
                "cross_statement_readiness": cross_class,
                "historical_readiness": hist_class,
                "evidence_explanation_readiness": evid_class,
                "participate_peer_relative": "yes" if can_peer else "no",
                "participate_cross_statement": "yes" if can_cross else "no",
                "participate_historical": "yes" if can_hist else "no",
                "participate_evidence_explanations": "yes" if can_evidence else "no",
                "usable_absolute_pkr_years": fmt_years(usable_ys),
                "longest_consecutive_usable_years": str(consec),
                "peer_eligible_year_basis_cells": str(len(elig_cells.get(cid, []))),
                "cross_statement_testable_pair_instances": str(testable_pairs),
                "evidence_traceability_pct_current_rows": f"{evid_pct:.1f}",
                "peer_status_note": peer_note,
            }
        )
        capability_detail_rows.append(
            {
                "company_id": cid,
                "industry": industry,
                "peer_relative_supported_years": fmt_years(peer_years),
                "peer_relative_ready": peer_class,
                "cross_statement_testable_pairs": str(testable_pairs),
                "cross_statement_pair_examples": ";".join(pair_detail[:12]),
                "cross_statement_ready": cross_class,
                "historical_consecutive_usable_years": str(consec),
                "historical_ready": hist_class,
                "evidence_traceable_current_rows": f"{ok_n}/{len(cur_rows)}",
                "evidence_ready": evid_class,
                "notes": (
                    "Comparative observations excluded. Bases never mixed. "
                    "Industries never cross-compared. Non-applicable industry "
                    "indicators are not treated as missing for cross-statement pairs."
                ),
            }
        )

    ready_map = {r["company_id"]: r["overall_readiness"] for r in readiness_rows}
    for row in coverage_rows:
        row["dataset_readiness_classification"] = ready_map[row["company_id"]]

    # ---------- indicator coverage on expanded set ----------
    indicator_rows = []
    expected_cy = len(companies) * len(TARGET_YEARS)
    for metric in AUDIT_INDICATORS + ["trade_receivables", "short_term_borrowings", "finance_cost"]:
        available = 0
        for co in companies:
            cid = co["company_id"]
            na = NON_APPLICABLE.get(co["_peer_key"], set())
            for y in TARGET_YEARS:
                # company-year available if any basis has metric
                has = any((cid, y, b, metric) in usable_idx for b in bases_seen)
                if metric in na:
                    continue
                if has:
                    available += 1
        applicable_cy = expected_cy - sum(
            len(TARGET_YEARS)
            for co in companies
            if metric in NON_APPLICABLE.get(co["_peer_key"], set())
        )
        coverage = 100.0 * available / applicable_cy if applicable_cy else 0.0
        indicator_rows.append(
            {
                "indicator": metric,
                "applicable_company_years": str(applicable_cy),
                "available_company_years": str(available),
                "coverage_pct": f"{coverage:.1f}",
            }
        )

    # ---------- write outputs ----------
    write_csv(OUT / "company_coverage_matrix.csv", coverage_rows)
    write_csv(OUT / "peer_group_eligibility.csv", peer_group_rows)
    write_csv(OUT / "peer_eligibility_by_company_year.csv", peer_cy_rows)
    write_csv(OUT / "capability_readiness_by_company.csv", readiness_rows)
    write_csv(OUT / "capability_detail_by_company.csv", capability_detail_rows)
    write_csv(OUT / "indicator_coverage.csv", indicator_rows)
    write_csv(
        OUT / "coverage_comparison_12a_vs_12b_inputs.csv",
        [
            {"metric": "Companies audited", "value": str(len(companies))},
            {"metric": "Observations", "value": str(len(observations))},
            {
                "metric": "Usable current absolute-PKR observations",
                "value": str(sum(1 for r in observations if is_usable(r))),
            },
            {"metric": "Eligible peer cells", "value": str(eligible_peer_cells)},
            {
                "metric": "Overall Ready",
                "value": str(sum(1 for r in readiness_rows if r["overall_readiness"] == "Ready")),
            },
            {
                "metric": "Overall Partially Ready",
                "value": str(
                    sum(1 for r in readiness_rows if r["overall_readiness"] == "Partially Ready")
                ),
            },
            {
                "metric": "Overall Not Ready",
                "value": str(
                    sum(1 for r in readiness_rows if r["overall_readiness"] == "Not Ready")
                ),
            },
            {
                "metric": "Overall Excluded",
                "value": str(
                    sum(1 for r in readiness_rows if r["overall_readiness"] == "Excluded")
                ),
            },
        ],
    )
    (OUT / "phase6_integrity_hashes.json").write_text(
        json.dumps({"captured_at": utc_now(), "hashes": hashes}, indent=2),
        encoding="utf-8",
    )

    def symbols(cap_field: str, status: str) -> list[str]:
        return [
            r["company_id"]
            for r in readiness_rows
            if r[cap_field] == status
        ]

    peer_ready = symbols("peer_relative_readiness", "Ready")
    peer_partial = symbols("peer_relative_readiness", "Partially Ready")
    peer_excl = symbols("peer_relative_readiness", "Excluded")
    peer_not = symbols("peer_relative_readiness", "Not Ready")
    cross_ready = symbols("cross_statement_readiness", "Ready")
    hist_ready = symbols("historical_readiness", "Ready")
    evid_ready = symbols("evidence_explanation_readiness", "Ready")
    overall_ready = symbols("overall_readiness", "Ready")
    overall_partial = symbols("overall_readiness", "Partially Ready")
    overall_not = symbols("overall_readiness", "Not Ready")
    overall_excl = symbols("overall_readiness", "Excluded")

    participate = {
        "peer_relative": [
            r["company_id"] for r in readiness_rows if r["participate_peer_relative"] == "yes"
        ],
        "cross_statement": [
            r["company_id"]
            for r in readiness_rows
            if r["participate_cross_statement"] == "yes"
        ],
        "historical": [
            r["company_id"] for r in readiness_rows if r["participate_historical"] == "yes"
        ],
        "evidence_explanations": [
            r["company_id"]
            for r in readiness_rows
            if r["participate_evidence_explanations"] == "yes"
        ],
    }

    # Industries too small for peer-relative
    small_industries = sorted(
        {
            s
            for s in sectors
            if sum(1 for c in companies if c["_peer_key"] == s) < MIN_PEER_GROUP
        }
    )

    lines = [
        "# Phase 12B — Capability Readiness (Expanded 34-Company Dataset)",
        "",
        f"- Generated (UTC): `{utc_now()}`",
        "- Source: `data/processed/expanded/` (Phase 12A unified dataset).",
        "- Phase 4–6 canonical files: **not modified** (integrity hashes recorded).",
        "- Purpose: gate which companies may participate in each research capability **before** detection-engine implementation/re-run.",
        "",
        "## Executive summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Companies audited | {len(companies)} |",
        f"| Observations | {len(observations)} |",
        f"| Usable current absolute-PKR observations | {sum(1 for r in observations if is_usable(r))} |",
        f"| Eligible peer cells (industry×year×basis) | {eligible_peer_cells} |",
        f"| Overall Ready | {len(overall_ready)} |",
        f"| Overall Partially Ready | {len(overall_partial)} |",
        f"| Overall Not Ready | {len(overall_not)} |",
        f"| Overall Excluded | {len(overall_excl)} |",
        "",
        "**Rules:** same industry, same year, same reporting basis; never mix consolidated with separate/unconsolidated; never compare cement↔textile or across industries; comparative rows excluded from current-period proof; non-applicable industry indicators are not treated as missing.",
        "",
        "## Participation by research capability",
        "",
        "| Capability | Can participate (Ready or Partially Ready) | Count |",
        "| --- | --- | ---: |",
        f"| Peer-relative anomaly detection | `{', '.join(participate['peer_relative']) or '—'}` | {len(participate['peer_relative'])} |",
        f"| Cross-statement inconsistency | `{', '.join(participate['cross_statement']) or '—'}` | {len(participate['cross_statement'])} |",
        f"| Historical / temporal anomaly | `{', '.join(participate['historical']) or '—'}` | {len(participate['historical'])} |",
        f"| Evidence explanations | `{', '.join(participate['evidence_explanations']) or '—'}` | {len(participate['evidence_explanations'])} |",
        "",
        "## Readiness detail by capability",
        "",
        f"- **Peer-relative Ready ({len(peer_ready)}):** {', '.join(peer_ready) or '—'}",
        f"- **Peer-relative Partially Ready ({len(peer_partial)}):** {', '.join(peer_partial) or '—'}",
        f"- **Peer-relative Excluded ({len(peer_excl)}):** {', '.join(peer_excl) or '—'}",
        f"- **Peer-relative Not Ready ({len(peer_not)}):** {', '.join(peer_not) or '—'}",
        f"- **Cross-statement Ready ({len(cross_ready)}):** {', '.join(cross_ready) or '—'}",
        f"- **Historical Ready ({len(hist_ready)}):** {', '.join(hist_ready) or '—'}",
        f"- **Evidence Ready ({len(evid_ready)}):** {', '.join(evid_ready) or '—'}",
        "",
        "## Overall classification",
        "",
        f"- **Ready:** {', '.join(overall_ready) or '—'}",
        f"- **Partially Ready:** {', '.join(overall_partial) or '—'}",
        f"- **Not Ready:** {', '.join(overall_not) or '—'}",
        f"- **Excluded:** {', '.join(overall_excl) or '—'}",
        "",
        "## Industry peer-pool limitations",
        "",
        f"Industries with fewer than {MIN_PEER_GROUP} companies (peer-relative blocked by pool size): "
        f"`{', '.join(small_industries) or 'none'}`.",
        "",
        "Companies in these industries may still participate in cross-statement, historical, and evidence capabilities when data allows.",
        "",
        "## Detection-engine gate",
        "",
        "Do **not** claim peer-relative detections for companies with `participate_peer_relative=no`.",
        "Do **not** force cross-industry peer groups to inflate eligibility.",
        "Implement detection only for company×capability pairs marked ready/partial in `capability_readiness_by_company.csv`.",
        "",
        "## Outputs",
        "",
        "- `capability_readiness_by_company.csv`",
        "- `capability_detail_by_company.csv`",
        "- `company_coverage_matrix.csv`",
        "- `peer_group_eligibility.csv`",
        "- `peer_eligibility_by_company_year.csv`",
        "- `indicator_coverage.csv`",
        "- `phase12b_capability_readiness_report.md`",
        "",
    ]
    (OUT / "phase12b_capability_readiness_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )

    print(f"Wrote {OUT}")
    print(f"Overall Ready={len(overall_ready)} Partial={len(overall_partial)} NotReady={len(overall_not)} Excluded={len(overall_excl)}")
    print(f"Peer participate={len(participate['peer_relative'])} Cross={len(participate['cross_statement'])} Hist={len(participate['historical'])} Evid={len(participate['evidence_explanations'])}")
    print(f"Eligible peer cells={eligible_peer_cells}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
