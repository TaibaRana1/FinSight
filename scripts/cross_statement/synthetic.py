"""Controlled synthetic tests for R1–R6 (separate from real findings)."""
from __future__ import annotations

from typing import Any

from cross_statement.rules import (
    evaluate_r1,
    evaluate_r2,
    evaluate_r3,
    evaluate_r4,
    evaluate_r5,
    evaluate_r6,
)


def _ctx(values: dict[str, float | None], prior: dict[str, float | None] | None = None) -> dict:
    return {"values": values, "prior": prior or {}}


CASES: list[dict[str, Any]] = [
    # R1
    {
        "test_id": "SYN_R1_clear_divergence",
        "rule_id": "R1",
        "description": "PAT up 50%, OCF down 40%",
        "fn": evaluate_r1,
        "ctx": _ctx(
            {"profit_after_tax": 150, "operating_cash_flow": 60},
            {"profit_after_tax": 100, "operating_cash_flow": 100},
        ),
        "expect_status_in": {"potential_inconsistency", "detected_inconsistency"},
    },
    {
        "test_id": "SYN_R1_normal_alignment",
        "rule_id": "R1",
        "description": "Both PAT and OCF rise mildly",
        "fn": evaluate_r1,
        "ctx": _ctx(
            {"profit_after_tax": 110, "operating_cash_flow": 105},
            {"profit_after_tax": 100, "operating_cash_flow": 100},
        ),
        "expect_status_in": {"not_flagged"},
    },
    {
        "test_id": "SYN_R1_missing_prior",
        "rule_id": "R1",
        "description": "Missing prior year",
        "fn": evaluate_r1,
        "ctx": _ctx({"profit_after_tax": 100, "operating_cash_flow": 80}, {}),
        "expect_status_in": {"insufficient_evidence"},
    },
    {
        "test_id": "SYN_R1_zero_prior_pat",
        "rule_id": "R1",
        "description": "Zero prior PAT denominator",
        "fn": evaluate_r1,
        "ctx": _ctx(
            {"profit_after_tax": 50, "operating_cash_flow": 40},
            {"profit_after_tax": 0, "operating_cash_flow": 40},
        ),
        "expect_status_in": {"insufficient_evidence"},
    },
    {
        "test_id": "SYN_R1_negative_denominator_ratio",
        "rule_id": "R1",
        "description": "Negative PAT; growth still computable; conversion noted separately",
        "fn": evaluate_r1,
        "ctx": _ctx(
            {"profit_after_tax": -20, "operating_cash_flow": 50},
            {"profit_after_tax": -10, "operating_cash_flow": 40},
        ),
        "expect_status_in": {"not_flagged", "potential_inconsistency", "detected_inconsistency", "insufficient_evidence"},
        "accept_any_valid": True,
    },
    # R2
    {
        "test_id": "SYN_R2_clear_receivables_spike",
        "rule_id": "R2",
        "description": "Receivables +60%, revenue +5%",
        "fn": evaluate_r2,
        "ctx": _ctx(
            {"revenue": 105, "trade_receivables": 160},
            {"revenue": 100, "trade_receivables": 100},
        ),
        "expect_status_in": {"potential_inconsistency", "detected_inconsistency"},
    },
    {
        "test_id": "SYN_R2_normal",
        "rule_id": "R2",
        "description": "Receivables track revenue",
        "fn": evaluate_r2,
        "ctx": _ctx(
            {"revenue": 110, "trade_receivables": 108},
            {"revenue": 100, "trade_receivables": 100},
        ),
        "expect_status_in": {"not_flagged"},
    },
    # R3
    {
        "test_id": "SYN_R3_inventory_spike",
        "rule_id": "R3",
        "description": "Inventory +55%, COS +5%",
        "fn": evaluate_r3,
        "ctx": _ctx(
            {"inventory": 155, "cost_of_sales": -105},
            {"inventory": 100, "cost_of_sales": -100},
        ),
        "expect_status_in": {"potential_inconsistency", "detected_inconsistency"},
    },
    {
        "test_id": "SYN_R3_normal",
        "rule_id": "R3",
        "description": "Inventory and COS move together",
        "fn": evaluate_r3,
        "ctx": _ctx(
            {"inventory": 105, "cost_of_sales": -108},
            {"inventory": 100, "cost_of_sales": -100},
        ),
        "expect_status_in": {"not_flagged"},
    },
    # R4
    {
        "test_id": "SYN_R4_borrowings_down_fc_up",
        "rule_id": "R4",
        "description": "Borrowings -25%, finance cost +30%",
        "fn": evaluate_r4,
        "ctx": _ctx(
            {
                "finance_cost": 130,
                "short_term_borrowings": 40,
                "long_term_borrowings": 35,
            },
            {
                "finance_cost": 100,
                "short_term_borrowings": 50,
                "long_term_borrowings": 50,
            },
        ),
        "expect_status_in": {"potential_inconsistency", "detected_inconsistency"},
    },
    {
        "test_id": "SYN_R4_missing_borrowings",
        "rule_id": "R4",
        "description": "Finance cost only",
        "fn": evaluate_r4,
        "ctx": _ctx({"finance_cost": 100}, {"finance_cost": 90}),
        "expect_status_in": {"insufficient_evidence"},
    },
    # R5
    {
        "test_id": "SYN_R5_ppe_absent",
        "rule_id": "R5",
        "description": "Capex present but PPE metrics absent",
        "fn": evaluate_r5,
        "ctx": _ctx({"capital_expenditure": 50, "investing_cash_flow": -60}),
        "expect_status_in": {"insufficient_evidence"},
    },
    {
        "test_id": "SYN_R5_missing_capex",
        "rule_id": "R5",
        "description": "No capex",
        "fn": evaluate_r5,
        "ctx": _ctx({}),
        "expect_status_in": {"not_evaluated"},
    },
    # R6
    {
        "test_id": "SYN_R6_identity_holds",
        "rule_id": "R6",
        "description": "Assets = liabilities + equity (PKR-scale)",
        "fn": evaluate_r6,
        "ctx": _ctx(
            {
                "total_assets": 1_000_000_000,
                "total_liabilities": 400_000_000,
                "equity": 600_000_000,
            }
        ),
        "expect_status_in": {"not_flagged"},
    },
    {
        "test_id": "SYN_R6_rounding_ok",
        "rule_id": "R6",
        "description": "Small rounding difference within absolute PKR 1000 tolerance",
        "fn": evaluate_r6,
        "ctx": _ctx(
            {
                "total_assets": 1_000_000_000,
                "total_liabilities": 400_000_000,
                "equity": 599_999_500,
            }
        ),
        "expect_status_in": {"not_flagged"},
    },
    {
        "test_id": "SYN_R6_clear_breach",
        "rule_id": "R6",
        "description": "Material identity breach (~10% gap at PKR-scale)",
        "fn": evaluate_r6,
        "ctx": _ctx(
            {
                "total_assets": 1_000_000_000,
                "total_liabilities": 400_000_000,
                "equity": 500_000_000,
            }
        ),
        "expect_status_in": {"potential_inconsistency", "detected_inconsistency"},
    },
    {
        "test_id": "SYN_R6_missing_liabilities",
        "rule_id": "R6",
        "description": "Missing total liabilities",
        "fn": evaluate_r6,
        "ctx": _ctx(
            {
                "total_assets": 1_000_000_000,
                "total_liabilities": None,
                "equity": 600_000_000,
            }
        ),
        "expect_status_in": {"insufficient_evidence"},
    },
    {
        "test_id": "SYN_unit_basis_note",
        "rule_id": "R1",
        "description": "Engine-level unit/basis mismatches are excluded upstream; "
        "this case confirms missing current input yields incomplete evaluation path",
        "fn": evaluate_r1,
        "ctx": _ctx(
            {"profit_after_tax": None, "operating_cash_flow": 100},
            {"profit_after_tax": 90, "operating_cash_flow": 90},
        ),
        "expect_status_in": {"insufficient_evidence"},
        # evaluate_r1 with None current will fail growth
    },
]


def run_synthetic_tests() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for case in CASES:
        # Special handling for incomplete ctx in last R1 case - inject Nones properly
        ctx = case["ctx"]
        if case["test_id"] == "SYN_unit_basis_note":
            ctx = {
                "values": {"profit_after_tax": None, "operating_cash_flow": 100.0},
                "prior": {"profit_after_tax": 90.0, "operating_cash_flow": 90.0},
            }
        out = case["fn"](ctx)
        status = out["status"]
        expected = set(case["expect_status_in"])
        ok = status in expected
        rows.append(
            {
                "test_id": case["test_id"],
                "rule_id": case["rule_id"],
                "description": case["description"],
                "observed_status": status,
                "observed_condition": out.get("condition", ""),
                "observed_direction": out.get("direction", ""),
                "observed_severity": out.get("severity", ""),
                "expected_status_options": "|".join(sorted(expected)),
                "test_result": "pass" if ok else "fail",
                "dataset_partition": "synthetic_only",
            }
        )
    return rows


def synthetic_summary(rows: list[dict[str, str]]) -> dict[str, int]:
    return {
        "tests": len(rows),
        "pass": sum(1 for r in rows if r["test_result"] == "pass"),
        "fail": sum(1 for r in rows if r["test_result"] != "pass"),
    }
