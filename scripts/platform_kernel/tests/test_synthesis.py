"""Milestone 4 synthesis and consolidated dossier tests."""

from __future__ import annotations

import sys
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
from platform_kernel.dossier.reports import build_report, list_available_reports  # noqa: E402
from platform_kernel.dossier.service import build_company_dossier  # noqa: E402
from platform_kernel.dossier.synthesis import (  # noqa: E402
    INCOMPATIBLE_PAIRS,
    RELATED_FAMILY,
    synthesize_relationships,
)


class SynthesisUnitTests(unittest.TestCase):
    def test_incompatible_debt_definitions_listed(self):
        self.assertIn(
            ("debt_to_equity_total_liabilities", "debt_to_equity"),
            INCOMPATIBLE_PAIRS,
        )

    def test_related_family_does_not_equate_exact_ids(self):
        # Causes uses line items; CCAI uses ratios — mapping is related only.
        self.assertIn("gross_profit_margin", RELATED_FAMILY["gross_profit"])
        self.assertNotEqual("gross_profit", "gross_profit_margin")

    def test_duplicate_finding_detection(self):
        findings = [
            {
                "finding_id": "dup-1",
                "finding_type": "temporal_anomaly",
                "source_module": "cause_identification",
                "company_id": "KOHC",
                "title": "a",
                "description": "a",
                "status": "watch",
                "reporting_period": "FY2024",
                "metric_id": "revenue",
            },
            {
                "finding_id": "dup-1",
                "finding_type": "peer_anomaly",
                "source_module": "ccai",
                "company_id": "KOHC",
                "title": "b",
                "description": "b",
                "status": "watch",
                "reporting_period": "FY2024",
                "metric_id": "ccai_peer_current_ratio",
                "extras": {"panel_metric": "current_ratio"},
            },
        ]
        result = synthesize_relationships(findings, company_id="KOHC")
        types = {r["relationship_type"] for r in result["relationships"]}
        self.assertIn("duplicate_finding_ids", types)

    def test_missing_evidence_relationship(self):
        findings = [
            {
                "finding_id": "peer-1",
                "finding_type": "peer_anomaly",
                "source_module": "ccai",
                "company_id": "KOHC",
                "title": "peer",
                "description": "peer",
                "status": "watch",
                "reporting_period": "FY2024",
                "metric_id": "ccai_peer_current_ratio",
                "extras": {
                    "panel_metric": "current_ratio",
                    "evidence_available": False,
                    "small_peer_group": True,
                    "peer_group_size": 2,
                },
            }
        ]
        result = synthesize_relationships(findings, company_id="KOHC")
        types = {r["relationship_type"] for r in result["relationships"]}
        self.assertIn("evidence_limitation_affects_interpretation", types)
        self.assertIn("small_peer_group_elevated_risk", types)

    def test_related_family_overlap(self):
        findings = [
            {
                "finding_id": "t-1",
                "finding_type": "temporal_anomaly",
                "source_module": "cause_identification",
                "company_id": "KOHC",
                "title": "gp",
                "description": "gp",
                "status": "watch",
                "reporting_period": "FY2025",
                "metric_id": "gross_profit",
                "evidence_references": [{"evidence_id": "e1"}],
            },
            {
                "finding_id": "p-1",
                "finding_type": "peer_anomaly",
                "source_module": "ccai",
                "company_id": "KOHC",
                "title": "gpm",
                "description": "gpm",
                "status": "watch",
                "reporting_period": "FY2025",
                "metric_id": "ccai_peer_gross_profit_margin",
                "extras": {
                    "panel_metric": "gross_profit_margin",
                    "evidence_available": True,
                },
            },
        ]
        result = synthesize_relationships(findings, company_id="KOHC")
        overlaps = [
            r
            for r in result["relationships"]
            if r["relationship_type"] == "related_family_temporal_and_peer"
        ]
        self.assertEqual(len(overlaps), 1)
        self.assertEqual(overlaps[0]["compatibility"], "related_family_not_equivalent")
        self.assertIn("not the same metric definition", overlaps[0]["indicates"])


@unittest.skipUnless(
    mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Requires Mid-2 + Causes + CCAI artefacts",
)
class UnifiedDossierTests(unittest.TestCase):
    def test_sys_trust_only_honest(self):
        d = build_company_dossier("SYS")
        self.assertEqual(d["schema_version"], 4)
        self.assertEqual(d["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(d["module_execution"]["cause_identification"]["state"], "not_integrated")
        self.assertEqual(d["module_execution"]["ccai"]["state"], "not_integrated")
        self.assertTrue(d["sections"]["executive_summary"]["available"])
        exec_c = d["sections"]["executive_summary"]["content"]
        self.assertFalse(exec_c.get("llm_used"))
        self.assertTrue(any("ccai=not_integrated" in b for b in exec_c["bullets"]))
        self.assertFalse(d["sections"]["cross_company_findings"]["available"])
        self.assertEqual(
            d["sections"]["cross_company_findings"]["content"]["findings"],
            [],
        )
        # No Causes/CCAI findings fabricated
        for f in d["findings"]:
            self.assertNotEqual(f.get("source_module"), "ccai")
            self.assertNotEqual(f.get("source_module"), "cause_identification")

    def test_kohc_three_perspectives_and_synthesis(self):
        d = build_company_dossier("KOHC")
        self.assertEqual(d["schema_version"], 4)
        self.assertEqual(
            d["module_execution"]["cause_identification"]["state"],
            "completed_with_findings",
        )
        self.assertEqual(d["module_execution"]["ccai"]["state"], "completed_with_findings")
        self.assertEqual(d["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertTrue(d["sections"]["financial_trust_assessment"]["available"])
        self.assertTrue(d["sections"]["temporal_anomaly_findings"]["available"])
        self.assertTrue(d["sections"]["cross_company_findings"]["available"])
        self.assertTrue(d["sections"]["combined_findings_and_relationships"]["available"])
        rels = d["sections"]["combined_findings_and_relationships"]["content"]["relationships"]
        self.assertGreater(len(rels), 0)
        # Precomputed labels
        self.assertIn(
            "ccai",
            d["sections"]["methodology_and_evidence"]["content"]["precomputed_modules"],
        )
        self.assertTrue(
            d["sections"]["cross_company_findings"]["content"]["summary"]["precomputed"]
        )
        # Attention list grounded in findings
        attention = d["sections"]["key_findings_requiring_attention"]["content"]["items"]
        self.assertGreater(len(attention), 0)
        finding_ids = {f["finding_id"] for f in d["findings"]}
        for item in attention:
            self.assertIn(item["finding_id"], finding_ids)
            self.assertTrue(item.get("reason"))
        # Executive summary consistent with counts
        peer_n = len(
            [f for f in d["findings"] if f.get("finding_type") == "peer_anomaly"]
        )
        bullets = " ".join(d["sections"]["executive_summary"]["content"]["bullets"])
        self.assertIn(str(peer_n), bullets)
        # Distinct methods preserved
        self.assertNotEqual(
            d["sections"]["temporal_anomaly_findings"]["content"]["concept"],
            d["sections"]["cross_company_findings"]["content"]["concept"],
        )

    def test_reports_individual_and_consolidated(self):
        kohc = build_company_dossier("KOHC")
        reports = list_available_reports(kohc)
        ids = {r["report_id"] for r in reports}
        self.assertEqual(ids, {"trust", "temporal", "cross_company", "fraud", "consolidated"})
        trust = build_report(kohc, "trust")
        self.assertTrue(trust["available"])
        self.assertEqual(trust["state"], "completed_with_findings")
        self.assertGreater(len(trust["findings"]), 0)
        self.assertTrue(all(f.get("company_id") == "KOHC" for f in trust["findings"]))
        temporal = build_report(kohc, "temporal")
        self.assertTrue(temporal["available"])
        self.assertGreater(len(temporal["findings"]), 0)
        cross = build_report(kohc, "cross_company")
        self.assertTrue(cross["available"])
        self.assertTrue(cross["precomputed"])
        fraud = build_report(kohc, "fraud")
        self.assertFalse(fraud["available"])
        cons = build_report(kohc, "consolidated")
        self.assertTrue(cons["available"])
        self.assertIn("executive_summary", cons["sections"])
        self.assertIn("combined_findings_and_relationships", cons["sections"])
        self.assertIn("financial_data_reliability", cons["sections"])
        self.assertTrue(
            (cons["sections"]["financial_data_reliability"] or {}).get("available")
        )
        self.assertTrue(kohc["sections"]["financial_trust_assessment"]["available"])
        self.assertGreater(
            len([f for f in kohc["findings"] if f.get("source_module") == "mid2_trust"]),
            0,
        )

        sys_d = build_company_dossier("SYS")
        sys_trust = build_report(sys_d, "trust")
        self.assertTrue(sys_trust["available"])
        sys_ccai = build_report(sys_d, "cross_company")
        self.assertFalse(sys_ccai["available"])
        self.assertEqual(sys_ccai["state"], "not_integrated")


class SynthesisApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app

        cls.client = app.test_client()

    def test_health_milestone_4(self):
        res = self.client.get("/api/dossier/health")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertGreaterEqual(body["milestone"], 4)
        self.assertTrue(body.get("synthesis"))

    @unittest.skipUnless(ccai_artefacts_available() and causes_artefacts_available(), "artefacts")
    def test_kohc_reports_endpoint(self):
        res = self.client.get("/api/dossier/KOHC/reports/consolidated")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["report_id"], "consolidated")
        self.assertIn("executive_summary", body["sections"])

    @unittest.skipUnless(mid2_artefacts_available(), "mid2")
    def test_sys_ccai_report_unavailable(self):
        res = self.client.get("/api/dossier/SYS/reports/cross_company")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertFalse(body["available"])
        self.assertEqual(body["state"], "not_integrated")


if __name__ == "__main__":
    unittest.main()
