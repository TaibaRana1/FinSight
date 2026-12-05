"""
Claim Verification & Evidence Linking.

For every numeric claim pulled out of the report text, this module:
  1. resolves which ground-truth figure it corresponds to (metric + period),
  2. recomputes/aggregates that figure independently from the raw
     statement data (never from the report text),
  3. compares the claim's stated value against it within a stated tolerance,
  4. returns a verdict plus the exact evidence (source fields, formula,
     raw inputs) so the claim can be traced back to its source.

Evaluative claims (superlative/comparative language with no anchoring
metric) are always returned as UNVERIFIABLE — this system has no peer
dataset to check them against, and that limitation is reported rather
than hidden.
"""

TOLERANCES = {
    "percent": 0.3,        # percentage points
    "ratio": 0.03,
    "eps": 0.02,
    "money": None,         # handled as relative tolerance below
}
MONEY_RELATIVE_TOLERANCE = 0.01  # 1%


def _resolve_period(period, latest_period, all_periods):
    if period is None:
        return latest_period, True   # implicit -> assume latest, flagged upstream
    if period in all_periods:
        return period, False
    return period, False  # may be a -FY period; handled by caller


def _aggregate_fy(company, year, metric_key):
    """Sum a flow metric (revenue/net_income/operating_cash_flow) across
    whichever quarters of `year` exist in the dataset. Returns
    (value, quarters_used, quarters_expected=4)."""
    quarters = [p for p in company["periods"] if p.startswith(f"{year}-Q")]
    if not quarters or metric_key not in ("revenue", "net_income", "operating_cash_flow"):
        return None, [], 4
    total = sum(company["statements"][p][metric_key] for p in quarters)
    return total, quarters, 4


def _within_tolerance(kind, claimed, truth):
    if truth is None or claimed is None:
        return False
    if kind == "money":
        if truth == 0:
            return claimed == 0
        return abs(claimed - truth) / abs(truth) <= MONEY_RELATIVE_TOLERANCE
    tol = TOLERANCES.get(kind, 0.01)
    return abs(claimed - truth) <= tol


def verify_numeric_claim(claim, company, metrics_by_period, latest_period):
    metric_key = claim["metric"]
    kind = claim["unit"]
    period, was_implicit = _resolve_period(claim["period"], latest_period, company["periods"])

    evidence = {"metric": metric_key, "period_used": period, "implicit_period": was_implicit}

    # Full-year citation: aggregate from raw statements.
    if period.endswith("-FY"):
        year = period.split("-")[0]
        total, quarters_used, expected = _aggregate_fy(company, year, metric_key)
        if total is None:
            return _result(claim, "UNVERIFIABLE", None, evidence,
                            reason=f"No ground-truth basis to verify a full-year figure for metric '{metric_key}'.")
        evidence.update({
            "computation": f"sum({metric_key}) over {quarters_used}",
            "quarters_used": quarters_used,
            "quarters_expected": expected,
            "raw_inputs": {q: company['statements'][q][metric_key] for q in quarters_used},
        })
        ok = _within_tolerance("money", claim["value"], total)
        note = None
        if len(quarters_used) < expected:
            note = f"Computed from only {len(quarters_used)} of {expected} quarters present in the evidence base."
        return _result(claim, "VERIFIED" if ok else "MISMATCH", total, evidence, reason=note)

    if period not in metrics_by_period:
        return _result(claim, "UNVERIFIABLE", None, evidence,
                        reason=f"Period '{period}' is not present in the evidence base.")

    period_metrics = metrics_by_period[period]

    if metric_key in ("revenue_qoq_pct",):
        truth = period_metrics.get("growth", {}).get("revenue_qoq_pct")
        if truth is None:
            return _result(claim, "UNVERIFIABLE", None, evidence,
                            reason="No prior-quarter figure available to compute growth for this period.")
        evidence["computation"] = "(revenue[t] - revenue[t-1]) / revenue[t-1] * 100"
        ok = _within_tolerance("percent", claim["value"], truth)
        return _result(claim, "VERIFIED" if ok else "MISMATCH", truth, evidence)

    if metric_key in period_metrics:
        truth = period_metrics[metric_key]
        evidence["computation"] = f"deterministic ratio/figure for {metric_key} in {period}"
        evidence["raw_inputs"] = company["statements"][period]
        ok = _within_tolerance(kind, claim["value"], truth)
        return _result(claim, "VERIFIED" if ok else "MISMATCH", truth, evidence)

    return _result(claim, "UNVERIFIABLE", None, evidence,
                    reason=f"No ground-truth metric named '{metric_key}' is computed by the finance engine.")


def _result(claim, status, true_value, evidence, reason=None):
    return {
        **claim,
        "status": status,
        "true_value": true_value,
        "evidence": evidence,
        "reason": reason,
    }


def verify_evaluative_claim(claim):
    return {
        **claim,
        "status": "UNVERIFIABLE",
        "true_value": None,
        "evidence": {},
        "reason": "Evaluative/comparative claim; no peer-comparison dataset is available to check it against.",
    }


def verify_all(extracted, company, metrics_by_period, latest_period):
    numeric_results = [
        verify_numeric_claim(c, company, metrics_by_period, latest_period)
        for c in extracted["numeric_claims"]
    ]
    evaluative_results = [verify_evaluative_claim(c) for c in extracted["evaluative_claims"]]
    return numeric_results, evaluative_results
