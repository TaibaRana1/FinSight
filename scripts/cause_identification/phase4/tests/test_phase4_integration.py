"""Integration tests against frozen Phase 1–3 outputs."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase4.cross_statement_analysis_service import (  # noqa: E402
    run_phase4_analysis,
)
from cause_identification.phase4.freeze_verification import verify_prior_phases  # noqa: E402
from cause_identification.phase4.paths import (  # noqa: E402
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
)


class TestPhase4Integration(unittest.TestCase):
    def test_prior_phases_frozen(self) -> None:
        before = {
            "p1": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE1_DERIVED.glob("*")
                if p.is_file()
            },
            "p2": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE2_DERIVED.glob("*")
                if p.is_file()
            },
            "p3": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE3_DERIVED.glob("*")
                if p.is_file()
            },
        }
        verify_prior_phases()
        after = {
            "p1": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE1_DERIVED.glob("*")
                if p.is_file()
            },
            "p2": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE2_DERIVED.glob("*")
                if p.is_file()
            },
            "p3": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in PHASE3_DERIVED.glob("*")
                if p.is_file()
            },
        }
        self.assertEqual(before, after)

    def test_pipeline(self) -> None:
        payload = run_phase4_analysis(verify_freeze=True)
        self.assertEqual(payload["summary"]["companies_evaluated"], 8)
        self.assertEqual(payload["summary"]["candidate_relationships_registered"], 8)
        self.assertGreater(payload["summary"]["relationship_year_evaluations"], 0)
        # Cross-statement pairs are not complete identities
        self.assertEqual(payload["summary"]["direct_mathematical"], 0)
        counts = payload["summary"]["classification_counts"]
        self.assertTrue(set(counts).issubset({
            "DIRECT_MATHEMATICAL",
            "STRONG_ASSOCIATION",
            "MODERATE_ASSOCIATION",
            "TEMPORAL_ASSOCIATION",
            "POSSIBLE_EXPLANATION",
            "UNSUPPORTED",
            "INSUFFICIENT_HISTORY",
        }))
        # Language safety sample
        for r in payload["relationships"][:30]:
            text = (r.get("interpretation") or "").lower()
            self.assertNotIn("definitively caused", text)
            self.assertNotIn("failed to pay", text)
            self.assertNotIn("accounting fraud", text)


if __name__ == "__main__":
    unittest.main()
