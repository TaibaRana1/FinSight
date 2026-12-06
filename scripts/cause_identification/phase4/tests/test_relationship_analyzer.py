"""Independent relationship scenario tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase4.relationship_analyzer import assess_year_pair  # noqa: E402
from cause_identification.phase4.relationship_classifier import (  # noqa: E402
    classify_relationship,
)
from cause_identification.phase4.relationship_registry import get_relationship  # noqa: E402


def _rec(direction: str, abs_ch: float, pct: float | None = 10.0, year: int = 2024) -> dict:
    return {
        "financial_year": year,
        "previous_financial_year": year - 1,
        "change_direction": direction,
        "absolute_change": abs_ch,
        "percentage_change": pct,
        "reporting_basis": "separate",
        "currency": "PKR",
        "unit": "analysis_value_pkr",
    }


class TestRelationshipScenarios(unittest.TestCase):
    def test_ar_up_ocf_down(self) -> None:
        spec = get_relationship("REL_AR_OCF_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 100), _rec("DECREASE", -50))
        self.assertTrue(a.supports_hypothesis)

    def test_ar_up_ocf_up_unsupported_pattern(self) -> None:
        spec = get_relationship("REL_AR_OCF_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 100), _rec("INCREASE", 50))
        self.assertFalse(a.supports_hypothesis)

    def test_inventory_up_ocf_down(self) -> None:
        spec = get_relationship("REL_INV_OCF_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 20), _rec("DECREASE", -10))
        self.assertTrue(a.supports_hypothesis)

    def test_revenue_ar_relative_growth(self) -> None:
        spec = get_relationship("REL_REV_AR_V1")
        a = assess_year_pair(
            spec,
            _rec("INCREASE", 100, pct=10.0),
            _rec("INCREASE", 50, pct=25.0),
        )
        self.assertTrue(a.supports_hypothesis)

    def test_borrowings_up_finance_burden_up(self) -> None:
        # finance cost more negative => burden up
        spec = get_relationship("REL_STB_FINANCE_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 1000), _rec("DECREASE", -200))
        self.assertTrue(a.supports_hypothesis)

    def test_borrowings_up_finance_burden_down(self) -> None:
        spec = get_relationship("REL_STB_FINANCE_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 1000), _rec("INCREASE", 50))
        self.assertFalse(a.supports_hypothesis)

    def test_profit_ocf_divergence(self) -> None:
        spec = get_relationship("REL_OP_OCF_V1")
        a = assess_year_pair(spec, _rec("INCREASE", 10), _rec("DECREASE", -5))
        self.assertTrue(a.supports_hypothesis)

    def test_classifier_insufficient(self) -> None:
        spec = get_relationship("REL_AR_OCF_V1")
        from cause_identification.phase4.relationship_analyzer import YearPairAssessment

        cur = YearPairAssessment(2022, None, "undefined", "x")
        out = classify_relationship(spec, current=cur, history_including_current=[cur])
        self.assertEqual(out.classification, "INSUFFICIENT_HISTORY")

    def test_classifier_strong(self) -> None:
        spec = get_relationship("REL_AR_OCF_V1")
        from cause_identification.phase4.relationship_analyzer import YearPairAssessment

        hist = [
            YearPairAssessment(2022, True, "a_up_b_down", "ok"),
            YearPairAssessment(2023, True, "a_up_b_down", "ok"),
            YearPairAssessment(2024, True, "a_up_b_down", "ok"),
        ]
        out = classify_relationship(spec, current=hist[-1], history_including_current=hist)
        self.assertEqual(out.classification, "STRONG_ASSOCIATION")
        self.assertNotIn("caused", out.interpretation.lower())
        self.assertNotIn("failed to pay", out.interpretation.lower())

    def test_classifier_unsupported(self) -> None:
        spec = get_relationship("REL_AR_OCF_V1")
        from cause_identification.phase4.relationship_analyzer import YearPairAssessment

        cur = YearPairAssessment(2024, False, "same_direction", "both up")
        out = classify_relationship(spec, current=cur, history_including_current=[cur])
        self.assertEqual(out.classification, "UNSUPPORTED")

    def test_basis_mismatch_gate_in_service_helpers(self) -> None:
        from cause_identification.phase4.cross_statement_analysis_service import _compatible

        a = _rec("INCREASE", 1)
        b = _rec("DECREASE", -1)
        b["reporting_basis"] = "consolidated"
        ok, why = _compatible(a, b)
        self.assertFalse(ok)
        self.assertEqual(why, "reporting_basis_mismatch")


if __name__ == "__main__":
    unittest.main()
