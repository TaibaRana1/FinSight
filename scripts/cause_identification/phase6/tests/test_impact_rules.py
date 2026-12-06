"""Unit tests for impact rules, severity, and safeguards."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase6.impact_categories import (  # noqa: E402
    CAT_INSUFFICIENT,
    CAT_INVENTORY,
    CAT_LEVERAGE,
    CAT_LIQUIDITY,
    CAT_OPEX,
    CAT_PROFITABILITY,
    CAT_RECEIVABLES,
    CAT_REVENUE,
    SEVERITY_ELEVATED,
    SEVERITY_LIMITED,
    SEVERITY_MODERATE,
    SEVERITY_NOT_ASSIGNED,
)
from cause_identification.phase6.impact_interpretation_service import (  # noqa: E402
    interpret_one,
)
from cause_identification.phase6.impact_rule_registry import rules_for  # noqa: E402
from cause_identification.phase6.severity_classifier import assign_severity  # noqa: E402


def _exp(**kwargs):
    base = {
        "explanation_id": "EXP::TEST::separate::FY2025::revenue",
        "anomaly_id": "AID::TEST::separate::FY2025::revenue",
        "change_id": "CHG::TEST::separate::FY2025::revenue",
        "company_id": "TEST",
        "ticker": "TEST",
        "reporting_basis": "separate",
        "financial_year": 2025,
        "previous_financial_year": 2024,
        "target_metric": "revenue",
        "anomaly_classification": "ANOMALOUS",
        "anomaly_score": 4.0,
        "change_direction": "DECREASE",
        "previous_value": 100.0,
        "current_value": 80.0,
        "absolute_change": -20.0,
        "percentage_change": -20.0,
        "percentage_change_valid": True,
        "explanation_classification": "ASSOCIATION_SUPPORTED",
        "evidence_strength": "association",
        "phase3_classification": "ASSOCIATIVE_ONLY",
        "phase3_analysis_id": "P3::TEST",
        "conflict_count": 0,
        "stage_b_observation_ids": "OBS1,OBS2",
        "currency": "PKR",
        "unit": "analysis_value_pkr",
    }
    base.update(kwargs)
    return base


class TestImpactRules(unittest.TestCase):
    def test_revenue_deterioration(self) -> None:
        rules = rules_for("revenue", "DECREASE")
        self.assertTrue(any(r.category == CAT_REVENUE for r in rules))

    def test_receivables_collection_risk(self) -> None:
        rules = rules_for("trade_receivables", "INCREASE")
        self.assertTrue(any(r.category == CAT_RECEIVABLES for r in rules))
        text = rules[0].implication_template.lower()
        self.assertIn("potential", text)
        self.assertNotIn("customers failed", text)

    def test_debt_leverage(self) -> None:
        self.assertTrue(any(r.category == CAT_LEVERAGE for r in rules_for("short_term_borrowings", "INCREASE")))
        self.assertTrue(any(r.category == CAT_LEVERAGE for r in rules_for("finance_cost", "INCREASE")))

    def test_ocf_liquidity(self) -> None:
        self.assertTrue(any(r.category == CAT_LIQUIDITY for r in rules_for("operating_cash_flow", "DECREASE")))

    def test_inventory_with_revenue_context(self) -> None:
        inv = _exp(
            explanation_id="EXP::INV",
            anomaly_id="AID::INV",
            target_metric="inventory",
            change_direction="INCREASE",
            previous_value=10.0,
            current_value=20.0,
            absolute_change=10.0,
        )
        rev = _exp(
            explanation_id="EXP::REV",
            anomaly_id="AID::REV",
            target_metric="revenue",
            change_direction="DECREASE",
        )
        rows = interpret_one(
            inv,
            all_explanations=[inv, rev],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        inv_rows = [r for r in rows if r["impact_category"] == CAT_INVENTORY]
        self.assertEqual(len(inv_rows), 1)
        self.assertIn("revenue declined", inv_rows[0]["explanation"].lower())

    def test_increase_not_always_adverse(self) -> None:
        # Revenue increase should not fire REVENUE_DETERIORATION
        rows = interpret_one(
            _exp(change_direction="INCREASE", previous_value=80.0, current_value=100.0, absolute_change=20.0),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        self.assertTrue(rows)
        self.assertFalse(any(r["impact_category"] == CAT_REVENUE for r in rows))

    def test_insufficient_evidence(self) -> None:
        rows = interpret_one(
            _exp(explanation_classification="INSUFFICIENT_EVIDENCE"),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["impact_category"], CAT_INSUFFICIENT)
        self.assertEqual(rows[0]["impact_severity"], SEVERITY_NOT_ASSIGNED)

    def test_missing_values(self) -> None:
        rows = interpret_one(
            _exp(previous_value=None, current_value=None),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        self.assertEqual(rows[0]["impact_category"], CAT_INSUFFICIENT)

    def test_conflicting_indicators_retained(self) -> None:
        rows = interpret_one(
            _exp(conflict_count=2, target_metric="operating_cash_flow", change_direction="DECREASE"),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={
                "EXP::TEST::separate::FY2025::revenue": []  # wrong key ok
            },
        )
        # Fix: interpret_one uses explanation_id as key
        rows = interpret_one(
            _exp(
                explanation_id="EXP::OCF",
                anomaly_id="AID::OCF",
                target_metric="operating_cash_flow",
                change_direction="DECREASE",
                conflict_count=2,
            ),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        self.assertIn("conflicting", rows[0]["explanation"].lower())

    def test_no_double_count_inventory(self) -> None:
        inv = _exp(
            explanation_id="EXP::INV",
            anomaly_id="AID::INV",
            target_metric="inventory",
            change_direction="INCREASE",
        )
        rev = _exp(
            explanation_id="EXP::REV",
            anomaly_id="AID::REV",
            target_metric="revenue",
            change_direction="DECREASE",
        )
        rows = interpret_one(
            inv, all_explanations=[inv, rev], contributions_by_exp={}, relationships_by_exp={}
        )
        cats = [r["impact_category"] for r in rows]
        self.assertEqual(cats.count(CAT_INVENTORY), 1)

    def test_severity_thresholds(self) -> None:
        s, _ = assign_severity(
            anomaly_classification="ANOMALOUS",
            explanation_classification="ASSOCIATION_SUPPORTED",
            impact_category=CAT_LIQUIDITY,
            has_conflict=False,
        )
        self.assertEqual(s, SEVERITY_ELEVATED)
        s, _ = assign_severity(
            anomaly_classification="WATCH",
            explanation_classification="ASSOCIATION_SUPPORTED",
            impact_category=CAT_OPEX,
            has_conflict=False,
        )
        self.assertEqual(s, SEVERITY_MODERATE)
        s, _ = assign_severity(
            anomaly_classification="WATCH",
            explanation_classification="POSSIBLE_EXPLANATION",
            impact_category=CAT_PROFITABILITY,
            has_conflict=False,
        )
        self.assertEqual(s, SEVERITY_LIMITED)

    def test_profitability_decline(self) -> None:
        rows = interpret_one(
            _exp(target_metric="gross_profit", change_direction="DECREASE"),
            all_explanations=[],
            contributions_by_exp={},
            relationships_by_exp={},
        )
        self.assertTrue(any(r["impact_category"] == CAT_PROFITABILITY for r in rows))


if __name__ == "__main__":
    unittest.main()
