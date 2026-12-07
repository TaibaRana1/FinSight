"""Dossier assembly and API tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available  # noqa: E402
from platform_kernel.dossier.assembler import assemble_dossier, validate_dossier  # noqa: E402
from platform_kernel.dossier.service import build_sys_trust_dossier  # noqa: E402
from platform_kernel.validation import KernelValidationError  # noqa: E402


class DossierAssemblyTests(unittest.TestCase):
    def test_empty_findings_dossier(self):
        dossier = assemble_dossier(company_id="SYS", findings=[], provenance={"note": "empty"})
        validate_dossier(dossier)
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_no_findings")
        self.assertEqual(dossier["module_execution"]["ccai"]["state"], "not_integrated")
        self.assertFalse(dossier["sections"]["cross_company_findings"]["available"])
        self.assertEqual(dossier["sections"]["cross_company_findings"]["content"]["findings"], [])

    def test_rejects_fabricated_cross_company_when_not_integrated(self):
        dossier = assemble_dossier(company_id="SYS", findings=[])
        dossier["sections"]["cross_company_findings"]["content"]["findings"] = [
            {"finding_id": "fake"}
        ]
        with self.assertRaises(KernelValidationError):
            validate_dossier(dossier)

    @unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
    def test_sys_trust_dossier_populated(self):
        dossier = build_sys_trust_dossier()
        validate_dossier(dossier)
        self.assertEqual(dossier["company"]["company_id"], "SYS")
        self.assertGreater(len(dossier["findings"]), 0)
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        # SYS is outside Tier A — Causes must not look "completed with zero findings".
        self.assertEqual(
            dossier["module_execution"]["cause_identification"]["state"],
            "not_integrated",
        )
        self.assertIn(
            "outside the current Tier A",
            dossier["module_execution"]["cause_identification"]["detail"],
        )
        self.assertEqual(dossier["module_execution"]["enterprise_fraud"]["state"], "not_integrated")
        self.assertTrue(dossier["sections"]["financial_trust_assessment"]["available"])
        self.assertTrue(dossier["sections"]["verification_findings"]["available"])
        self.assertTrue(dossier["sections"]["available_financial_metrics"]["available"])
        self.assertFalse(dossier["sections"]["temporal_anomaly_findings"]["available"])
        # Evidence traceability: at least one evidence id collected
        evidence = dossier["sections"]["methodology_and_evidence"]["content"]["evidence_index"]
        self.assertGreaterEqual(len(evidence), 1)

    @unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
    def test_json_serialisable(self):
        import json

        dossier = build_sys_trust_dossier()
        raw = json.dumps(dossier)
        self.assertIn("dossier_id", raw)
        self.assertIn("claim_support", raw.lower() + json.dumps(dossier["sections"]))


class DossierApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app

        cls.client = app.test_client()

    def test_health(self):
        res = self.client.get("/api/dossier/health")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["ok"])
        self.assertGreaterEqual(body["milestone"], 3)
        self.assertIn("causes_available", body)
        self.assertIn("ccai_available", body)

    def test_metrics_endpoint(self):
        res = self.client.get("/api/dossier/metrics")
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(res.get_json()["metrics"]), 1)

    def test_unknown_company(self):
        res = self.client.get("/api/dossier/NOTREAL")
        self.assertEqual(res.status_code, 404)

    @unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
    def test_sys_dossier_endpoint(self):
        res = self.client.get("/api/dossier/SYS")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["dossier"]["company"]["company_id"], "SYS")

    def test_dossier_page(self):
        res = self.client.get("/dossier")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Financial Intelligence Dossier", res.data)


if __name__ == "__main__":
    unittest.main()
