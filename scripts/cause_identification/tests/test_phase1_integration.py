"""Integration tests against real Stage B observations (read-only)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.change_detection import detect_changes_for_company_metric  # noqa: E402
from cause_identification.eligibility import evaluate_tier_a  # noqa: E402
from cause_identification.engine import run_phase1_pipeline  # noqa: E402
from cause_identification.metric_dictionary import DEFAULT_COMPANY_TRACKS  # noqa: E402
from cause_identification.stage_b_loader import (  # noqa: E402
    load_all_rows,
    validate_stage_b_stats,
)


class TestPhase1Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = load_all_rows()
        cls.stats = validate_stage_b_stats(cls.rows)

    def test_stage_b_row_count(self) -> None:
        self.assertEqual(self.stats["row_count"], 8154)
        self.assertTrue(self.stats["row_count_matches_expected"])

    def test_tier_a_companies_pass_metric_level(self) -> None:
        results = evaluate_tier_a(self.rows)
        self.assertEqual(len(results), 8)
        for cre in results:
            self.assertIn(cre.company_id, DEFAULT_COMPANY_TRACKS)
            self.assertEqual(cre.reporting_basis, DEFAULT_COMPANY_TRACKS[cre.company_id])
            self.assertIn(
                cre.company_eligibility_status,
                {"ELIGIBLE", "PARTIALLY_ELIGIBLE"},
                msg=cre.company_id,
            )
            self.assertTrue(
                cre.metrics_eligible or cre.metrics_partial,
                msg=f"{cre.company_id} should have at least one comparable metric",
            )

    def test_kohc_revenue_hand_check(self) -> None:
        # Independent values from Stage B sample inspection:
        # FY2021 CUR 24057375992; FY2022 CUR 32876949179
        # abs = 8819573187; pct = 8819573187 / 24057375992 * 100
        elig, changes = detect_changes_for_company_metric(
            company_id="KOHC",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=self.rows,
        )
        self.assertIn(elig.eligibility_status, {"ELIGIBLE", "PARTIALLY_ELIGIBLE"})
        pair = next(c for c in changes if c.financial_year == 2022)
        self.assertEqual(pair.previous_value, 24057375992.0)
        self.assertEqual(pair.current_value, 32876949179.0)
        expected_abs = 32876949179.0 - 24057375992.0
        expected_pct = (expected_abs / 24057375992.0) * 100.0
        self.assertEqual(pair.absolute_change, expected_abs)
        self.assertAlmostEqual(pair.percentage_change, expected_pct, places=10)
        self.assertEqual(pair.change_direction, "INCREASE")
        self.assertEqual(pair.calculation_status, "OK")
        self.assertTrue(pair.previous_observation_id)
        self.assertTrue(pair.current_observation_id)

    def test_pipeline_produces_changes(self) -> None:
        payload = run_phase1_pipeline(write_outputs=False)
        self.assertGreater(payload["summary"]["comparable_change_records"], 0)
        self.assertEqual(payload["summary"]["companies_evaluated"], 8)
        # Every change must be traceable
        for ch in payload["financial_changes"][:50]:
            self.assertTrue(ch["previous_observation_id"])
            self.assertTrue(ch["current_observation_id"])
            self.assertEqual(ch["currency"], "PKR")


if __name__ == "__main__":
    unittest.main()
