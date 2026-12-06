"""Peer-relative anomaly detection over Phase 6 ratio panels."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from peer_anomaly.comparability import (
    DEFAULT_ALLOWED_PEER_SECTORS,
    DEFAULT_MIN_PEER_GROUP_SIZE,
    PRIMARY_RATIOS,
    PeerKey,
    build_peer_groups,
    parse_float,
)
from peer_anomaly.explain import build_explanation
from peer_anomaly.statistics import (
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
    compute_peer_stats,
    leave_one_out_peer_values,
    score_observation,
)

# Ratio -> input metrics used for provenance lookup.
RATIO_INPUT_METRICS: dict[str, tuple[str, ...]] = {
    "gross_profit_margin": ("gross_profit", "revenue"),
    "operating_profit_margin": ("operating_profit", "revenue"),
    "net_profit_margin": ("profit_after_tax", "revenue"),
    "current_ratio": ("current_assets", "current_liabilities"),
    "quick_ratio": ("current_assets", "inventory", "current_liabilities"),
    "debt_to_equity": (
        "equity",
        "long_term_borrowings",
        "short_term_borrowings",
        "total_liabilities",
    ),
    "asset_turnover": ("revenue", "total_assets"),
    "operating_cash_flow_to_net_profit": ("operating_cash_flow", "profit_after_tax"),
}


def _fmt(value: float | None, digits: int = 8) -> str:
    if value is None:
        return ""
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return text


def index_observations(
    observations: list[dict[str, str]],
) -> dict[tuple[str, int, str, str], list[dict[str, str]]]:
    """(company_id, year, reporting_basis, metric_name) -> current available rows."""
    idx: dict[tuple[str, int, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in observations:
        if row.get("period_designation") != "current":
            continue
        if row.get("availability_status") != "available":
            continue
        key = (
            row["company_id"],
            int(row["financial_year"]),
            row["reporting_basis"],
            row["metric_name"],
        )
        idx[key].append(row)
    return idx


def observation_lookup_bases(member: dict[str, Any]) -> list[str]:
    """
    Bases to try when resolving observations for a peer-group member.

    Phase 14 harmonizes separate|unconsolidated → standalone for grouping only.
    Observations retain the original labeling, so provenance must prefer
    reporting_basis_original (and never invent IDs).
    """
    original = (member.get("reporting_basis_original") or "").strip()
    current = (member.get("reporting_basis") or "").strip()
    # When the pre-harmonization basis is known, use it exclusively so we do not
    # cross-bind separate vs unconsolidated labels for the same issuer-year.
    if original and original != "standalone":
        return [original]
    bases: list[str] = []
    for b in (original, current):
        if b and b not in bases:
            bases.append(b)
    # Safety net when original was not preserved (or was already "standalone").
    if not original or original == "standalone" or current == "standalone":
        for b in ("separate", "unconsolidated"):
            if b not in bases:
                bases.append(b)
    return bases


def _rows_for_metric(
    obs_index: dict[tuple[str, int, str, str], list[dict[str, str]]],
    company: str,
    year: int,
    bases: list[str],
    metric: str,
) -> list[dict[str, str]]:
    for basis in bases:
        rows = obs_index.get((company, year, basis, metric), [])
        if rows:
            return rows
    return []


def provenance_for_ratio(
    member: dict[str, Any],
    obs_index: dict[tuple[str, int, str, str], list[dict[str, str]]],
) -> dict[str, str]:
    metrics = RATIO_INPUT_METRICS.get(member["ratio_name"], ())
    year = int(member["financial_year"])
    company = member["company_id"]
    bases = observation_lookup_bases(member)
    ids: list[str] = []
    paths: list[str] = []
    pages: list[str] = []
    files: list[str] = []
    for metric in metrics:
        rows = _rows_for_metric(obs_index, company, year, bases, metric)
        for r in rows:
            oid = r.get("observation_id") or r.get("phase5_extraction_id") or ""
            if oid and oid not in ids:
                ids.append(oid)
            path = r.get("source_pdf_relative_path", "")
            page = str(r.get("source_pdf_page_number", ""))
            fn = r.get("source_report_filename", "")
            if path and path not in paths:
                paths.append(path)
            if page and page not in pages:
                pages.append(page)
            if fn and fn not in files:
                files.append(fn)
    return {
        "source_observation_ids": ";".join(ids),
        "source_pdf_relative_paths": ";".join(paths),
        "source_pdf_page_numbers": ";".join(pages),
        "source_report_filenames": ";".join(files),
    }


def index_temporal(
    temporal_rows: list[dict[str, str]],
) -> dict[tuple[str, int, str, str], dict[str, str]]:
    """Map company/year/basis/metric -> available temporal YoY row."""
    out: dict[tuple[str, int, str, str], dict[str, str]] = {}
    for row in temporal_rows:
        if row.get("calculation_status") != "available":
            continue
        # Temporal metrics are on raw financial metrics, not ratios.
        key = (
            row["company_id"],
            int(row["financial_year"]),
            row["reporting_basis"],
            row["metric_name"],
        )
        out[key] = row
    return out


def temporal_context_for_ratio(
    member: dict[str, Any],
    temporal_index: dict[tuple[str, int, str, str], dict[str, str]],
) -> dict[str, str]:
    """
    Supplementary own-history context using underlying metrics' YoY percent changes.
    Not used as a peer-anomaly decision.
    """
    metrics = RATIO_INPUT_METRICS.get(member["ratio_name"], ())
    year = int(member["financial_year"])
    company = member["company_id"]
    bases = observation_lookup_bases(member)
    bits: list[str] = []
    for metric in metrics:
        row = None
        for basis in bases:
            row = temporal_index.get((company, year, basis, metric))
            if row:
                break
        if not row:
            continue
        pct = row.get("percent_change", "")
        bits.append(f"{metric}:{pct}")
    return {
        "temporal_context_metric_yoy": ";".join(bits),
        "temporal_context_note": (
            "supplementary_own_history_yoy_for_input_metrics_not_used_as_peer_decision"
            if bits
            else "no_available_temporal_context"
        ),
    }


def run_peer_detection(
    ratio_rows: list[dict[str, str]],
    observations: list[dict[str, str]],
    temporal_rows: list[dict[str, str]],
    *,
    min_peer_group_size: int = DEFAULT_MIN_PEER_GROUP_SIZE,
    z_threshold: float = Z_SCORE_THRESHOLD,
    modified_z_threshold: float = MODIFIED_Z_THRESHOLD,
    iqr_multiplier: float = IQR_MULTIPLIER,
    allowed_peer_sectors: frozenset[str] | None = DEFAULT_ALLOWED_PEER_SECTORS,
) -> dict[str, Any]:
    groups, comparison_rows, exclusions = build_peer_groups(
        ratio_rows,
        min_group_size=min_peer_group_size,
        allowed_ratios=PRIMARY_RATIOS,
        allowed_peer_sectors=allowed_peer_sectors,
    )
    obs_index = index_observations(observations)
    temporal_index = index_temporal(temporal_rows)

    results: list[dict[str, str]] = []
    anomaly_seq = 0

    for key, members in groups.items():
        # Full-group stats for reporting peer median/mean (all members including self).
        all_values = [m["ratio_value_float"] for m in members]
        full_stats = compute_peer_stats(all_values)

        for member in members:
            company_id = member["company_id"]
            value, peer_values, peer_ids = leave_one_out_peer_values(members, company_id)
            # Full group already satisfies min_peer_group_size; leave-one-out has n-1.
            # Require at least 2 peers to compute any dispersion-based score.
            if len(peer_values) < 2:
                exclusions.append(
                    {
                        "exclusion_id": f"EXCL_LOO_{member.get('ratio_id')}",
                        "ratio_id": member.get("ratio_id", ""),
                        "company_id": company_id,
                        "financial_year": str(key.financial_year),
                        "reporting_basis": key.reporting_basis,
                        "ratio_name": key.ratio_name,
                        "exclusion_stage": "leave_one_out_size",
                        "exclusion_reason": (
                            f"leave_one_out_peer_count_{len(peer_values)}_insufficient"
                        ),
                        "peer_group_id": key.as_id(),
                        "peer_group_size": str(len(members)),
                    }
                )
                continue

            loo_stats = compute_peer_stats(peer_values)
            score = score_observation(
                value,
                loo_stats,
                z_threshold=z_threshold,
                modified_z_threshold=modified_z_threshold,
                iqr_multiplier=iqr_multiplier,
            )
            small_loo_note = ""
            if len(peer_values) < 3:
                small_loo_note = "leave_one_out_peers_lt_3_higher_false_positive_risk"
            prov = provenance_for_ratio(member, obs_index)
            temporal_ctx = temporal_context_for_ratio(member, temporal_index)
            methods = ";".join(score.methods_flagged) if score.methods_flagged else "none"
            primary_method = (
                score.methods_flagged[0] if score.methods_flagged else "none"
            )

            anomaly_seq += 1
            anomaly_id = (
                f"ANOM_{anomaly_seq:05d}_{company_id}_{key.financial_year}_"
                f"{key.reporting_basis}_{key.ratio_name}"
            )
            explanation = build_explanation(
                company_name=member.get("company_name", company_id),
                company_id=company_id,
                ratio_name=key.ratio_name,
                observed_value=value,
                peer_median=loo_stats.median,
                peer_mean=loo_stats.mean,
                peer_size=loo_stats.n,
                direction=score.direction,
                deviation=score.deviation_from_median,
                methods_flagged=score.methods_flagged,
                peer_company_ids=peer_ids,
                provenance=prov,
                detection_status=score.detection_status,
            )

            results.append(
                {
                    "anomaly_id": anomaly_id,
                    "company_id": company_id,
                    "company_name": member.get("company_name", ""),
                    "sector": member.get("sector", ""),
                    "peer_sector": key.peer_sector,
                    "financial_year": str(key.financial_year),
                    "financial_metric": key.ratio_name,
                    "observed_value": _fmt(value),
                    "peer_group_median": _fmt(loo_stats.median),
                    "peer_group_mean": _fmt(loo_stats.mean),
                    "peer_group_stdev": _fmt(loo_stats.stdev),
                    "peer_group_mad": _fmt(loo_stats.mad),
                    "peer_group_q1": _fmt(loo_stats.q1),
                    "peer_group_q3": _fmt(loo_stats.q3),
                    "peer_group_size": str(loo_stats.n),
                    "full_group_size_including_self": str(full_stats.n),
                    "modified_z_score": _fmt(score.modified_z_score),
                    "z_score": _fmt(score.z_score),
                    "iqr_flag": "yes" if score.iqr_flag else "no",
                    "iqr_lower_fence": _fmt(score.iqr_lower),
                    "iqr_upper_fence": _fmt(score.iqr_upper),
                    "z_flag": "yes" if score.z_flag else "no",
                    "modified_z_flag": "yes" if score.modified_z_flag else "no",
                    "detection_method": primary_method,
                    "methods_flagged": methods,
                    "method_agreement_count": str(len(score.methods_flagged)),
                    "anomaly_direction": score.direction,
                    "deviation_magnitude": _fmt(abs(score.deviation_from_median)),
                    "deviation_signed": _fmt(score.deviation_from_median),
                    "reporting_basis": key.reporting_basis,
                    "currency": key.currency,
                    "period_designation": "current",
                    "detection_status": score.detection_status,
                    "status_detail": ";".join(
                        x for x in (score.status_detail, small_loo_note) if x
                    ),
                    "is_anomaly": "yes" if score.any_flag and score.detection_status == "anomaly" else "no",
                    "peer_group_id": key.as_id(),
                    "peer_company_ids": ";".join(peer_ids),
                    "ratio_id": member.get("ratio_id", ""),
                    "source_observation_ids": prov["source_observation_ids"],
                    "source_pdf_relative_paths": prov["source_pdf_relative_paths"],
                    "source_pdf_page_numbers": prov["source_pdf_page_numbers"],
                    "source_report_filenames": prov["source_report_filenames"],
                    "temporal_context_metric_yoy": temporal_ctx["temporal_context_metric_yoy"],
                    "temporal_context_note": temporal_ctx["temporal_context_note"],
                    "explanation": explanation,
                    "z_threshold": _fmt(z_threshold, 4),
                    "modified_z_threshold": _fmt(modified_z_threshold, 4),
                    "iqr_multiplier": _fmt(iqr_multiplier, 4),
                    "min_peer_group_size": str(min_peer_group_size),
                    "experiment": "real_company_peer_relative",
                }
            )

    summary = build_summary(results, groups, exclusions, min_peer_group_size)
    return {
        "results": results,
        "comparison_rows": comparison_rows,
        "exclusions": exclusions,
        "summary_rows": summary,
        "groups": groups,
        "config": {
            "min_peer_group_size": min_peer_group_size,
            "z_threshold": z_threshold,
            "modified_z_threshold": modified_z_threshold,
            "iqr_multiplier": iqr_multiplier,
        },
    }


def build_summary(
    results: list[dict[str, str]],
    groups: dict[PeerKey, list[dict[str, Any]]],
    exclusions: list[dict[str, str]],
    min_peer_group_size: int,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(metric: str, value: str, detail: str = "") -> None:
        rows.append(
            {
                "summary_id": f"SUM_{len(rows)+1:04d}",
                "metric": metric,
                "value": value,
                "detail": detail,
            }
        )

    evaluated_companies = sorted({r["company_id"] for r in results})
    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    add("companies_evaluated", str(len(evaluated_companies)), ";".join(evaluated_companies))
    add("comparable_peer_groups", str(len(groups)))
    add("observations_scored", str(len(results)))
    add("anomalies_total", str(len(anomalies)))
    add("min_peer_group_size", str(min_peer_group_size))

    by_sector = Counter(r["peer_sector"] for r in anomalies)
    for k, v in sorted(by_sector.items()):
        add("anomalies_by_sector", str(v), k)

    by_metric = Counter(r["financial_metric"] for r in anomalies)
    for k, v in sorted(by_metric.items()):
        add("anomalies_by_metric", str(v), k)

    by_method = Counter()
    for r in anomalies:
        for m in (r.get("methods_flagged") or "").split(";"):
            if m and m != "none":
                by_method[m] += 1
    for k, v in sorted(by_method.items()):
        add("anomaly_flags_by_method", str(v), k)

    company_counts = Counter(r["company_id"] for r in anomalies)
    top = company_counts.most_common(10)
    add(
        "companies_with_most_anomalies",
        str(len(top)),
        ";".join(f"{c}:{n}" for c, n in top),
    )

    agreement = Counter(r["method_agreement_count"] for r in anomalies)
    for k, v in sorted(agreement.items()):
        add("anomaly_method_agreement_count", str(v), f"methods_agreeing={k}")

    excl_reasons = Counter(r["exclusion_reason"] for r in exclusions)
    add("exclusions_total", str(len(exclusions)))
    for k, v in excl_reasons.most_common(20):
        add("exclusion_reason", str(v), k)

    # False-positive risk notes (qualitative, deterministic)
    add(
        "false_positive_risk_note",
        "qualitative",
        "Small peer panels (n=4) inflate outlier rates; MAD=0 groups suppress modified-z; "
        "no ground-truth fraud labels — anomalies are statistical only.",
    )
    add(
        "missing_observation_impact_note",
        "qualitative",
        "Companies/years missing ratios are absent from peer panels, shrinking groups and "
        "excluding those firm-years from evaluation rather than imputing values.",
    )
    return rows
