"""Controlled vocabulary and alias patterns for PSX statement extraction."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ItemRule:
    standardized_item_name: str
    statement_type: str
    patterns: tuple[re.Pattern[str], ...]
    priority: int = 100  # lower wins on multi-match


def _p(*exprs: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(e, re.I) for e in exprs)


# Ordered rules: more specific patterns should have lower priority numbers.
ITEM_RULES: list[ItemRule] = [
    # Profit or loss
    ItemRule("revenue", "profit_or_loss", _p(
        r"^revenue from contracts with customers(?:\s*-\s*net)?$",
        r"^r+evenue(?:\s*[–-]\s*net)?$",  # issuer OCR/typo variants e.g. RREVENUE
        r"^net sales$",
        r"^sales(?:\s*[–-]\s*net)?$",
        r"^sales-net$",
        r"^net turnover$",
        r"^turnover(?:\s*[–-]\s*net)?$",
    ), 10),
    ItemRule("cost_of_sales", "profit_or_loss", _p(r"^cost of sales$"), 10),
    ItemRule("gross_profit", "profit_or_loss", _p(
        r"^gross profit$",
        r"^gross profit\s*/\s*\(loss\)$",
        r"^gross \(loss\)\s*/\s*profit$",
    ), 10),
    ItemRule("administrative_expenses", "profit_or_loss", _p(
        r"^administrative (expenses|costs)$",
    ), 20),
    ItemRule("distribution_cost", "profit_or_loss", _p(
        r"^distribution (cost|costs)$",
        r"^selling and distribution expenses$",
    ), 20),
    ItemRule("other_expenses", "profit_or_loss", _p(
        r"^other expenses$",
        r"^other operating expenses$",
    ), 30),
    ItemRule("other_income", "profit_or_loss", _p(r"^other income(?:\s*-\s*net)?$"), 30),
    ItemRule("operating_expenses", "profit_or_loss", _p(
        r"^operating expenses$",
        r"^total operating expenses$",
    ), 40),
    ItemRule("operating_profit", "profit_or_loss", _p(
        r"^operating profit$",
        r"^profit from operations$",
        r"^operating \(loss\)\s*/\s*profit$",
    ), 10),
    ItemRule("finance_cost", "profit_or_loss", _p(
        r"^finance costs?$",
        r"^finance cost$",
        r"^finance cost\s*-\s*net$",
        r"^net finance cost$",
    ), 10),
    ItemRule("profit_before_levy_and_tax", "profit_or_loss", _p(
        r"^profit before levy and income tax$",
        r"^profit before levies and income tax$",
        r"^profit before taxation and levy$",
        r"^profit before income tax and final tax(?:es)?$",
        r"^profit before final taxes and income tax$",
        r"^profit before income tax and levy$",
    ), 15),
    ItemRule("profit_before_tax", "profit_or_loss", _p(
        r"^profit before (income )?tax(?:ation)?$",
        r"^profit\s*/\s*\(loss\) before tax(?:ation)?$",
        r"^\(loss\)\s*/\s*profit before (?:income )?tax(?:ation)?$",
        r"^loss before income tax$",
        r"^profit before tax$",
    ), 20),
    ItemRule("income_tax_expense", "profit_or_loss", _p(
        r"^income tax$",
        r"^income tax expense$",
        r"^taxation$",
    ), 30),
    ItemRule("profit_after_tax", "profit_or_loss", _p(
        r"^profit (after taxation|for the year)$",
        r"^profit after tax(?:ation)?$",
        r"^net profit for the year$",
        r"^profit\s*/\s*\(loss\) after tax(?:ation)?$",
        r"^\(loss\)\s*/\s*profit (?:after tax(?:ation)?|for the year)$",
        r"^profit for the year$",
    ), 10),
    # Financial position
    ItemRule("equity", "financial_position", _p(
        r"^total equity$",
        # BWCL prints equity subtotal unlabeled; synthetic label used by extractor
    ), 10),
    ItemRule("long_term_borrowings", "financial_position", _p(
        r"^long[- ]term financ(?:es|ing)(?: from financial institutions)?(?:\s*-\s*secured)?$",
        r"^long[- ]term borrowings$",
        r"^long[- ]term financing(?:\s*-\s*secured)?$",
    ), 20),
    ItemRule("short_term_borrowings", "financial_position", _p(
        r"^short[- ]term borrowings(?: from financial institutions)?(?:\s*-\s*secured)?$",
        r"^short[- ]term borrowings(?:\s*-\s*net)?$",
        r"^short[- ]term running finance(?:\s*[–-]\s*secured)?$",
    ), 20),
    ItemRule("current_liabilities", "financial_position", _p(
        r"^total current liabilities$",
        # bare section totals often appear as a lone number line after CURRENT LIABILITIES block;
        # handled separately in extractor when labeled.
    ), 30),
    ItemRule("total_liabilities", "financial_position", _p(
        r"^total liabilities$",
    ), 10),
    ItemRule("inventory", "financial_position", _p(
        r"^stock[- ]in[- ]trade$",
        r"^stock in trade$",
        r"^inventor(?:y|ies)$",
    ), 10),
    ItemRule("trade_receivables", "financial_position", _p(
        r"^trade debts$",
        r"^trade receivables$",
    ), 10),
    ItemRule("cash_and_cash_equivalents", "financial_position", _p(
        r"^cash and bank balances$",
        r"^cash and cash equivalents$",
    ), 10),
    ItemRule("current_assets", "financial_position", _p(
        r"^total current assets$",
    ), 20),
    ItemRule("total_assets", "financial_position", _p(
        r"^total assets$",
    ), 10),
    # Cash flows
    ItemRule("operating_cash_flow", "cash_flows", _p(
        r"^net cash generated from operating activities$",
        r"^net cash inflow from operating activities$",
        r"^net cash outflow from operating activities$",
        r"^net cash used in operating activities$",
        r"^net cash \(used in\) / generated from operating activities$",
        r"^net cash generated from / \(used in\) operating activities$",
        r"^net cash from / \(used in\) operating activities$",
        r"^net cash \(outflow\) / inflow from operating activities$",
        r"^net cash (?:inflow|outflow|from|used in|generated from).*(?:operating activities)$",
    ), 10),
    ItemRule("investing_cash_flow", "cash_flows", _p(
        r"^net cash (?:inflow|outflow|from|used in|generated from).*(?:investing activities)$",
        r"^net cash inflow from investing activities$",
        r"^net cash outflow from investing activities$",
        r"^net cash from / \(used in\) investing activities$",
        r"^net cash \(used in\) / from investing activities$",
        r"^net cash \(used in\) / generated from investing activities$",
        r"^net cash generated from / \(used in\) investing activities$",
        r"^net cash used in investing activities$",
        r"^net cash from investing activities$",
    ), 10),
    ItemRule("financing_cash_flow", "cash_flows", _p(
        r"^net cash (?:inflow|outflow|from|used in|generated from).*(?:financing activities)$",
        r"^net cash \(outflow\) / inflow from financing activities$",
        r"^net cash from financing activities$",
        r"^net cash used in financing activities$",
        r"^net cash outflow from financing activities$",
        r"^net cash \(used in\) / from financing activities$",
        r"^net cash from / \(used in\) financing activities$",
        r"^net cash generated from financing activities$",
        r"^net cash \(used in\) / generated from financing activities$",
        r"^net cash generated from / \(used in\) financing activities$",
        r"^net cash \(used in\) financing activities$",
    ), 10),
    ItemRule("capital_expenditure", "cash_flows", _p(
        r"^payments for property, plant and equipment$",
        r"^capital expenditure on property, plant and equipment$",
        r"^purchase of property, plant and equipment$",
        r"^fixed capital expenditure$",
        r"^capital expenditure during the year$",
        r"^addition(?:s)? to property, plant and equipment$",
        r"^purchase of operating fixed assets$",
        r"^additions in property, plant and equipment$",
    ), 10),
    ItemRule("net_change_in_cash", "cash_flows", _p(
        r"^net (?:increase|decrease|(?:\(decrease\) / increase)|(?:\(increase\) / decrease)) in cash and cash equivalents$",
        r"^net increase in cash and cash equivalents$",
        r"^net decrease in cash and cash equivalents$",
        r"^net increase / \(decrease\) in cash and cash equivalents$",
        r"^net \(decrease\) / increase in cash and cash equivalents$",
        r"^net \(increase\) / decrease in cash and cash equivalents$",
    ), 10),
]


def normalize_label(label: str) -> str:
    lab = label.replace("\xa0", " ")
    lab = lab.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    lab = lab.replace("–", "-").replace("—", "-").replace("−", "-")
    lab = re.sub(r"\s+", " ", lab).strip()
    # Drop common CID / encoding garbage markers for matching only
    return lab


def _is_garbled_label(label: str) -> bool:
    lab = normalize_label(label)
    if not lab:
        return True
    if "cid:" in lab.lower():
        return True
    # High ratio of non-ascii letters → likely broken embedded font encoding
    letters = [c for c in lab if c.isalpha()]
    if not letters:
        return False
    weird = sum(1 for c in letters if ord(c) > 127)
    return (weird / len(letters)) > 0.4


# After a known PL line, the next garbled-valued line is often this item (ILP etc.)
GARBLED_PL_SEQUENCE = {
    "cost_of_sales": "gross_profit",
    "other_income": "operating_profit",
    "finance_cost": "profit_before_levy_and_tax",
    "profit_before_levy_and_tax": "profit_before_tax",
    "income_tax_expense": "profit_after_tax",
}


def map_item(label: str, statement_type: str) -> tuple[str, float]:
    """Return (standardized_item_name, mapping_confidence)."""
    lab = normalize_label(label)
    candidates: list[tuple[int, str, float]] = []
    for rule in ITEM_RULES:
        if rule.statement_type != statement_type:
            continue
        for pat in rule.patterns:
            if pat.fullmatch(lab) or pat.search(lab):
                # Prefer fullmatch-like anchors already in patterns (^...$)
                conf = 0.95 if rule.priority <= 15 else 0.85
                candidates.append((rule.priority, rule.standardized_item_name, conf))
                break
    if not candidates:
        return "unmapped", 0.0
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1], candidates[0][2]
