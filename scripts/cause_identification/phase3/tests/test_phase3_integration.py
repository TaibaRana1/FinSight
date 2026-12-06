"""Integration tests against frozen Phase 1/2 outputs."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase3.contribution_analysis_service import (  # noqa: E402
    run_contribution_analysis,
)
from cause_identification.phase3.freeze_verification import verify_prior_phases  # noqa: E402
from cause_identification.phase3.paths import PHASE1_DERIVED, PHASE2_DERIVED  # noqa: E402


class TestPhase3Integration(unittest.TestCase):
    def test_prior_phases_frozen(self) -> None:
        before1 = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE1_DERIVED.glob("*")
            if p.is_file()
        }
        before2 = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE2_DERIVED.glob("*")
            if p.is_file()
        }
        verify_prior_phases()
        after1 = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE1_DERIVED.glob("*")
            if p.is_file()
        }
        after2 = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE2_DERIVED.glob("*")
            if p.is_file()
        }
        self.assertEqual(before1, after1)
        self.assertEqual(before2, after2)

    def test_pipeline_on_frozen_inputs(self) -> None:
        payload = run_contribution_analysis(verify_freeze=True)
        self.assertEqual(payload["priority_phase2_records"], 72)
        self.assertEqual(payload["priority_breakdown"]["ANOMALOUS"], 25)
        self.assertEqual(payload["priority_breakdown"]["WATCH"], 47)
        self.assertEqual(payload["summary"]["companies_processed"], 8)
        counts = payload["summary"]["contribution_classification_counts"]
        # Must not invent direct contributions for everything
        self.assertGreater(counts.get("ASSOCIATIVE_ONLY", 0) + counts.get("NOT_SUPPORTED", 0), 0)
        # GP identities among GP anomalies should reconcile when data present
        direct = [
            a
            for a in payload["analyses"]
            if a["contribution_classification"] == "DIRECT_MATHEMATICAL"
        ]
        for a in direct:
            for ir in a["identity_results"]:
                if ir["identity_id"] == "GP_REV_COS_V1":
                    self.assertEqual(ir["reconciliation_status"], "RECONCILED")
        # NORMAL Phase 2 records never appear
        for a in payload["analyses"]:
            self.assertIn(a["phase2_classification"], {"ANOMALOUS", "WATCH"})


if __name__ == "__main__":
    unittest.main()
