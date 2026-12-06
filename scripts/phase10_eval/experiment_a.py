"""Experiment A — Phase 7 robustness (outputs to phase10 only)."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from peer_anomaly.detect import run_peer_detection
from peer_anomaly.statistics import (
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
)
from phase10_eval.common import anomaly_set, finding_key_p7, jaccard


# Documented alternative thresholds (literature-aligned, not arbitrary).
# Baseline: Iglewicz & Hoaglin Mz=3.5; classic |z|>=2; Tukey 1.5 IQR.
THRESHOLD_CONFIGS: list[dict[str, Any]] = [
    {
        "config_id": "baseline_primary",
        "rationale": "Phase 7 primary published configuration",
        "z_threshold": Z_SCORE_THRESHOLD,
        "modified_z_threshold": MODIFIED_Z_THRESHOLD,
        "iqr_multiplier": IQR_MULTIPLIER,
        "min_peer_group_size": 4,
    },
    {
        "config_id": "permissive_z1_5_mz3_iqr1_5",
        "rationale": "More permissive classic z (1.5) and slightly softer modified-z (3.0)",
        "z_threshold": 1.5,
        "modified_z_threshold": 3.0,
        "iqr_multiplier": 1.5,
        "min_peer_group_size": 4,
    },
    {
        "config_id": "strict_z2_5_mz3_5_iqr2",
        "rationale": "Stricter z (2.5) and Tukey outer fence style IQR×2",
        "z_threshold": 2.5,
        "modified_z_threshold": 3.5,
        "iqr_multiplier": 2.0,
        "min_peer_group_size": 4,
    },
    {
        "config_id": "strict_z3_mz3_5_iqr3",
        "rationale": "Very strict classic z (3.0) and outer IQR×3",
        "z_threshold": 3.0,
        "modified_z_threshold": 3.5,
        "iqr_multiplier": 3.0,
        "min_peer_group_size": 4,
    },
]


def _summarize_run(config_id: str, out: dict[str, Any], **params: Any) -> dict[str, str]:
    results = out["results"]
    flags = [r for r in results if r.get("is_anomaly") == "yes"]
    multi = [r for r in flags if int(r.get("method_agreement_count") or 0) >= 2]
    by_co = Counter(r["company_id"] for r in flags)
    by_metric = Counter(r["financial_metric"] for r in flags)
    by_year = Counter(r["financial_year"] for r in flags)
    return {
        "config_id": config_id,
        "min_peer_group_size": str(params.get("min_peer_group_size", "")),
        "z_threshold": str(params.get("z_threshold", "")),
        "modified_z_threshold": str(params.get("modified_z_threshold", "")),
        "iqr_multiplier": str(params.get("iqr_multiplier", "")),
        "companies_evaluated": str(len({r["company_id"] for r in results})),
        "peer_groups": str(len(out["groups"])),
        "cells_scored": str(len(results)),
        "total_flags": str(len(flags)),
        "multi_method_flags": str(len(multi)),
        "exclusions": str(len(out.get("exclusions") or [])),
        "flags_per_company": ";".join(f"{k}:{v}" for k, v in sorted(by_co.items())),
        "flags_per_metric": ";".join(f"{k}:{v}" for k, v in sorted(by_metric.items())),
        "flags_per_year": ";".join(f"{k}:{v}" for k, v in sorted(by_year.items())),
        "experiment_partition": "phase10_evaluation_only",
    }


def run_experiment_a(
    ratios: list[dict[str, str]],
    observations: list[dict[str, str]],
    temporal: list[dict[str, str]],
) -> dict[str, Any]:
    robustness_rows: list[dict[str, str]] = []
    method_rows: list[dict[str, str]] = []
    stability_rows: list[dict[str, str]] = []
    runs: dict[str, dict[str, Any]] = {}

    # A1 — peer size sensitivity
    for n in (3, 4, 5, 6):
        cfg = f"peer_size_n{n}"
        out = run_peer_detection(
            ratios,
            observations,
            temporal,
            min_peer_group_size=n,
            z_threshold=Z_SCORE_THRESHOLD,
            modified_z_threshold=MODIFIED_Z_THRESHOLD,
            iqr_multiplier=IQR_MULTIPLIER,
        )
        runs[cfg] = out
        robustness_rows.append(
            _summarize_run(
                cfg,
                out,
                min_peer_group_size=n,
                z_threshold=Z_SCORE_THRESHOLD,
                modified_z_threshold=MODIFIED_Z_THRESHOLD,
                iqr_multiplier=IQR_MULTIPLIER,
            )
        )

    # A2 — threshold sensitivity at primary n=4
    for cfg in THRESHOLD_CONFIGS:
        cid = cfg["config_id"]
        if cid == "baseline_primary" and "peer_size_n4" in runs:
            out = runs["peer_size_n4"]
        else:
            out = run_peer_detection(
                ratios,
                observations,
                temporal,
                min_peer_group_size=int(cfg["min_peer_group_size"]),
                z_threshold=float(cfg["z_threshold"]),
                modified_z_threshold=float(cfg["modified_z_threshold"]),
                iqr_multiplier=float(cfg["iqr_multiplier"]),
            )
            runs[cid] = out
        row = _summarize_run(cid, out, **{k: cfg[k] for k in (
            "min_peer_group_size", "z_threshold", "modified_z_threshold", "iqr_multiplier"
        )})
        row["rationale"] = cfg["rationale"]
        robustness_rows.append(row)

    # Ensure baseline alias
    if "baseline_primary" not in runs:
        runs["baseline_primary"] = runs["peer_size_n4"]

    # A3 — method agreement on baseline
    baseline = runs["baseline_primary"]["results"]
    flags = [r for r in baseline if r.get("is_anomaly") == "yes"]
    counts = Counter()
    for r in flags:
        methods = [m for m in (r.get("methods_flagged") or "").split(";") if m and m != "none"]
        n = len(methods)
        if n == 1:
            counts[f"only_{methods[0]}"] += 1
        elif n == 2:
            counts["two_method_agreement"] += 1
            counts["pair_" + "+".join(sorted(methods))] += 1
        elif n >= 3:
            counts["three_method_agreement"] += 1
        else:
            counts["unspecified_methods"] += 1
    for k, v in sorted(counts.items()):
        method_rows.append(
            {
                "metric": k,
                "count": str(v),
                "share_of_flags": f"{v / len(flags):.4f}" if flags else "0",
                "baseline_total_flags": str(len(flags)),
                "config_id": "baseline_primary",
            }
        )
    method_rows.append(
        {
            "metric": "total_flags",
            "count": str(len(flags)),
            "share_of_flags": "1",
            "baseline_total_flags": str(len(flags)),
            "config_id": "baseline_primary",
        }
    )

    # A4 — Jaccard stability (unit = company|year|basis|metric among flagged cells)
    baseline_set = anomaly_set(runs["baseline_primary"]["results"], phase="p7")
    compare_ids = [
        "peer_size_n3",
        "peer_size_n5",
        "peer_size_n6",
        "permissive_z1_5_mz3_iqr1_5",
        "strict_z2_5_mz3_5_iqr2",
        "strict_z3_mz3_5_iqr3",
    ]
    for cid in compare_ids:
        if cid not in runs:
            continue
        other = anomaly_set(runs[cid]["results"], phase="p7")
        # Restrict Jaccard to keys that exist in BOTH scored universes where possible:
        # Use flagged sets only — missing observations are not treated as non-anomalous.
        jac = jaccard(baseline_set, other)
        # Slice similarities
        def by_field(s: set[str], idx: int) -> dict[str, set[str]]:
            d: dict[str, set[str]] = defaultdict(set)
            for k in s:
                parts = k.split("|")
                d[parts[idx]].add(k)
            return d

        company_sims = []
        for co, keys in by_field(baseline_set | other, 0).items():
            a = {k for k in baseline_set if k.startswith(co + "|")}
            b = {k for k in other if k.startswith(co + "|")}
            if a or b:
                company_sims.append(jaccard(a, b))
        metric_sims = []
        for met, _ in by_field(baseline_set | other, 3).items():
            a = {k for k in baseline_set if k.endswith("|" + met)}
            b = {k for k in other if k.endswith("|" + met)}
            if a or b:
                metric_sims.append(jaccard(a, b))
        year_sims = []
        for yr, _ in by_field(baseline_set | other, 1).items():
            a = {k for k in baseline_set if f"|{yr}|" in k}
            b = {k for k in other if f"|{yr}|" in k}
            if a or b:
                year_sims.append(jaccard(a, b))

        stability_rows.append(
            {
                "comparison_id": f"baseline_vs_{cid}",
                "baseline_config": "baseline_primary_n4",
                "other_config": cid,
                "comparison_unit": "company|year|basis|metric among flagged cells only",
                "baseline_flag_count": str(len(baseline_set)),
                "other_flag_count": str(len(other)),
                "intersection": str(len(baseline_set & other)),
                "union": str(len(baseline_set | other)),
                "jaccard_overall": f"{jac:.6f}",
                "jaccard_company_mean": (
                    f"{sum(company_sims)/len(company_sims):.6f}" if company_sims else ""
                ),
                "jaccard_metric_mean": (
                    f"{sum(metric_sims)/len(metric_sims):.6f}" if metric_sims else ""
                ),
                "jaccard_year_mean": (
                    f"{sum(year_sims)/len(year_sims):.6f}" if year_sims else ""
                ),
                "note": "Missing observations excluded from both sets; not counted as non-anomalous",
            }
        )

    return {
        "phase7_robustness_results": robustness_rows,
        "phase7_method_agreement": method_rows,
        "phase7_stability_results": stability_rows,
        "runs": runs,
    }
