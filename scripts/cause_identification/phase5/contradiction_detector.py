"""Detect conflicting evidence without discarding either side."""

from __future__ import annotations

from typing import Any

from .ids import phase4_result_id


SUPPORTIVE = frozenset(
    {
        "STRONG_ASSOCIATION",
        "MODERATE_ASSOCIATION",
        "TEMPORAL_ASSOCIATION",
        "POSSIBLE_EXPLANATION",
        "DIRECT_MATHEMATICAL",
    }
)
NEGATIVE = frozenset({"UNSUPPORTED"})


def detect_conflicts(
    *,
    anomaly: dict[str, Any],
    relationships: list[dict[str, Any]],
    phase3_class: str | None,
) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    ticker = anomaly["ticker"]
    basis = anomaly["reporting_basis"]
    fy = int(anomaly["financial_year"])

    supportive = [r for r in relationships if r.get("classification") in SUPPORTIVE]
    unsupported = [r for r in relationships if r.get("classification") in NEGATIVE]

    if supportive and unsupported:
        # Same relationship family opposing current-year support vs contradiction
        by_rel: dict[str, list[dict[str, Any]]] = {}
        for r in relationships:
            by_rel.setdefault(r.get("relationship_id") or "unknown", []).append(r)

        for rid, group in by_rel.items():
            classes = {g.get("classification") for g in group}
            if classes & SUPPORTIVE and classes & NEGATIVE:
                # Unusual within same year eval set — still report company-year mix
                pass

        # Company-year: supportive vs unsupported on metrics tied to same anomaly
        supp_ids = [
            phase4_result_id(
                relationship_id=r["relationship_id"],
                ticker=ticker,
                reporting_basis=basis,
                financial_year=int(r.get("target_financial_year") or fy),
            )
            for r in supportive
        ]
        unsup_ids = [
            phase4_result_id(
                relationship_id=r["relationship_id"],
                ticker=ticker,
                reporting_basis=basis,
                financial_year=int(r.get("target_financial_year") or fy),
            )
            for r in unsupported
        ]
        conflicts.append(
            {
                "conflict_id": f"CONF::{ticker}::{basis}::FY{fy}::{anomaly.get('metric')}",
                "description": (
                    f"For {ticker} FY{fy} {anomaly.get('metric')}, Phase 4 returned both "
                    f"supportive association(s) ({len(supportive)}) and UNSUPPORTED "
                    f"evaluation(s) ({len(unsupported)}). Both sides are retained."
                ),
                "evidence_ids": ",".join(supp_ids),
                "contradictory_evidence_ids": ",".join(unsup_ids),
                "conflict_type": "supportive_vs_unsupported_relationships",
            }
        )

    # Directional conflict: related metrics moving against registered hypothesis
    for r in relationships:
        if r.get("evidence_strength") == "contradicted" or (
            r.get("classification") == "UNSUPPORTED"
            and "contradict" in (r.get("reason") or "").lower()
        ):
            rid = phase4_result_id(
                relationship_id=r["relationship_id"],
                ticker=ticker,
                reporting_basis=basis,
                financial_year=int(r.get("target_financial_year") or fy),
            )
            conflicts.append(
                {
                    "conflict_id": f"CONF::{rid}",
                    "description": (
                        f"Relationship {r.get('relationship_id')} reports contradicted "
                        f"directional evidence: {r.get('reason') or r.get('interpretation')}"
                    ),
                    "evidence_ids": rid,
                    "contradictory_evidence_ids": rid,
                    "conflict_type": "directional_contradiction",
                }
            )

    # Math vs association tension: DIRECT math but strong unsupported WC narrative
    if phase3_class == "DIRECT_MATHEMATICAL" and unsupported:
        conflicts.append(
            {
                "conflict_id": (
                    f"CONF::{ticker}::{basis}::FY{fy}::"
                    f"{anomaly.get('metric')}::math_vs_unsupported"
                ),
                "description": (
                    "A reconciled mathematical identity coexists with unsupported "
                    "cross-statement evaluations for the same company-year context. "
                    "Mathematical bridge explains accounting composition only."
                ),
                "evidence_ids": "",
                "contradictory_evidence_ids": ",".join(
                    phase4_result_id(
                        relationship_id=r["relationship_id"],
                        ticker=ticker,
                        reporting_basis=basis,
                        financial_year=int(r.get("target_financial_year") or fy),
                    )
                    for r in unsupported
                ),
                "conflict_type": "math_with_unsupported_context",
            }
        )

    # Deduplicate by conflict_id
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for c in conflicts:
        cid = c["conflict_id"]
        if cid in seen:
            continue
        seen.add(cid)
        unique.append(c)
    return unique
