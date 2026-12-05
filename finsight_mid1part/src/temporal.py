"""Temporal consistency: does the period the report STATES match the period of the evidence?"""
from __future__ import annotations
from typing import Optional
from .schema import Claim, Fact
from .store import EvidenceStore


def _close(claim: Claim, fact: Fact, rel_tol: float = 0.005) -> bool:
    return abs(claim.value - fact.value) <= max(claim.tol_abs, rel_tol * abs(fact.value))


def find_period_mismatch(claim: Claim, store: EvidenceStore, entity: str) -> Optional[Fact]:
    """Claim's number doesn't fit its stated period - but does it fit ANOTHER period of the same metric?
    (e.g. a Q3 figure presented as the annual figure, or last year's number presented as this year's)."""
    for f in store.same_metric(entity, claim.metric):
        if f.period != claim.period and _close(claim, f):
            return f
    return None


def check_citation_period(claim: Claim, store: EvidenceStore) -> Optional[str]:
    """Report says FY2024 but the evidence ID it cites belongs to another period."""
    for cid in claim.cited_ids:
        f = store.by_id(cid)
        if f and f.metric == claim.metric and claim.period and f.period != claim.period:
            return f"TEMPORAL: report states {claim.period} but cites {cid} ({f.period})"
    return None
