"""Eligibility engine unit tests (fixtures + Stage B smoke)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.eligibility import (  # noqa: E402
    evaluate_company_eligibility,
    evaluate_metric_eligibility,
    longest_consecutive_run,
)
from cause_identification.metric_dictionary import resolve_canonical  # noqa: E402
from cause_identification.models import StageBObservation  # noqa: E402


def _obs(
    *,
    company: str = "AAA",
    year: int,
    metric: str = "revenue",
    value: float = 1.0,
    basis: str = "separate",
    period: str = "current",
    unit: str = "absolute",
    currency: str = "PKR",
    missing: bool = False,
    quarantine: str = "no",
    oid: str | None = None,
    path: str | None = "x.pdf",
    page: int | None = 1,
) -> StageBObservation:
    return StageBObservation(
        observation_id=oid or f"{company}_{year}_{metric}_{basis}_{period}",
        company_id=company,
        ticker=company,
        financial_year=year,
        reporting_basis=basis,
        period_designation=period,
        metric_name=metric,
        standardized_metric_name=metric,
        analysis_value_pkr=None if missing else value,
        unit=unit,
        currency=currency,
        is_missing=missing,
        quarantine_flag=quarantine,
        availability_status="available",
        is_restated_comparative="no",
        source_pdf_relative_path=path,
        source_pdf_page_number=page,
        evidence_ref_id=None,
        validation_status="ok",
    )


class TestEligibility(unittest.TestCase):
    def test_longest_consecutive_run(self) -> None:
        self.assertEqual(longest_consecutive_run([2021, 2022, 2024, 2025, 2026]), [2024, 2025, 2026])
        self.assertEqual(longest_consecutive_run([2020]), [2020])
        self.assertEqual(longest_consecutive_run([]), [])

    def test_metric_aliases(self) -> None:
        self.assertEqual(resolve_canonical("net_profit"), "profit_after_tax")
        self.assertEqual(resolve_canonical("long_term_debt"), "long_term_borrowings")
        self.assertEqual(resolve_canonical("trade_payables"), "trade_payables")

    def test_eligible_five_year_metric(self) -> None:
        obs = [_obs(year=y, value=float(y)) for y in range(2021, 2026)]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        self.assertEqual(r.eligibility_status, "ELIGIBLE")
        self.assertEqual(r.consecutive_run_length, 5)
        self.assertEqual(r.comparability_status, "COMPARABLE_MULTI_YEAR")

    def test_insufficient_history(self) -> None:
        obs = [_obs(year=2021, value=10.0)]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        self.assertEqual(r.eligibility_status, "INSUFFICIENT_HISTORY")

    def test_ineligible_unsupported_metric(self) -> None:
        obs = [_obs(year=2021, value=1.0), _obs(year=2022, value=2.0)]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="trade_payables",
            observations=obs,
        )
        self.assertEqual(r.eligibility_status, "INELIGIBLE")

    def test_incompatible_basis_status(self) -> None:
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="combined",
            canonical_metric="revenue",
            observations=[_obs(year=2021, value=1.0), _obs(year=2022, value=2.0)],
        )
        self.assertEqual(r.eligibility_status, "INCOMPATIBLE_BASIS")

    def test_duplicate_observations_resolved(self) -> None:
        obs = [
            _obs(year=2021, value=100.0, oid="A_DUP_1"),
            _obs(year=2021, value=100.0, oid="A_DUP_2"),
            _obs(year=2022, value=110.0, oid="A_2022"),
        ]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        self.assertIn(2021, r.duplicate_years)
        self.assertEqual(r.observation_ids_by_year["2021"], "A_DUP_1")  # lexicographic prefer
        self.assertTrue(any(e.reason_code == "DUPLICATE_OBSERVATION" for e in r.excluded))

    def test_original_unit_labels_do_not_block_analysis_pkr(self) -> None:
        # Stage B often labels original presentation as thousand while analysis_value_pkr
        # is already absolute PKR — comparability must use analysis_value_pkr.
        obs = [
            _obs(year=2021, value=1000.0, unit="absolute"),
            _obs(year=2022, value=2000.0, unit="thousand"),
        ]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        self.assertEqual(r.eligibility_status, "PARTIALLY_ELIGIBLE")
        self.assertTrue(any("Original unit labels differ" in x for x in r.reasons))

    def test_missing_evidence_does_not_block_comparability(self) -> None:
        obs = [
            _obs(year=2021, value=10.0, path=None, page=None),
            _obs(year=2022, value=12.0, path=None, page=None),
            _obs(year=2023, value=14.0, path=None, page=None),
        ]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        self.assertEqual(r.eligibility_status, "PARTIALLY_ELIGIBLE")
        self.assertEqual(r.evidence_status, "MISSING")
        self.assertEqual(r.comparability_status, "COMPARABLE_MULTI_YEAR")

    def test_metric_level_company_not_fully_rejected(self) -> None:
        obs = [
            _obs(year=y, metric="revenue", value=float(y)) for y in range(2021, 2026)
        ] + [
            _obs(year=2021, metric="operating_cash_flow", value=1.0),
        ]
        cre = evaluate_company_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            observations=obs,
            metrics=["revenue", "operating_cash_flow"],
        )
        self.assertEqual(cre.company_eligibility_status, "ELIGIBLE")
        self.assertIn("revenue", cre.metrics_eligible)
        self.assertIn("operating_cash_flow", cre.metrics_ineligible)

    def test_quarantine_and_missing_excluded(self) -> None:
        obs = [
            _obs(year=2021, value=1.0, quarantine="yes", oid="Q"),
            _obs(year=2021, value=1.0, missing=True, oid="M"),
            _obs(year=2022, value=2.0, oid="OK22"),
            _obs(year=2023, value=3.0, oid="OK23"),
        ]
        r = evaluate_metric_eligibility(
            company_id="AAA",
            reporting_basis="separate",
            canonical_metric="revenue",
            observations=obs,
        )
        codes = {e.reason_code for e in r.excluded}
        self.assertIn("quarantined", codes)
        self.assertIn("is_missing", codes)
        self.assertEqual(r.eligibility_status, "PARTIALLY_ELIGIBLE")


if __name__ == "__main__":
    unittest.main()
