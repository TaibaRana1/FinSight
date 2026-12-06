"""Integration tests against frozen Phase 1 outputs."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase2.anomaly_detection_service import detect_anomalies  # noqa: E402
from cause_identification.phase2.freeze_manifest import (  # noqa: E402
    assert_phase1_immutable,
    compute_phase1_digests,
)
from cause_identification.phase2.paths import PHASE1_DERIVED, PHASE2_DERIVED  # noqa: E402


class TestPhase2Integration(unittest.TestCase):
    def test_phase1_freeze_stable(self) -> None:
        d1 = compute_phase1_digests()
        manifest = assert_phase1_immutable()
        d2 = compute_phase1_digests()
        self.assertEqual(d1, d2)
        self.assertEqual(manifest["comparable_change_records_expected"], 442)
        self.assertEqual(len(manifest["approved_tracks"]), 8)

    def test_detect_on_frozen_phase1(self) -> None:
        before = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE1_DERIVED.glob("*")
            if p.is_file()
        }
        payload = detect_anomalies(verify_freeze=True)
        after = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in PHASE1_DERIVED.glob("*")
            if p.is_file()
        }
        self.assertEqual(before, after, "Phase 1 artifacts must remain unchanged")
        self.assertEqual(payload["records_assessed"], 442)
        counts = payload["classification_counts"]
        allowed = {
            "NORMAL",
            "WATCH",
            "ANOMALOUS",
            "INSUFFICIENT_HISTORY",
            "NOT_EVALUABLE",
        }
        self.assertTrue(set(counts).issubset(allowed))
        self.assertEqual(sum(counts.values()), 442)
        # First YoY pairs lack priors → substantial insufficient-history share
        self.assertGreater(counts.get("INSUFFICIENT_HISTORY", 0), 50)
        # Sanity: anomalies must not dominate ordinary / insufficient cases
        self.assertLess(
            counts.get("ANOMALOUS", 0),
            counts.get("NORMAL", 0) + counts.get("INSUFFICIENT_HISTORY", 0),
        )

    def test_phase2_output_dir_is_separate(self) -> None:
        self.assertNotEqual(PHASE2_DERIVED, PHASE1_DERIVED)
        self.assertTrue(str(PHASE2_DERIVED).endswith("phase2"))


if __name__ == "__main__":
    unittest.main()
