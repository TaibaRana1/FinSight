"""Hand-calculated contribution identity tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase3.accounting_identity_registry import (  # noqa: E402
    get_identity,
)
from cause_identification.phase3.contribution_calculator import (  # noqa: E402
    LevelPoint,
    calculate_identity_contribution,
)


def _lp(metric: str, year: int, value: float, basis: str = "separate") -> LevelPoint:
    return LevelPoint(
        metric=metric,
        year=year,
        value=value,
        observation_id=f"{metric}_{year}",
        unit="analysis_value_pkr",
        currency="PKR",
        reporting_basis=basis,
    )


class TestGrossProfitContribution(unittest.TestCase):
    def test_hand_calc_example_from_brief(self) -> None:
        # Brief uses positive COS magnitude; Stage B stores COS negative.
        # Prev: Rev 1000, COS -700, GP 300; Curr: Rev 1200, COS -850, GP 350
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000),
            "cost_of_sales": _lp("cost_of_sales", 2021, -700),
            "gross_profit": _lp("gross_profit", 2021, 300),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 1200),
            "cost_of_sales": _lp("cost_of_sales", 2022, -850),
            "gross_profit": _lp("gross_profit", 2022, 350),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.contribution_classification, "DIRECT_MATHEMATICAL")
        self.assertEqual(r.reconciliation_status, "RECONCILED")
        self.assertEqual(r.actual_target_change, 50)
        # Revenue contribution +200; COS contribution -150; sum +50
        by = {c.component_metric: c for c in r.components}
        self.assertEqual(by["revenue"].signed_contribution, 200)
        self.assertEqual(by["cost_of_sales"].signed_contribution, -150)
        self.assertEqual(by["revenue"].contribution_percentage, 400.0)  # 200/50*100
        self.assertEqual(by["cost_of_sales"].contribution_percentage, -300.0)
        self.assertIsNotNone(r.reconciliation_residual)
        self.assertAlmostEqual(float(r.reconciliation_residual), 0.0, places=9)

    def test_both_decreasing(self) -> None:
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000),
            "cost_of_sales": _lp("cost_of_sales", 2021, -600),
            "gross_profit": _lp("gross_profit", 2021, 400),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 800),
            "cost_of_sales": _lp("cost_of_sales", 2022, -500),
            "gross_profit": _lp("gross_profit", 2022, 300),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.reconciliation_status, "RECONCILED")
        self.assertEqual(r.actual_target_change, -100)
        by = {c.component_metric: c for c in r.components}
        self.assertEqual(by["revenue"].signed_contribution, -200)
        self.assertEqual(by["cost_of_sales"].signed_contribution, 100)

    def test_zero_target_change_no_percentages(self) -> None:
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000),
            "cost_of_sales": _lp("cost_of_sales", 2021, -700),
            "gross_profit": _lp("gross_profit", 2021, 300),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 1100),
            "cost_of_sales": _lp("cost_of_sales", 2022, -800),
            "gross_profit": _lp("gross_profit", 2022, 300),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.actual_target_change, 0)
        self.assertEqual(r.reconciliation_status, "RECONCILED")
        for c in r.components:
            self.assertIsNone(c.contribution_percentage)

    def test_missing_component_never_zero(self) -> None:
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000),
            "gross_profit": _lp("gross_profit", 2021, 300),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 1200),
            "gross_profit": _lp("gross_profit", 2022, 350),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.contribution_classification, "INSUFFICIENT_DATA")
        self.assertIn("cost_of_sales", r.missing_metrics)

    def test_non_reconciling_complete_identity_rejected(self) -> None:
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000),
            "cost_of_sales": _lp("cost_of_sales", 2021, -700),
            "gross_profit": _lp("gross_profit", 2021, 300),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 1200),
            "cost_of_sales": _lp("cost_of_sales", 2022, -850),
            "gross_profit": _lp("gross_profit", 2022, 999),  # broken GP
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.reconciliation_status, "NOT_RECONCILED")
        self.assertEqual(r.contribution_classification, "NOT_SUPPORTED")

    def test_basis_mismatch(self) -> None:
        ident = get_identity("GP_REV_COS_V1")
        prev = {
            "revenue": _lp("revenue", 2021, 1000, basis="separate"),
            "cost_of_sales": _lp("cost_of_sales", 2021, -700, basis="consolidated"),
            "gross_profit": _lp("gross_profit", 2021, 300, basis="separate"),
        }
        cur = {
            "revenue": _lp("revenue", 2022, 1200, basis="separate"),
            "cost_of_sales": _lp("cost_of_sales", 2022, -850, basis="consolidated"),
            "gross_profit": _lp("gross_profit", 2022, 350, basis="separate"),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.reconciliation_status, "REJECTED_BASIS_MISMATCH")

    def test_partial_op_no_percentages(self) -> None:
        ident = get_identity("OP_GP_ADMIN_PARTIAL_V1")
        prev = {
            "gross_profit": _lp("gross_profit", 2021, 500),
            "administrative_expenses": _lp("administrative_expenses", 2021, -100),
            "operating_profit": _lp("operating_profit", 2021, 300),
        }
        cur = {
            "gross_profit": _lp("gross_profit", 2022, 600),
            "administrative_expenses": _lp("administrative_expenses", 2022, -120),
            "operating_profit": _lp("operating_profit", 2022, 350),
        }
        r = calculate_identity_contribution(ident, previous_levels=prev, current_levels=cur)
        self.assertEqual(r.contribution_classification, "PARTIAL_MATHEMATICAL")
        for c in r.components:
            self.assertIsNone(c.contribution_percentage)
        self.assertIsNotNone(r.reconciliation_residual)

    def test_unsupported_ocf(self) -> None:
        ident = get_identity("OCF_UNSUPPORTED_V1")
        r = calculate_identity_contribution(ident, previous_levels={}, current_levels={})
        self.assertEqual(r.contribution_classification, "NOT_SUPPORTED")


if __name__ == "__main__":
    unittest.main()
