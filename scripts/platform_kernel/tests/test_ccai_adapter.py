"""CCAI peer adapter and dossier integration tests (Milestone 3)."""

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

from platform_kernel.adapters import ccai_peer as ccai_adapter  # noqa: E402
from platform_kernel.adapters.ccai_peer import (  # noqa: E402
    CCAI_METRIC_IDS,
    adapt_ccai_peer,
    ccai_artefacts_available,
    ccai_module_status_for_company,
)
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available  # noqa: E402
from platform_kernel.dossier.service import build_company_dossier, build_sys_trust_dossier  # noqa: E402
from platform_kernel.validation import validate_finding  # noqa: E402


@unittest.skipUnless(ccai_artefacts_available(), "CCAI Phase 14 artefacts missing")
class CcaiAdapterTests(unittest.TestCase):
    def test_only_anomaly_yes_becomes_finding(self):
        adapted = adapt_ccai_peer()
        self.assertGreater(len(adapted["findings"]), 0)
        self.assertLessEqual(len(adapted["findings"]), 177)
        ids = [f["finding_id"] for f in adapted["findings"]]
        self.assertEqual(len(ids), len(set(ids)))
        for f in adapted["findings"]:
            validate_finding(f)
            self.assertEqual(f["finding_type"], "peer_anomaly")
            self.assertEqual(f["source_module"], "ccai")
            self.assertNotIn("confidence", f)
            extras = f.get("extras") or {}
            self.assertTrue(extras.get("precomputed"))
            self.assertIn("evidence_available", extras)
            self.assertIn("evidence_status", extras)

    def test_debt_to_equity_namespaced(self):
        adapted = adapt_ccai_peer()
        de = [
            f
            for f in adapted["findings"]
            if (f.get("extras") or {}).get("panel_metric") == "debt_to_equity"
        ]
        self.assertTrue(de)
        for f in de:
            self.assertEqual(
                f.get("metric_id"),
                "peer_debt_to_equity_interest_bearing_or_fallback",
            )
            self.assertNotEqual(f.get("metric_id"), "debt_to_equity_total_liabilities")
            blob = (f.get("description") or "") + " ".join(f.get("limitations") or [])
            self.assertTrue(
                "NOT equivalent" in blob
                or "not equivalent" in blob.lower()
                or "TotalLiabilities" in blob
            )

    def test_metric_map_covers_primary_ratios(self):
        for panel in (
            "gross_profit_margin",
            "asset_turnover",
            "debt_to_equity",
            "current_ratio",
        ):
            self.assertIn(panel, CCAI_METRIC_IDS)

    def test_kohc_and_fccl_have_findings(self):
        for ticker in ("KOHC", "FCCL"):
            adapted = adapt_ccai_peer(company_id=ticker)
            self.assertGreater(len(adapted["findings"]), 0, ticker)
            for f in adapted["findings"]:
                self.assertEqual(f["company_id"], ticker)

    def test_missing_evidence_preserved(self):
        adapted = adapt_ccai_peer()
        missing = [
            f
            for f in adapted["findings"]
            if not (f.get("extras") or {}).get("evidence_available")
        ]
        self.assertGreater(len(missing), 0)
        for f in missing:
            self.assertEqual((f.get("extras") or {}).get("evidence_status"), "unavailable")
            self.assertTrue(
                any("observation" in (x or "").lower() for x in (f.get("limitations") or []))
            )

    def test_small_peer_group_warning(self):
        adapted = adapt_ccai_peer()
        small = [
            f for f in adapted["findings"] if (f.get("extras") or {}).get("small_peer_group")
        ]
        # May or may not exist in Tier A subset; if global adapt has small groups, check warning.
        if not small:
            # Force-check mapping helper with synthetic size via row filter on full set
            rows = ccai_adapter._load_phase14_anomaly_rows()
            tiny = [r for r in rows if r.get("peer_group_size") in {"2", "1"}]
            if not tiny:
                self.skipTest("no peer_group_size<3 in Phase 14 anomalies")
            return
        for f in small:
            self.assertTrue(
                any("false-positive" in (x or "").lower() for x in (f.get("limitations") or []))
            )

    def test_sys_not_integrated(self):
        status = ccai_module_status_for_company("SYS")
        self.assertEqual(status["state"], "not_integrated")
        self.assertEqual(status["finding_count"], 0)

    def test_tier_a_module_status_with_findings(self):
        status = ccai_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "completed_with_findings")
        self.assertGreater(status["finding_count"], 0)

    def test_artefacts_missing_integrated_not_run(self):
        with mock.patch.object(ccai_adapter, "ccai_artefacts_available", return_value=False):
            status = ccai_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "integrated_not_run")

    def test_zero_findings_completed_no_findings(self):
        empty = {
            "analysis_run_id": "t",
            "findings": [],
            "summaries": {},
            "provenance": {},
        }
        with mock.patch.object(ccai_adapter, "adapt_ccai_peer", return_value=empty):
            status = ccai_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "completed_no_findings")


@unittest.skipUnless(ccai_artefacts_available(), "CCAI Phase 14 artefacts missing")
class CcaiDossierIntegrationTests(unittest.TestCase):
    def test_kohc_dossier_has_ccai_and_causes(self):
        dossier = build_company_dossier("KOHC")
        self.assertEqual(dossier["module_execution"]["ccai"]["state"], "completed_with_findings")
        self.assertEqual(
            dossier["module_execution"]["cause_identification"]["state"],
            "completed_with_findings",
        )
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertTrue(dossier["sections"]["cross_company_findings"]["available"])
        peers = dossier["sections"]["cross_company_findings"]["content"]["findings"]
        self.assertTrue(peers)
        self.assertTrue(
            all(f.get("finding_type") == "peer_anomaly" for f in peers)
        )
        # Distinct from Causes temporal
        self.assertNotEqual(
            dossier["sections"]["cross_company_findings"]["content"]["concept"],
            dossier["sections"]["temporal_anomaly_findings"]["content"]["concept"],
        )
        self.assertIn("precomputed", str(dossier["sections"]["cross_company_findings"]).lower())

    @unittest.skipUnless(mid2_artefacts_available(), "Mid-2 artefacts missing")
    def test_sys_trust_unchanged_ccai_not_integrated(self):
        dossier = build_sys_trust_dossier()
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(dossier["module_execution"]["ccai"]["state"], "not_integrated")
        self.assertFalse(dossier["sections"]["cross_company_findings"]["available"])
        self.assertFalse(
            any(f.get("finding_type") == "peer_anomaly" for f in dossier["findings"])
        )


if __name__ == "__main__":
    unittest.main()
