"""SYS Mid-2 Trust adapter tests against gold artefacts."""

from __future__ import annotations

import unittest

from platform_kernel.adapters.mid2_sys_trust import (
    adapt_mid2_sys_trust,
    mid2_artefacts_available,
)
from platform_kernel.validation import validate_finding


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
class Mid2AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapted = adapt_mid2_sys_trust(company_id="SYS", created_at="2026-12-07T00:00:00+00:00")

    def test_company_mapping(self):
        self.assertEqual(self.adapted["company"]["company_id"], "SYS")
        self.assertEqual(self.adapted["company"]["display_name"], "Systems Limited")

    def test_findings_validate(self):
        for row in self.adapted["findings"]:
            validate_finding(row)

    def test_trust_summaries_present(self):
        types = {f["finding_type"] for f in self.adapted["findings"]}
        self.assertIn("financial_trust_summary", types)
        self.assertIn("claim_verification", types)
        self.assertIn("financial_metric", types)
        regimes = {
            f.get("score_regime")
            for f in self.adapted["findings"]
            if f["finding_type"] == "financial_trust_summary"
        }
        self.assertIn("claim_support_mid2_independent", regimes)
        self.assertIn("claim_support_mid2_generation", regimes)

    def test_evidence_preserved_on_claims(self):
        claims = [f for f in self.adapted["findings"] if f["finding_type"] == "claim_verification"]
        self.assertGreaterEqual(len(claims), 1)
        with_refs = [c for c in claims if c.get("evidence_references")]
        self.assertGreaterEqual(len(with_refs), 1)

    def test_no_fraud_or_peer_finding_types(self):
        banned = {"peer_anomaly", "temporal_anomaly", "fraud_investigation_lead", "transaction_anomaly"}
        types = {f["finding_type"] for f in self.adapted["findings"]}
        self.assertTrue(types.isdisjoint(banned))

    def test_debt_to_equity_not_recalculated_from_wrong_definition(self):
        metrics = [
            f
            for f in self.adapted["findings"]
            if f.get("finding_type") == "financial_metric"
            and (f.get("extras") or {}).get("mid2_metric_key") == "DebtToEquity"
            and f.get("reporting_period") == "FY2025"
        ]
        self.assertEqual(len(metrics), 1)
        # Gold rounded value from Mid-2 SYS_metrics.json
        self.assertAlmostEqual(float(metrics[0]["observed_value"]), 0.55, places=2)
        self.assertIn("TotalLiabilities/TotalEquity", " ".join(metrics[0].get("limitations") or []) + metrics[0]["description"] + str(metrics[0].get("extras")))

    def test_zero_not_invented_for_missing_metric_values(self):
        # Adapter skips payloads without numeric value; ensure no fabricated 0 metrics with empty formula.
        for f in self.adapted["findings"]:
            if f["finding_type"] == "financial_metric":
                self.assertIsNotNone(f.get("observed_value"))

    def test_independent_summary_matches_gold_support_rate(self):
        ind = self.adapted["summaries"]["independent"]
        self.assertEqual(ind["total_claims"], 17)
        self.assertEqual(ind["supported"], 17)
        self.assertEqual(ind["claim_support_rate"], 100.0)


if __name__ == "__main__":
    unittest.main()
