"""Phase 13 peer-relative detection — reuses peer_anomaly with canonical gates."""
from __future__ import annotations

from typing import Any

from peer_anomaly.comparability import DEFAULT_MIN_PEER_GROUP_SIZE
from peer_anomaly.detect import run_peer_detection
from peer_anomaly.statistics import IQR_MULTIPLIER, MODIFIED_Z_THRESHOLD, Z_SCORE_THRESHOLD

from phase13.eligibility import CompanyEligibility, eligibility_exclusion


# Prefer slightly stricter primary min-n for multi-industry expanded panels.
PHASE13_MIN_PEER_GROUP_SIZE = 4


def run_phase13_peer(
    *,
    ratio_rows: list[dict[str, str]],
    observations: list[dict[str, str]],
    temporal_rows: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
    min_peer_group_size: int = PHASE13_MIN_PEER_GROUP_SIZE,
) -> dict[str, Any]:
    gate_exclusions: list[dict[str, str]] = []
    eligible_ids = {
        cid for cid, e in eligibility.items() if e.participate_peer_relative
    }
    blocked_ids = {
        cid for cid, e in eligibility.items() if not e.participate_peer_relative
    }

    for cid in sorted(blocked_ids):
        e = eligibility[cid]
        gate_exclusions.append(
            eligibility_exclusion(
                company_id=cid,
                detector="peer",
                gate="participate_peer_relative",
                reason="canonical_gate_blocked",
                detail=(
                    f"peer_relative_readiness={e.peer_relative_readiness};"
                    f"overall={e.overall_readiness}"
                ),
            )
        )

    filtered_ratios = []
    for row in ratio_rows:
        cid = row.get("company_id", "")
        if cid in blocked_ids:
            gate_exclusions.append(
                {
                    "exclusion_id": f"ELIG_peer_row_{row.get('ratio_id', cid)}",
                    "company_id": cid,
                    "detector": "peer",
                    "gate": "participate_peer_relative",
                    "exclusion_reason": "row_dropped_canonical_gate",
                    "detail": row.get("ratio_name", ""),
                }
            )
            continue
        if cid not in eligible_ids and cid not in eligibility:
            # Unknown company — exclude rather than silently include
            gate_exclusions.append(
                eligibility_exclusion(
                    company_id=cid,
                    detector="peer",
                    gate="canonical_universe",
                    reason="company_not_in_canonical_readiness",
                )
            )
            continue
        if cid not in eligible_ids:
            continue
        filtered_ratios.append(row)

    # Allow all industries present; PeerKey still separates sectors.
    out = run_peer_detection(
        filtered_ratios,
        observations,
        temporal_rows,
        min_peer_group_size=min_peer_group_size,
        z_threshold=Z_SCORE_THRESHOLD,
        modified_z_threshold=MODIFIED_Z_THRESHOLD,
        iqr_multiplier=IQR_MULTIPLIER,
        allowed_peer_sectors=None,
    )

    for r in out["results"]:
        r["phase"] = "phase13"
        r["eligibility_gate"] = "participate_peer_relative=yes"
        r["experiment"] = "phase13_expanded_peer_relative"

    out["eligibility_exclusions"] = gate_exclusions
    out["eligible_company_ids"] = sorted(eligible_ids)
    out["evaluated_company_ids"] = sorted({r["company_id"] for r in out["results"]})
    out["anomaly_company_ids"] = sorted(
        {r["company_id"] for r in out["results"] if r.get("is_anomaly") == "yes"}
    )
    out["anomaly_count"] = sum(1 for r in out["results"] if r.get("is_anomaly") == "yes")
    out["config"] = {
        **out.get("config", {}),
        "min_peer_group_size": min_peer_group_size,
        "allowed_peer_sectors": "any_non_empty_grouped_by_peer_sector",
        "default_phase7_min": DEFAULT_MIN_PEER_GROUP_SIZE,
    }
    return out
