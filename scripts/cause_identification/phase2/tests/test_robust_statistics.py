"""Robust statistics unit tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase2.robust_statistics import (  # noqa: E402
    mad,
    median,
    modified_z_scores,
)


class TestRobustStatistics(unittest.TestCase):
    def test_median_odd_even(self) -> None:
        self.assertEqual(median([1, 3, 2]), 2)
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_mad(self) -> None:
        # values 1,2,3 median 2; abs dev 1,0,1 median 1
        self.assertEqual(mad([1, 2, 3]), 1)

    def test_modified_z_outlier(self) -> None:
        sample = [10.0, 11.0, 9.5, 10.5, 10.2]
        mz, med, m = modified_z_scores(sample, x=30.0)
        self.assertIsNotNone(mz)
        assert mz is not None
        self.assertGreater(abs(mz), 3.5)
        self.assertAlmostEqual(med, median(sample))
        self.assertGreater(m, 0)

    def test_zero_mad(self) -> None:
        mz, med, m = modified_z_scores([5.0, 5.0, 5.0], x=5.0)
        self.assertIsNone(mz)
        self.assertEqual(med, 5.0)
        self.assertEqual(m, 0.0)


if __name__ == "__main__":
    unittest.main()
