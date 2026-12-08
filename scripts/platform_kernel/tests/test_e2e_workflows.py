"""Milestone 6 end-to-end workflow regression tests (Flask test client)."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from platform_kernel.adapters.ccai_peer import ccai_artefacts_available  # noqa: E402
from platform_kernel.adapters.cause_identification import (  # noqa: E402
    causes_artefacts_available,
)
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available  # noqa: E402


@unittest.skipUnless(
    mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Requires Mid-2 + Causes + CCAI artefacts",
)
class EndToEndWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app

        cls.client = app.test_client()

    def test_pages_ok(self):
        for path in ("/mid2", "/mid1", "/ccai", "/causes", "/dossier"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, path)

    def test_workflow_kohc(self):
        res = self.client.get("/api/dossier/KOHC")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["ok"])
        d = body["dossier"]
        self.assertEqual(d["module_execution"]["cause_identification"]["state"], "completed_with_findings")
        self.assertEqual(d["module_execution"]["ccai"]["state"], "completed_with_findings")
        self.assertEqual(d["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertGreater(
            len(d["sections"]["temporal_anomaly_findings"]["content"]["findings"]), 0
        )
        self.assertGreater(
            len(d["sections"]["cross_company_findings"]["content"]["findings"]), 0
        )
        self.assertGreater(
            d["sections"]["combined_findings_and_relationships"]["content"][
                "relationship_count"
            ],
            0,
        )
        self.assertTrue(d["sections"]["executive_summary"]["available"])
        # Distinct concepts
        self.assertNotEqual(
            d["sections"]["temporal_anomaly_findings"]["content"]["concept"],
            d["sections"]["cross_company_findings"]["content"]["concept"],
        )

    def test_workflow_sys_trust_only(self):
        res = self.client.get("/api/dossier/SYS")
        self.assertEqual(res.status_code, 200)
        d = res.get_json()["dossier"]
        self.assertEqual(d["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(d["module_execution"]["cause_identification"]["state"], "not_integrated")
        self.assertEqual(d["module_execution"]["ccai"]["state"], "not_integrated")
        self.assertFalse(d["sections"]["cross_company_findings"]["available"])
        self.assertEqual(d["sections"]["cross_company_findings"]["content"]["findings"], [])
        bullets = " ".join(d["sections"]["executive_summary"]["content"]["bullets"])
        self.assertIn("not_integrated", bullets)

    def test_unsupported_company(self):
        res = self.client.get("/api/dossier/NOTREALCO")
        self.assertEqual(res.status_code, 404)
        body = res.get_json()
        self.assertEqual(body["error"], "unknown_company")
        self.assertIn("not in the platform registry", body["message"])

    def test_invalid_report(self):
        res = self.client.get("/api/dossier/KOHC/reports/not_a_report")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.get_json()["error"], "unknown_report")

    def test_sys_cross_company_report_not_available(self):
        res = self.client.get("/api/dossier/SYS/reports/cross_company")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertFalse(body["available"])
        self.assertEqual(body["state"], "not_integrated")

    def test_dossier_determinism(self):
        a = self.client.get("/api/dossier/KOHC").get_json()["dossier"]
        b = self.client.get("/api/dossier/KOHC").get_json()["dossier"]
        self.assertEqual(
            sorted(f["finding_id"] for f in a["findings"]),
            sorted(f["finding_id"] for f in b["findings"]),
        )
        self.assertEqual(
            a["sections"]["combined_findings_and_relationships"]["content"][
                "relationship_count"
            ],
            b["sections"]["combined_findings_and_relationships"]["content"][
                "relationship_count"
            ],
        )

    def test_dossier_response_time_budget(self):
        # Practical local budget — not a formal SLA.
        t0 = time.perf_counter()
        res = self.client.get("/api/dossier/KOHC")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(res.status_code, 200)
        self.assertLess(elapsed_ms, 5000, f"KOHC dossier took {elapsed_ms:.0f}ms")


if __name__ == "__main__":
    unittest.main()
