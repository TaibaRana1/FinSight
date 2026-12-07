"""Zero-denominator and definition guards for Mid-2 metrics."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data_processing"))

from metrics import (  # noqa: E402
    calculate_metrics,
    current_ratio,
    debt_to_equity,
    gross_profit_margin,
    net_profit_margin,
    revenue_growth,
)


def test_ratio_helpers_reject_zero_denominators():
    with pytest.raises(ValueError):
        gross_profit_margin(10.0, 0.0)
    with pytest.raises(ValueError):
        net_profit_margin(10.0, 0.0)
    with pytest.raises(ValueError):
        debt_to_equity(10.0, 0.0)
    with pytest.raises(ValueError):
        current_ratio(10.0, 0.0)
    with pytest.raises(ValueError):
        revenue_growth(10.0, 0.0)


def test_debt_to_equity_is_total_liabilities_over_equity():
    """Documented Mid-2 definition: TotalLiabilities / TotalEquity."""
    assert debt_to_equity(55.0, 100.0) == pytest.approx(0.55)


def test_revenue_growth_uses_abs_previous():
    assert revenue_growth(110.0, 100.0) == pytest.approx(10.0)
    assert revenue_growth(90.0, -100.0) == pytest.approx(190.0)


def test_calculate_metrics_skips_zero_revenue_margins():
    cleaned = {
        "entity": "TEST",
        "name": "Test Co",
        "currency": "PKR",
        "basis": "consolidated",
        "periods": {
            "FY2024": {
                "fields": {
                    "Revenue": {"value": 0.0, "evidence_id": "E-REV24"},
                    "GrossProfit": {"value": 0.0, "evidence_id": "E-GP24"},
                    "NetIncome": {"value": 0.0, "evidence_id": "E-NI24"},
                    "TotalLiabilities": {"value": 10.0, "evidence_id": "E-TL24"},
                    "TotalEquity": {"value": 0.0, "evidence_id": "E-TE24"},
                    "CurrentAssets": {"value": 5.0, "evidence_id": "E-CA24"},
                    "CurrentLiabilities": {"value": 0.0, "evidence_id": "E-CL24"},
                }
            },
            "FY2025": {
                "fields": {
                    "Revenue": {"value": 100.0, "evidence_id": "E-REV25"},
                    "GrossProfit": {"value": 40.0, "evidence_id": "E-GP25"},
                    "NetIncome": {"value": 10.0, "evidence_id": "E-NI25"},
                    "TotalLiabilities": {"value": 50.0, "evidence_id": "E-TL25"},
                    "TotalEquity": {"value": 100.0, "evidence_id": "E-TE25"},
                    "CurrentAssets": {"value": 20.0, "evidence_id": "E-CA25"},
                    "CurrentLiabilities": {"value": 10.0, "evidence_id": "E-CL25"},
                }
            },
        },
    }
    metrics = calculate_metrics(cleaned)
    fy24 = metrics["metrics_by_period"]["FY2024"]
    fy25 = metrics["metrics_by_period"]["FY2025"]
    # Zero-denominator FY2024 ratios must not invent numeric values.
    # Dual-basis may attach explicit unavailable records (value/rounded None).
    for name in ("GrossProfitMargin", "DebtToEquity", "CurrentRatio"):
        row = fy24.get(name)
        if row is not None:
            assert row.get("available") is False or row.get("value") is None
            assert row.get("rounded") is None
    assert "NetProfitMargin" not in fy24 or fy24["NetProfitMargin"].get("value") is None
    assert fy25["GrossProfitMargin"]["rounded"] == pytest.approx(40.0)
    assert fy25["DebtToEquity"]["rounded"] == pytest.approx(0.5)
    # Growth vs zero FY2024 revenue must not invent a percentage.
    assert "RevenueGrowth" not in fy25
