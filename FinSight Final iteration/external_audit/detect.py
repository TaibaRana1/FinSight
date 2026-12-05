"""Identify company and reporting period from external report text."""
from __future__ import annotations

import re
from typing import Any

# Registry of companies FinSight currently has local evidence for.
COMPANY_REGISTRY = [
    {
        "entity": "SYS",
        "name": "Systems Limited",
        "aliases": [
            r"systems\s+limited",
            r"\bsystems\s+ltd\b",
            r"\bsys\b",
            r"ticker\s*[:\-]?\s*sys\b",
        ],
        "exchange": "PSX",
        "currency": "PKR",
        "basis": "consolidated",
    },
]

YEAR_ENDED_RE = re.compile(
    r"(?:year\s+ended|for\s+the\s+year\s+ended|as\s+at)\s+"
    r"(?:31\s+)?(?:december|dec)[,\s]+(?P<year>20\d{2})",
    re.I,
)
FY_RE = re.compile(r"\bFY\s*(?P<year>20\d{2})\b", re.I)
ANNUAL_REPORT_RE = re.compile(r"annual\s+report\s*(?P<year>20\d{2})", re.I)
QUARTER_RE = re.compile(
    r"\b(?:Q(?P<q>[1-4])| (?P<ord>1st|2nd|3rd|first|second|third|fourth)\s+quarter)\s*"
    r"(?:of\s+)?(?P<year>20\d{2})\b",
    re.I,
)
HALF_YEAR_RE = re.compile(
    r"\b(?:half[\s\-]?year|HY|H1|six\s+months)\b[^\n]{0,40}?(?P<year>20\d{2})",
    re.I,
)


def detect_company(text: str) -> dict[str, Any]:
    sample = text[:12000]
    hits: list[dict[str, Any]] = []
    for company in COMPANY_REGISTRY:
        score = 0
        matched_aliases: list[str] = []
        for alias in company["aliases"]:
            found = re.findall(alias, sample, flags=re.I)
            if found:
                score += len(found)
                matched_aliases.append(alias)
        if score:
            hits.append(
                {
                    **company,
                    "score": score,
                    "matched_aliases": matched_aliases,
                }
            )
    hits.sort(key=lambda h: h["score"], reverse=True)
    if not hits:
        return {
            "entity": None,
            "name": None,
            "confidence": "low",
            "reason": "No registered company aliases found in report text",
            "candidates": [],
        }
    top = hits[0]
    confidence = "high" if top["score"] >= 3 else "medium" if top["score"] >= 1 else "low"
    return {
        "entity": top["entity"],
        "name": top["name"],
        "exchange": top.get("exchange"),
        "currency": top.get("currency"),
        "basis": top.get("basis"),
        "confidence": confidence,
        "score": top["score"],
        "matched_aliases": top["matched_aliases"],
        "candidates": [
            {"entity": h["entity"], "name": h["name"], "score": h["score"]} for h in hits[:3]
        ],
        "reason": f"Matched aliases for {top['name']}",
    }


def detect_periods(text: str) -> dict[str, Any]:
    sample = text[:20000]
    annual_years: list[int] = []
    for rx in (YEAR_ENDED_RE, FY_RE, ANNUAL_REPORT_RE):
        for match in rx.finditer(sample):
            annual_years.append(int(match.group("year")))

    quarters: list[str] = []
    for match in QUARTER_RE.finditer(sample):
        year = match.group("year")
        q = match.group("q")
        if not q:
            ord_map = {
                "1st": "1",
                "first": "1",
                "2nd": "2",
                "second": "2",
                "3rd": "3",
                "third": "3",
                "fourth": "4",
            }
            q = ord_map.get((match.group("ord") or "").lower())
        if q and year:
            quarters.append(f"Q{q}-{year}")

    half_years = [f"HY{m.group('year')}" for m in HALF_YEAR_RE.finditer(sample)]

    # Prefer most frequent / latest annual year as primary reporting period.
    primary = None
    period_kind = "unknown"
    if annual_years:
        # majority vote then max year
        counts: dict[int, int] = {}
        for y in annual_years:
            counts[y] = counts.get(y, 0) + 1
        primary_year = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)[0][0]
        primary = f"FY{primary_year}"
        period_kind = "annual"
    elif quarters:
        primary = quarters[0]
        period_kind = "quarter"
    elif half_years:
        primary = half_years[0]
        period_kind = "half_year"

    unique_annual = sorted({f"FY{y}" for y in annual_years})
    return {
        "primary_period": primary,
        "period_kind": period_kind,
        "annual_periods": unique_annual,
        "quarter_periods": sorted(set(quarters)),
        "half_year_periods": sorted(set(half_years)),
        "comparison_candidates": unique_annual[-2:] if len(unique_annual) >= 2 else unique_annual,
        "note": (
            "Annual periods are preferred for verification against FinSight's "
            "current official filing evidence store."
        ),
    }


def detect_metadata(text: str) -> dict[str, Any]:
    company = detect_company(text)
    periods = detect_periods(text)
    return {"company": company, "periods": periods}
