"""Consistency Agent — conflict / missing-evidence checks across sources."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def check_consistency(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    *,
    reference_path: Path | None = None,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    unsupported: list[dict[str, Any]] = []

    facts = { (f.get("period"), f.get("metric")): f for f in packet.get("facts") or [] }
    computed = {
        (c.get("period"), c.get("metric")): c for c in packet.get("computed_metrics") or []
    }

    required = [
        ("FY2025", "Revenue", "fact"),
        ("FY2024", "Revenue", "fact"),
        ("FY2025", "NetIncome", "fact"),
        ("FY2025", "RevenueGrowth", "metric"),
        ("FY2025", "GrossProfitMargin", "metric"),
        ("FY2025", "NetProfitMargin", "metric"),
        ("FY2025", "DebtToEquity", "metric"),
        ("FY2025", "CurrentRatio", "metric"),
    ]
    for period, metric, kind in required:
        hit = facts.get((period, metric)) if kind == "fact" else computed.get((period, metric))
        if not hit or hit.get("value") is None:
            unsupported.append(
                {
                    "code": "missing_required_evidence",
                    "period": period,
                    "metric": metric,
                    "message": f"Missing {kind} evidence for {period} {metric}.",
                }
            )

    # Period mixing guard: reject if any fact claims quarterly period in annual packet
    for fact in packet.get("facts") or []:
        period = str(fact.get("period") or "")
        if period.startswith("Q") or "HY" in period.upper():
            issues.append(
                {
                    "code": "period_kind_mix",
                    "severity": "high",
                    "message": f"Non-annual period {period} present in annual evidence packet.",
                    "evidence_id": fact.get("evidence_id"),
                }
            )

    # Cross-source vs independent reference (if available)
    cross_source: list[dict[str, Any]] = []
    independence_limited = True
    if reference_path and reference_path.exists():
        ref = json.loads(reference_path.read_text(encoding="utf-8"))
        independence_limited = bool(
            (ref.get("independence_summary") or {}).get("limited_independence", True)
        )
        for diff in ref.get("cross_source_differences_vs_generation") or []:
            cross_source.append(diff)
            issues.append(
                {
                    "code": "cross_source_difference",
                    "severity": "medium",
                    "message": (
                        f"{diff.get('period')} {diff.get('metric')}: generation "
                        f"{diff.get('generation_value')} vs reference {diff.get('reference_value')} "
                        f"(delta={diff.get('delta')}). May reflect restatement."
                    ),
                    "period": diff.get("period"),
                    "metric": diff.get("metric"),
                }
            )

    for anomaly in reasoning.get("anomalies") or []:
        issues.append(
            {
                "code": anomaly.get("code") or "reasoning_anomaly",
                "severity": "high",
                "message": anomaly.get("message"),
                "evidence_ids": anomaly.get("evidence_ids") or [],
            }
        )

    # News without period refs is fine but flagged as unverified context
    for item in packet.get("news") or []:
        if not item.get("period_refs"):
            unsupported.append(
                {
                    "code": "news_without_period",
                    "message": f"News item lacks period_refs: {item.get('headline') or item}",
                }
            )

    passed = not any(i.get("severity") == "high" for i in issues) and not unsupported
    return {
        "agent": "consistency",
        "passed": passed,
        "issues": issues,
        "unsupported_conclusions": unsupported,
        "cross_source_differences": cross_source,
        "independence_limited": independence_limited,
        "summary": {
            "issue_count": len(issues),
            "unsupported_count": len(unsupported),
            "high_severity": sum(1 for i in issues if i.get("severity") == "high"),
        },
    }
