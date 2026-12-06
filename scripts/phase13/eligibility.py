"""Canonical Phase 12B readiness gates for Phase 13 detectors."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from phase13.io_util import read_csv

CANONICAL_REL = Path("data/processed/phase12b_reconciliation/canonical_capability_readiness.csv")

GATE_PEER = "participate_peer_relative"
GATE_CROSS = "participate_cross_statement"
GATE_HIST = "participate_historical"
GATE_EVID = "participate_evidence_explanations"


@dataclass(frozen=True)
class CompanyEligibility:
    company_id: str
    industry: str
    overall_readiness: str
    peer_relative_readiness: str
    cross_statement_readiness: str
    historical_readiness: str
    evidence_explanation_readiness: str
    participate_peer_relative: bool
    participate_cross_statement: bool
    participate_historical: bool
    participate_evidence_explanations: bool
    historical_consecutive_usable_years: int
    cross_statement_testable_pairs: int


def _yes(value: str) -> bool:
    return str(value or "").strip().lower() == "yes"


def load_canonical_eligibility(root: Path) -> dict[str, CompanyEligibility]:
    path = root / CANONICAL_REL
    if not path.exists():
        raise FileNotFoundError(f"Canonical readiness missing: {path}")
    rows = read_csv(path)
    out: dict[str, CompanyEligibility] = {}
    for r in rows:
        cid = r["company_id"]
        out[cid] = CompanyEligibility(
            company_id=cid,
            industry=r.get("industry", ""),
            overall_readiness=r.get("overall_readiness", ""),
            peer_relative_readiness=r.get("peer_relative_readiness", ""),
            cross_statement_readiness=r.get("cross_statement_readiness", ""),
            historical_readiness=r.get("historical_readiness", ""),
            evidence_explanation_readiness=r.get("evidence_explanation_readiness", ""),
            participate_peer_relative=_yes(r.get(GATE_PEER, "")),
            participate_cross_statement=_yes(r.get(GATE_CROSS, "")),
            participate_historical=_yes(r.get(GATE_HIST, "")),
            participate_evidence_explanations=_yes(r.get(GATE_EVID, "")),
            historical_consecutive_usable_years=int(
                float(r.get("historical_consecutive_usable_years") or 0)
            ),
            cross_statement_testable_pairs=int(float(r.get("cross_statement_testable_pairs") or 0)),
        )
    if len(out) != 34:
        raise ValueError(f"Expected 34 canonical companies, found {len(out)}")
    return out


def eligibility_exclusion(
    *,
    company_id: str,
    detector: str,
    gate: str,
    reason: str,
    detail: str = "",
) -> dict[str, str]:
    return {
        "exclusion_id": f"ELIG_{detector}_{company_id}_{gate}",
        "company_id": company_id,
        "detector": detector,
        "gate": gate,
        "exclusion_reason": reason,
        "detail": detail,
    }
