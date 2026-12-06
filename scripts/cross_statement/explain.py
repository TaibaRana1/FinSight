"""Deterministic explanations for cross-statement findings (no LLM)."""
from __future__ import annotations

from typing import Any


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "unavailable"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{v:.{digits}f}".rstrip("0").rstrip(".")


def _page_ref(metric: str, provenance: dict[str, dict[str, str]]) -> str:
    p = provenance.get(metric) or {}
    page = p.get("source_pdf_page_number") or "unknown"
    path = p.get("source_pdf_relative_path") or "unknown"
    stmt = p.get("statement_type") or "statement"
    return f"{metric}: {stmt}, page {page} ({path})"


def build_explanation(
    *,
    rule_id: str,
    rule_name: str,
    company_name: str,
    company_id: str,
    year: int,
    status: str,
    direction: str,
    condition: str,
    detail: dict[str, Any],
    provenance: dict[str, dict[str, str]],
    metrics_used: list[str],
) -> tuple[str, str]:
    """Return (explanation, investigation_recommendation)."""
    refs = "; ".join(_page_ref(m, provenance) for m in metrics_used if m in provenance)
    if not refs:
        refs = "source page references unavailable for one or more inputs"

    if status in {"insufficient_evidence", "not_evaluated"}:
        explanation = (
            f"{company_name} ({company_id}) FY{year} was not fully evaluated for "
            f"{rule_id} ({rule_name}) because required evidence is incomplete "
            f"(condition={condition}). Relevant attempted inputs: {', '.join(metrics_used)}. "
            f"Evidence refs: {refs}. This is not a fraud classification."
        )
        recommendation = (
            "Collect or re-extract the missing statement items before re-running this rule."
        )
        return explanation, recommendation

    if status == "not_flagged":
        explanation = (
            f"{company_name} ({company_id}) FY{year} did not meet {rule_id} "
            f"({rule_name}) inconsistency thresholds (condition={condition}; "
            f"direction={direction}). Evidence refs: {refs}. "
            f"Absence of a flag is not assurance of reporting quality."
        )
        recommendation = "No inconsistency investigation triggered by this rule for this firm-year."
        return explanation, recommendation

    # Flagged statuses
    if rule_id == "R1":
        explanation = (
            f"Potential earnings-to-cash-flow divergence for {company_name} ({company_id}) "
            f"FY{year}: net profit growth={_fmt(detail.get('pat_growth'))}, "
            f"operating cash flow growth={_fmt(detail.get('ocf_growth'))}, "
            f"OCF/PAT={_fmt(detail.get('ocf_to_pat'))} (status={detail.get('ocf_to_pat_status')}). "
            f"Detection condition: {condition}; direction: {direction}. "
            f"Relevant evidence — {_page_ref('profit_after_tax', provenance)}; "
            f"{_page_ref('operating_cash_flow', provenance)}. "
            f"This identifies an unusual relationship, not established earnings manipulation."
        )
        recommendation = (
            "Investigate working-capital movements, receivables, inventory and payables "
            "to understand differences between reported earnings and operating cash generation. "
            "Do not treat the flag as proof of improper recognition."
        )
    elif rule_id == "R2":
        explanation = (
            f"Potential revenue-receivables divergence for {company_name} ({company_id}) "
            f"FY{year}: revenue growth={_fmt(detail.get('revenue_growth'))}, "
            f"trade receivables growth={_fmt(detail.get('receivables_growth'))}, "
            f"growth gap={_fmt(detail.get('growth_gap'))}, "
            f"receivables/revenue={_fmt(detail.get('receivables_to_revenue'))}. "
            f"Condition: {condition}. Evidence — {_page_ref('revenue', provenance)}; "
            f"{_page_ref('trade_receivables', provenance)}. "
            f"Rising receivables relative to revenue can have commercial explanations."
        )
        recommendation = (
            "Review receivables aging, credit terms, and revenue cut-off disclosures; "
            "compare with sector seasonality before inferring recognition issues."
        )
    elif rule_id == "R3":
        explanation = (
            f"Potential inventory vs cost-of-sales divergence for {company_name} ({company_id}) "
            f"FY{year}: inventory growth={_fmt(detail.get('inventory_growth'))}, "
            f"cost-of-sales growth={_fmt(detail.get('cost_of_sales_growth'))}, "
            f"growth gap={_fmt(detail.get('growth_gap'))}. Condition: {condition}. "
            f"Evidence — {_page_ref('inventory', provenance)}; "
            f"{_page_ref('cost_of_sales', provenance)}. "
            f"Inventory build-ups may reflect seasonality or stocking strategy."
        )
        recommendation = (
            "Inspect inventory composition notes, production volumes, and write-down policies; "
            "avoid treating inventory growth alone as evidence of concealment."
        )
    elif rule_id == "R4":
        explanation = (
            f"Potential borrowings vs finance-cost divergence for {company_name} ({company_id}) "
            f"FY{year}: borrowings growth={_fmt(detail.get('borrowings_growth'))}, "
            f"finance-cost growth={_fmt(detail.get('finance_cost_growth'))}. "
            f"Condition: {condition}; direction: {direction}. "
            f"Evidence refs: {refs}. Interest-rate changes, borrowing mix, and timing can explain gaps."
        )
        recommendation = (
            "Compare average borrowing balances, interest-rate disclosures, capitalized interest, "
            "and repayment timing before concluding on inconsistency causes."
        )
    elif rule_id == "R6":
        explanation = (
            f"Balance-sheet identity discrepancy for {company_name} ({company_id}) FY{year}: "
            f"total assets={_fmt(detail.get('total_assets'))}, "
            f"total liabilities={_fmt(detail.get('total_liabilities'))}, "
            f"equity={_fmt(detail.get('equity'))}, "
            f"liabilities+equity={_fmt(detail.get('liabilities_plus_equity'))}, "
            f"difference={_fmt(detail.get('difference'))}, "
            f"relative difference={_fmt(detail.get('relative_difference'))}. "
            f"Condition: {condition}. Evidence refs: {refs}. "
            f"Discrepancies may reflect extraction/unit issues rather than issuer error."
        )
        recommendation = (
            "Re-check extracted totals against the PDF face, reporting basis, and unit scaling; "
            "confirm whether non-controlling interests or presentation lines affect the identity."
        )
    else:
        explanation = (
            f"{company_name} ({company_id}) FY{year} flagged under {rule_id} ({rule_name}) "
            f"with status={status}, condition={condition}, direction={direction}. "
            f"Evidence refs: {refs}."
        )
        recommendation = "Review source statement pages and related notes for context."

    explanation += " This is not a fraud classification."
    return explanation, recommendation
