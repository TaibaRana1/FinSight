"""Generalized Mid-2 Trust adapter: SYS regression + KOHC triad company."""

from __future__ import annotations

import unittest

from platform_kernel.adapters.mid2_sys_trust import (
    adapt_mid2_sys_trust,
    adapt_mid2_trust,
    default_trust_period,
    list_available_trust_periods,
    mid2_artefacts_available,
    mid2_artefacts_available_for,
    resolve_mid2_artefact_paths,
)
from platform_kernel.dossier.service import build_company_dossier, dossier_catalog
from platform_kernel.validation import validate_finding


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
class SysTrustRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapted = adapt_mid2_sys_trust(
            company_id="SYS", created_at="2026-12-07T00:00:00+00:00"
        )

    def test_sys_finding_count_unchanged(self):
        self.assertEqual(len(self.adapted["findings"]), 33)

    def test_sys_support_rates_unchanged(self):
        ind = self.adapted["summaries"]["independent"]
        gen = self.adapted["summaries"]["generation"]
        self.assertEqual(ind["total_claims"], 17)
        self.assertEqual(ind["supported"], 17)
        self.assertEqual(ind["claim_support_rate"], 100.0)
        self.assertEqual(gen["claim_support_rate"], 100.0)

    def test_sys_legacy_gold_paths(self):
        paths = resolve_mid2_artefact_paths("SYS", "FY2025")
        self.assertIn("metrics/SYS_metrics.json", str(paths["metrics"]).replace("\\", "/"))
        self.assertTrue(self.adapted["provenance"].get("legacy_sys_gold"))


@unittest.skipUnless(
    mid2_artefacts_available_for("KOHC", "FY2025"),
    "KOHC FY2025 Mid-2 company artefacts missing",
)
class KohcTrustAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapted = adapt_mid2_trust(
            company_id="KOHC",
            period="FY2025",
            created_at="2026-12-07T00:00:00+00:00",
        )

    def test_company_and_period_identity(self):
        self.assertEqual(self.adapted["company"]["company_id"], "KOHC")
        self.assertEqual(self.adapted["reporting_period"], "FY2025")
        for row in self.adapted["findings"]:
            self.assertEqual(row["company_id"], "KOHC")
            validate_finding(row)

    def test_paths_use_companies_tree(self):
        artefacts = self.adapted["provenance"]["artefacts"]
        self.assertIn("companies/KOHC/FY2025", artefacts["metrics"].replace("\\", "/"))
        self.assertFalse(self.adapted["provenance"].get("legacy_sys_gold"))

    def test_basis_preserved_separate(self):
        self.assertEqual(self.adapted["summaries"]["basis"], "separate")
        self.assertIn("separate", " ".join(self.adapted["findings"][0].get("limitations") or []))

    def test_missing_metric_values_not_zeroed(self):
        for f in self.adapted["findings"]:
            if f["finding_type"] == "financial_metric":
                self.assertIsNotNone(f.get("observed_value"))

    def test_coverage_diagnostics_visible(self):
        ind = self.adapted["summaries"]["independent"]
        self.assertEqual(ind["claim_support_rate"], 100.0)
        # Coverage ≠ invent agreement: PDF coverage fields are surfaced when present.
        self.assertIn("independent_pdf_supported", ind)
        self.assertEqual(ind["independent_pdf_supported"], 15)
        self.assertEqual(ind["limited_independence_supported"], 2)

    def test_multiple_periods_listed(self):
        periods = list_available_trust_periods("KOHC")
        self.assertIn("FY2025", periods)
        self.assertGreaterEqual(len(periods), 2)
        self.assertEqual(default_trust_period("KOHC"), "FY2025")

    def test_fy2024_bundle_loads(self):
        if not mid2_artefacts_available_for("KOHC", "FY2024"):
            self.skipTest("KOHC FY2024 artefacts missing")
        adapted = adapt_mid2_trust(company_id="KOHC", period="FY2024")
        self.assertEqual(adapted["reporting_period"], "FY2024")
        self.assertEqual(adapted["company"]["company_id"], "KOHC")
        self.assertGreater(len(adapted["findings"]), 0)


@unittest.skipUnless(
    mid2_artefacts_available_for("KOHC", "FY2025") and mid2_artefacts_available(),
    "Need SYS gold + KOHC FY2025 artefacts",
)
class KohcTriadDossierTests(unittest.TestCase):
    def test_dossier_triad_completed(self):
        dossier = build_company_dossier("KOHC")
        modules = dossier["module_execution"]
        self.assertEqual(modules["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(modules["cause_identification"]["state"], "completed_with_findings")
        self.assertEqual(modules["ccai"]["state"], "completed_with_findings")
        self.assertEqual(modules["enterprise_fraud"]["state"], "not_integrated")
        self.assertGreater(modules["mid2_trust"]["finding_count"], 0)
        self.assertGreater(modules["cause_identification"]["finding_count"], 0)
        self.assertGreater(modules["ccai"]["finding_count"], 0)

        trust_findings = [
            f for f in dossier["findings"] if f.get("source_module") == "mid2_trust"
        ]
        self.assertTrue(all(f.get("company_id") == "KOHC" for f in trust_findings))
        self.assertTrue(
            any(f.get("reporting_period") == "FY2025" for f in trust_findings)
        )

    def test_trust_report_projection_available(self):
        from platform_kernel.dossier.reports import list_available_reports, build_report

        dossier = build_company_dossier("KOHC")
        available = {r["report_id"]: r for r in list_available_reports(dossier)}
        self.assertTrue(available["trust"]["available"])
        self.assertTrue(available["temporal"]["available"])
        self.assertTrue(available["cross_company"]["available"])
        self.assertTrue(available["consolidated"]["available"])
        trust_report = build_report(dossier, "trust")
        self.assertEqual(trust_report["report_id"], "trust")
        self.assertTrue(trust_report.get("available") or trust_report.get("sections") or trust_report.get("findings") is not None)

    def test_catalog_marks_kohc_trust(self):
        catalog = dossier_catalog()
        row = next(c for c in catalog["companies"] if c["company_id"] == "KOHC")
        self.assertTrue(row["mid2_trust_available"])
        self.assertEqual(row["mid2_trust_period"], "FY2025")
        self.assertTrue(row["lanes"].get("mid2_trust"))


class UnsupportedTrustHandlingTests(unittest.TestCase):
    def test_unknown_company_rejected_by_registry(self):
        with self.assertRaises(Exception):
            adapt_mid2_trust(company_id="NOTAREALCO", period="FY2025")

    def test_invalid_period_rejected(self):
        with self.assertRaises(ValueError):
            adapt_mid2_trust(company_id="SYS", period="Q1-2025")


if __name__ == "__main__":
    unittest.main()
