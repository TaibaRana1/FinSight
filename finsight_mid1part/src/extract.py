"""Claim extraction: report text -> atomic numeric claims with character spans.
Rule-based by default (deterministic, testable); optional LLM extraction with the same output."""
from __future__ import annotations
import json, re
from .schema import Claim
from . import llm

PERIOD_RE = re.compile(r"Q([1-4])[\s-]*(?:FY)?\s*(\d{4})|(?:FY|fiscal(?:\s+year)?)\s*(\d{4})", re.I)
NUM_RE = re.compile(r"(?P<neg>(?<![\w.])[-−])?(?P<dollar>\$)?\s?(?P<num>\d[\d,]*(?:\.\d+)?)\s?"
                    r"(?P<suf>%|percent\b|times\b|x\b|trillion\b|billion\b|bn\b|million\b|mn\b|[BM]\b)?", re.I)
SCALE = {"trillion": 1e6, "billion": 1e3, "bn": 1e3, "b": 1e3, "million": 1, "mn": 1, "m": 1}

# (regex, metric, kind) - nearest compatible keyword before the number wins
KEYWORDS = [
    (r"(?:revenue|sales)\b[^.%$]{0,40}?(?:growth|grew|rose|increased|declined|fell|decreased)", "RevenueGrowth", "percent"),
    (r"gross (?:profit )?margin", "GrossMargin", "percent"),
    (r"net (?:profit |income )?margin|profit margin", "NetMargin", "percent"),
    (r"debt[- ]to[- ]equity|leverage", "DebtToEquity", "ratio"),
    (r"current ratio", "CurrentRatio", "ratio"),
    (r"earnings per share|\beps\b|per share", "EPS", "usd"),
    (r"revenue|net sales|total sales|sales", "Revenue", "usd"),
    (r"net income|net profit|profit|earnings", "NetIncome", "usd"),
    (r"total assets|assets", "TotalAssets", "usd"),
    (r"current assets", "CurrentAssets", "usd"),
    (r"current liabilities", "CurrentLiabilities", "usd"),
    (r"total liabilities|liabilities", "TotalLiabilities", "usd"),
    (r"shareholders[’']? equity|stockholders[’']? equity|total equity", "TotalEquity", "usd"),
]
KW = [(re.compile(p, re.I), m, k) for p, m, k in KEYWORDS]


def norm_period(m: re.Match) -> str:
    return f"Q{m.group(1)}-{m.group(2)}" if m.group(1) else f"FY{m.group(3)}"


def sentences(text: str):
    start = 0
    for m in re.finditer(r"(?<=[.!?])\s+|\n+", text):
        if m.start() > start:
            yield start, text[start:m.start()]
        start = m.end()
    if start < len(text):
        yield start, text[start:]


def _nearest(masked: str, pos: int, kinds: set[str]):
    best = None
    for rx, metric, kind in KW:
        if kind not in kinds:
            continue
        for m in rx.finditer(masked):
            if m.end() <= pos:
                cand = (m.end(), m.end() - m.start(), metric)
                if best is None or cand[:2] > best[:2]:
                    best = cand
    if best is None:                       # fallback: first keyword after the number
        after = None
        for rx, metric, kind in KW:
            if kind in kinds:
                m = rx.search(masked, pos)
                if m and (after is None or m.start() < after[0]):
                    after = (m.start(), metric)
        return after[1] if after else None
    return best[2]


def extract_rules(text: str) -> list[Claim]:
    claims, last_period = [], None
    for off, sent in sentences(text):
        cited = [c.strip() for grp in re.findall(r"\[([^\]]+)\]", sent) for c in grp.split(",")]
        masked = re.sub(r"\[[^\]]*\]", lambda m: " " * len(m.group()), sent)       # hide evidence IDs
        period_m = PERIOD_RE.search(masked)
        period = norm_period(period_m) if period_m else last_period
        last_period = period
        masked = PERIOD_RE.sub(lambda m: " " * len(m.group()), masked)               # hide period tokens
        for m in NUM_RE.finditer(masked):
            suf = (m.group("suf") or "").lower()
            dollar = bool(m.group("dollar"))
            num_s = m.group("num")
            val = float(num_s.replace(",", ""))
            dec = len(num_s.split(".")[1]) if "." in num_s else 0
            if suf in ("%", "percent"):
                kinds, unit, scale = {"percent"}, "percent", 1.0
            elif suf in ("x", "times"):
                kinds, unit, scale = {"ratio"}, "ratio", 1.0
            elif dollar or suf in SCALE:
                kinds, unit, scale = {"usd"}, "USD_millions", SCALE.get(suf, 1.0)
            else:
                kinds, unit, scale = {"ratio"}, "ratio", 1.0
                if not _nearest(masked, m.start(), kinds):   # bare number, no ratio keyword: ignore
                    continue
            metric = _nearest(masked, m.start(), kinds)
            if kinds == {"usd"} and metric == "EPS":
                unit, scale = "USD", 1.0
            s0 = m.start("dollar") if dollar else m.start("num")
            e0 = m.end("suf") if m.group("suf") else m.end("num")
            sign = -1.0 if m.group("neg") else 1.0
            if kinds == {"percent"} and re.search(r"declin|fell|decreas|drop|down|lower|contract|shrank",
                                                  masked[max(0, m.start() - 25):m.start()], re.I):
                sign = -1.0
            claims.append(Claim(text=text[off + s0:off + e0], sentence=sent.strip(), metric=metric,
                                period=period, value=sign * val * scale, unit=unit,
                                tol_abs=0.5 * 10 ** (-dec) * scale, start=off + s0, end=off + e0,
                                cited_ids=cited))
    return claims


LLM_SYSTEM = """Extract every numeric claim from the financial report as JSON, no prose.
Return a JSON list; each item: {"entity": ticker like "AAPL" or null,
"text": exact number substring as written (e.g. "$391.0 billion"),
"sentence": the full sentence, "metric": one of Revenue, NetIncome, EPS, RevenueGrowth, GrossMargin,
NetMargin, DebtToEquity, CurrentRatio, TotalAssets, TotalLiabilities, TotalEquity, CurrentAssets,
CurrentLiabilities or null, "period": "FY2024" or "Q3-2024" or null, "value": number as written
without unit conversion}. Do not invent or recalculate numbers."""


def extract_llm(text: str, entity: str | None = None) -> list[Claim]:
    """LLM proposes (entity, metric, period, value); spans/units still come from rule parsing."""
    raw = llm.complete(LLM_SYSTEM, text, max_tokens=2000)
    items = json.loads(re.sub(r"```(?:json)?", "", raw).strip())
    rule = {(c.start, c.end): c for c in extract_rules(text)}
    out, used = [], set()
    for it in items:
        i = text.find(it["text"])
        if i < 0:
            continue
        base = next((c for (s, e), c in rule.items() if s <= i < e or i <= s < i + len(it["text"])), None)
        if base is None or (base.start, base.end) in used:
            continue
        used.add((base.start, base.end))
        out.append(base.model_copy(update={
            "entity": it.get("entity") or entity or base.entity,
            "metric": it.get("metric") or base.metric,
            "period": it.get("period") or base.period,
        }))
    return out


def extract_claims(text: str, use_llm: bool = False, entity: str | None = None) -> list[Claim]:
    if use_llm and llm.available():
        try:
            claims = extract_llm(text, entity=entity)
            if entity:
                return [c.model_copy(update={"entity": c.entity or entity}) for c in claims]
            return claims
        except Exception:
            pass
    claims = extract_rules(text)
    if entity:
        return [c.model_copy(update={"entity": entity}) for c in claims]
    return claims
