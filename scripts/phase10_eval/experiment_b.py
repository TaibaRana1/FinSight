"""Experiment B — Phase 8 sensitivity (in-memory; does not overwrite phase8/)."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Callable

from cross_statement.engine import index_current_observations, metric_values
from cross_statement.rules import (
    IDENTITY_ABS_TOL,
    IDENTITY_REL_TOL,
    RULES,
    safe_growth,
    safe_ratio,
    total_borrowings,
)
from phase10_eval.common import anomaly_set, jaccard


def _eval_r1(ctx: dict, *, g_soft: float, g_hard: float) -> dict[str, Any]:
    pat = ctx["values"]["profit_after_tax"]
    ocf = ctx["values"]["operating_cash_flow"]
    pat_g, _ = safe_growth(pat, ctx["prior"].get("profit_after_tax"))
    ocf_g, _ = safe_growth(ocf, ctx["prior"].get("operating_cash_flow"))
    if pat_g is None or ocf_g is None:
        return {"status": "insufficient_evidence"}
    if (pat_g >= g_soft and ocf_g <= -g_soft) or (pat_g <= -g_soft and ocf_g >= g_soft):
        return {"status": "potential_inconsistency"}
    if pat_g * ocf_g < 0 and abs(pat_g) >= g_hard and abs(ocf_g) >= g_hard:
        return {"status": "detected_inconsistency"}
    return {"status": "not_flagged"}


def _eval_r2(ctx: dict, *, g_min: float, gap_min: float, gap_hard: float) -> dict[str, Any]:
    rev_g, _ = safe_growth(ctx["values"]["revenue"], ctx["prior"].get("revenue"))
    recv_g, _ = safe_growth(
        ctx["values"]["trade_receivables"], ctx["prior"].get("trade_receivables")
    )
    if rev_g is None or recv_g is None:
        return {"status": "insufficient_evidence"}
    gap = recv_g - rev_g
    if recv_g >= g_min and gap >= gap_min:
        return {
            "status": (
                "detected_inconsistency" if gap >= gap_hard else "potential_inconsistency"
            )
        }
    return {"status": "not_flagged"}


def _eval_r3(ctx: dict, *, g_min: float, gap_min: float, gap_hard: float) -> dict[str, Any]:
    inv_g, _ = safe_growth(ctx["values"]["inventory"], ctx["prior"].get("inventory"))
    cos_g, _ = safe_growth(ctx["values"]["cost_of_sales"], ctx["prior"].get("cost_of_sales"))
    if inv_g is None or cos_g is None:
        return {"status": "insufficient_evidence"}
    gap = inv_g - cos_g
    if inv_g >= g_min and gap >= gap_min:
        return {
            "status": (
                "detected_inconsistency" if gap >= gap_hard else "potential_inconsistency"
            )
        }
    return {"status": "not_flagged"}


def _eval_r4(ctx: dict, *, soft: float, hard: float) -> dict[str, Any]:
    fc = ctx["values"]["finance_cost"]
    borrow, _ = total_borrowings(
        ctx["values"].get("short_term_borrowings"),
        ctx["values"].get("long_term_borrowings"),
    )
    prior_borrow, _ = total_borrowings(
        ctx["prior"].get("short_term_borrowings"),
        ctx["prior"].get("long_term_borrowings"),
    )
    if borrow is None:
        return {"status": "insufficient_evidence"}
    fc_g, _ = safe_growth(fc, ctx["prior"].get("finance_cost"))
    b_g, _ = safe_growth(borrow, prior_borrow)
    if fc_g is None or b_g is None:
        return {"status": "insufficient_evidence"}
    if (b_g <= -soft and fc_g >= soft) or (b_g >= 0.30 and fc_g <= -soft):
        return {"status": "potential_inconsistency"}
    if b_g * fc_g < 0 and abs(b_g) >= hard and abs(fc_g) >= hard:
        return {"status": "detected_inconsistency"}
    return {"status": "not_flagged"}


def _eval_r5(ctx: dict, **_: Any) -> dict[str, Any]:
    if ctx["values"].get("capital_expenditure") is None:
        return {"status": "not_evaluated"}
    return {"status": "insufficient_evidence"}


def _eval_r6(ctx: dict, *, abs_tol: float, rel_tol: float) -> dict[str, Any]:
    a = ctx["values"]["total_assets"]
    l = ctx["values"]["total_liabilities"]
    e = ctx["values"]["equity"]
    if a is None or l is None or e is None:
        return {"status": "insufficient_evidence"}
    diff = a - (l + e)
    scale = max(abs(a), abs(l + e), 1.0)
    rel = abs(diff) / scale
    if abs(diff) <= abs_tol or rel <= rel_tol:
        return {"status": "not_flagged", "diff": diff, "rel": rel}
    return {
        "status": "detected_inconsistency" if rel >= 0.02 else "potential_inconsistency",
        "diff": diff,
        "rel": rel,
    }


THRESHOLD_SETS: list[dict[str, Any]] = [
    {
        "config_id": "baseline_primary",
        "rationale": "Phase 8 published thresholds",
        "r1": {"g_soft": 0.20, "g_hard": 0.35},
        "r2": {"g_min": 0.30, "gap_min": 0.25, "gap_hard": 0.50},
        "r3": {"g_min": 0.30, "gap_min": 0.25, "gap_hard": 0.50},
        "r4": {"soft": 0.20, "hard": 0.40},
        "r6": {"abs_tol": IDENTITY_ABS_TOL, "rel_tol": IDENTITY_REL_TOL},
    },
    {
        "config_id": "permissive",
        "rationale": "Lower growth/gap barriers (~25% softer)",
        "r1": {"g_soft": 0.15, "g_hard": 0.25},
        "r2": {"g_min": 0.20, "gap_min": 0.15, "gap_hard": 0.35},
        "r3": {"g_min": 0.20, "gap_min": 0.15, "gap_hard": 0.35},
        "r4": {"soft": 0.15, "hard": 0.30},
        "r6": {"abs_tol": 5000.0, "rel_tol": 0.01},
    },
    {
        "config_id": "strict",
        "rationale": "Higher growth/gap barriers (~50% stricter)",
        "r1": {"g_soft": 0.30, "g_hard": 0.50},
        "r2": {"g_min": 0.40, "gap_min": 0.40, "gap_hard": 0.60},
        "r3": {"g_min": 0.40, "gap_min": 0.40, "gap_hard": 0.60},
        "r4": {"soft": 0.30, "hard": 0.50},
        "r6": {"abs_tol": 100.0, "rel_tol": 0.001},
    },
]


def _score_all(
    indexed: dict,
    config: dict[str, Any],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    keys = sorted(indexed.keys(), key=lambda k: (k[0], k[1], k[2]))
    evaluators: dict[str, Callable] = {
        "R1": lambda ctx: _eval_r1(ctx, **config["r1"]),
        "R2": lambda ctx: _eval_r2(ctx, **config["r2"]),
        "R3": lambda ctx: _eval_r3(ctx, **config["r3"]),
        "R4": lambda ctx: _eval_r4(ctx, **config["r4"]),
        "R5": _eval_r5,
        "R6": lambda ctx: _eval_r6(ctx, **config["r6"]),
    }
    for company_id, year, basis in keys:
        bucket = indexed[(company_id, year, basis)]
        prior = indexed.get((company_id, year - 1, basis), {})
        for rule in RULES:
            needed = list(rule.required_metrics) + list(rule.optional_metrics)
            values = metric_values(bucket, tuple(needed))
            prior_vals = (
                metric_values(prior, tuple(needed)) if prior else {m: None for m in needed}
            )
            missing = [m for m in rule.required_metrics if values.get(m) is None]
            has_prior = bool(prior)
            if missing and rule.rule_id != "R5":
                status = "insufficient_evidence"
            else:
                status = evaluators[rule.rule_id](
                    {"values": values, "prior": prior_vals}
                )["status"]
            rows.append(
                {
                    "config_id": config["config_id"],
                    "company_id": company_id,
                    "financial_year": str(year),
                    "reporting_basis": basis,
                    "rule_id": rule.rule_id,
                    "detection_status": status,
                    "has_prior_year_same_basis": "yes" if has_prior else "no",
                    "missing_required": ",".join(missing),
                }
            )
    return rows


def run_experiment_b(observations: list[dict[str, str]]) -> dict[str, Any]:
    indexed = index_current_observations(observations)
    sensitivity: list[dict[str, str]] = []
    exclusions: list[dict[str, str]] = []
    all_scored: dict[str, list[dict[str, str]]] = {}

    for config in THRESHOLD_SETS:
        scored = _score_all(indexed, config)
        all_scored[config["config_id"]] = scored
        for rule in RULES:
            subset = [r for r in scored if r["rule_id"] == rule.rule_id]
            c = Counter(r["detection_status"] for r in subset)
            with_prior = sum(1 for r in subset if r["has_prior_year_same_basis"] == "yes")
            missing = sum(1 for r in subset if r["missing_required"])
            flagged = c.get("potential_inconsistency", 0) + c.get("detected_inconsistency", 0)
            sensitivity.append(
                {
                    "config_id": config["config_id"],
                    "rationale": config["rationale"],
                    "rule_id": rule.rule_id,
                    "rule_name": rule.rule_name,
                    "attempted_cases": str(len(subset)),
                    "with_prior_year": str(with_prior),
                    "without_prior_year": str(len(subset) - with_prior),
                    "missing_required_input_cases": str(missing),
                    "insufficient_or_not_evaluated": str(
                        c.get("insufficient_evidence", 0) + c.get("not_evaluated", 0)
                    ),
                    "not_flagged": str(c.get("not_flagged", 0)),
                    "potential_inconsistency": str(c.get("potential_inconsistency", 0)),
                    "detected_inconsistency": str(c.get("detected_inconsistency", 0)),
                    "flagged_total": str(flagged),
                    "required_metrics": ";".join(rule.required_metrics),
                }
            )

        # Exclusion analysis (baseline emphasis, but record all configs)
        for r in scored:
            if r["missing_required"]:
                exclusions.append(
                    {
                        "config_id": config["config_id"],
                        "company_id": r["company_id"],
                        "financial_year": r["financial_year"],
                        "reporting_basis": r["reporting_basis"],
                        "rule_id": r["rule_id"],
                        "exclusion_reason": "missing_required_metrics",
                        "missing_inputs": r["missing_required"],
                        "has_prior_year_same_basis": r["has_prior_year_same_basis"],
                    }
                )

    # Historical coverage (baseline)
    base = all_scored["baseline_primary"]
    hist_rows = []
    for rule in RULES:
        subset = [r for r in base if r["rule_id"] == rule.rule_id]
        for prior_flag, label in (("yes", "prior_available"), ("no", "prior_missing")):
            sub = [r for r in subset if r["has_prior_year_same_basis"] == prior_flag]
            flagged = sum(
                1
                for r in sub
                if r["detection_status"]
                in {"potential_inconsistency", "detected_inconsistency"}
            )
            hist_rows.append(
                {
                    "config_id": "baseline_primary",
                    "rule_id": rule.rule_id,
                    "historical_slice": label,
                    "cases": str(len(sub)),
                    "flagged": str(flagged),
                }
            )
    for row in hist_rows:
        sensitivity.append(
            {
                **{k: "" for k in sensitivity[0].keys()},
                "config_id": row["config_id"],
                "rule_id": row["rule_id"],
                "rule_name": f"HIST::{row['historical_slice']}",
                "attempted_cases": row["cases"],
                "flagged_total": row["flagged"],
                "rationale": "historical_coverage_slice",
            }
        )

    # Reporting-basis check: ensure no cell mixes bases in indexing
    basis_ok = True
    for (cid, year, basis), bucket in indexed.items():
        for row in bucket.values():
            if row.get("reporting_basis") != basis:
                basis_ok = False
    sensitivity.append(
        {
            "config_id": "basis_integrity_check",
            "rationale": "Indexed current PKR buckets never mix reporting bases",
            "rule_id": "ALL",
            "rule_name": "reporting_basis_integrity",
            "attempted_cases": str(len(indexed)),
            "flagged_total": "0" if basis_ok else "1",
            "not_flagged": "pass" if basis_ok else "fail",
            "with_prior_year": "",
            "without_prior_year": "",
            "missing_required_input_cases": "",
            "insufficient_or_not_evaluated": "",
            "potential_inconsistency": "",
            "detected_inconsistency": "",
            "required_metrics": "",
        }
    )

    # R6 verification detail on baseline
    r6_detail = []
    for r in base:
        if r["rule_id"] != "R6":
            continue
        if r["detection_status"] == "insufficient_evidence":
            continue
        # recompute
        key = (r["company_id"], int(r["financial_year"]), r["reporting_basis"])
        bucket = indexed[key]
        vals = metric_values(bucket, ("total_assets", "total_liabilities", "equity"))
        out = _eval_r6({"values": vals, "prior": {}}, abs_tol=IDENTITY_ABS_TOL, rel_tol=IDENTITY_REL_TOL)
        r6_detail.append(
            {
                "company_id": r["company_id"],
                "financial_year": r["financial_year"],
                "reporting_basis": r["reporting_basis"],
                "status": out["status"],
                "difference": f"{out.get('diff', '')}",
                "relative_difference": f"{out.get('rel', '')}",
                "interpretation": (
                    "within_rounding_or_tolerance"
                    if out["status"] == "not_flagged"
                    else "identity_breach_or_extraction_issue"
                ),
            }
        )

    # Jaccard baseline vs permissive/strict for flagged sets
    base_set = {
        f"{r['company_id']}|{r['financial_year']}|{r['reporting_basis']}|{r['rule_id']}"
        for r in base
        if r["detection_status"]
        in {"potential_inconsistency", "detected_inconsistency"}
    }
    for cid in ("permissive", "strict"):
        other = {
            f"{r['company_id']}|{r['financial_year']}|{r['reporting_basis']}|{r['rule_id']}"
            for r in all_scored[cid]
            if r["detection_status"]
            in {"potential_inconsistency", "detected_inconsistency"}
        }
        sensitivity.append(
            {
                "config_id": f"jaccard_baseline_vs_{cid}",
                "rationale": "Flag-set Jaccard (company|year|basis|rule); missing inputs excluded",
                "rule_id": "ALL",
                "rule_name": "stability",
                "attempted_cases": str(len(base_set | other)),
                "flagged_total": f"{jaccard(base_set, other):.6f}",
                "not_flagged": f"base={len(base_set)};other={len(other)};inter={len(base_set & other)}",
                "with_prior_year": "",
                "without_prior_year": "",
                "missing_required_input_cases": "",
                "insufficient_or_not_evaluated": "",
                "potential_inconsistency": "",
                "detected_inconsistency": "",
                "required_metrics": "",
            }
        )

    # R5 limitation documentation row
    sensitivity.append(
        {
            "config_id": "r5_data_limitation",
            "rationale": (
                "PPE gross/net, depreciation/amortisation, disposals, and acquisitions "
                "are required; absent from Phase 6 metric vocabulary"
            ),
            "rule_id": "R5",
            "rule_name": "capital_expenditure_vs_ppe_movements",
            "attempted_cases": str(sum(1 for r in base if r["rule_id"] == "R5")),
            "flagged_total": "0",
            "required_metrics": (
                "capital_expenditure;ppe_carrying_amount;depreciation;"
                "disposals;acquisitions;accumulated_depreciation"
            ),
            "not_flagged": "blocked_missing_ppe_fields",
            "with_prior_year": "",
            "without_prior_year": "",
            "missing_required_input_cases": "",
            "insufficient_or_not_evaluated": "",
            "potential_inconsistency": "",
            "detected_inconsistency": "",
        }
    )

    # Summarize exclusions for dedicated file (baseline)
    excl_summary = []
    base_excl = [e for e in exclusions if e["config_id"] == "baseline_primary"]
    for (rule, reason), n in Counter(
        (e["rule_id"], e["missing_inputs"]) for e in base_excl
    ).most_common():
        excl_summary.append(
            {
                "config_id": "baseline_primary",
                "rule_id": rule,
                "missing_inputs": reason,
                "exclusion_count": str(n),
                "exclusion_reason": "missing_required_metrics",
            }
        )

    return {
        "phase8_sensitivity_results": sensitivity,
        "phase8_exclusion_analysis": excl_summary,
        "phase8_r6_identity_detail": r6_detail,
        "scored_by_config": all_scored,
    }
