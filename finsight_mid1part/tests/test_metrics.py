import pytest
from src import metrics

# hand calculations (Apple FY2023/FY2024 sample numbers, USD millions)
def test_revenue_growth():   assert metrics.revenue_growth(391035, 383285) == pytest.approx(2.0221, abs=1e-3)   # 7750/383285
def test_gross_margin():     assert metrics.gross_margin(180683, 391035) == pytest.approx(46.206, abs=1e-3)
def test_net_margin():       assert metrics.net_margin(93736, 391035) == pytest.approx(23.971, abs=1e-3)
def test_debt_to_equity():   assert metrics.debt_to_equity(308030, 56950) == pytest.approx(5.4088, abs=1e-3)
def test_current_ratio():    assert metrics.current_ratio(152987, 176392) == pytest.approx(0.8673, abs=1e-3)
def test_negative_growth():  assert metrics.revenue_growth(90, 100) == pytest.approx(-10.0)

@pytest.mark.parametrize("fn,args", [(metrics.revenue_growth, (1, 0)), (metrics.gross_margin, (1, 0)),
                                     (metrics.net_margin, (1, 0)), (metrics.debt_to_equity, (1, 0)),
                                     (metrics.current_ratio, (1, 0))])
def test_zero_denominator_fails_loudly(fn, args):
    with pytest.raises(ValueError):
        fn(*args)


def test_debt_to_equity_definition_is_total_liabilities_over_equity():
    """Mid-1 DebtToEquity = TotalLiabilities / Equity (not interest-bearing debt)."""
    assert metrics.debt_to_equity(308030, 56950) == pytest.approx(5.4088, abs=1e-3)


def test_compute_all_skips_zero_denominators():
    from datetime import date, datetime, timezone
    from src.schema import Fact
    from src.store import EvidenceStore

    now = datetime.now(timezone.utc)
    store = EvidenceStore()
    for metric, value in (
        ("Revenue", 0.0),
        ("GrossProfit", 0.0),
        ("NetIncome", 1.0),
        ("TotalLiabilities", 10.0),
        ("TotalEquity", 0.0),
        ("CurrentAssets", 5.0),
        ("CurrentLiabilities", 0.0),
    ):
        store.add(
            Fact(
                id=f"TEST-FY2024-{metric}",
                entity="TEST",
                metric=metric,
                value=value,
                unit="USD_millions",
                period="FY2024",
                period_end=date(2024, 12, 31),
                source="test",
                retrieved_at=now,
            )
        )
    # Prior period revenue zero → RevenueGrowth must also be skipped.
    store.add(
        Fact(
            id="TEST-FY2023-Revenue",
            entity="TEST",
            metric="Revenue",
            value=0.0,
            unit="USD_millions",
            period="FY2023",
            period_end=date(2023, 12, 31),
            source="test",
            retrieved_at=now,
        )
    )
    out = metrics.compute_all(store, "TEST", "FY2024")
    names = {f.metric for f in out}
    assert "GrossMargin" not in names
    assert "NetMargin" not in names
    assert "DebtToEquity" not in names
    assert "CurrentRatio" not in names
    assert "RevenueGrowth" not in names
