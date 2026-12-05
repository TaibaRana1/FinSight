"""Extract numerical financial claims from external reports (no evidence IDs required)."""
from __future__ import annotations

import re
from typing import Any

PERIOD_TOKEN_RE = re.compile(r"\b(?:FY\s*)?(?P<fy>20\d{2})\b|\bFY(?P<fy2>20\d{2})\b", re.I)
FY_EXPLICIT_RE = re.compile(r"\bFY\s*(?P<year>20\d{2})\b", re.I)

# Ordered: more specific phrases first (NetProfitGrowth before RevenueGrowth)
METRIC_PATTERNS = [
    (re.compile(r"net\s+profit\s+growth|profit\s+growth|earnings\s+growth", re.I), "NetProfitGrowth", "Net profit growth", {"percent"}),
    (re.compile(r"revenue\s+growth|y/?o/?y\s+growth|year[- ]over[- ]year\s+growth", re.I), "RevenueGrowth", "Revenue growth", {"percent"}),
    (re.compile(r"gross\s+profit\s+margin|gross\s+margin", re.I), "GrossProfitMargin", "Gross profit margin", {"percent"}),
    (re.compile(r"net\s+profit\s+margin|net\s+margin", re.I), "NetProfitMargin", "Net profit margin", {"percent"}),
    (re.compile(r"debt[- ]to[- ]equity|leverage\s+ratio", re.I), "DebtToEquity", "Debt-to-equity", {"ratio"}),
    (re.compile(r"current\s+ratio", re.I), "CurrentRatio", "Current ratio", {"ratio"}),
    (re.compile(r"profit\s+after\s+tax|profit\s+for\s+the\s+year|net\s+profit|net\s+income", re.I), "NetIncome", "Net income", {"money"}),
    (re.compile(r"gross\s+profit", re.I), "GrossProfit", "Gross profit", {"money"}),
    (re.compile(r"cost\s+of\s+revenue|cost\s+of\s+sales", re.I), "CostOfRevenue", "Cost of revenue", {"money"}),
    (re.compile(r"\brevenue\b|\bnet\s+sales\b", re.I), "Revenue", "Revenue", {"money"}),
]

MONEY_RE = re.compile(
    r"""
    (?:
        (?P<cur>PKR|Rs\.?|PKR\.?)\s*
        (?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)
        (?:\s*(?P<scale>billion|million|bn|mn))?
      |
        (?P<num2>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)
        \s*(?P<scale2>billion|million|bn|mn)
        \s*(?P<cur2>PKR|rupees)?
    )
    """,
    re.I | re.VERBOSE,
)

PCT_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*%")
RATIO_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*x\b", re.I)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def _parse_period(
    sentence: str,
    default_period: str | None,
    *,
    around: int | None = None,
) -> str | None:
    """Resolve period near a claim span when possible."""
    if around is not None:
        after = sentence[around : around + 48]
        m_after = re.search(r"(?:in|for|during)\s+FY\s*(20\d{2})\b|\bFY\s*(20\d{2})\b", after, re.I)
        if m_after:
            year = m_after.group(1) or m_after.group(2)
            return f"FY{year}"
        before = sentence[max(0, around - 48) : around]
        m_before = re.search(r"\bFY\s*(20\d{2})\b", before, re.I)
        if m_before:
            return f"FY{m_before.group(1)}"

    # For growth phrases: "in FY2025 versus FY2024" -> FY2025
    growth = re.search(
        r"\bFY\s*(20\d{2})\b\s+(?:versus|vs\.?|compared with|compared to)\s+FY\s*(20\d{2})\b",
        sentence,
        re.I,
    )
    if growth:
        return f"FY{growth.group(1)}"

    explicit = list(FY_EXPLICIT_RE.finditer(sentence))
    if explicit:
        return f"FY{explicit[0].group('year')}"

    years = re.findall(r"\b(20\d{2})\b", sentence)
    if years and default_period and default_period.startswith("FY"):
        def_year = default_period[2:]
        if def_year in years:
            return f"FY{def_year}"
        return f"FY{years[0]}"
    return default_period


def _money_to_claim(num_s: str, scale: str | None) -> tuple[float, str]:
    value = float(num_s.replace(",", ""))
    scale_l = (scale or "").lower()
    if scale_l in {"billion", "bn"}:
        return value, "PKR_billion"
    if scale_l in {"million", "mn"}:
        # keep millions as billions for comparison convenience if large, else PKR_million
        return value, "PKR_million"
    # bare Rs amount → assume absolute PKR
    return value, "PKR"


def extract_external_claims(
    text: str,
    *,
    default_period: str | None = None,
    entity: str | None = None,
) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []

    for sent_i, sentence in enumerate(split_sentences(text)):
        if len(sentence) < 20:
            continue
        # Find metric mentions in this sentence
        metric_hits = []
        for rx, key, label, kinds in METRIC_PATTERNS:
            for m in rx.finditer(sentence):
                metric_hits.append((m.start(), m.end(), key, label, kinds))
        if not metric_hits:
            continue
        metric_hits.sort(key=lambda t: t[0])

        def nearest_metric(pos: int, wanted_kinds: set[str]):
            """Prefer metric phrases immediately before the number (local window)."""
            window_start = max(0, pos - 80)
            local = sentence[window_start:pos]
            local_hits = []
            for rx, key, label, kinds in METRIC_PATTERNS:
                if kinds.isdisjoint(wanted_kinds):
                    continue
                for m in rx.finditer(local):
                    local_hits.append((m.end(), key, label))
            if local_hits:
                local_hits.sort(key=lambda t: t[0])
                return local_hits[-1][1], local_hits[-1][2]

            # Fallback: nearest earlier metric in the full sentence
            best = None
            for start, end, key, label, kinds in metric_hits:
                if kinds.isdisjoint(wanted_kinds):
                    continue
                if end <= pos:
                    cand = (end, key, label)
                    if best is None or cand[0] > best[0]:
                        best = cand
            if best:
                return best[1], best[2]
            return None, None

        # Money claims
        for m in MONEY_RE.finditer(sentence):
            num = m.group("num") or m.group("num2")
            scale = m.group("scale") or m.group("scale2")
            key, label = nearest_metric(m.start(), {"money"})
            if not key:
                continue
            claimed_value, unit = _money_to_claim(num, scale)
            period = _parse_period(sentence, default_period, around=m.start())
            claims.append(
                {
                    "metric": label,
                    "metric_key": key,
                    "claimed_value": claimed_value,
                    "unit": unit,
                    "period": period,
                    "comparison_period": None,
                    "evidence_id": None,
                    "entity": entity,
                    "sentence": sentence,
                    "sentence_index": sent_i,
                    "span_in_sentence": {
                        "start": m.start(),
                        "end": m.end(),
                        "text": m.group(0),
                    },
                    "extraction_method": "external_regex",
                }
            )

        # Percent claims
        for m in PCT_RE.finditer(sentence):
            key, label = nearest_metric(m.start(), {"percent"})
            if not key:
                continue
            period = _parse_period(sentence, default_period, around=m.start())
            comparison = None
            if key == "RevenueGrowth":
                vs = re.search(
                    r"(?:versus|vs\.?|compared with|compared to)\s+FY?\s*(20\d{2})",
                    sentence,
                    re.I,
                )
                if vs:
                    comparison = f"FY{vs.group(1)}"
                elif period and period.startswith("FY"):
                    comparison = f"FY{int(period[2:]) - 1}"
            claims.append(
                {
                    "metric": label,
                    "metric_key": key,
                    "claimed_value": float(m.group("num")),
                    "unit": "%",
                    "period": period,
                    "comparison_period": comparison,
                    "evidence_id": None,
                    "entity": entity,
                    "sentence": sentence,
                    "sentence_index": sent_i,
                    "span_in_sentence": {
                        "start": m.start(),
                        "end": m.end(),
                        "text": m.group(0),
                    },
                    "extraction_method": "external_regex",
                }
            )

        # Ratio claims
        for m in RATIO_RE.finditer(sentence):
            key, label = nearest_metric(m.start(), {"ratio"})
            if not key:
                continue
            period = _parse_period(sentence, default_period, around=m.start())
            claims.append(
                {
                    "metric": label,
                    "metric_key": key,
                    "claimed_value": float(m.group("num")),
                    "unit": "x",
                    "period": period,
                    "comparison_period": None,
                    "evidence_id": None,
                    "entity": entity,
                    "sentence": sentence,
                    "sentence_index": sent_i,
                    "span_in_sentence": {
                        "start": m.start(),
                        "end": m.end(),
                        "text": m.group(0),
                    },
                    "extraction_method": "external_regex",
                }
            )

    # Deduplicate exact same metric/period/value/unit
    deduped: list[dict[str, Any]] = []
    seen = set()
    for claim in claims:
        sig = (
            claim.get("metric_key"),
            claim.get("period"),
            claim.get("claimed_value"),
            claim.get("unit"),
        )
        if sig in seen:
            continue
        seen.add(sig)
        deduped.append(claim)

    for i, claim in enumerate(deduped, start=1):
        claim["claim_id"] = f"E{i:03d}"
    return deduped
