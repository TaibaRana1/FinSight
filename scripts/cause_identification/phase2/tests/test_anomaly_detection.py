"""Independent anomaly-detection scenario tests (fixtures; no Phase 1 mutation)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase2.anomaly_detection_service import (  # noqa: E402
    detect_anomalies,
    evaluate_record,
)
from cause_identification.phase2.historical_baseline import group_changes_by_series  # noqa: E402


def _rec(
    *,
    year: int,
    prev_year: int | None = None,
    metric: str = "revenue",
    prev: float,
    cur: float,
    company: str = "DEMO",
    basis: str = "separate",
    calc: str = "OK",
) -> dict:
    abs_ch = cur - prev
    if calc == "ABSOLUTE_ONLY_ZERO_PRIOR":
        pct = None
    elif prev == 0:
        pct = None
        calc = "ABSOLUTE_ONLY_ZERO_PRIOR"
    elif calc == "OK_NEGATIVE_PRIOR" or prev < 0:
        pct = (abs_ch / prev) * 100.0
        calc = "OK_NEGATIVE_PRIOR" if prev < 0 else calc
    else:
        pct = (abs_ch / prev) * 100.0
    return {
        "company_id": company,
        "ticker": company,
        "financial_year": year,
        "previous_financial_year": prev_year if prev_year is not None else year - 1,
        "reporting_basis": basis,
        "metric_name": metric,
        "canonical_metric": metric,
        "previous_value": prev,
        "current_value": cur,
        "absolute_change": abs_ch,
        "percentage_change": pct,
        "change_direction": (
            "INCREASE" if abs_ch > 0 else "DECREASE" if abs_ch < 0 else "UNCHANGED"
        ),
        "unit": "analysis_value_pkr",
        "currency": "PKR",
        "eligibility_status": "ELIGIBLE",
        "comparability_status": "COMPARABLE_MULTI_YEAR",
        "evidence_status": "COMPLETE",
        "source_reference": {},
        "calculation_status": calc,
        "previous_observation_id": f"{company}_{year-1}",
        "current_observation_id": f"{company}_{year}",
        "trend_window_years": [],
        "trend_values": [],
        "notes": [],
    }


def _eval(series: list[dict], year: int) -> dict:
    grouped = group_changes_by_series(series)
    rec = next(r for r in series if r["financial_year"] == year)
    key = next(iter(grouped))
    return evaluate_record(rec, grouped[key])


class TestAnomalyDetectionScenarios(unittest.TestCase):
    def test_ordinary_revenue_growth_is_normal(self) -> None:
        # Stable ~10% growth history; current also ~10% — must be NORMAL
        series = [
            _rec(year=2021, prev=100, cur=110),  # +10%
            _rec(year=2022, prev=110, cur=121),  # +10%
            _rec(year=2023, prev=121, cur=133),  # ~+9.9%
            _rec(year=2024, prev=133, cur=146),  # ~+9.8%
        ]
        # Evaluate 2024 against priors 2021-2023
        out = _eval(series, 2024)
        self.assertEqual(out["classification"], "NORMAL")

    def test_large_pct_without_history_is_insufficient_not_anomalous(self) -> None:
        # +200% with no prior history must NOT be ANOMALOUS
        series = [_rec(year=2022, prev=100, cur=300)]
        out = _eval(series, 2022)
        self.assertEqual(out["classification"], "INSUFFICIENT_HISTORY")
        self.assertNotEqual(out["classification"], "ANOMALOUS")

    def test_unusually_high_revenue_growth(self) -> None:
        series = [
            _rec(year=2021, prev=100, cur=110),
            _rec(year=2022, prev=110, cur=121),
            _rec(year=2023, prev=121, cur=133),
            _rec(year=2024, prev=133, cur=400),  # huge jump
        ]
        out = _eval(series, 2024)
        self.assertIn(out["classification"], {"WATCH", "ANOMALOUS"})
        self.assertGreater(out["anomaly_score"] or 0, 2.0)

    def test_unusually_declining_revenue(self) -> None:
        series = [
            _rec(year=2021, prev=100, cur=105),
            _rec(year=2022, prev=105, cur=110),
            _rec(year=2023, prev=110, cur=115),
            _rec(year=2024, prev=115, cur=20),
        ]
        out = _eval(series, 2024)
        self.assertIn(out["classification"], {"WATCH", "ANOMALOUS"})

    def test_increasing_finance_costs_relative(self) -> None:
        series = [
            _rec(year=2021, prev=50, cur=52, metric="finance_cost"),
            _rec(year=2022, prev=52, cur=54, metric="finance_cost"),
            _rec(year=2023, prev=54, cur=55, metric="finance_cost"),
            _rec(year=2024, prev=55, cur=200, metric="finance_cost"),
        ]
        out = _eval(series, 2024)
        self.assertIn(out["classification"], {"WATCH", "ANOMALOUS"})
        self.assertIn("financing pressure", out["interpretation_note"].lower())

    def test_negative_operating_profit_history(self) -> None:
        series = [
            _rec(year=2021, prev=-100, cur=-90, metric="operating_profit"),
            _rec(year=2022, prev=-90, cur=-80, metric="operating_profit"),
            _rec(year=2023, prev=-80, cur=-70, metric="operating_profit"),
            _rec(year=2024, prev=-70, cur=500, metric="operating_profit"),
        ]
        out = _eval(series, 2024)
        # Uses abs_change path for negative priors in history/current as appropriate
        self.assertIn(out["classification"], {"NORMAL", "WATCH", "ANOMALOUS", "INSUFFICIENT_HISTORY"})
        self.assertIsNotNone(out["classification"])

    def test_zero_previous_value_uses_abs_path(self) -> None:
        series = [
            _rec(year=2021, prev=0, cur=10, metric="operating_cash_flow"),
            _rec(year=2022, prev=10, cur=12, metric="operating_cash_flow"),
            _rec(year=2023, prev=12, cur=11, metric="operating_cash_flow"),
            _rec(year=2024, prev=11, cur=1000, metric="operating_cash_flow"),
        ]
        out = _eval(series, 2024)
        self.assertNotEqual(out["classification"], "NOT_EVALUABLE")

    def test_short_series_insufficient(self) -> None:
        series = [
            _rec(year=2021, prev=100, cur=110),
            _rec(year=2022, prev=110, cur=500),
        ]
        out = _eval(series, 2022)
        self.assertEqual(out["classification"], "INSUFFICIENT_HISTORY")

    def test_missing_years_gap_series_still_uses_available_priors(self) -> None:
        # Non-consecutive years in list — prior_records uses year < current only
        series = [
            _rec(year=2020, prev=100, cur=110),
            _rec(year=2021, prev=110, cur=120),
            _rec(year=2023, prev=200, cur=210),  # gap year 2022 missing as a change row
        ]
        out = _eval(series, 2023)
        # 2 priors → evaluable but cannot be ANOMALOUS
        self.assertIn(out["classification"], {"NORMAL", "WATCH"})

    def test_stable_history_extreme_outlier(self) -> None:
        series = [
            _rec(year=y, prev=100 + (y - 2021), cur=101 + (y - 2021))
            for y in range(2021, 2025)
        ]
        # Replace last with extreme
        series[-1] = _rec(year=2024, prev=103, cur=10000)
        out = _eval(series, 2024)
        self.assertEqual(out["classification"], "ANOMALOUS")

    def test_naturally_volatile_metric_not_auto_flagged(self) -> None:
        # Inventory with historically large swings; current within that band → NORMAL
        series = [
            _rec(year=2021, prev=100, cur=180, metric="inventory"),  # +80%
            _rec(year=2022, prev=180, cur=90, metric="inventory"),  # -50%
            _rec(year=2023, prev=90, cur=150, metric="inventory"),  # +66%
            _rec(year=2024, prev=150, cur=240, metric="inventory"),  # +60% ordinary for this firm
        ]
        out = _eval(series, 2024)
        self.assertEqual(out["classification"], "NORMAL")

    def test_rejected_phase1_not_evaluable(self) -> None:
        series = [
            _rec(year=2022, prev=100, cur=110),
        ]
        series[0]["calculation_status"] = "REJECTED_INCOMPATIBLE_BASIS"
        series[0]["absolute_change"] = None
        out = _eval(series, 2022)
        self.assertEqual(out["classification"], "NOT_EVALUABLE")

    def test_thin_history_caps_anomalous_to_watch(self) -> None:
        series = [
            _rec(year=2021, prev=100, cur=105),
            _rec(year=2022, prev=105, cur=110),
            _rec(year=2023, prev=110, cur=1000),
        ]
        out = _eval(series, 2023)
        # n_prior=2 → cannot be ANOMALOUS
        self.assertEqual(out["classification"], "WATCH")

    def test_detect_anomalies_pipeline_fixture(self) -> None:
        changes = [
            _rec(year=2021, prev=100, cur=110, company="X"),
            _rec(year=2022, prev=110, cur=120, company="X"),
            _rec(year=2023, prev=120, cur=130, company="X"),
            _rec(year=2024, prev=130, cur=140, company="X"),
        ]
        payload = detect_anomalies(changes, verify_freeze=False)
        self.assertEqual(payload["records_assessed"], 4)
        self.assertIn("INSUFFICIENT_HISTORY", payload["classification_counts"])
        self.assertIn("NORMAL", payload["classification_counts"])


if __name__ == "__main__":
    unittest.main()
