"""Deterministic financial engine. The LLM NEVER does arithmetic - this module does."""
from __future__ import annotations
from .schema import Fact, prior_period
from .store import EvidenceStore


def _div(a: float, b: float, what: str) -> float:
    if b == 0:
        raise ValueError(f"{what}: division by zero")
    return a / b


def revenue_growth(cur: float, prev: float) -> float:
    return _div(cur - prev, abs(prev), "revenue growth") * 100


def gross_margin(gross_profit: float, revenue: float) -> float:
    return _div(gross_profit, revenue, "gross margin") * 100


def net_margin(net_income: float, revenue: float) -> float:
    return _div(net_income, revenue, "net margin") * 100


def debt_to_equity(total_liabilities: float, equity: float) -> float:
    """Total liabilities / shareholders' equity (Mid-1 definition).

    Not interest-bearing-debt / equity. Zero equity is undefined (raises).
    """
    return _div(total_liabilities, equity, "debt-to-equity")


def current_ratio(current_assets: float, current_liabilities: float) -> float:
    return _div(current_assets, current_liabilities, "current ratio")


# Mid-1 metric set (5 computed + EPS from filings — EPS is not recalculated here):
# RevenueGrowth, GrossMargin, NetMargin, DebtToEquity, CurrentRatio, EPS.


def compute_all(store: EvidenceStore, entity: str, period: str) -> list[Fact]:
    """Compute whatever metrics the available facts allow for one period.

    Skips ratios with zero denominators instead of inventing values or crashing
    the report pipeline mid-run.
    """
    g = lambda m, p=period: store.get(entity, m, p)
    rev = g("Revenue")
    out: list[Fact] = []

    def emit(name: str, value: float, unit: str, inputs: list[Fact]):
        out.append(Fact(id=f"{entity}-{period}-{name}", entity=entity, metric=name, value=value,
                        unit=unit, period=period, period_end=inputs[0].period_end,
                        source="computed", retrieved_at=inputs[0].retrieved_at,
                        inputs=[i.id for i in inputs]))

    if rev and (prev := g("Revenue", prior_period(period))) and prev.value != 0:
        emit("RevenueGrowth", revenue_growth(rev.value, prev.value), "percent", [rev, prev])
    if rev and rev.value != 0:
        gp, cost = g("GrossProfit"), g("CostOfRevenue")
        if gp:
            emit("GrossMargin", gross_margin(gp.value, rev.value), "percent", [gp, rev])
        elif cost:
            emit("GrossMargin", gross_margin(rev.value - cost.value, rev.value), "percent", [rev, cost])
        if ni := g("NetIncome"):
            emit("NetMargin", net_margin(ni.value, rev.value), "percent", [ni, rev])
    if (tl := g("TotalLiabilities")) and (eq := g("TotalEquity")) and eq.value != 0:
        emit("DebtToEquity", debt_to_equity(tl.value, eq.value), "ratio", [tl, eq])
    if (ca := g("CurrentAssets")) and (cl := g("CurrentLiabilities")) and cl.value != 0:
        emit("CurrentRatio", current_ratio(ca.value, cl.value), "ratio", [ca, cl])
    # EPS is loaded from SEC company facts (EarningsPerShareBasic), not invented here.
    return out
