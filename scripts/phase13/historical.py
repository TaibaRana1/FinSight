"""
Phase 13 historical YoY anomaly detection.

Method (defensible, not raw % thresholds alone):
1. Use consecutive-year temporal metrics (same company, basis, currency, metric).
2. Restrict to canonical participate_historical=yes companies.
3. Pool YoY percent_change within (peer_sector, metric_name, reporting_basis).
4. Require pool size >= MIN_CHANGE_POOL (leave-one-out peers >= MIN_CHANGE_POOL-1).
5. Score each change with the same Z / modified-Z / IQR toolkit as Phase 7.
6. Require |percent_change| >= MIN_ABS_PCT so tiny movements never flag alone.
7. Require at least 2 methods agreeing OR modified-z alone (robust) for is_anomaly=yes.
8. Missing prior years / insufficient pools recorded as exclusions — never imputed.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from peer_anomaly.statistics import (
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
    compute_peer_stats,
    score_observation,
)

from phase13.eligibility import CompanyEligibility, eligibility_exclusion

# Core statement items + ratios with research relevance
HIST_METRICS: frozenset[str] = frozenset(
    {
        "revenue",
        "gross_profit",
        "operating_profit",
        "profit_after_tax",
        "operating_cash_flow",
        "total_assets",
        "total_liabilities",
        "equity",
        "current_assets",
        "current_liabilities",
        "inventory",
        "trade_receivables",
        "finance_cost",
        "capital_expenditure",
        "long_term_borrowings",
        "short_term_borrowings",
    }
)

MIN_CHANGE_POOL = 6
MIN_ABS_PCT = 0.20  # 20% absolute YoY change floor before statistical flag can stick
MIN_LOO_PEERS = 4


def _parse_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _fmt(value: float | None, digits: int = 8) -> str:
    if value is None:
        return ""
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return text


def run_phase13_historical(
    *,
    temporal_rows: list[dict[str, str]],
    observations: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
) -> dict[str, Any]:
    gate_exclusions: list[dict[str, str]] = []
    exclusions: list[dict[str, str]] = []
    eligible_ids = {cid for cid, e in eligibility.items() if e.participate_historical}
    blocked_ids = {cid for cid, e in eligibility.items() if not e.participate_historical}

    for cid in sorted(blocked_ids):
        e = eligibility[cid]
        gate_exclusions.append(
            eligibility_exclusion(
                company_id=cid,
                detector="historical",
                gate="participate_historical",
                reason="canonical_gate_blocked",
                detail=(
                    f"historical_readiness={e.historical_readiness};"
                    f"consecutive_years={e.historical_consecutive_usable_years}"
                ),
            )
        )

    # Index observations for provenance
    obs_by_id = {r.get("observation_id", ""): r for r in observations if r.get("observation_id")}

    # Collect usable YoY changes
    members_by_key: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in temporal_rows:
        cid = row.get("company_id", "")
        if cid in blocked_ids or cid not in eligible_ids:
            continue
        metric = row.get("metric_name", "")
        if metric not in HIST_METRICS:
            continue
        if row.get("calculation_status") != "available":
            exclusions.append(
                {
                    "exclusion_id": f"HIST_UNAV_{row.get('temporal_id', '')}",
                    "company_id": cid,
                    "financial_year": str(row.get("financial_year", "")),
                    "metric_name": metric,
                    "exclusion_reason": row.get("limitation_detail")
                    or row.get("calculation_status")
                    or "temporal_unavailable",
                    "prior_financial_year": str(row.get("prior_financial_year", "")),
                }
            )
            continue
        # Enforce consecutive years explicitly
        try:
            year = int(row["financial_year"])
            prior_year = int(row["prior_financial_year"])
        except (KeyError, ValueError, TypeError):
            exclusions.append(
                {
                    "exclusion_id": f"HIST_YEAR_{row.get('temporal_id', '')}",
                    "company_id": cid,
                    "financial_year": str(row.get("financial_year", "")),
                    "metric_name": metric,
                    "exclusion_reason": "unparseable_year_fields",
                    "prior_financial_year": str(row.get("prior_financial_year", "")),
                }
            )
            continue
        if year - prior_year != 1:
            exclusions.append(
                {
                    "exclusion_id": f"HIST_NONCONS_{row.get('temporal_id', '')}",
                    "company_id": cid,
                    "financial_year": str(year),
                    "metric_name": metric,
                    "exclusion_reason": "non_consecutive_years_rejected",
                    "prior_financial_year": str(prior_year),
                }
            )
            continue
        pct = _parse_float(row.get("percent_change"))
        if pct is None:
            exclusions.append(
                {
                    "exclusion_id": f"HIST_PCT_{row.get('temporal_id', '')}",
                    "company_id": cid,
                    "financial_year": str(year),
                    "metric_name": metric,
                    "exclusion_reason": "percent_change_unparseable",
                    "prior_financial_year": str(prior_year),
                }
            )
            continue
        sector = row.get("peer_sector") or row.get("sector") or ""
        basis = row.get("reporting_basis") or ""
        if not sector or not basis:
            exclusions.append(
                {
                    "exclusion_id": f"HIST_META_{row.get('temporal_id', '')}",
                    "company_id": cid,
                    "financial_year": str(year),
                    "metric_name": metric,
                    "exclusion_reason": "missing_sector_or_basis",
                    "prior_financial_year": str(prior_year),
                }
            )
            continue
        key = (sector, metric, basis)
        members_by_key[key].append(
            {
                **row,
                "pct_float": pct,
                "year_int": year,
                "prior_year_int": prior_year,
                "sector": sector,
            }
        )

    results: list[dict[str, str]] = []
    seq = 0
    for key, members in sorted(members_by_key.items(), key=lambda kv: kv[0]):
        sector, metric, basis = key
        n = len(members)
        if n < MIN_CHANGE_POOL:
            for m in members:
                exclusions.append(
                    {
                        "exclusion_id": f"HIST_POOL_{m.get('temporal_id', '')}",
                        "company_id": m.get("company_id", ""),
                        "financial_year": str(m.get("year_int", "")),
                        "metric_name": metric,
                        "exclusion_reason": (
                            f"change_pool_size_{n}_below_minimum_{MIN_CHANGE_POOL}"
                        ),
                        "prior_financial_year": str(m.get("prior_year_int", "")),
                    }
                )
            continue

        # Deduplicate company-year within pool
        by_cy: dict[tuple[str, int], dict[str, Any]] = {}
        for m in members:
            cy = (m["company_id"], m["year_int"])
            if cy not in by_cy:
                by_cy[cy] = m
        unique = list(by_cy.values())
        if len(unique) < MIN_CHANGE_POOL:
            for m in unique:
                exclusions.append(
                    {
                        "exclusion_id": f"HIST_POOLDEDUP_{m.get('temporal_id', '')}",
                        "company_id": m.get("company_id", ""),
                        "financial_year": str(m.get("year_int", "")),
                        "metric_name": metric,
                        "exclusion_reason": (
                            f"unique_change_pool_size_{len(unique)}_below_minimum_{MIN_CHANGE_POOL}"
                        ),
                        "prior_financial_year": str(m.get("prior_year_int", "")),
                    }
                )
            continue

        for focal in unique:
            cid = focal["company_id"]
            peers = [m for m in unique if not (m["company_id"] == cid and m["year_int"] == focal["year_int"])]
            # Prefer leave-one-out excluding only the focal observation
            peer_values = [m["pct_float"] for m in peers]
            if len(peer_values) < MIN_LOO_PEERS:
                exclusions.append(
                    {
                        "exclusion_id": f"HIST_LOO_{focal.get('temporal_id', '')}",
                        "company_id": cid,
                        "financial_year": str(focal["year_int"]),
                        "metric_name": metric,
                        "exclusion_reason": (
                            f"leave_one_out_peers_{len(peer_values)}_below_{MIN_LOO_PEERS}"
                        ),
                        "prior_financial_year": str(focal["prior_year_int"]),
                    }
                )
                continue

            value = focal["pct_float"]
            stats = compute_peer_stats(peer_values)
            score = score_observation(
                value,
                stats,
                z_threshold=Z_SCORE_THRESHOLD,
                modified_z_threshold=MODIFIED_Z_THRESHOLD,
                iqr_multiplier=IQR_MULTIPLIER,
            )

            abs_ok = abs(value) >= MIN_ABS_PCT
            methods = list(score.methods_flagged)
            agreement = len(methods)
            # Conservative: need statistical flag AND magnitude floor AND
            # (multi-method agreement OR robust modified-z)
            robust = score.modified_z_flag or agreement >= 2
            is_anom = bool(score.any_flag and score.detection_status == "anomaly" and abs_ok and robust)

            cur_oid = focal.get("current_observation_id", "")
            pri_oid = focal.get("prior_observation_id", "")
            cur_obs = obs_by_id.get(cur_oid, {})
            pri_obs = obs_by_id.get(pri_oid, {})

            seq += 1
            anomaly_id = (
                f"HIST_{seq:05d}_{cid}_{focal['year_int']}_{basis}_{metric}"
            )
            direction = score.direction
            explanation = (
                f"{focal.get('company_name', cid)} ({cid}) FY{focal['year_int']} "
                f"{basis}: YoY percent change in {metric} is {_fmt(value, 4)} "
                f"(prior FY{focal['prior_year_int']} value {_fmt(_parse_float(focal.get('prior_value_pkr')))}, "
                f"current {_fmt(_parse_float(focal.get('current_value_pkr')))}). "
                f"Industry-basis change pool n={len(peer_values)} (leave-one-out); "
                f"median={_fmt(stats.median, 4)}, modified_z={_fmt(score.modified_z_score, 4)}, "
                f"z={_fmt(score.z_score, 4)}, methods={';'.join(methods) or 'none'}. "
                f"Flag requires |Δ|≥{MIN_ABS_PCT:.0%} and statistical unusualness "
                f"(multi-method or modified-z). "
                f"{'ANOMALY.' if is_anom else 'Not flagged as historical anomaly.'} "
                f"Not a fraud classification."
            )

            results.append(
                {
                    "anomaly_id": anomaly_id,
                    "company_id": cid,
                    "company_name": focal.get("company_name", ""),
                    "sector": sector,
                    "peer_sector": sector,
                    "financial_year": str(focal["year_int"]),
                    "prior_financial_year": str(focal["prior_year_int"]),
                    "reporting_basis": basis,
                    "currency": focal.get("currency", "PKR"),
                    "financial_metric": metric,
                    "current_value_pkr": str(focal.get("current_value_pkr", "")),
                    "prior_value_pkr": str(focal.get("prior_value_pkr", "")),
                    "absolute_change_pkr": str(focal.get("absolute_change_pkr", "")),
                    "percent_change": _fmt(value),
                    "change_pool_size": str(len(peer_values)),
                    "change_pool_median": _fmt(stats.median),
                    "change_pool_mean": _fmt(stats.mean),
                    "change_pool_mad": _fmt(stats.mad),
                    "z_score": _fmt(score.z_score),
                    "modified_z_score": _fmt(score.modified_z_score),
                    "iqr_flag": "yes" if score.iqr_flag else "no",
                    "z_flag": "yes" if score.z_flag else "no",
                    "modified_z_flag": "yes" if score.modified_z_flag else "no",
                    "methods_flagged": ";".join(methods) if methods else "none",
                    "method_agreement_count": str(agreement),
                    "anomaly_direction": direction,
                    "min_abs_pct_floor": str(MIN_ABS_PCT),
                    "abs_pct_floor_met": "yes" if abs_ok else "no",
                    "detection_status": "anomaly" if is_anom else score.detection_status,
                    "is_anomaly": "yes" if is_anom else "no",
                    "status_detail": score.status_detail,
                    "detection_method": "historical_yoy_change_pool_loo_stats",
                    "source_observation_ids": ";".join(
                        x for x in (cur_oid, pri_oid) if x
                    ),
                    "source_pdf_relative_paths": ";".join(
                        x
                        for x in (
                            cur_obs.get("source_pdf_relative_path", ""),
                            pri_obs.get("source_pdf_relative_path", ""),
                        )
                        if x
                    ),
                    "source_pdf_page_numbers": ";".join(
                        x
                        for x in (
                            str(cur_obs.get("source_pdf_page_number", "")),
                            str(pri_obs.get("source_pdf_page_number", "")),
                        )
                        if x
                    ),
                    "source_report_filenames": ";".join(
                        x
                        for x in (
                            cur_obs.get("source_report_filename", ""),
                            pri_obs.get("source_report_filename", ""),
                        )
                        if x
                    ),
                    "explanation": explanation,
                    "eligibility_gate": "participate_historical=yes",
                    "phase": "phase13",
                    "experiment": "phase13_historical_yoy",
                    "temporal_id": focal.get("temporal_id", ""),
                }
            )

    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    return {
        "results": results,
        "anomalies": anomalies,
        "exclusions": exclusions,
        "eligibility_exclusions": gate_exclusions,
        "eligible_company_ids": sorted(eligible_ids),
        "evaluated_company_ids": sorted({r["company_id"] for r in results}),
        "anomaly_company_ids": sorted({r["company_id"] for r in anomalies}),
        "anomaly_count": len(anomalies),
        "config": {
            "min_change_pool": MIN_CHANGE_POOL,
            "min_loo_peers": MIN_LOO_PEERS,
            "min_abs_pct": MIN_ABS_PCT,
            "z_threshold": Z_SCORE_THRESHOLD,
            "modified_z_threshold": MODIFIED_Z_THRESHOLD,
            "iqr_multiplier": IQR_MULTIPLIER,
            "hist_metrics": sorted(HIST_METRICS),
        },
    }
