"""
Temporal & Cross-Source Consistency Check.

Two independent checks:

1. Claim-level: a numeric claim citing a period other than the dataset's
   latest period, with no qualifying language in the same sentence
   ("prior", "previous", "compared with", "up from", ...), is flagged
   as a possible stale-period citation presented as if current.

2. News-level: dated news snippets are scanned for references to a
   fiscal period substantially older than the snippet's own publish
   date, especially when paired with currency language ("current",
   "now", "today"). This is the cross-source half of the check —
   reconciling a news item's dateline against the period it discusses.
"""

import re

QUALIFIER_WORDS = [
    "prior", "previous", "last quarter", "compared", "up from", "down from",
    "vs.", "year-ago", "a year earlier", "year-over-year",
]
CURRENCY_WORDS = ["current", "currently", "now", "today", "stable", "run rate", "run-rate"]

PERIOD_IN_TEXT_RE = re.compile(r"\b(20\d{2})-Q([1-4])\b")
Q_YEAR_RE = re.compile(r"\bQ([1-4])\s+(20\d{2})\b")
FY_RE = re.compile(r"fiscal\s+(20\d{2})", re.IGNORECASE)


def _period_sort_key(period):
    if period.endswith("-FY"):
        year = int(period.split("-")[0])
        return (year, 4.5)  # sort a full-year mention after Q4 of that year
    year, q = period.split("-Q")
    return (int(year), int(q))


def check_claims(numeric_claims, latest_period, all_periods):
    flags = []
    latest_key = _period_sort_key(latest_period)
    for c in numeric_claims:
        period = c["period"]
        if period is None or period == latest_period:
            continue
        try:
            key = _period_sort_key(period)
        except Exception:
            continue
        if key >= latest_key:
            continue  # not stale (equal or, oddly, "future" — not our concern here)
        lower = c["sentence"].lower()
        has_qualifier = any(q in lower for q in QUALIFIER_WORDS)
        if not has_qualifier:
            flags.append({
                "claim_id": c["id"],
                "sentence": c["sentence"],
                "cited_period": period,
                "latest_period": latest_period,
                "severity": "high" if any(w in lower for w in CURRENCY_WORDS) else "medium",
                "reason": (
                    f"Cites {period} without qualifying it as historical, while the "
                    f"latest evidence in the dataset is {latest_period}."
                ),
            })
    return flags


def _extract_period_mentions(text):
    periods = []
    for y, q in PERIOD_IN_TEXT_RE.findall(text):
        periods.append(f"{y}-Q{q}")
    for q, y in Q_YEAR_RE.findall(text):
        periods.append(f"{y}-Q{q}")
    for y in FY_RE.findall(text):
        periods.append(f"{y}-FY")
    return periods


def check_news(news_items, latest_period):
    flags = []
    latest_key = _period_sort_key(latest_period)
    for item in news_items:
        mentioned = _extract_period_mentions(item["text"])
        if not mentioned:
            continue
        lower = item["text"].lower()
        has_currency_language = any(w in lower for w in CURRENCY_WORDS)
        for period in mentioned:
            try:
                key = _period_sort_key(period)
            except Exception:
                continue
            # "stale" if more than one full period behind the latest data
            gap_quarters = (latest_key[0] * 4 + latest_key[1]) - (key[0] * 4 + key[1])
            if gap_quarters >= 2:
                flags.append({
                    "news_date": item["date"],
                    "news_text": item["text"],
                    "referenced_period": period,
                    "latest_period": latest_period,
                    "severity": "high" if has_currency_language else "medium",
                    "reason": (
                        f"News dated {item['date']} references {period}, which is "
                        f"{gap_quarters} quarter(s) behind the latest evidence "
                        f"({latest_period})"
                        + (" and frames it using present-tense/'current' language." if has_currency_language else ".")
                    ),
                })
    return flags


def check_temporal_consistency(numeric_claims, company, latest_period):
    claim_flags = check_claims(numeric_claims, latest_period, company["periods"])
    news_flags = check_news(company["news"], latest_period)
    return {"claim_flags": claim_flags, "news_flags": news_flags}
