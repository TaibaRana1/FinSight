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
