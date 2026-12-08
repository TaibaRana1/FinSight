"""Logical consistency checks across related claims and metrics."""
from __future__ import annotations

from typing import Any

from rules import STATUS_CONTRADICTED, STATUS_SUPPORTED, values_agree
from run_context import get_context


def _by_key(results: list[dict[str, Any]]) -> dict[tuple[str | None, str | None], dict[str, Any]]:
    out = {}
    for row in results:
        out[(row.get("period"), row.get("metric_key"))] = row
    return out


def check_logical_consistency(
    results: list[dict[str, Any]],
    *,
    cleaned: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return logical issues (does not rewrite claim statuses by itself)."""
    issues: list[dict[str, Any]] = []
    index = _by_key(results)

    # If revenue growth is Supported as positive, current revenue should be >= prior revenue
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev
    g = index.get((cur, "RevenueGrowth"))
    r25 = index.get((cur, "Revenue"))
    r24 = index.get((prior, "Revenue")) if prior else None
    if g and r25 and r24 and g.get("status") == STATUS_SUPPORTED:
        try:
            growth = float(g.get("claimed_value"))
            v25 = float(r25.get("claimed_value"))
            v24 = float(r24.get("claimed_value"))
            if growth > 0.5 and v25 < v24:
                issues.append(
                    {
                        "code": "growth_vs_levels",
                        "severity": "high",
                        "message": (
                            f"Supported positive revenue growth conflicts with {cur} revenue "
                            f"claimed below {prior} revenue."
                        ),
                        "claim_ids": [g.get("claim_id"), r25.get("claim_id"), r24.get("claim_id")],
                    }
                )
            if growth < -0.5 and v25 > v24:
                issues.append(
                    {
                        "code": "growth_vs_levels",
                        "severity": "high",
                        "message": (
                            f"Supported negative revenue growth conflicts with {cur} revenue "
                            f"claimed above {prior} revenue."
                        ),
                        "claim_ids": [g.get("claim_id"), r25.get("claim_id"), r24.get("claim_id")],
                    }
                )
        except (TypeError, ValueError):
            pass

    # Margin and absolute profit direction soft check using cleaned facts if available
    if cleaned:
        for period in tuple(reversed(ctx.periods)):
            fields = ((cleaned.get("periods") or {}).get(period) or {}).get("fields") or {}
            rev = (fields.get("Revenue") or {}).get("value")
            cogs = (fields.get("CostOfRevenue") or {}).get("value")
            gp = (fields.get("GrossProfit") or {}).get("value")
            if None not in (rev, cogs, gp):
                expected = float(rev) - float(cogs)
                # 1 PKR, or one unit of the printed scale (figures reported in thousands).
                tolerance = max(
                    1.0,
                    *(float((fields.get(m) or {}).get("unit_scale_factor") or 1)
                      for m in ("Revenue", "CostOfRevenue", "GrossProfit")),
                )
                if abs(expected - float(gp)) > tolerance:
                    issues.append(
                        {
                            "code": "gross_profit_identity",
                            "severity": "high",
                            "message": (
                                f"{period}: cleaned GrossProfit does not equal Revenue-COGS "
                                f"(expected {expected}, got {gp})."
                            ),
                            "claim_ids": [],
                        }
                    )

    # Contradictory statuses on same metric/period
    seen: dict[tuple, list[str]] = {}
    for row in results:
        key = (row.get("period"), row.get("metric_key"), row.get("claimed_value"), row.get("unit"))
        seen.setdefault(key, []).append(row.get("status"))
    # Different claims same metric/period with incompatible statuses + different values
    by_metric_period: dict[tuple, list] = {}
    for row in results:
        if not row.get("metric_key"):
            continue
        by_metric_period.setdefault((row.get("period"), row.get("metric_key")), []).append(row)
    for (period, metric), rows in by_metric_period.items():
        values = {r.get("claimed_value") for r in rows if r.get("claimed_value") is not None}
        if len(values) > 1:
            # If more than one distinct numeric claim for same metric/period, flag
            supported_or_contra = [
                r for r in rows if r.get("status") in {STATUS_SUPPORTED, STATUS_CONTRADICTED}
            ]
            if len(supported_or_contra) >= 2:
                issues.append(
                    {
                        "code": "conflicting_claims_same_metric",
                        "severity": "medium",
                        "message": (
                            f"Multiple distinct values claimed for {metric} in {period}: {sorted(values)}."
                        ),
                        "claim_ids": [r.get("claim_id") for r in rows],
                    }
                )

    return issues


def apply_logical_flags(document: dict[str, Any], issues: list[dict[str, Any]]) -> dict[str, Any]:
    document = dict(document)
    document["logical_consistency"] = {
        "issue_count": len(issues),
        "issues": issues,
        "passed": not any(i.get("severity") == "high" for i in issues),
    }
    # High-severity logical issues attached to claim reasons when claim_ids present
    by_claim: dict[str, list[str]] = {}
    for issue in issues:
        for cid in issue.get("claim_ids") or []:
            if cid:
                by_claim.setdefault(cid, []).append(issue["message"])
    results = []
    for row in document.get("results") or []:
        row = dict(row)
        msgs = by_claim.get(row.get("claim_id") or "", [])
        if msgs and row.get("status") == STATUS_SUPPORTED:
            # Do not silently flip to Contradicted without numeric conflict; mark Unverifiable only
            # when growth-vs-levels high severity hits these claims.
            if any("growth conflicts" in m or "conflicts with" in m for m in msgs):
                row["status"] = "Unverifiable"
                row["reason"] = (row.get("reason") or "") + "; LOGICAL: " + " | ".join(msgs)
            else:
                row["reason"] = (row.get("reason") or "") + "; LOGICAL_NOTE: " + " | ".join(msgs)
        elif msgs:
            row["reason"] = (row.get("reason") or "") + "; LOGICAL_NOTE: " + " | ".join(msgs)
        results.append(row)
    document["results"] = results
    # refresh summary counts
    document["summary"] = {
        "total_claims": len(results),
        "supported": sum(r["status"] == "Supported" for r in results),
        "contradicted": sum(r["status"] == "Contradicted" for r in results),
        "unverifiable": sum(r["status"] == "Unverifiable" for r in results),
        "temporal_flags": sum(
            1
            for r in results
            if (r.get("temporal_check") or {}).get("issues")
            and not (r.get("temporal_check") or {}).get("passed")
        ),
        "logical_issues": len(issues),
    }
    return document
