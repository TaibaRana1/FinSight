"""Intelligence Kernel unit tests."""

from __future__ import annotations

import unittest

from platform_kernel.finding_envelope import EvidenceReference, FindingEnvelope
from platform_kernel.identity import get_company, list_companies
from platform_kernel.metrics_dictionary import get_metric, list_metrics, resolve_mid2_metric
from platform_kernel.validation import KernelValidationError, validate_finding


class MetricDictionaryTests(unittest.TestCase):
    def test_sys_metrics_present(self):
        ids = {m["metric_id"] for m in list_metrics()}
        self.assertIn("debt_to_equity_total_liabilities", ids)
        self.assertIn("gross_profit_margin", ids)

    def test_de_definition_is_total_liabilities(self):
        m = get_metric("debt_to_equity_total_liabilities")
        assert m is not None
        self.assertIn("TotalLiabilities", m.formula)
        self.assertIn("NOT interest-bearing", m.description)

    def test_resolve_mid2_keys(self):
        self.assertEqual(resolve_mid2_metric("DebtToEquity").metric_id, "debt_to_equity_total_liabilities")
        self.assertEqual(resolve_mid2_metric("RevenueGrowth").metric_id, "revenue_growth")


class IdentityTests(unittest.TestCase):
    def test_sys_registered(self):
        companies = list_companies()
        self.assertTrue(any(c.company_id == "SYS" for c in companies))
        sys_co = get_company("SYS")
        assert sys_co is not None
        self.assertEqual(sys_co.display_name, "Systems Limited")
        self.assertIsNotNone(sys_co.period("FY2025"))

    def test_tier_a_causes_companies_registered(self):
        ids = {c.company_id for c in list_companies()}
        for ticker in ("FCCL", "KOHC", "MLCF", "NCL", "NML", "SFL", "KML", "KTML"):
            self.assertIn(ticker, ids)
            co = get_company(ticker)
            assert co is not None
            self.assertTrue(co.lanes.get("cause_identification"))



class FindingValidationTests(unittest.TestCase):
    def _base(self, **overrides):
        data = {
            "finding_id": "F1",
            "finding_type": "claim_verification",
            "source_module": "mid2_trust",
            "company_id": "SYS",
            "title": "t",
            "description": "d",
            "status": "supported",
            "evidence_references": [{"evidence_id": "E1"}],
        }
        data.update(overrides)
        return data

    def test_valid_finding(self):
        f = validate_finding(self._base())
        self.assertEqual(f.finding_id, "F1")
        self.assertEqual(len(f.evidence_references), 1)

    def test_invalid_finding_type(self):
        with self.assertRaises(KernelValidationError):
            validate_finding(self._base(finding_type="made_up_type"))

    def test_missing_required_field(self):
        with self.assertRaises(KernelValidationError):
            validate_finding(self._base(title=""))

    def test_optional_numeric_none_ok(self):
        f = validate_finding(self._base(observed_value=None, confidence=None))
        self.assertIsNone(f.observed_value)

    def test_missing_numeric_not_coerced_from_bool(self):
        with self.assertRaises(KernelValidationError):
            validate_finding(self._base(observed_value=True))

    def test_evidence_requires_id(self):
        with self.assertRaises(KernelValidationError):
            validate_finding(self._base(evidence_references=[{"source": "x"}]))

    def test_dataclass_roundtrip(self):
        f = FindingEnvelope(
            finding_id="F2",
            finding_type="financial_metric",
            source_module="mid2_trust",
            company_id="SYS",
            title="Revenue Growth",
            description="copied",
            status="informational",
            observed_value=19.15,
            unit="percent",
            evidence_references=[EvidenceReference(evidence_id="SYS-FY2025-RevenueGrowth")],
        )
        validated = validate_finding(f)
        payload = validated.to_dict()
        self.assertEqual(payload["observed_value"], 19.15)
        self.assertNotIn("confidence", payload)


if __name__ == "__main__":
    unittest.main()
