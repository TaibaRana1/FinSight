"""
Phase 14 peer-relative expansion.

1. Canonical participate_peer_relative gate (unchanged).
2. Harmonize separate/unconsolidated → standalone for peer keys only.
3. Score with min group size 3 (leave-one-out ≥2).
4. Classify each scored row:
   - primary_n4: full_group_size ≥ 4 — standard Phase 7 anomaly rule
   - extended_n3: full_group_size == 3 — anomaly only if ≥2 methods agree
5. Industries that never reach n≥3 remain documented exclusions.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from peer_anomaly.detect import run_peer_detection
from peer_anomaly.statistics import IQR_MULTIPLIER, MODIFIED_Z_THRESHOLD, Z_SCORE_THRESHOLD

from phase13.eligibility import CompanyEligibility, eligibility_exclusion, load_canonical_eligibility
from phase14.basis import annotate_ratios_for_peer_grouping

PRIMARY_MIN_N = 4
EXTENDED_MIN_N = 3
EXTENDED_MIN_METHOD_AGREEMENT = 2


def analyze_peer_opportunities(
    ratio_rows: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
) -> list[dict[str, str]]:
    """Industry×year×harmonized-basis×ratio cell sizes for peer-eligible companies."""
    peer_yes = {cid for cid, e in eligibility.items() if e.participate_peer_relative}
    annotated = annotate_ratios_for_peer_grouping(
        [r for r in ratio_rows if r.get("calculation_status") == "available" and r.get("company_id") in peer_yes]
    )
    cells: dict[tuple[str, str, str, str], set[str]] = defaultdict(set)
    for r in annotated:
        key = (
            r.get("peer_sector") or "",
            str(r.get("financial_year") or ""),
            r.get("reporting_basis") or "",
            r.get("ratio_name") or "",
        )
        cells[key].add(r["company_id"])

    rows: list[dict[str, str]] = []
    for (sector, year, basis, ratio), cos in sorted(cells.items()):
        n = len(cos)
        if n >= PRIMARY_MIN_N:
            track = "primary_n4_eligible"
        elif n >= EXTENDED_MIN_N:
            track = "extended_n3_candidate"
        else:
            track = "insufficient_peer_size"
        rows.append(
            {
                "peer_sector": sector,
                "financial_year": year,
                "peer_basis_key": basis,
                "ratio_name": ratio,
                "peer_group_size": str(n),
                "company_ids": ";".join(sorted(cos)),
                "track": track,
            }
        )
    return rows


def run_phase14_peer(
    *,
    ratio_rows: list[dict[str, str]],
    observations: list[dict[str, str]],
    temporal_rows: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
) -> dict[str, Any]:
    gate_exclusions: list[dict[str, str]] = []
    eligible_ids = {cid for cid, e in eligibility.items() if e.participate_peer_relative}
    blocked_ids = {cid for cid, e in eligibility.items() if not e.participate_peer_relative}

    for cid in sorted(blocked_ids):
        e = eligibility[cid]
        gate_exclusions.append(
            eligibility_exclusion(
                company_id=cid,
                detector="peer_phase14",
                gate="participate_peer_relative",
                reason="canonical_gate_blocked",
                detail=f"peer_relative_readiness={e.peer_relative_readiness}",
            )
        )

    filtered = [r for r in ratio_rows if r.get("company_id") in eligible_ids]
    annotated = annotate_ratios_for_peer_grouping(filtered)

    opportunity_rows = analyze_peer_opportunities(ratio_rows, eligibility)

    # Run detection at extended minimum; post-classify primary vs extended.
    raw = run_peer_detection(
        annotated,
        observations,
        temporal_rows,
        min_peer_group_size=EXTENDED_MIN_N,
        z_threshold=Z_SCORE_THRESHOLD,
        modified_z_threshold=MODIFIED_Z_THRESHOLD,
        iqr_multiplier=IQR_MULTIPLIER,
        allowed_peer_sectors=None,
    )

    results: list[dict[str, str]] = []
    for r in raw["results"]:
        row = dict(r)
        full_n = int(float(row.get("full_group_size_including_self") or 0))
        agreement = int(float(row.get("method_agreement_count") or 0))
        raw_flag = row.get("is_anomaly") == "yes"

        if full_n >= PRIMARY_MIN_N:
            track = "primary_n4"
            is_anom = raw_flag
            rule = "standard_phase7_thresholds"
        elif full_n == EXTENDED_MIN_N:
            track = "extended_n3_strict"
            # Stricter: require multi-method agreement for small panels
            is_anom = raw_flag and agreement >= EXTENDED_MIN_METHOD_AGREEMENT
            rule = (
                f"n3_requires_method_agreement>={EXTENDED_MIN_METHOD_AGREEMENT};"
                "loo_peers=2_elevated_false_positive_risk"
            )
        else:
            track = "below_extended_minimum"
            is_anom = False
            rule = "should_not_appear_scored"

        # Restore original basis for transparency when available via ratio_id lookup
        # reporting_basis currently harmonized; keep both fields
        row["peer_basis_key"] = row.get("reporting_basis", "")
        row["peer_track"] = track
        row["anomaly_rule"] = rule
        row["is_anomaly_raw_statistical"] = "yes" if raw_flag else "no"
        row["is_anomaly"] = "yes" if is_anom else "no"
        if raw_flag and not is_anom and track == "extended_n3_strict":
            row["detection_status"] = "not_anomaly_insufficient_method_agreement_for_n3"
            row["status_detail"] = (
                (row.get("status_detail") or "")
                + ";demoted_n3_requires_multi_method_agreement"
            ).strip(";")
        row["phase"] = "phase14"
        row["experiment"] = f"phase14_peer_{track}"
        row["eligibility_gate"] = "participate_peer_relative=yes"
        results.append(row)

    # Enrich comparison rows similarly
    comparison = []
    for c in raw["comparison_rows"]:
        cc = dict(c)
        n = int(float(cc.get("peer_group_size") or 0))
        cc["peer_track"] = (
            "primary_n4" if n >= PRIMARY_MIN_N else ("extended_n3_strict" if n == EXTENDED_MIN_N else "insufficient")
        )
        comparison.append(cc)

    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    primary_eval = sorted({r["company_id"] for r in results if r.get("peer_track") == "primary_n4"})
    extended_eval = sorted({r["company_id"] for r in results if r.get("peer_track") == "extended_n3_strict"})
    all_eval = sorted({r["company_id"] for r in results})

    summary_rows = [
        {"metric": "eligible_canonical_peer", "value": str(len(eligible_ids)), "detail": ";".join(sorted(eligible_ids))},
        {"metric": "companies_evaluated_any_track", "value": str(len(all_eval)), "detail": ";".join(all_eval)},
        {"metric": "companies_evaluated_primary_n4", "value": str(len(primary_eval)), "detail": ";".join(primary_eval)},
        {"metric": "companies_evaluated_extended_n3", "value": str(len(extended_eval)), "detail": ";".join(extended_eval)},
        {"metric": "anomalies_total", "value": str(len(anomalies)), "detail": ""},
        {
            "metric": "anomalies_primary_n4",
            "value": str(sum(1 for r in anomalies if r["peer_track"] == "primary_n4")),
            "detail": "",
        },
        {
            "metric": "anomalies_extended_n3",
            "value": str(sum(1 for r in anomalies if r["peer_track"] == "extended_n3_strict")),
            "detail": "",
        },
        {
            "metric": "scored_rows",
            "value": str(len(results)),
            "detail": "",
        },
        {
            "metric": "basis_harmonization",
            "value": "separate_unconsolidated_to_standalone",
            "detail": "consolidated never merged",
        },
        {
            "metric": "extended_n3_rule",
            "value": f"method_agreement>={EXTENDED_MIN_METHOD_AGREEMENT}",
            "detail": "standard thresholds still computed; anomaly claim demoted if agreement insufficient",
        },
    ]

    # Per-sector max sizes for documentation
    sector_max: dict[str, int] = {}
    for row in opportunity_rows:
        sec = row["peer_sector"]
        sector_max[sec] = max(sector_max.get(sec, 0), int(row["peer_group_size"]))
    for sec, mx in sorted(sector_max.items()):
        summary_rows.append(
            {"metric": "max_peer_cell_size_by_sector", "value": str(mx), "detail": sec}
        )

    return {
        "results": results,
        "comparison_rows": comparison,
        "exclusions": raw["exclusions"],
        "eligibility_exclusions": gate_exclusions,
        "opportunity_rows": opportunity_rows,
        "summary_rows": summary_rows,
        "eligible_company_ids": sorted(eligible_ids),
        "evaluated_company_ids": all_eval,
        "primary_evaluated_company_ids": primary_eval,
        "extended_evaluated_company_ids": extended_eval,
        "anomaly_company_ids": sorted({r["company_id"] for r in anomalies}),
        "anomaly_count": len(anomalies),
        "config": {
            "primary_min_n": PRIMARY_MIN_N,
            "extended_min_n": EXTENDED_MIN_N,
            "extended_min_method_agreement": EXTENDED_MIN_METHOD_AGREEMENT,
            "z_threshold": Z_SCORE_THRESHOLD,
            "modified_z_threshold": MODIFIED_Z_THRESHOLD,
            "iqr_multiplier": IQR_MULTIPLIER,
            "basis_harmonization": "separate_unconsolidated_to_standalone",
        },
    }


def compare_to_phase13(
    phase14_results: list[dict[str, str]],
    phase13_results: list[dict[str, str]],
) -> list[dict[str, str]]:
    p13_cos = sorted({r["company_id"] for r in phase13_results})
    p14_cos = sorted({r["company_id"] for r in phase14_results})
    p13_anom = sum(1 for r in phase13_results if r.get("is_anomaly") == "yes")
    p14_anom = sum(1 for r in phase14_results if r.get("is_anomaly") == "yes")
    newly = sorted(set(p14_cos) - set(p13_cos))
    return [
        {"metric": "phase13_companies_evaluated", "value": str(len(p13_cos)), "detail": ";".join(p13_cos)},
        {"metric": "phase14_companies_evaluated", "value": str(len(p14_cos)), "detail": ";".join(p14_cos)},
        {"metric": "newly_evaluated_companies", "value": str(len(newly)), "detail": ";".join(newly)},
        {"metric": "phase13_anomaly_count", "value": str(p13_anom), "detail": ""},
        {"metric": "phase14_anomaly_count", "value": str(p14_anom), "detail": ""},
        {
            "metric": "phase14_primary_n4_companies",
            "value": str(len({r["company_id"] for r in phase14_results if r.get("peer_track") == "primary_n4"})),
            "detail": ";".join(
                sorted({r["company_id"] for r in phase14_results if r.get("peer_track") == "primary_n4"})
            ),
        },
        {
            "metric": "phase14_extended_n3_companies",
            "value": str(
                len({r["company_id"] for r in phase14_results if r.get("peer_track") == "extended_n3_strict"})
            ),
            "detail": ";".join(
                sorted(
                    {r["company_id"] for r in phase14_results if r.get("peer_track") == "extended_n3_strict"}
                )
            ),
        },
    ]
