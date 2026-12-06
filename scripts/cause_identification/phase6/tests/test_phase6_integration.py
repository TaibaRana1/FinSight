"""Integration tests against frozen Cause Identification Phase 1–5 outputs."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase6.impact_interpretation_service import (  # noqa: E402
    run_phase6_interpretation,
)
from cause_identification.phase6.impact_output_repository import (  # noqa: E402
    write_phase6_outputs,
)
from cause_identification.phase6.freeze_verification import verify_prior_phases  # noqa: E402
from cause_identification.phase6.paths import (  # noqa: E402
    APPROVED_TRACKS,
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
    PHASE5_DERIVED,
)


def _digests(directory: Path) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(directory.glob("*"))
        if p.is_file()
    }


class TestPhase6Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = run_phase6_interpretation(verify_freeze=True)

    def test_prior_phases_frozen(self) -> None:
        before = {f"p{i}": _digests(d) for i, d in enumerate(
            [PHASE1_DERIVED, PHASE2_DERIVED, PHASE3_DERIVED, PHASE4_DERIVED, PHASE5_DERIVED],
            start=1,
        )}
        verify_prior_phases()
        after = {f"p{i}": _digests(d) for i, d in enumerate(
            [PHASE1_DERIVED, PHASE2_DERIVED, PHASE3_DERIVED, PHASE4_DERIVED, PHASE5_DERIVED],
            start=1,
        )}
        self.assertEqual(before, after)

    def test_pipeline_counts(self) -> None:
        s = self.payload["summary"]
        self.assertEqual(s["companies_count"], 8)
        self.assertEqual(s["eligible_anomalies"], 72)
        self.assertGreater(s["interpretations_generated"], 0)
        self.assertTrue(s["validation_pass"])
        self.assertTrue(s["evidence_traceability_pass"])
        self.assertTrue(s["no_causation_asserted"])

    def test_determinism(self) -> None:
        a = run_phase6_interpretation(verify_freeze=True)
        b = run_phase6_interpretation(verify_freeze=True)
        ids_a = [i["interpretation_id"] for i in a["interpretations"]]
        ids_b = [i["interpretation_id"] for i in b["interpretations"]]
        self.assertEqual(ids_a, ids_b)
        cats_a = [i["impact_category"] for i in a["interpretations"]]
        cats_b = [i["impact_category"] for i in b["interpretations"]]
        self.assertEqual(cats_a, cats_b)

    def test_evidence_traceability(self) -> None:
        for i in self.payload["interpretations"]:
            self.assertTrue(i["supporting_evidence_ids"])
            self.assertIn(i["explanation_id"], i["supporting_evidence_ids"])
            self.assertFalse(i["causation_asserted"])

    def test_watch_anomalous_preserved(self) -> None:
        for i in self.payload["interpretations"]:
            self.assertIn(i["anomaly_classification"], {"ANOMALOUS", "WATCH"})

    def test_impact_categories_present(self) -> None:
        cats = set(self.payload["summary"]["impact_category_counts"])
        # Expect several of the required families on real data
        expected_any = {
            "LIQUIDITY_CASH_FLOW_PRESSURE",
            "PROFITABILITY_MARGIN_PRESSURE",
            "LEVERAGE_DEBT_EXPOSURE",
            "RECEIVABLES_COLLECTION_RISK",
            "INVENTORY_ACCUMULATION_TURNOVER",
            "REVENUE_DETERIORATION",
            "OPERATING_COST_PRESSURE",
        }
        self.assertTrue(cats & expected_any)

    def test_write_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = write_phase6_outputs(self.payload, output_dir=Path(tmp))
            for name in (
                "interpretations.csv",
                "exclusions.csv",
                "validation_checks.csv",
                "coverage_summary.csv",
                "summary.json",
                "coverage_report.json",
            ):
                self.assertTrue((out / name).is_file(), msg=name)

    def test_reporting_basis(self) -> None:
        for i in self.payload["interpretations"]:
            self.assertEqual(APPROVED_TRACKS[i["ticker"]], i["reporting_basis"])


if __name__ == "__main__":
    unittest.main()
