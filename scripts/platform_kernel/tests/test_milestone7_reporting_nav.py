"""Milestone 7 tests — reporting architecture clarity, navigation, and coverage honesty."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from cause_identification.phase7.freeze_verification import (  # noqa: E402
    directory_fingerprint,
    verify_prior_phases,
)
from cause_identification.phase7.paths import (  # noqa: E402
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
    PHASE5_DERIVED,
    PHASE6_DERIVED,
)
from platform_kernel.reporting_nav import (  # noqa: E402
    build_context,
    causes_coverage,
    ccai_coverage,
    dossier_coverage,
    mid1_coverage,
    mid2_coverage,
)


class Milestone7NavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from app import app

        cls.client = app.test_client()

    def test_main_navigation_and_dashboard_primary_entry(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for label in (
            "Dashboard",
            "Company Intelligence",
            "Research Reports",
            "Fraud Investigation",
        ):
            self.assertIn(label, html)
        self.assertIn('href="/dossier"', html)
        self.assertIn('href="/research"', html)
        self.assertIn("Financial Intelligence Dossier", html)
        self.assertIn("primary", html.lower())
        # Legacy POC must not be presented as a user-facing analytical feature link
        self.assertNotIn('href="/poc"', html)
        self.assertNotIn("generate_poc", html)

    def test_reporting_stylesheet_served(self) -> None:
        with self.client.get("/static/reporting.css") as res:
            self.assertEqual(res.status_code, 200)
            body = res.get_data(as_text=True)
            self.assertTrue(body)

    def test_research_and_fraud_pages(self) -> None:
        research = self.client.get("/research")
        self.assertEqual(research.status_code, 200)
        r_html = research.get_data(as_text=True)
        self.assertIn("Reference report", r_html)
        self.assertIn("Experimental report", r_html)
        self.assertIn("Individual report", r_html)
        self.assertIn("AAPL, MSFT, GOOGL only", r_html)
        # Mid-2 is no longer SYS-only; the page now describes registry-driven coverage.
        self.assertIn("Mid-2 eligibility registry", r_html)
        self.assertIn("pre-generated gold report retrieved from disk", r_html)

        fraud = self.client.get("/fraud")
        self.assertEqual(fraud.status_code, 200)
        self.assertIn("Fraud Investigation", fraud.get_data(as_text=True))

    def test_primary_nav_consistent_across_surfaces(self) -> None:
        for path in ("/", "/dossier", "/research", "/fraud", "/mid1", "/mid2", "/causes", "/ccai"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, path)
            html = res.get_data(as_text=True)
            self.assertIn("finsight-product-nav", html, path)
            self.assertIn('href="/dossier"', html, path)
            self.assertIn('href="/research"', html, path)

    def test_mid1_supported_company_behaviour(self) -> None:
        companies_res = self.client.get("/api/mid1/companies")
        self.assertEqual(companies_res.status_code, 200)
        body = companies_res.get_json()
        self.assertEqual(body["report_type"], "experimental_report")
        self.assertEqual(body["supported_companies"], ["AAPL", "MSFT", "GOOGL"])

        data_res = self.client.get("/api/mid1/companies/AAPL/data?source=sample")
        self.assertEqual(data_res.status_code, 200)
        gen_res = self.client.post(
            "/api/mid1/companies/AAPL/generate",
            json={"source": "sample", "period": "FY2024", "use_llm": False},
        )
        self.assertEqual(gen_res.status_code, 200)
        self.assertEqual(gen_res.get_json()["ticker"], "AAPL")

    def test_mid1_unsupported_company_behaviour(self) -> None:
        for ticker in ("KOHC", "SYS"):
            res = self.client.get(f"/api/mid1/companies/{ticker}/data?source=sample")
            self.assertEqual(res.status_code, 422)
            body = res.get_json()
            self.assertEqual(body["code"], "unsupported_company")
            self.assertEqual(body["supported_companies"], ["AAPL", "MSFT", "GOOGL"])
            self.assertIn("experimental", body["error"].lower())
            self.assertIn("AAPL, MSFT, GOOGL", body["error"])
            self.assertIn("Not a general PSX", body["error"].replace("not a general PSX", "Not a general PSX"))
            self.assertEqual(body["dossier_href"], f"/dossier?company={ticker}")

            gen_res = self.client.post(
                f"/api/mid1/companies/{ticker}/generate",
                json={"source": "sample", "period": "FY2025", "use_llm": False},
            )
            self.assertEqual(gen_res.status_code, 422)
            self.assertEqual(gen_res.get_json()["code"], "unsupported_company")

        page = self.client.get("/mid1?company=KOHC")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn("KOHC is not supported by Mid-1", html)
        self.assertIn("/dossier?company=KOHC", html)

    def test_mid2_sys_coverage_and_pre_generated_status(self) -> None:
        status_res = self.client.get("/api/mid2/status")
        self.assertEqual(status_res.status_code, 200)
        s = status_res.get_json()
        self.assertEqual(s["report_type"], "reference_report")
        self.assertEqual(s["company_id"], "SYS")
        self.assertEqual(s["supported_periods"], ["FY2024", "FY2025"])
        self.assertEqual(s["generation_status"], "pre_generated_on_disk")
        self.assertFalse(s["live_generation"])

        # Mid-2 now covers every eligible company-year in the eligibility registry; SYS FY2025
        # stays the curated reference retrieved from disk. The old "SYS only" wording was
        # outdated and is no longer rendered.
        page = self.client.get("/mid2")
        html = page.get_data(as_text=True)
        self.assertIn("curated reference report, retrieved from disk", html)
        self.assertIn("eligibility registry", html)
        self.assertNotIn("Systems Limited (SYS) only", html)

        # NRL has no eligible report-year in the registry.
        bad_co = self.client.get("/mid2?company=NRL")
        self.assertEqual(bad_co.status_code, 200)
        self.assertIn("NRL is not covered", bad_co.get_data(as_text=True))

        bad_p = self.client.get("/mid2?company=SYS&period=FY2021")
        self.assertEqual(bad_p.status_code, 200)
        self.assertIn("SYS FY2021 is not covered", bad_p.get_data(as_text=True))

    def test_dossier_module_availability_and_no_fake_zero_findings(self) -> None:
        kohc = self.client.get("/api/dossier/KOHC").get_json()["dossier"]
        self.assertEqual(kohc["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(kohc["module_execution"]["enterprise_fraud"]["state"], "not_integrated")
        self.assertEqual(kohc["module_execution"]["cause_identification"]["state"], "completed_with_findings")
        self.assertEqual(kohc["module_execution"]["ccai"]["state"], "completed_with_findings")

        sys_d = self.client.get("/api/dossier/SYS").get_json()["dossier"]
        self.assertEqual(sys_d["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(sys_d["module_execution"]["cause_identification"]["state"], "not_integrated")
        self.assertEqual(sys_d["module_execution"]["ccai"]["state"], "not_integrated")

    def test_company_and_period_validation_and_context_preservation(self) -> None:
        # Default behaviour when no parameters supplied
        default_ctx = self.client.get("/api/navigation/context").get_json()
        self.assertTrue(default_ctx["ok"])
        self.assertFalse(default_ctx["company"]["supplied"])
        self.assertEqual(default_ctx["modules"]["dossier"]["href"], "/dossier")

        # Valid KOHC + FY2025 preserves context across supported modules
        ctx = self.client.get("/api/navigation/context?company=kohc&period=fy2025").get_json()
        self.assertTrue(ctx["company"]["ok"])
        self.assertEqual(ctx["company"]["company_id"], "KOHC")
        self.assertTrue(ctx["period"]["ok"])
        self.assertEqual(ctx["period"]["period"], "FY2025")
        self.assertEqual(ctx["modules"]["dossier"]["href"], "/dossier?company=KOHC&period=FY2025")
        self.assertTrue(ctx["modules"]["causes"]["supported"])
        self.assertEqual(ctx["modules"]["causes"]["href"], "/causes/company/KOHC?period=FY2025")
        self.assertTrue(ctx["modules"]["ccai"]["supported"])
        self.assertEqual(ctx["modules"]["ccai"]["href"], "/ccai/companies/KOHC?period=FY2025")
        # KOHC FY2025 is eligible in the Mid-2 registry; Mid-1 must not pretend to support it.
        self.assertTrue(ctx["modules"]["mid2"]["supported"])
        self.assertEqual(ctx["modules"]["mid2"]["href"], "/mid2?company=KOHC&period=FY2025")
        nrl = self.client.get("/api/navigation/context?company=NRL&period=FY2025").get_json()
        if nrl["company"]["ok"]:
            self.assertFalse(nrl["modules"]["mid2"]["supported"])
            self.assertEqual(nrl["modules"]["mid2"]["href"], "/mid2")
        self.assertFalse(ctx["modules"]["mid1"]["supported"])
        self.assertEqual(ctx["modules"]["mid1"]["href"], "/mid1")

        # Valid SYS + FY2025 preserves context for Dossier & Mid-2, marks Causes/CCAI unavailable
        sys_ctx = self.client.get("/api/navigation/context?company=SYS&period=FY2025").get_json()
        self.assertTrue(sys_ctx["modules"]["dossier"]["supported"])
        self.assertTrue(sys_ctx["modules"]["mid2"]["supported"])
        self.assertEqual(sys_ctx["modules"]["mid2"]["href"], "/mid2?company=SYS&period=FY2025")
        self.assertFalse(sys_ctx["modules"]["causes"]["supported"])
        self.assertEqual(sys_ctx["modules"]["causes"]["href"], "/causes")
        self.assertFalse(sys_ctx["modules"]["ccai"]["supported"])
        self.assertEqual(sys_ctx["modules"]["ccai"]["href"], "/ccai")

        # Actual module coverage check: NCL Causes covers FY2025 only (not FY2024)
        ncl_2024 = build_context("NCL", "FY2024")
        self.assertTrue(ncl_2024["modules"]["dossier"]["supported"])
        self.assertTrue(ncl_2024["modules"]["ccai"]["supported"])
        self.assertFalse(ncl_2024["modules"]["causes"]["supported"])
        self.assertEqual(ncl_2024["modules"]["causes"]["href"], "/causes/company/NCL")
        self.assertIn("FY2025", ncl_2024["modules"]["causes"]["message"])

        # Unknown company rejected cleanly
        bad_co = self.client.get("/api/navigation/context?company=NOTREAL").get_json()
        self.assertFalse(bad_co["company"]["ok"])
        self.assertFalse(bad_co["modules"]["dossier"]["supported"])

        # Invalid period rejected cleanly on dossier API
        bad_p = self.client.get("/api/dossier/KOHC?period=FY2099")
        self.assertEqual(bad_p.status_code, 422)
        self.assertEqual(bad_p.get_json()["error"], "unsupported_period")

        bad_sys_p = self.client.get("/api/dossier/SYS?period=FY2021")
        self.assertEqual(bad_sys_p.status_code, 422)
        self.assertEqual(bad_sys_p.get_json()["error"], "unsupported_period")

    def test_no_accidental_invocation_of_frozen_pipelines(self) -> None:
        before = {
            "p1": directory_fingerprint(PHASE1_DERIVED),
            "p2": directory_fingerprint(PHASE2_DERIVED),
            "p3": directory_fingerprint(PHASE3_DERIVED),
            "p4": directory_fingerprint(PHASE4_DERIVED),
            "p5": directory_fingerprint(PHASE5_DERIVED),
            "p6": directory_fingerprint(PHASE6_DERIVED),
        }
        with mock.patch("subprocess.run", side_effect=AssertionError("Must not run subprocess")):
            self.client.get("/")
            self.client.get("/research")
            self.client.get("/dossier?company=KOHC&period=FY2025")
            self.client.get("/api/navigation/context?company=KOHC&period=FY2025")
            self.client.get("/api/dossier/KOHC?period=FY2025")
            self.client.get("/mid2")
        verify_prior_phases()
        after = {
            "p1": directory_fingerprint(PHASE1_DERIVED),
            "p2": directory_fingerprint(PHASE2_DERIVED),
            "p3": directory_fingerprint(PHASE3_DERIVED),
            "p4": directory_fingerprint(PHASE4_DERIVED),
            "p5": directory_fingerprint(PHASE5_DERIVED),
            "p6": directory_fingerprint(PHASE6_DERIVED),
        }
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
