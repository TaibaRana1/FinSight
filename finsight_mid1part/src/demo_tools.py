"""Break the report on purpose (the 20-second demo that proves the verifier works)."""
from __future__ import annotations
from .extract import extract_claims
from .store import EvidenceStore


def _replace(text: str, claim, new: str) -> str:
    return text[:claim.start] + new + text[claim.end:]


def inject_numeric_error(text: str, metric: str = "RevenueGrowth", new_value: str = "18.0%") -> str:
    """e.g. change a growth figure to 18.0%."""
    for c in extract_claims(text):
        if c.metric == metric:
            return _replace(text, c, new_value)
    return text


def inject_temporal_error(text: str, store: EvidenceStore, entity: str) -> str:
    """Present a Q3 revenue figure as the annual one (prefer same fiscal year)."""
    for c in extract_claims(text):
        if c.metric == "Revenue" and c.period and c.period.startswith("FY"):
            year = c.period[2:]
            qs = [f for f in store.same_metric(entity, "Revenue") if f.period.startswith("Q")]
            same_year = [f for f in qs if f.period.endswith(f"-{year}")]
            pick = same_year[-1] if same_year else (qs[-1] if qs else None)
            if pick:
                return _replace(text, c, f"${pick.value / 1000:,.1f} billion")
    return text
