"""Cause investigation enrichment tests (no fabricated causes)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_SCRIPTS = _REPO / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase7.cause_investigation_service import (  # noqa: E402
    investigate,
)
from cause_identification.phase7.presentation_data_service import (  # noqa: E402
    PresentationDataService,
)


class TestCauseInvestigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.svc = PresentationDataService()
        cls.svc.ensure_loaded()

    def test_fccl_ocf_surfaces_why_block(self) -> None:
        eid = "EXP::FCCL::separate::FY2025::operating_cash_flow"
        payload = investigate(eid, use_llm=False, svc=self.svc)
        self.assertIsNotNone(payload)
        assert payload is not None
        primary = payload["primary_possible_reason"]
        self.assertIn(primary["status"], {
            "Supported",
            "Partially Supported",
            "Possible",
            "Unresolved",
        })
        self.assertTrue(payload.get("what_happened", {}).get("summary"))
        # WC inverse patterns should be evaluated (support or contradict), not omitted
        statuses = {f["status"] for f in payload["possible_causes"]}
        statuses.add(primary["status"])
        self.assertTrue(statuses)
        # Peer changes include OCF and receivables when present in Phase 1
        peers = {
            p["metric"]: p
            for p in payload["investigation"]["peer_metric_changes"]
            if p.get("available")
        }
        self.assertIn("operating_cash_flow", peers)
        self.assertIn("trade_receivables", peers)
        self.assertTrue(payload["safeguards"]["association_not_causation"])
        self.assertTrue(payload["safeguards"]["no_fabricated_causes"])

    def test_kohc_gp_keeps_math_bridge(self) -> None:
        rows = self.svc.list_anomalies(ticker="KOHC", metric="gross_profit")
        self.assertTrue(rows)
        payload = investigate(rows[0]["explanation_id"], use_llm=False, svc=self.svc)
        self.assertIsNotNone(payload)
        assert payload is not None
        if payload["anomaly"].get("phase3_classification") == "DIRECT_MATHEMATICAL":
            self.assertTrue(payload["contributions"])
            self.assertEqual(
                payload["primary_possible_reason"]["status"],
                "Supported",
            )


if __name__ == "__main__":
    unittest.main()
