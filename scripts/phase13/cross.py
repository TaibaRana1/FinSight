"""Phase 13 cross-statement detection — reuses cross_statement engine with gates."""
from __future__ import annotations

from typing import Any

from cross_statement.engine import run_detection

from phase13.eligibility import CompanyEligibility, eligibility_exclusion


def run_phase13_cross(
    *,
    observations: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
) -> dict[str, Any]:
    gate_exclusions: list[dict[str, str]] = []
    eligible_ids = {
        cid for cid, e in eligibility.items() if e.participate_cross_statement
    }
    blocked_ids = {
        cid for cid, e in eligibility.items() if not e.participate_cross_statement
    }

    for cid in sorted(blocked_ids):
        e = eligibility[cid]
        gate_exclusions.append(
            eligibility_exclusion(
                company_id=cid,
                detector="cross",
                gate="participate_cross_statement",
                reason="canonical_gate_blocked",
                detail=(
                    f"cross_statement_readiness={e.cross_statement_readiness};"
                    f"overall={e.overall_readiness}"
                ),
            )
        )

    filtered_obs = []
    for row in observations:
        cid = row.get("company_id", "")
        if cid in blocked_ids:
            continue
        if cid not in eligibility:
            continue
        if cid not in eligible_ids:
            continue
        filtered_obs.append(row)

    out = run_detection(filtered_obs)

    unavailable_indicator_rows: list[dict[str, str]] = []
    for r in out["results"]:
        r["phase"] = "phase13"
        r["eligibility_gate"] = "participate_cross_statement=yes"
        r["experiment"] = "phase13_expanded_cross_statement"
        if r.get("rule_id") == "R5":
            # Surface unavailable PPE indicators separately from negative findings
            if r.get("detection_status") in {
                "not_flagged",
                "potential_inconsistency",
                "detected_inconsistency",
                "insufficient_evidence",
            }:
                unavailable_indicator_rows.append(
                    {
                        "company_id": r["company_id"],
                        "financial_year": r["financial_year"],
                        "reporting_basis": r["reporting_basis"],
                        "rule_id": "R5",
                        "unavailable_indicators": "ppe;depreciation;disposals",
                        "proxy_rule_used": "capex_yoy_vs_total_assets_yoy",
                        "detection_status": r.get("detection_status", ""),
                        "note": (
                            "PPE roll-forward metrics absent in schema; "
                            "R5 uses capex vs total_assets YoY proxy; "
                            "not recorded as a negative finding solely due to missing PPE"
                        ),
                    }
                )

    flagged = [
        r
        for r in out["results"]
        if r.get("detection_status")
        in {"potential_inconsistency", "detected_inconsistency"}
    ]

    out["eligibility_exclusions"] = gate_exclusions
    out["unavailable_indicators"] = unavailable_indicator_rows
    out["eligible_company_ids"] = sorted(eligible_ids)
    out["evaluated_company_ids"] = sorted({r["company_id"] for r in out["results"]})
    out["flagged_company_ids"] = sorted({r["company_id"] for r in flagged})
    out["flagged_count"] = len(flagged)
    out["flagged_results"] = flagged
    return out
