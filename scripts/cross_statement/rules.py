"""Cross-statement relationship rules R1–R6."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def safe_growth(current: float | None, prior: float | None) -> tuple[float | None, str]:
    """YoY growth = (current - prior) / abs(prior)."""
    if current is None or prior is None:
        return None, "missing_prior_or_current"
    if prior == 0:
        return None, "zero_prior_denominator"
    return (current - prior) / abs(prior), "ok"


def safe_ratio(num: float | None, den: float | None) -> tuple[float | None, str]:
    if num is None or den is None:
        return None, "missing_input"
    if den == 0:
        return None, "zero_denominator"
    # Near-zero denominator relative to numerator magnitude
    if abs(den) < max(1.0, abs(num) * 1e-6):
        return None, "near_zero_denominator"
    return num / den, "ok"


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    rule_name: str
    statements: str
    required_metrics: tuple[str, ...]
    optional_metrics: tuple[str, ...]
    description: str


RULES: tuple[RuleSpec, ...] = (
    RuleSpec(
        "R1",
        "net_profit_vs_operating_cash_flow",
        "profit_or_loss + cash_flows",
        ("profit_after_tax", "operating_cash_flow"),
        (),
        "Directional divergence between net profit and operating cash flow",
    ),
    RuleSpec(
        "R2",
        "revenue_vs_trade_receivables",
        "profit_or_loss + financial_position",
        ("revenue", "trade_receivables"),
        (),
        "Receivables growth outpacing revenue growth",
    ),
    RuleSpec(
        "R3",
        "inventory_vs_cost_of_sales",
        "profit_or_loss + financial_position",
        ("inventory", "cost_of_sales"),
        (),
        "Inventory growth outpacing cost-of-sales growth",
    ),
    RuleSpec(
        "R4",
        "borrowings_vs_finance_costs",
        "financial_position + profit_or_loss",
        ("finance_cost",),
        ("short_term_borrowings", "long_term_borrowings"),
        "Finance-cost changes inconsistent with borrowing-level changes",
    ),
    RuleSpec(
        "R5",
        "capital_expenditure_vs_asset_base_movements",
        "cash_flows + financial_position",
        ("capital_expenditure", "total_assets"),
        ("investing_cash_flow",),
        "Capex YoY vs total-assets YoY when PPE/depreciation/disposals are unavailable",
    ),
    RuleSpec(
        "R6",
        "balance_sheet_accounting_identity",
        "financial_position",
        ("total_assets", "total_liabilities", "equity"),
        (),
        "Total assets vs total liabilities + equity identity",
    ),
)


def total_borrowings(
    short_term: float | None, long_term: float | None
) -> tuple[float | None, str]:
    if short_term is None and long_term is None:
        return None, "missing_borrowings"
    return (short_term or 0.0) + (long_term or 0.0), "sum_available_components"


def evaluate_r1(ctx: dict[str, Any]) -> dict[str, Any]:
    pat = ctx["values"]["profit_after_tax"]
    ocf = ctx["values"]["operating_cash_flow"]
    pat_g, pat_gs = safe_growth(pat, ctx["prior"].get("profit_after_tax"))
    ocf_g, ocf_gs = safe_growth(ocf, ctx["prior"].get("operating_cash_flow"))
    conv, conv_s = safe_ratio(ocf, pat)

    detail = {
        "profit_after_tax": pat,
        "operating_cash_flow": ocf,
        "pat_growth": pat_g,
        "ocf_growth": ocf_g,
        "ocf_to_pat": conv,
        "pat_growth_status": pat_gs,
        "ocf_growth_status": ocf_gs,
        "ocf_to_pat_status": conv_s,
    }

    if pat_g is None or ocf_g is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_or_invalid_yoy_growth",
            "detail": detail,
            "evidence_completeness": "partial" if pat is not None and ocf is not None else "insufficient",
        }

    # Clear divergence: profit up strongly, cash flow down strongly
    if pat_g >= 0.20 and ocf_g <= -0.20:
        return {
            "status": "potential_inconsistency",
            "severity": "medium",
            "direction": "profit_up_cash_down",
            "condition": "pat_growth>=0.20_and_ocf_growth<=-0.20",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    if pat_g <= -0.20 and ocf_g >= 0.20:
        return {
            "status": "potential_inconsistency",
            "severity": "medium",
            "direction": "profit_down_cash_up",
            "condition": "pat_growth<=-0.20_and_ocf_growth>=0.20",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    # Stronger: both large and opposite signs
    if pat_g * ocf_g < 0 and abs(pat_g) >= 0.35 and abs(ocf_g) >= 0.35:
        return {
            "status": "detected_inconsistency",
            "severity": "high",
            "direction": "opposite_large_moves",
            "condition": "opposite_growth_abs>=0.35",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    return {
        "status": "not_flagged",
        "severity": "none",
        "direction": "aligned_or_mild",
        "condition": "no_rule_threshold_met",
        "detail": detail,
        "evidence_completeness": "complete",
    }


def evaluate_r2(ctx: dict[str, Any]) -> dict[str, Any]:
    rev = ctx["values"]["revenue"]
    recv = ctx["values"]["trade_receivables"]
    rev_g, rev_gs = safe_growth(rev, ctx["prior"].get("revenue"))
    recv_g, recv_gs = safe_growth(recv, ctx["prior"].get("trade_receivables"))
    rtr, rtr_s = safe_ratio(recv, rev)
    detail = {
        "revenue": rev,
        "trade_receivables": recv,
        "revenue_growth": rev_g,
        "receivables_growth": recv_g,
        "receivables_to_revenue": rtr,
        "revenue_growth_status": rev_gs,
        "receivables_growth_status": recv_gs,
        "receivables_to_revenue_status": rtr_s,
    }
    if rev_g is None or recv_g is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_or_invalid_yoy_growth",
            "detail": detail,
            "evidence_completeness": "partial",
        }
    gap = recv_g - rev_g
    if recv_g >= 0.30 and gap >= 0.25:
        severity = "high" if gap >= 0.50 else "medium"
        status = "detected_inconsistency" if gap >= 0.50 else "potential_inconsistency"
        return {
            "status": status,
            "severity": severity,
            "direction": "receivables_outpace_revenue",
            "condition": "recv_growth>=0.30_and_gap_vs_revenue_growth>=0.25",
            "detail": {**detail, "growth_gap": gap},
            "evidence_completeness": "complete",
        }
    return {
        "status": "not_flagged",
        "severity": "none",
        "direction": "aligned_or_mild",
        "condition": "no_rule_threshold_met",
        "detail": {**detail, "growth_gap": gap},
        "evidence_completeness": "complete",
    }


def evaluate_r3(ctx: dict[str, Any]) -> dict[str, Any]:
    inv = ctx["values"]["inventory"]
    cos = ctx["values"]["cost_of_sales"]
    inv_g, inv_gs = safe_growth(inv, ctx["prior"].get("inventory"))
    cos_g, cos_gs = safe_growth(cos, ctx["prior"].get("cost_of_sales"))
    # Use abs(COS) for ratio stability when COS stored negative
    cos_abs = abs(cos) if cos is not None else None
    itr, itr_s = safe_ratio(inv, cos_abs)
    detail = {
        "inventory": inv,
        "cost_of_sales": cos,
        "inventory_growth": inv_g,
        "cost_of_sales_growth": cos_g,
        "inventory_to_abs_cos": itr,
        "inventory_growth_status": inv_gs,
        "cost_of_sales_growth_status": cos_gs,
        "inventory_to_abs_cos_status": itr_s,
    }
    if inv_g is None or cos_g is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_or_invalid_yoy_growth",
            "detail": detail,
            "evidence_completeness": "partial",
        }
    gap = inv_g - cos_g
    if inv_g >= 0.30 and gap >= 0.25:
        severity = "high" if gap >= 0.50 else "medium"
        status = "detected_inconsistency" if gap >= 0.50 else "potential_inconsistency"
        return {
            "status": status,
            "severity": severity,
            "direction": "inventory_outpace_cost_of_sales",
            "condition": "inv_growth>=0.30_and_gap_vs_cos_growth>=0.25",
            "detail": {**detail, "growth_gap": gap},
            "evidence_completeness": "complete",
        }
    return {
        "status": "not_flagged",
        "severity": "none",
        "direction": "aligned_or_mild",
        "condition": "no_rule_threshold_met",
        "detail": {**detail, "growth_gap": gap},
        "evidence_completeness": "complete",
    }


def evaluate_r4(ctx: dict[str, Any]) -> dict[str, Any]:
    fc = ctx["values"]["finance_cost"]
    st = ctx["values"].get("short_term_borrowings")
    lt = ctx["values"].get("long_term_borrowings")
    borrow, b_s = total_borrowings(st, lt)
    prior_st = ctx["prior"].get("short_term_borrowings")
    prior_lt = ctx["prior"].get("long_term_borrowings")
    prior_borrow, pb_s = total_borrowings(prior_st, prior_lt)
    fc_g, fc_gs = safe_growth(fc, ctx["prior"].get("finance_cost"))
    b_g, b_gs = safe_growth(borrow, prior_borrow)
    detail = {
        "finance_cost": fc,
        "short_term_borrowings": st,
        "long_term_borrowings": lt,
        "total_borrowings": borrow,
        "finance_cost_growth": fc_g,
        "borrowings_growth": b_g,
        "borrowings_status": b_s,
        "prior_borrowings_status": pb_s,
        "finance_cost_growth_status": fc_gs,
        "borrowings_growth_status": b_gs,
    }
    if borrow is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_borrowings",
            "detail": detail,
            "evidence_completeness": "insufficient",
        }
    if fc_g is None or b_g is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_or_invalid_yoy_growth",
            "detail": detail,
            "evidence_completeness": "partial",
        }
    # Borrowings fall while finance cost rises sharply (or opposite)
    if b_g <= -0.20 and fc_g >= 0.20:
        return {
            "status": "potential_inconsistency",
            "severity": "medium",
            "direction": "borrowings_down_finance_cost_up",
            "condition": "borrowings_growth<=-0.20_and_finance_cost_growth>=0.20",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    if b_g >= 0.30 and fc_g <= -0.20:
        return {
            "status": "potential_inconsistency",
            "severity": "medium",
            "direction": "borrowings_up_finance_cost_down",
            "condition": "borrowings_growth>=0.30_and_finance_cost_growth<=-0.20",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    if b_g * fc_g < 0 and abs(b_g) >= 0.40 and abs(fc_g) >= 0.40:
        return {
            "status": "detected_inconsistency",
            "severity": "high",
            "direction": "opposite_large_moves",
            "condition": "opposite_growth_abs>=0.40",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    return {
        "status": "not_flagged",
        "severity": "none",
        "direction": "aligned_or_mild",
        "condition": "no_rule_threshold_met",
        "detail": detail,
        "evidence_completeness": "complete",
    }


def evaluate_r5(ctx: dict[str, Any]) -> dict[str, Any]:
    """
    PPE / depreciation / disposals remain unavailable in the observation schema.

    Phase 13 replacement logic (defensible proxy, not a PPE roll-forward):
    compare YoY growth of capital_expenditure with YoY growth of total_assets
    on the same reporting basis. Large opposite moves are flagged as potential /
    detected inconsistencies. Unavailable PPE indicators are recorded explicitly
    and never fabricated.
    """
    capex = ctx["values"].get("capital_expenditure")
    assets = ctx["values"].get("total_assets")
    investing = ctx["values"].get("investing_cash_flow")
    prior = ctx.get("prior") or {}
    capex_prior = prior.get("capital_expenditure")
    assets_prior = prior.get("total_assets")

    unavailable_indicators = ["ppe", "depreciation", "disposals"]
    detail: dict[str, Any] = {
        "capital_expenditure": capex,
        "total_assets": assets,
        "investing_cash_flow": investing,
        "ppe": None,
        "depreciation": None,
        "disposals": None,
        "unavailable_indicators": unavailable_indicators,
        "ppe_rollforward_available": False,
        "proxy_rule": "capex_yoy_vs_total_assets_yoy",
    }

    if capex is None or assets is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_capex_or_total_assets",
            "detail": detail,
            "evidence_completeness": "insufficient",
        }
    if capex_prior is None or assets_prior is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_prior_year_capex_or_total_assets_same_basis",
            "detail": detail,
            "evidence_completeness": "insufficient",
        }

    capex_g, capex_st = safe_growth(capex, capex_prior)
    assets_g, assets_st = safe_growth(assets, assets_prior)
    detail.update(
        {
            "capex_growth": capex_g,
            "capex_growth_status": capex_st,
            "total_assets_growth": assets_g,
            "total_assets_growth_status": assets_st,
            "capital_expenditure_prior": capex_prior,
            "total_assets_prior": assets_prior,
        }
    )
    if capex_g is None or assets_g is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": f"growth_unavailable:{capex_st}/{assets_st}",
            "detail": detail,
            "evidence_completeness": "insufficient",
        }

    # Opposite large moves: capex expanding while asset base contracts (or reverse).
    opposite = capex_g * assets_g < 0
    if opposite and abs(capex_g) >= 0.40 and abs(assets_g) >= 0.15:
        return {
            "status": "detected_inconsistency",
            "severity": "high",
            "direction": "capex_vs_assets_opposite_large",
            "condition": "opposite_growth_capex_abs>=0.40_and_assets_abs>=0.15",
            "detail": detail,
            "evidence_completeness": "partial_proxy_without_ppe_rollforward",
        }
    if opposite and abs(capex_g) >= 0.25 and abs(assets_g) >= 0.10:
        return {
            "status": "potential_inconsistency",
            "severity": "medium",
            "direction": "capex_vs_assets_opposite_moderate",
            "condition": "opposite_growth_capex_abs>=0.25_and_assets_abs>=0.10",
            "detail": detail,
            "evidence_completeness": "partial_proxy_without_ppe_rollforward",
        }
    return {
        "status": "not_flagged",
        "severity": "none",
        "direction": "aligned_or_mild",
        "condition": "no_capex_asset_proxy_threshold_met",
        "detail": detail,
        "evidence_completeness": "partial_proxy_without_ppe_rollforward",
    }


# Rounding tolerance for identity: relative 0.5% or absolute PKR 1,000
IDENTITY_REL_TOL = 0.005
IDENTITY_ABS_TOL = 1000.0


def evaluate_r6(ctx: dict[str, Any]) -> dict[str, Any]:
    assets = ctx["values"]["total_assets"]
    liabilities = ctx["values"]["total_liabilities"]
    equity = ctx["values"]["equity"]
    detail = {
        "total_assets": assets,
        "total_liabilities": liabilities,
        "equity": equity,
    }
    if assets is None or liabilities is None or equity is None:
        return {
            "status": "insufficient_evidence",
            "severity": "none",
            "direction": "none",
            "condition": "missing_identity_inputs",
            "detail": detail,
            "evidence_completeness": "insufficient",
        }
    rhs = liabilities + equity
    diff = assets - rhs
    scale = max(abs(assets), abs(rhs), 1.0)
    rel = abs(diff) / scale
    detail.update({"liabilities_plus_equity": rhs, "difference": diff, "relative_difference": rel})
    if abs(diff) <= IDENTITY_ABS_TOL or rel <= IDENTITY_REL_TOL:
        return {
            "status": "not_flagged",
            "severity": "none",
            "direction": "identity_holds_within_tolerance",
            "condition": "abs_diff<=1000_or_rel_diff<=0.005",
            "detail": detail,
            "evidence_completeness": "complete",
        }
    severity = "high" if rel >= 0.02 else "medium"
    status = "detected_inconsistency" if rel >= 0.02 else "potential_inconsistency"
    return {
        "status": status,
        "severity": severity,
        "direction": "assets_gt_liabilities_plus_equity" if diff > 0 else "assets_lt_liabilities_plus_equity",
        "condition": "balance_sheet_identity_breach_beyond_tolerance",
        "detail": detail,
        "evidence_completeness": "complete",
    }


EVALUATORS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "R1": evaluate_r1,
    "R2": evaluate_r2,
    "R3": evaluate_r3,
    "R4": evaluate_r4,
    "R5": evaluate_r5,
    "R6": evaluate_r6,
}
