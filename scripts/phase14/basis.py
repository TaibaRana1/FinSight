"""
Reporting-basis harmonization for peer grouping only.

Maps parent-only labeling variants `separate` and `unconsolidated` to a common
peer key `standalone`. Never merges with `consolidated`.

Rationale: taxonomy forbids mixing consol vs parent statements, but notes that
`separate` vs `unconsolidated` are labeling variants of parent-company faces.
Phase 13 left DGKC/MLCF stranded in unconsolidated cells of size ≤3 while
cement `separate` cells reached n≥4.
"""
from __future__ import annotations

STANDALONE_LABELS = frozenset({"separate", "unconsolidated"})
HARMONIZED_STANDALONE = "standalone"


def harmonize_basis_for_peer_key(reporting_basis: str) -> str:
    b = (reporting_basis or "").strip().lower()
    if b in STANDALONE_LABELS:
        return HARMONIZED_STANDALONE
    return b


def annotate_ratios_for_peer_grouping(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return copies with original basis preserved and grouping basis applied."""
    out: list[dict[str, str]] = []
    for r in rows:
        c = dict(r)
        original = c.get("reporting_basis") or ""
        c["reporting_basis_original"] = original
        c["reporting_basis"] = harmonize_basis_for_peer_key(original)
        c["peer_basis_harmonization"] = (
            "separate_unconsolidated_to_standalone"
            if harmonize_basis_for_peer_key(original) == HARMONIZED_STANDALONE
            and original != HARMONIZED_STANDALONE
            else "unchanged"
        )
        out.append(c)
    return out
