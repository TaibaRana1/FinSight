"""Claim generation and quality safeguards."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase5.claim_generator import (  # noqa: E402
    generate_claims,
    narrative_from_claims,
)
from cause_identification.phase5.contradiction_detector import detect_conflicts  # noqa: E402
from cause_identification.phase5.explanation_assembly_service import (  # noqa: E402
    assemble_one,
)


def _anomaly(**kwargs):
    base = {
        "ticker": "TEST",
        "company_id": "TEST",
        "reporting_basis": "separate",
        "financial_year": 2025,
        "previous_financial_year": 2024,
        "metric": "gross_profit",
        "canonical_metric": "gross_profit",
        "classification": "ANOMALOUS",
        "previous_value": 100.0,
        "current_value": 150.0,
        "absolute_change": 50.0,
        "percentage_change": 50.0,
        "change_direction": "INCREASE",
        "anomaly_score": 4.0,
        "currency": "PKR",
        "unit": "analysis_value_pkr",
        "phase1_source": {"calculation_status": "OK"},
    }
    base.update(kwargs)
    return base


class TestClaimSafeguards(unittest.TestCase):
    def test_negative_prior_percentage_withheld(self) -> None:
        anomaly = _anomaly(
            previous_value=-100.0,
            current_value=-50.0,
            absolute_change=50.0,
            percentage_change=-50.0,
            phase1_source={"calculation_status": "OK_NEGATIVE_PRIOR"},
            metric="cost_of_sales",
            canonical_metric="cost_of_sales",
        )
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=anomaly,
            anomaly_id="AID::TEST",
            change={
                "previous_value": -100.0,
                "current_value": -50.0,
                "absolute_change": 50.0,
                "percentage_change": -50.0,
                "calculation_status": "OK_NEGATIVE_PRIOR",
            },
            change_id="CHG::TEST",
            phase3={"contribution_classification": "ASSOCIATIVE_ONLY", "reasons": []},
            phase3_id="P3::TEST",
            contributions=[],
            relationships=[],
            relationship_ids=[],
            classification="POSSIBLE_EXPLANATION",
            conflicts=[],
        )
        self.assertIn("withheld", claims[0]["claim_text"].lower())

    def test_partial_not_complete_language(self) -> None:
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=_anomaly(metric="operating_profit", canonical_metric="operating_profit"),
            anomaly_id="AID::TEST",
            change=None,
            change_id=None,
            phase3={"contribution_classification": "PARTIAL_MATHEMATICAL", "reasons": []},
            phase3_id="P3::TEST",
            contributions=[
                {
                    "contribution_id": "P3C::1",
                    "component_metric": "gross_profit",
                    "signed_contribution": 10.0,
                    "reconciliation_status": "NOT_RECONCILED",
                    "accounting_identity_id": "OP_PARTIAL_V1",
                }
            ],
            relationships=[],
            relationship_ids=[],
            classification="PARTIALLY_SUPPORTED",
            conflicts=[],
        )
        c02 = next(c for c in claims if c["claim_id"].endswith("::C02"))
        self.assertIn("partial", c02["claim_text"].lower())
        self.assertNotIn("complete accounting identity reconciles", c02["claim_text"].lower())

    def test_association_not_causation(self) -> None:
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=_anomaly(
                metric="trade_receivables", canonical_metric="trade_receivables"
            ),
            anomaly_id="AID::TEST",
            change=None,
            change_id=None,
            phase3={"contribution_classification": "ASSOCIATIVE_ONLY", "reasons": []},
            phase3_id="P3::TEST",
            contributions=[],
            relationships=[
                {
                    "classification": "STRONG_ASSOCIATION",
                    "relationship_name": "AR vs OCF",
                    "relationship_id": "REL_AR_OCF_V1",
                    "related_metric": "operating_cash_flow",
                    "target_metric": "trade_receivables",
                }
            ],
            relationship_ids=["P4::REL_AR_OCF_V1::TEST::separate::FY2025"],
            classification="ASSOCIATION_SUPPORTED",
            conflicts=[],
        )
        assoc = [c for c in claims if c["claim_classification"] == "CROSS_STATEMENT_ASSOCIATION"]
        self.assertTrue(assoc)
        blob = " ".join(c["claim_text"].lower() for c in assoc)
        self.assertIn("does not prove causation", blob)
        narrative = narrative_from_claims(
            classification="ASSOCIATION_SUPPORTED",
            evidence_strength="association",
            claims=claims,
            limitations=[],
            unresolved=[],
        ).lower()
        for banned in (
            "failed to pay",
            "accounting fraud",
            "liquidity distress",
            "definitively caused",
        ):
            self.assertNotIn(banned, narrative)

    def test_conflicting_signals_retained(self) -> None:
        anomaly = _anomaly(
            metric="trade_receivables", canonical_metric="trade_receivables"
        )
        rels = [
            {
                "classification": "STRONG_ASSOCIATION",
                "relationship_id": "REL_AR_OCF_V1",
                "reason": "supported",
                "target_financial_year": 2025,
            },
            {
                "classification": "UNSUPPORTED",
                "relationship_id": "REL_INV_OCF_V1",
                "reason": "Current-year directions contradict the registered hypothesis.",
                "evidence_strength": "contradicted",
                "target_financial_year": 2025,
            },
        ]
        conflicts = detect_conflicts(
            anomaly=anomaly, relationships=rels, phase3_class="ASSOCIATIVE_ONLY"
        )
        self.assertTrue(conflicts)
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=anomaly,
            anomaly_id="AID::TEST",
            change=None,
            change_id=None,
            phase3={"contribution_classification": "ASSOCIATIVE_ONLY", "reasons": []},
            phase3_id="P3::TEST",
            contributions=[],
            relationships=rels,
            relationship_ids=["P4::A", "P4::B"],
            classification="PARTIALLY_SUPPORTED",
            conflicts=conflicts,
        )
        conflict_claims = [c for c in claims if c["claim_classification"] == "CONFLICT"]
        self.assertTrue(conflict_claims)

    def test_multiple_anomalies_same_company_year_separate(self) -> None:
        a1 = _anomaly(metric="revenue", canonical_metric="revenue")
        a2 = _anomaly(metric="gross_profit", canonical_metric="gross_profit")
        r1 = assemble_one(
            a1, changes_idx={}, phase3_idx={}, relationships=[]
        )
        r2 = assemble_one(
            a2, changes_idx={}, phase3_idx={}, relationships=[]
        )
        self.assertNotEqual(
            r1["explanation"]["explanation_id"], r2["explanation"]["explanation_id"]
        )
        self.assertEqual(r1["explanation"]["company_id"], r2["explanation"]["company_id"])
        self.assertEqual(r1["explanation"]["financial_year"], r2["explanation"]["financial_year"])

    def test_missing_evidence_claim(self) -> None:
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=_anomaly(),
            anomaly_id="AID::TEST",
            change=None,
            change_id=None,
            phase3=None,
            phase3_id=None,
            contributions=[],
            relationships=[],
            relationship_ids=[],
            classification="INSUFFICIENT_EVIDENCE",
            conflicts=[],
        )
        c02 = next(c for c in claims if "::C02" in c["claim_id"])
        self.assertEqual(c02["claim_classification"], "MISSING_EVIDENCE")

    def test_zero_previous_not_used_as_percent_base(self) -> None:
        anomaly = _anomaly(previous_value=0.0, percentage_change=None)
        claims = generate_claims(
            explanation_id="EXP::TEST",
            anomaly=anomaly,
            anomaly_id="AID::TEST",
            change={
                "previous_value": 0.0,
                "current_value": 10.0,
                "absolute_change": 10.0,
                "percentage_change": None,
                "calculation_status": "OK",
            },
            change_id="CHG::TEST",
            phase3=None,
            phase3_id=None,
            contributions=[],
            relationships=[],
            relationship_ids=[],
            classification="UNRESOLVED",
            conflicts=[],
        )
        self.assertIn("withheld", claims[0]["claim_text"].lower())


if __name__ == "__main__":
    unittest.main()
