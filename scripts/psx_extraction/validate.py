"""Validation checks for extracted financial observations. Flags only — no corrections."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


PRIORITY_ITEMS = {
    "profit_or_loss": {
        "revenue",
        "cost_of_sales",
        "gross_profit",
        "operating_profit",
        "finance_cost",
        "profit_before_tax",
        "profit_after_tax",
    },
    "financial_position": {
        "total_assets",
        "current_assets",
        "inventory",
        "trade_receivables",
        "cash_and_cash_equivalents",
        "current_liabilities",
        "total_liabilities",
        "equity",
        "short_term_borrowings",
        "long_term_borrowings",
    },
    "cash_flows": {
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditure",
        "net_change_in_cash",
    },
}


@dataclass
class ValidationIssue:
    report_id: str
    ticker: str
    reporting_period: str
    statement_basis: str
    check_name: str
    severity: str
    detail: str
    related_extraction_ids: str


def _num(obs: dict) -> float | None:
    v = obs.get("normalized_value") or ""
    if v == "":
        # fall back to original numeric * scale if normalized blank but both present
        raw = obs.get("original_value_numeric") or ""
        scale = obs.get("unit_scale_factor") or ""
        if raw == "" or scale == "":
            return None
        try:
            return float(raw) * float(scale)
        except ValueError:
            return None
    try:
        return float(v)
    except ValueError:
        return None


def _current_only(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("comparative_period_label") in {"", "unavailable", None}]


def validate_observations(rows: list[dict]) -> tuple[list[dict], list[ValidationIssue]]:
    """Return (rows_with_updated_validation_status, issues)."""
    issues: list[ValidationIssue] = []
    by_id = {r["extraction_id"]: r for r in rows}

    # Duplicate extraction_ids
    seen = set()
    for r in rows:
        if r["extraction_id"] in seen:
            issues.append(
                ValidationIssue(
                    r["report_id"],
                    r["ticker"],
                    r["reporting_period"],
                    r["statement_basis"],
                    "duplicate_extraction_id",
                    "error",
                    f"duplicate id {r['extraction_id']}",
                    r["extraction_id"],
                )
            )
        seen.add(r["extraction_id"])

    # Group current-year facts
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in _current_only(rows):
        key = (
            r["report_id"],
            r["statement_basis"],
            r["reporting_period"],
        )
        groups[key].append(r)

    for key, items in groups.items():
        report_id, basis, period = key
        ticker = items[0]["ticker"]
        by_std = {i["standardized_item_name"]: i for i in items if i["is_missing"] != "yes"}

        # Missing priority items by statement
        present_types = {i["statement_type"] for i in items}
        for stmt, required in PRIORITY_ITEMS.items():
            if stmt not in present_types:
                # statement not extracted at all
                issues.append(
                    ValidationIssue(
                        report_id,
                        ticker,
                        period,
                        basis,
                        "missing_statement",
                        "warn",
                        f"no observations for statement_type={stmt}",
                        "",
                    )
                )
                continue
            for name in required:
                if name not in by_std:
                    issues.append(
                        ValidationIssue(
                            report_id,
                            ticker,
                            period,
                            basis,
                            "missing_priority_item",
                            "warn",
                            f"{stmt}:{name} not extracted",
                            "",
                        )
                    )

        # Gross profit check
        if {"revenue", "cost_of_sales", "gross_profit"} <= by_std.keys():
            rev = _num(by_std["revenue"])
            cos = _num(by_std["cost_of_sales"])
            gp = _num(by_std["gross_profit"])
            if rev is not None and cos is not None and gp is not None:
                # cost_of_sales usually negative in signed parse; use abs for identity
                expected = rev - abs(cos) if cos < 0 or by_std["cost_of_sales"]["value_sign_convention"] == "parentheses_negative" else rev - cos
                # If cos already negative, rev + cos
                if cos < 0:
                    expected = rev + cos
                else:
                    expected = rev - cos
                tol = max(1000.0, abs(expected) * 0.002)  # 0.2% or 1k PKR
                if abs(expected - gp) > tol:
                    issues.append(
                        ValidationIssue(
                            report_id,
                            ticker,
                            period,
                            basis,
                            "gross_profit_identity",
                            "error",
                            f"revenue({rev}) cost_of_sales({cos}) gross_profit({gp}) expected≈{expected}",
                            ",".join(
                                [
                                    by_std["revenue"]["extraction_id"],
                                    by_std["cost_of_sales"]["extraction_id"],
                                    by_std["gross_profit"]["extraction_id"],
                                ]
                            ),
                        )
                    )
                    for k in ("revenue", "cost_of_sales", "gross_profit"):
                        by_id[by_std[k]["extraction_id"]]["validation_status"] = "failed_crosscheck"
                else:
                    for k in ("revenue", "cost_of_sales", "gross_profit"):
                        if by_id[by_std[k]["extraction_id"]]["validation_status"] == "unvalidated":
                            by_id[by_std[k]["extraction_id"]]["validation_status"] = "passed_crosscheck"

        # Balance sheet identity
        if {"total_assets", "total_liabilities", "equity"} <= by_std.keys():
            a = _num(by_std["total_assets"])
            l = _num(by_std["total_liabilities"])
            e = _num(by_std["equity"])
            if a is not None and l is not None and e is not None:
                expected = l + e
                tol = max(1000.0, abs(a) * 0.002)
                if abs(a - expected) > tol:
                    issues.append(
                        ValidationIssue(
                            report_id,
                            ticker,
                            period,
                            basis,
                            "balance_sheet_identity",
                            "error",
                            f"assets({a}) vs liabilities+equity({expected})",
                            ",".join(
                                [
                                    by_std["total_assets"]["extraction_id"],
                                    by_std["total_liabilities"]["extraction_id"],
                                    by_std["equity"]["extraction_id"],
                                ]
                            ),
                        )
                    )
                    for k in ("total_assets", "total_liabilities", "equity"):
                        by_id[by_std[k]["extraction_id"]]["validation_status"] = "failed_crosscheck"
                else:
                    for k in ("total_assets", "total_liabilities", "equity"):
                        if by_id[by_std[k]["extraction_id"]]["validation_status"] == "unvalidated":
                            by_id[by_std[k]["extraction_id"]]["validation_status"] = "passed_crosscheck"

        # Cash flow arithmetic: O+I+F ≈ net change
        if {"operating_cash_flow", "investing_cash_flow", "financing_cash_flow", "net_change_in_cash"} <= by_std.keys():
            o = _num(by_std["operating_cash_flow"])
            inv = _num(by_std["investing_cash_flow"])
            f = _num(by_std["financing_cash_flow"])
            n = _num(by_std["net_change_in_cash"])
            if None not in (o, inv, f, n):
                expected = o + inv + f
                tol = max(1000.0, abs(expected) * 0.005)
                if abs(expected - n) > tol:
                    issues.append(
                        ValidationIssue(
                            report_id,
                            ticker,
                            period,
                            basis,
                            "cash_flow_identity",
                            "warn",
                            f"O+I+F({expected}) vs net_change({n}); FX/other lines may explain gap",
                            ",".join(
                                [
                                    by_std["operating_cash_flow"]["extraction_id"],
                                    by_std["investing_cash_flow"]["extraction_id"],
                                    by_std["financing_cash_flow"]["extraction_id"],
                                    by_std["net_change_in_cash"]["extraction_id"],
                                ]
                            ),
                        )
                    )
                    for k in (
                        "operating_cash_flow",
                        "investing_cash_flow",
                        "financing_cash_flow",
                        "net_change_in_cash",
                    ):
                        if by_id[by_std[k]["extraction_id"]]["validation_status"] == "unvalidated":
                            by_id[by_std[k]["extraction_id"]]["validation_status"] = "needs_review"
                else:
                    for k in (
                        "operating_cash_flow",
                        "investing_cash_flow",
                        "financing_cash_flow",
                        "net_change_in_cash",
                    ):
                        if by_id[by_std[k]["extraction_id"]]["validation_status"] == "unvalidated":
                            by_id[by_std[k]["extraction_id"]]["validation_status"] = "passed_crosscheck"

        # Implausible unit conversion: normalized magnitude absurd vs original
        for i in items:
            if i["unit_scale_factor"] and i["original_value_numeric"] and i["normalized_value"]:
                try:
                    raw = abs(float(i["original_value_numeric"]))
                    norm = abs(float(i["normalized_value"]))
                    scale = float(i["unit_scale_factor"])
                    if raw > 0 and abs(norm / raw - scale) > 1e-6:
                        issues.append(
                            ValidationIssue(
                                report_id,
                                ticker,
                                period,
                                basis,
                                "unit_scale_mismatch",
                                "error",
                                f"{i['extraction_id']} norm/raw != scale",
                                i["extraction_id"],
                            )
                        )
                        by_id[i["extraction_id"]]["validation_status"] = "failed_crosscheck"
                except ValueError:
                    pass

        # Conflicting consolidated vs standalone same item (informational)
        # Handled globally below.

    # Consolidated vs separate conflicts for same report/period/item
    pivot: dict[tuple, dict[str, float]] = defaultdict(dict)
    for r in _current_only(rows):
        if r["is_missing"] == "yes":
            continue
        n = _num(r)
        if n is None:
            continue
        key = (r["report_id"], r["reporting_period"], r["standardized_item_name"])
        pivot[key][r["statement_basis"]] = n
    for key, bases in pivot.items():
        if "consolidated" in bases and ("unconsolidated" in bases or "separate" in bases):
            other = "unconsolidated" if "unconsolidated" in bases else "separate"
            if abs(bases["consolidated"] - bases[other]) > max(1000.0, abs(bases["consolidated"]) * 0.001):
                # Not a failure — expected difference — record as info
                issues.append(
                    ValidationIssue(
                        key[0],
                        key[0].split("_")[0],
                        key[1],
                        "multiple",
                        "basis_value_divergence",
                        "info",
                        f"{key[2]} consolidated={bases['consolidated']} {other}={bases[other]}",
                        "",
                    )
                )

    # Mark remaining unvalidated current mapped items as needs_review if statement had errors
    failed_reports = {
        (i.report_id, i.statement_basis)
        for i in issues
        if i.severity == "error" and i.check_name in {"gross_profit_identity", "balance_sheet_identity"}
    }
    updated = []
    for r in rows:
        if r["validation_status"] == "unvalidated":
            if (r["report_id"], r["statement_basis"]) in failed_reports:
                r["validation_status"] = "needs_review"
            else:
                r["validation_status"] = "unvalidated"
        updated.append(r)
    return updated, issues
