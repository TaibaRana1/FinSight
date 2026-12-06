"""Hand-calculated change-detection tests (in-memory fixtures only)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.change_detection import compute_change  # noqa: E402
from cause_identification.models import StageBObservation  # noqa: E402


def _obs(
    *,
    year: int,
    value: float | None,
    basis: str = "separate",
    metric: str = "revenue",
    oid: str | None = None,
    unit: str = "absolute",
    currency: str = "PKR",
    page: int | None = 10,
    path: str | None = "data/raw/psx/x.pdf",
) -> StageBObservation:
    return StageBObservation(
        observation_id=oid or f"TEST_{year}_{metric}",
        company_id="TEST",
        ticker="TEST",
        financial_year=year,
        reporting_basis=basis,
        period_designation="current",
        metric_name=metric,
        standardized_metric_name=metric,
        analysis_value_pkr=value,
        unit=unit,
        currency=currency,
        is_missing=False,
        quarantine_flag="no",
        availability_status="available",
        is_restated_comparative="no",
        source_pdf_relative_path=path,
        source_pdf_page_number=page,
        evidence_ref_id=None,
        validation_status="ok",
    )


class TestChangeDetectionHandCalculated(unittest.TestCase):
    def test_positive_increase(self) -> None:
        # Hand calc: 100 -> 150 => abs +50, pct +50%
        prev = _obs(year=2021, value=100.0)
        cur = _obs(year=2022, value=150.0)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, 50.0)
        self.assertEqual(r.percentage_change, 50.0)
        self.assertEqual(r.change_direction, "INCREASE")
        self.assertEqual(r.calculation_status, "OK")

    def test_negative_decrease(self) -> None:
        # Hand calc: 200 -> 50 => abs -150, pct -75%
        prev = _obs(year=2021, value=200.0)
        cur = _obs(year=2022, value=50.0)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, -150.0)
        self.assertEqual(r.percentage_change, -75.0)
        self.assertEqual(r.change_direction, "DECREASE")

    def test_zero_previous_value(self) -> None:
        # Hand calc: 0 -> 40 => abs +40, pct undefined
        prev = _obs(year=2021, value=0.0)
        cur = _obs(year=2022, value=40.0)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, 40.0)
        self.assertIsNone(r.percentage_change)
        self.assertEqual(r.calculation_status, "ABSOLUTE_ONLY_ZERO_PRIOR")
        self.assertEqual(r.change_direction, "INCREASE")

    def test_negative_financial_values(self) -> None:
        # Hand calc: -100 -> -40 => abs +60, pct = 60/-100 * 100 = -60%
        prev = _obs(year=2021, value=-100.0, metric="operating_cash_flow")
        cur = _obs(year=2022, value=-40.0, metric="operating_cash_flow")
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, 60.0)
        self.assertEqual(r.percentage_change, -60.0)
        self.assertEqual(r.calculation_status, "OK_NEGATIVE_PRIOR")
        self.assertEqual(r.change_direction, "INCREASE")

    def test_unchanged(self) -> None:
        prev = _obs(year=2021, value=10.0)
        cur = _obs(year=2022, value=10.0)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, 0.0)
        self.assertEqual(r.percentage_change, 0.0)
        self.assertEqual(r.change_direction, "UNCHANGED")

    def test_incompatible_basis(self) -> None:
        prev = _obs(year=2021, value=100.0, basis="separate")
        cur = _obs(year=2022, value=120.0, basis="consolidated")
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertIsNone(r.absolute_change)
        self.assertEqual(r.calculation_status, "REJECTED_INCOMPATIBLE_BASIS")

    def test_missing_years_non_consecutive(self) -> None:
        prev = _obs(year=2021, value=100.0)
        cur = _obs(year=2023, value=130.0)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="PARTIALLY_ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.calculation_status, "REJECTED_NON_CONSECUTIVE_YEARS")
        self.assertIsNone(r.percentage_change)

    def test_null_value(self) -> None:
        prev = _obs(year=2021, value=100.0)
        cur = _obs(year=2022, value=None)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.calculation_status, "REJECTED_NULL_VALUE")

    def test_missing_evidence_still_calculates(self) -> None:
        prev = _obs(year=2021, value=100.0, path=None, page=None)
        cur = _obs(year=2022, value=110.0, path=None, page=None)
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        self.assertEqual(r.absolute_change, 10.0)
        self.assertEqual(r.percentage_change, 10.0)
        self.assertEqual(r.evidence_status, "MISSING")
        self.assertEqual(r.calculation_status, "OK")

    def test_source_traceability(self) -> None:
        prev = _obs(year=2021, value=5.0, oid="OID_PREV")
        cur = _obs(year=2022, value=8.0, oid="OID_CUR")
        r = compute_change(
            previous=prev,
            current=cur,
            eligibility_status="ELIGIBLE",
            comparability_status="COMPARABLE_YOY",
        )
        # Hand calc: abs 3, pct 60%
        self.assertEqual(r.absolute_change, 3.0)
        self.assertEqual(r.percentage_change, 60.0)
        self.assertEqual(r.previous_observation_id, "OID_PREV")
        self.assertEqual(r.current_observation_id, "OID_CUR")
        self.assertEqual(r.source_reference["previous_observation_id"], "OID_PREV")


if __name__ == "__main__":
    unittest.main()
