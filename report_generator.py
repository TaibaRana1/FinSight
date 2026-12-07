"""
LEGACY POC report generator — NOT FinSight Mid-1/Mid-2 production reporting.

Status: offline / test-only (`test_pipeline.py`). Not imported by `app.py`,
`/mid1`, or `/mid2`. Do not present this module's output as a real financial
intelligence report.

Intentional test behaviour: one revenue figure is deliberately inflated (~8%)
so the verification pipeline can demonstrate mismatch detection on every POC
run. That inflation is a fixture, not a bug and not a real company figure.

See also: `enterprise/docs/TRUST_SCORES.md` (legacy weighted trust ≠ Mid-2).
"""

# Explicit markers so importers / greps can detect the legacy POC surface.
LEGACY_POC = True
INTENTIONAL_REVENUE_INFLATION = True
POC_INFLATION_FACTOR = 1.08


def _money_millions(value):
    return f"${value / 1_000_000:,.1f} million"


def _percentage(value):
    if value is None:
        return "not available"
    return f"{value:.2f}%"


def _ratio(value):
    if value is None:
        return "not available"
    return f"{value:.2f}"


def _eps(value):
    if value is None:
        return "not available"
    return f"${value:.2f}"


def generate_report(company, metrics, latest_period):
    """
    Generate a financial report.

    Required return format:
        (report_text, mode, injected_errors)
    """

    if not company:
        raise ValueError("Company data was not provided.")

    if latest_period not in metrics:
        raise ValueError(
            f"Metrics for period {latest_period} were not found."
        )

    current = metrics[latest_period]

    company_name = company["name"]
    ticker = company["ticker"]

    # Get the actual revenue from the deterministic finance engine.
    actual_revenue = current["revenue"]

    # Controlled error injection (LEGACY POC ONLY):
    # Deliberately report revenue ~8% higher than the actual value.
    # This allows the verification engine to detect a mismatch.
    reported_revenue = round(actual_revenue * POC_INFLATION_FACTOR, -3)

    injected_errors = [{
        "metric": "revenue",
        "period": latest_period,
        "actual_value": actual_revenue,
        "reported_value": reported_revenue,
        "error_type": "controlled_revenue_inflation",
        "description": (
            "Revenue was deliberately increased by approximately 8% "
            "to test claim verification."
        )
    }]

    lines = [
        f"Financial Performance Report: {company_name} ({ticker}).",
        f"This report summarizes the financial performance of "
        f"{company_name} for {latest_period}.",

        f"Revenue for {latest_period} was "
        f"{_money_millions(reported_revenue)}.",

        f"Net income for {latest_period} was "
        f"{_money_millions(current['net_income'])}.",

        f"Gross margin for {latest_period} was "
        f"{_percentage(current['gross_margin_pct'])}.",

        f"Net margin for {latest_period} was "
        f"{_percentage(current['net_margin_pct'])}.",

        f"Return on equity (ROE) for {latest_period} was "
        f"{_percentage(current['roe_pct'])}.",

        f"Return on assets (ROA) for {latest_period} was "
        f"{_percentage(current['roa_pct'])}.",

        f"Current ratio for {latest_period} was "
        f"{_ratio(current['current_ratio'])}.",

        f"Debt-to-equity ratio for {latest_period} was "
        f"{_ratio(current['debt_to_equity'])}.",

        f"Earnings per share (EPS) for {latest_period} was "
        f"{_eps(current['eps'])}.",

        f"Operating cash flow for {latest_period} was "
        f"{_money_millions(current['operating_cash_flow'])}."
    ]

    # Include revenue growth when the previous-quarter comparison exists.
    growth = current.get("growth", {})
    revenue_growth = growth.get("revenue_qoq_pct")

    if revenue_growth is not None:
        lines.append(
            f"Revenue increased {revenue_growth:.2f}% "
            f"quarter-over-quarter in {latest_period}."
        )

    report_text = "\n\n".join(lines)

    return report_text, "template", injected_errors
