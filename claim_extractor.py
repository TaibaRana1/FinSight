"""
Claim-Level Extraction.

Takes plain report text and pulls out structured claims:

  - numeric claims: a sentence asserting a specific figure for a named
    metric, optionally tied to a specific period.
  - evaluative claims: a sentence using comparative/superlative language
    ("peer-leading", "industry-leading", "best-in-class", ...) that
    asserts a qualitative judgement rather than a checkable figure.

This module has NO access to the ground-truth metrics or to which
errors were deliberately injected into the template report — it only
sees the text, exactly as a real verification layer would when facing
LLM output it did not produce itself.
"""

import re

PERIOD_RE = re.compile(r"\b(20\d{2})-Q([1-4])\b")
MONEY_RE = re.compile(r"\$\s?([\d,]+\.?\d*)\s*million", re.IGNORECASE)
PERCENT_RE = re.compile(r"(-?\d+\.?\d*)\s*%")
RATIO_AFTER_RE = re.compile(r"(-?\d+\.?\d*)")
EPS_RE = re.compile(r"\$\s?(\d+\.\d+)")

METRIC_KEYWORDS = [
    # (regex on lowercased sentence, metric key, value extractor)
    (re.compile(r"quarter[- ]over[- ]quarter"), "revenue_qoq_pct", "percent"),
    (re.compile(r"net margin"), "net_margin_pct", "percent"),
    (re.compile(r"gross margin"), "gross_margin_pct", "percent"),
    (re.compile(r"return on equity|\broe\b"), "roe_pct", "percent"),
    (re.compile(r"return on assets|\broa\b"), "roa_pct", "percent"),
    (re.compile(r"current ratio"), "current_ratio", "ratio"),
    (re.compile(r"debt-to-equity"), "debt_to_equity", "ratio"),
    (re.compile(r"diluted eps|\beps\b"), "eps", "eps"),
    (re.compile(r"operating cash flow"), "operating_cash_flow", "money"),
    (re.compile(r"net income"), "net_income", "money"),
    (re.compile(r"\brevenue\b"), "revenue", "money"),
]

EVALUATIVE_PHRASES = [
    "peer-leading", "industry-leading", "best-in-class", "best in class",
    "market-leading", "significantly outperform", "unmatched", "unrivaled",
    "far ahead of", "clear leader",
]

QUALIFIER_WORDS = [
    "prior", "previous", "last quarter", "compared", "up from", "down from",
    "vs.", "year-ago", "a year earlier", "year-over-year",
]


def _split_sentences(text):
    # Keep it simple and dependency-free: split on sentence-ending
    # punctuation followed by whitespace, but not on decimal points.
    raw = re.split(r"(?<!\d)(?<=[.!?])\s+(?=[A-Z(])", text.replace("\n", " "))
    return [s.strip() for s in raw if s.strip()]


def _find_period(sentence):
    m = PERIOD_RE.search(sentence)
    if m:
        return f"{m.group(1)}-Q{m.group(2)}"
    # loose textual forms like "fiscal 2024 full-year" or "Q4 2024"
    m2 = re.search(r"\bQ([1-4])\s+(20\d{2})\b", sentence)
    if m2:
        return f"{m2.group(2)}-Q{m2.group(1)}"
    m3 = re.search(r"fiscal\s+(20\d{2})", sentence, re.IGNORECASE)
    if m3:
        return f"{m3.group(1)}-FY"
    return None


# A sentence can state more than one figure ("revenue of $X, with net
# income of $Y") or restate the same metric under two framings ("Revenue
# grew N% quarter-over-quarter ... up from $M million"). Matching is
# therefore proximity-based: each metric keyword claims the nearest
# same-kind number within a short window, rather than "the first number
# in the sentence" — the latter silently mislabels the second figure in
# any two-figure sentence.
MAX_KEYWORD_VALUE_DISTANCE = 60  # characters

# If both keys matched in one sentence, drop the more generic one — it's
# almost always restating the specific one's subject, not a second fact.
MUTUALLY_EXCLUSIVE = [("revenue", "revenue_qoq_pct")]


def _numeric_candidates(sentence):
    money = [(m.start(), m.end(), float(m.group(1).replace(",", "")) * 1_000_000)
             for m in MONEY_RE.finditer(sentence)]
    percent = [(m.start(), m.end(), float(m.group(1))) for m in PERCENT_RE.finditer(sentence)]
    eps = [(m.start(), m.end(), float(m.group(1))) for m in EPS_RE.finditer(sentence)]

    reserved = [(s, e) for s, e, _ in money + percent + eps]
    reserved += [(m.start(), m.end()) for m in PERIOD_RE.finditer(sentence)]
    reserved += [(m.start(), m.end()) for m in re.finditer(r"\bQ[1-4]\s+20\d{2}\b", sentence)]
    reserved += [(m.start(), m.end()) for m in re.finditer(r"fiscal\s+20\d{2}", sentence, re.IGNORECASE)]

    ratio = []
    for m in re.finditer(r"-?\d+\.\d+|-?\d+", sentence):
        if any(s <= m.start() < e for s, e in reserved):
            continue
        ratio.append((m.start(), m.end(), float(m.group())))

    return {"money": money, "percent": percent, "eps": eps, "ratio": ratio}


def extract_claims(report_text):
    sentences = _split_sentences(report_text)
    numeric_claims = []
    evaluative_claims = []
    claim_id = 0

    for sentence in sentences:
        lower = sentence.lower()
        period = _find_period(sentence)
        has_qualifier = any(q in lower for q in QUALIFIER_WORDS)

        keyword_matches = []
        matched_keys = set()
        for pattern, metric_key, kind in METRIC_KEYWORDS:
            m = pattern.search(lower)
            if m:
                keyword_matches.append((metric_key, kind, m))
                matched_keys.add(metric_key)

        for generic, specific in MUTUALLY_EXCLUSIVE:
            if generic in matched_keys and specific in matched_keys:
                keyword_matches = [km for km in keyword_matches if km[0] != generic]

        candidates = _numeric_candidates(sentence)

        for metric_key, kind, kw_match in keyword_matches:
            kw_center = (kw_match.start() + kw_match.end()) / 2
            pool = candidates.get(kind, [])
            if not pool:
                continue
            # Prefer a value stated after the keyword ("ROA of 2.11%") —
            # this is the dominant pattern in financial prose and avoids
            # ties being broken arbitrarily when two candidates are
            # symmetric around the keyword. Fall back to nearest in
            # either direction only if nothing follows the keyword.
            forward = [c for c in pool if c[0] >= kw_match.end()]
            search_pool = forward if forward else pool
            best = min(search_pool, key=lambda c: abs(((c[0] + c[1]) / 2) - kw_center))
            distance = abs(((best[0] + best[1]) / 2) - kw_center)
            if distance > MAX_KEYWORD_VALUE_DISTANCE:
                continue
            claim_id += 1
            numeric_claims.append({
                "id": f"c{claim_id}",
                "sentence": sentence,
                "metric": metric_key,
                "value": best[2],
                "unit": kind,
                "period": period,          # None => implicit/unspecified
                "has_qualifier": has_qualifier,
            })

        if any(p in lower for p in EVALUATIVE_PHRASES):
            claim_id += 1
            evaluative_claims.append({
                "id": f"c{claim_id}",
                "sentence": sentence,
                "matched_phrases": [p for p in EVALUATIVE_PHRASES if p in lower],
            })

    return {"numeric_claims": numeric_claims, "evaluative_claims": evaluative_claims}
