"""Directional / temporal / relative-growth relationship analysis (no Pearson on short series)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .relationship_registry import RelationshipSpec


def _dir(rec: dict[str, Any]) -> str:
    return str(rec.get("change_direction") or "UNDEFINED")


def _abs_ch(rec: dict[str, Any]) -> float | None:
    v = rec.get("absolute_change")
    return float(v) if v is not None else None


def finance_burden_up(rec: dict[str, Any]) -> bool | None:
    """Finance cost stored negative: burden rises when absolute_change < 0 (more negative)."""
    ch = _abs_ch(rec)
    if ch is None:
        return None
    return ch < 0


def level_up(rec: dict[str, Any]) -> bool | None:
    d = _dir(rec)
    if d == "INCREASE":
        return True
    if d == "DECREASE":
        return False
    if d == "UNCHANGED":
        return False
    return None


def level_down(rec: dict[str, Any]) -> bool | None:
    up = level_up(rec)
    return None if up is None else (not up and _dir(rec) == "DECREASE")


@dataclass
class YearPairAssessment:
    financial_year: int
    supports_hypothesis: bool | None
    pattern_label: str
    detail: str


def assess_year_pair(
    spec: RelationshipSpec,
    rec_a: dict[str, Any],
    rec_b: dict[str, Any],
) -> YearPairAssessment:
    year = int(rec_a["financial_year"])
    mode = spec.support_mode

    if mode == "inverse_wc":
        # A up & B down, or A down & B up
        a_up = level_up(rec_a)
        b_up = level_up(rec_b)
        if a_up is None or b_up is None:
            return YearPairAssessment(year, None, "undefined_direction", "Missing directional data")
        if a_up and (b_up is False and _dir(rec_b) == "DECREASE"):
            return YearPairAssessment(
                year, True, "a_up_b_down", "Primary metric increased; cash-flow metric decreased"
            )
        if (a_up is False and _dir(rec_a) == "DECREASE") and b_up:
            return YearPairAssessment(
                year, True, "a_down_b_up", "Primary metric decreased; cash-flow metric increased"
            )
        if a_up == b_up:
            return YearPairAssessment(
                year, False, "same_direction", "Both metrics moved in the same direction"
            )
        return YearPairAssessment(year, False, "other", "Directions do not match WC hypothesis")

    if mode == "relative_growth":
        a_up = level_up(rec_a)
        b_up = level_up(rec_b)
        pct_a = rec_a.get("percentage_change")
        pct_b = rec_b.get("percentage_change")
        if a_up is True and b_up is True and pct_a is not None and pct_b is not None:
            if float(pct_b) > float(pct_a):
                return YearPairAssessment(
                    year,
                    True,
                    "receivables_outpace_revenue",
                    f"Receivables %Δ {pct_b:.4g} exceeds revenue %Δ {pct_a:.4g}",
                )
            return YearPairAssessment(
                year,
                False,
                "receivables_not_outpacing",
                f"Receivables %Δ {pct_b:.4g} does not exceed revenue %Δ {pct_a:.4g}",
            )
        if a_up is None or b_up is None or pct_a is None or pct_b is None:
            return YearPairAssessment(
                year, None, "pct_unavailable", "Percentage change unavailable for relative growth"
            )
        return YearPairAssessment(
            year, False, "not_both_increasing", "Both metrics did not increase together"
        )

    if mode == "debt_finance":
        debt_up = level_up(rec_a)
        burden = finance_burden_up(rec_b)
        if debt_up is None or burden is None:
            return YearPairAssessment(year, None, "undefined", "Missing debt/finance directions")
        if debt_up and burden:
            return YearPairAssessment(
                year, True, "debt_up_burden_up", "Borrowings rose with higher finance-cost burden"
            )
        if (debt_up is False and _dir(rec_a) == "DECREASE") and (burden is False):
            return YearPairAssessment(
                year, True, "debt_down_burden_down", "Borrowings and finance-cost burden both eased"
            )
        return YearPairAssessment(
            year, False, "inconsistent_debt_finance", "Debt and finance-cost burden directions diverge"
        )

    if mode == "joint_liquidity":
        da, db = _dir(rec_a), _dir(rec_b)
        if da == "UNCHANGED" and db == "UNCHANGED":
            return YearPairAssessment(
                year, False, "both_unchanged", "Neither current assets nor liabilities changed"
            )
        if da in {"UNDEFINED"} or db in {"UNDEFINED"}:
            return YearPairAssessment(year, None, "undefined", "Missing CA/CL directions")
        a_up = level_up(rec_a)
        b_up = level_up(rec_b)
        if a_up is None or b_up is None:
            # One unchanged — still a short-term position signal
            return YearPairAssessment(
                year, True, "partial_movement", "Only one of CA/CL changed materially"
            )
        if a_up == b_up:
            return YearPairAssessment(
                year, True, "co_movement", "Current assets and liabilities moved in the same direction"
            )
        return YearPairAssessment(
            year,
            True,
            "divergent_totals",
            "CA and CL moved differently — short-term position composition may be changing",
        )

    if mode == "divergence":
        a_up = level_up(rec_a)
        b_up = level_up(rec_b)
        if a_up is None or b_up is None:
            return YearPairAssessment(year, None, "undefined", "Missing profit/OCF directions")
        if a_up != b_up and _dir(rec_a) in {"INCREASE", "DECREASE"} and _dir(rec_b) in {
            "INCREASE",
            "DECREASE",
        }:
            return YearPairAssessment(
                year, True, "directional_divergence", "Profit and OCF moved in opposite directions"
            )
        if a_up == b_up:
            return YearPairAssessment(
                year, False, "aligned", "Profit and OCF moved in the same direction"
            )
        return YearPairAssessment(year, False, "other", "No clear divergence pattern")

    return YearPairAssessment(year, None, "unknown_mode", f"Unknown support_mode {mode}")


def persistence_count(history: list[YearPairAssessment]) -> int:
    """Count consecutive trailing years (including current) supporting hypothesis."""
    n = 0
    for item in reversed(history):
        if item.supports_hypothesis is True:
            n += 1
        else:
            break
    return n
