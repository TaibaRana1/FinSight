"""Focused dossier/adapter checks for Wave 2 Batch 1 Causes lane enablement."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase7.presentation_data_service import (  # noqa: E402
    get_service,
    reset_service,
)
from cause_identification.phase7.paths import (  # noqa: E402
    WAVE2_BATCH1_TRACKS,
    wave2_batch1_artefacts_available,
)
from platform_kernel.adapters.cause_identification import (  # noqa: E402
    adapt_cause_identification,
    causes_artefacts_available,
    causes_module_status_for_company,
)
from platform_kernel.dossier.service import build_company_dossier  # noqa: E402
from platform_kernel.identity import require_company  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
VALIDATION = (
    REPO_ROOT
    / "data"
    / "cause_identification"
    / "wave2"
    / "batch1_strong_eligible"
    / "validation"
    / "batch1_full_validation.json"
)


@unittest.skipUnless(wave2_batch1_artefacts_available(), "Wave 2 Batch 1 artefacts missing")
@unittest.skipUnless(causes_artefacts_available(), "Tier A Causes artefacts missing")
class Wave2Batch1CausesLaneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        reset_service()
        if VALIDATION.is_file():
            cls.validation = json.loads(VALIDATION.read_text(encoding="utf-8"))
        else:
            cls.validation = {"status": "UNKNOWN"}

    def test_validation_gate_passed(self) -> None:
        self.assertEqual(self.validation.get("status"), "PASS")

    def test_registry_lanes_enabled_for_batch1(self) -> None:
        for cid, basis in WAVE2_BATCH1_TRACKS.items():
            company = require_company(cid)
            self.assertTrue(company.lanes.get("cause_identification"), cid)
            self.assertTrue(company.lanes.get("mid2_trust"), cid)
            self.assertEqual(company.default_basis, basis, cid)

    def test_sys_still_not_integrated(self) -> None:
        company = require_company("SYS")
        self.assertFalse(company.lanes.get("cause_identification"))
        status = causes_module_status_for_company("SYS")
        self.assertEqual(status["state"], "not_integrated")

    def test_adapter_emits_findings_for_batch1(self) -> None:
        for cid in WAVE2_BATCH1_TRACKS:
            adapted = adapt_cause_identification(company_id=cid)
            self.assertGreaterEqual(adapted["summaries"]["cards_considered"], 1, cid)
            self.assertGreaterEqual(len(adapted["findings"]), 1, cid)
            for f in adapted["findings"]:
                self.assertEqual(f["company_id"], cid)
                self.assertEqual(f["source_module"], "cause_identification")
                self.assertIn(f["finding_type"], {"temporal_anomaly", "cause_identification"})

    def test_presentation_overlay_lists_batch1(self) -> None:
        service = get_service()
        tickers = {c["ticker"] for c in service.list_companies()}
        for cid in WAVE2_BATCH1_TRACKS:
            self.assertIn(cid, tickers)
        health = service.health()
        self.assertTrue(health.get("wave2_batch1_loaded"))

    def test_dossier_module_completed_with_findings(self) -> None:
        for cid in WAVE2_BATCH1_TRACKS:
            dossier = build_company_dossier(cid)
            causes = (dossier.get("module_execution") or {}).get("cause_identification") or {}
            self.assertEqual(causes.get("state"), "completed_with_findings", cid)
            self.assertGreater(causes.get("finding_count") or 0, 0, cid)


if __name__ == "__main__":
    unittest.main()
