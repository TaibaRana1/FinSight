"""Step 2a: turn messy SEC company-facts JSON into typed Fact records.
Handles: tag aliases, duplicate filings (latest wins), units (-> USD millions),
annual vs quarterly periods, and period labels."""
from __future__ import annotations
from datetime import date, datetime, timedelta, timezone
from .schema import Fact

TAGS = {  # our metric -> candidate us-gaap tags, in priority order
    "Revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "CostOfRevenue": ["CostOfGoodsAndServicesSold", "CostOfRevenue"],
    "GrossProfit": ["GrossProfit"],
    "NetIncome": ["NetIncomeLoss"],
    "EPS": ["EarningsPerShareBasic"],
    "TotalAssets": ["Assets"],
    "TotalLiabilities": ["Liabilities"],
    "TotalEquity": ["StockholdersEquity"],
    "CurrentAssets": ["AssetsCurrent"],
    "CurrentLiabilities": ["LiabilitiesCurrent"],
}
FLOW = {"Revenue", "CostOfRevenue", "GrossProfit", "NetIncome", "EPS"}   # measured over a duration


def _fy_end_for(end: date, fy_ends: list[date]) -> date:
    for e in fy_ends:
        if e >= end:
            return e
    e = fy_ends[-1]
    while e < end:
        e += timedelta(days=364)
    return e


def parse_companyfacts(raw: dict, ticker: str, source: str = "SEC EDGAR",
                       retrieved_at: datetime | None = None) -> list[Fact]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc)
    gaap = raw.get("facts", {}).get("us-gaap", {})

    rows = []  # (metric, rank, tag, kind, end, filed, val, unit_key)
    for metric, tags in TAGS.items():
        for rank, tag in enumerate(tags):
            for unit_key, entries in gaap.get(tag, {}).get("units", {}).items():
                if unit_key not in ("USD", "USD/shares"):
                    continue
                for r in entries:
                    form, end = r.get("form"), date.fromisoformat(r["end"])
                    if metric in FLOW:
                        if not r.get("start"):
                            continue
                        days = (end - date.fromisoformat(r["start"])).days
                        if form == "10-K" and 340 <= days <= 380:
                            kind = "annual"
                        elif form == "10-Q" and 80 <= days <= 100:
                            kind = "quarter"
                        else:
                            continue
                    else:
                        kind = {"10-K": "annual", "10-Q": "quarter"}.get(form)
                        if not kind:
                            continue
                    rows.append((metric, rank, tag, kind, end, r.get("filed", ""), r["val"], unit_key))

    fy_ends = sorted({r[4] for r in rows if r[3] == "annual"})
    if not fy_ends:
        return []

    best: dict[tuple[str, str], tuple] = {}
    for metric, rank, tag, kind, end, filed, val, unit_key in rows:
        if kind == "annual":
            period = f"FY{end.year}"          # fiscal year named by the year it ends in
        else:
            if end in fy_ends:
                continue
            fy_end = _fy_end_for(end, fy_ends)
            q = 4 - round((fy_end - end).days / 91.3)
            if not 1 <= q <= 3:
                continue
            period = f"Q{q}-{fy_end.year}"
        key = (metric, period)
        score = (rank, -date.fromisoformat(filed).toordinal() if filed else 0)  # best tag, latest filing
        if key not in best or score < best[key][0]:
            best[key] = (score, tag, end, val, unit_key)

    facts = []
    for (metric, period), (_, tag, end, val, unit_key) in best.items():
        if unit_key == "USD":
            value, unit = val / 1e6, "USD_millions"
        else:
            value, unit = float(val), "USD"      # EPS
        facts.append(Fact(id=f"{ticker}-{period}-{metric}", entity=ticker, metric=metric,
                          value=value, unit=unit, period=period, period_end=end,
                          source=f"{source}:us-gaap/{tag}", retrieved_at=retrieved_at))
    return facts
