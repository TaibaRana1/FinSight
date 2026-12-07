"""
LEGACY POC financial engine for `report_generator.py` / `test_pipeline.py`.

Not used by Mid-1 (`finsight_mid1part`), Mid-2 (`FinSight Final iteration`),
CCAI, Cause Identification, or Enterprise. Debt-to-equity here is
total_liabilities / equity (same accounting definition as Mid-1/Mid-2).
Zero denominators yield None rather than fabricated ratios.
"""

LEGACY_POC = True


def _pct(a, b):
    """Percentage change from b to a. Returns None if undefined."""
    if b in (0, None) or a is None:
        return None
    return ((a - b) / abs(b)) * 100.0


def compute_period_metrics(period_data):
    """Compute ratios/margins for a single period's raw statement figures."""
    rev = period_data["revenue"]
    cogs = period_data["cogs"]
    ni = period_data["net_income"]
    assets = period_data["total_assets"]
    liab = period_data["total_liabilities"]
    equity = period_data["total_equity"]
    cur_assets = period_data["current_assets"]
    cur_liab = period_data["current_liabilities"]
    ocf = period_data["operating_cash_flow"]
    shares = period_data["shares_outstanding"]

    gross_profit = rev - cogs
    return {
        "revenue": rev,
        "net_income": ni,
        "gross_margin_pct": round((gross_profit / rev) * 100.0, 2) if rev else None,
        "net_margin_pct": round((ni / rev) * 100.0, 2) if rev else None,
        "roe_pct": round((ni / equity) * 100.0, 2) if equity else None,
        "roa_pct": round((ni / assets) * 100.0, 2) if assets else None,
        "current_ratio": round(cur_assets / cur_liab, 2) if cur_liab else None,
        "debt_to_equity": round(liab / equity, 2) if equity else None,
        "eps": round(ni / shares, 2) if shares else None,
        "operating_cash_flow": ocf,
        "total_assets": assets,
        "total_equity": equity,
    }


def compute_all_metrics(company):
    """
    Returns {period: {metrics...}} for every period, plus growth figures
    (QoQ vs previous period, YoY vs same quarter last year when available)
    attached to each period under 'growth'.
    """
    periods = company["periods"]
    stmts = company["statements"]
    market = company["market"]

    metrics_by_period = {}
    for p in periods:
        m = compute_period_metrics(stmts[p])
        m["market"] = market.get(p)
        metrics_by_period[p] = m

    for i, p in enumerate(periods):
        growth = {}
        if i > 0:
            prev = periods[i - 1]
            growth["revenue_qoq_pct"] = round(_pct(stmts[p]["revenue"], stmts[prev]["revenue"]), 2) \
                if _pct(stmts[p]["revenue"], stmts[prev]["revenue"]) is not None else None
            growth["net_income_qoq_pct"] = round(_pct(stmts[p]["net_income"], stmts[prev]["net_income"]), 2) \
                if _pct(stmts[p]["net_income"], stmts[prev]["net_income"]) is not None else None
        if i >= 4:
            yoy_ref = periods[i - 4]
            growth["revenue_yoy_pct"] = round(_pct(stmts[p]["revenue"], stmts[yoy_ref]["revenue"]), 2) \
                if _pct(stmts[p]["revenue"], stmts[yoy_ref]["revenue"]) is not None else None
        metrics_by_period[p]["growth"] = growth

    return metrics_by_period


def latest_metrics(company):
    metrics = compute_all_metrics(company)
    return metrics[company["latest_period"]], metrics
