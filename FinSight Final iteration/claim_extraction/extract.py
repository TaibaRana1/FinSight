"""Extract numerical and qualitative claims from FinSight and external reports.

Combines deterministic regex/NLP heuristics with optional LLM assistance.
Does not calculate or verify values.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path
from typing import Any

import sys as _sys

_FFI_ROOT = str(Path(__file__).resolve().parents[1])
if _FFI_ROOT not in _sys.path:
    _sys.path.insert(0, _FFI_ROOT)

from run_context import get_context  # noqa: E402

# Cited FinSight format: number + optional period + [Evidence-ID]
CLAIM_RE = re.compile(
    r"""
    (?:
        (?P<pkr>PKR)\s+(?P<pkr_num>-?\d[\d,]*(?:\.\d+)?)\s+(?P<pkr_scale>billion|million)
      | (?<![\w.])(?P<pct_num>-?\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)
      | (?<![\w.])(?P<ratio_num>-?\d[\d,]*(?:\.\d+)?)\s*(?P<ratio>x)
    )
    (?:
        \s+in\s+FY\d{4}
      | \s+for\s+FY\d{4}
      | \s+during\s+FY\d{4}
      | \s+(?:versus|vs\.?|compared\s+with|compared\s+to)\s+FY\d{4}
    )?
    \s*\[(?P<evidence_id>[A-Z0-9-]+)\]
    """,
    re.IGNORECASE | re.VERBOSE,
)

# External / uncited numerical claims
UNCITED_MONEY_RE = re.compile(
    r"(?:PKR|Rs\.?)\s*(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<scale>billion|million|bn|mn))?",
    re.I,
)
UNCITED_PCT_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*%")
UNCITED_RATIO_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*x\b", re.I)

PERIOD_RE = re.compile(r"\bFY\d{4}\b")
COMPARE_RE = re.compile(
    r"(?:versus|vs\.?|compared with|compared to)\s+(FY\d{4})",
    re.IGNORECASE,
)

EVIDENCE_METRIC_LABELS = {
    "Revenue": "Revenue",
    "NetIncome": "Net income",
    "RevenueGrowth": "Revenue growth",
    "NetProfitGrowth": "Net profit growth",
    "GrossProfitMargin": "Gross profit margin",
    "NetProfitMargin": "Net profit margin",
    "DebtToEquity": "Debt-to-equity",
    "CurrentRatio": "Current ratio",
    "CostOfRevenue": "Cost of revenue",
    "GrossProfit": "Gross profit",
    "CurrentAssets": "Current assets",
    "CurrentLiabilities": "Current liabilities",
    "TotalLiabilities": "Total liabilities",
    "TotalEquity": "Total equity",
}

# Ordered most-specific first for local metric binding
METRIC_PATTERNS: list[tuple[re.Pattern[str], str, str, set[str]]] = [
    (re.compile(r"net\s+profit\s+growth|profit\s+growth|earnings\s+growth", re.I), "NetProfitGrowth", "Net profit growth", {"percent"}),
    (re.compile(r"revenue\s+growth|y/?o/?y\s+growth|year[- ]over[- ]year\s+growth", re.I), "RevenueGrowth", "Revenue growth", {"percent"}),
    (re.compile(r"gross\s+profit\s+margin|gross\s+margin", re.I), "GrossProfitMargin", "Gross profit margin", {"percent"}),
    (re.compile(r"net\s+profit\s+margin|net\s+margin", re.I), "NetProfitMargin", "Net profit margin", {"percent"}),
    (re.compile(r"debt[- ]to[- ]equity|leverage\s+ratio", re.I), "DebtToEquity", "Debt-to-equity", {"ratio"}),
    (re.compile(r"current\s+ratio", re.I), "CurrentRatio", "Current ratio", {"ratio"}),
    (re.compile(r"profit\s+for\s+the\s+year|profit\s+after\s+tax|net\s+profit|net\s+income", re.I), "NetIncome", "Net income", {"money"}),
    (re.compile(r"gross\s+profit", re.I), "GrossProfit", "Gross profit", {"money"}),
    (re.compile(r"cost\s+of\s+revenue|cost\s+of\s+sales", re.I), "CostOfRevenue", "Cost of revenue", {"money"}),
    (re.compile(r"consolidated\s+revenue|\brevenue\b|\bnet\s+sales\b", re.I), "Revenue", "Revenue", {"money"}),
]

QUALITATIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("risk", re.compile(r"\b(risk|uncertainty|volatil|exposure|headwind|challenge)s?\b", re.I)),
    ("outlook", re.compile(r"\b(outlook|expect|forecast|guidance|ahead|prospect)s?\b", re.I)),
    ("performance_qualitative", re.compile(r"\b(strong|solid|robust|improved|weak|soft|resilient)\b", re.I)),
    ("analytical_conclusion", re.compile(r"\b(indicates?|suggests?|implies?|reflects?|driven by|attributable)\b", re.I)),
]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_report_path() -> Path:
    return get_context().report_txt_path


def default_claims_path() -> Path:
    return get_context().claims_path


def load_report(path: Path | None = None) -> str:
    report_path = path or default_report_path()
    return report_path.read_text(encoding="utf-8")


def split_sentences(text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    start = 0
    for match in re.finditer(r"(?<=[.!?])\s+|\n+", text):
        if match.start() > start:
            sentence = text[start : match.start()].strip()
            if sentence:
                results.append({"start": start, "end": match.start(), "text": sentence})
        start = match.end()
    tail = text[start:].strip()
    if tail:
        results.append({"start": start, "end": len(text), "text": tail})
    return results


def _parse_evidence_id(evidence_id: str) -> tuple[str | None, str | None]:
    parts = evidence_id.split("-")
    if len(parts) < 3:
        return None, None
    # SYS-REF-FY2024-Revenue or SYS-FY2025-RevenueGrowth
    if parts[1] == "REF" and len(parts) >= 4:
        return parts[2], "-".join(parts[3:])
    period = parts[1]
    metric_key = "-".join(parts[2:])
    if not period.startswith("FY"):
        return None, metric_key
    return period, metric_key


def nearest_metric(sentence: str, pos: int, wanted_kinds: set[str]) -> tuple[str | None, str | None]:
    """Bind metric using the closest phrase in a local window before the number."""
    window_start = max(0, pos - 90)
    local = sentence[window_start:pos]
    local_hits: list[tuple[int, str, str]] = []
    for rx, key, label, kinds in METRIC_PATTERNS:
        if kinds.isdisjoint(wanted_kinds):
            continue
        for m in rx.finditer(local):
            local_hits.append((m.end(), key, label))
    if local_hits:
        local_hits.sort(key=lambda t: t[0])
        return local_hits[-1][1], local_hits[-1][2]

    # Fallback: nearest earlier metric in full sentence with matching kind
    best = None
    for rx, key, label, kinds in METRIC_PATTERNS:
        if kinds.isdisjoint(wanted_kinds):
            continue
        for m in rx.finditer(sentence):
            if m.end() <= pos:
                cand = (m.end(), key, label)
                if best is None or cand[0] > best[0]:
                    best = cand
    if best:
        return best[1], best[2]
    return None, None


def _normalize_metric_label(phrase: str | None, metric_key: str | None) -> str:
    if metric_key and metric_key in EVIDENCE_METRIC_LABELS:
        return EVIDENCE_METRIC_LABELS[metric_key]
    if phrase:
        return phrase.strip()
    return metric_key or "Unknown"


def _comparison_period(sentence: str, claim_period: str | None, claim_start: int) -> str | None:
    match = COMPARE_RE.search(sentence)
    if match and claim_period and claim_period != match.group(1):
        return match.group(1)
    compared = re.search(r"compared with|compared to", sentence, re.I)
    if compared and claim_start < compared.start():
        after = sentence[compared.end() :]
        periods_after = PERIOD_RE.findall(after)
        if periods_after and claim_period and periods_after[0] != claim_period:
            return periods_after[0]
    return None


def _base_claim(**kwargs: Any) -> dict[str, Any]:
    claim = {
        "claim_id": None,
        "original_text": kwargs.get("sentence"),
        "claim_category": kwargs.get("claim_category", "numerical"),
        "metric": kwargs.get("metric"),
        "metric_key": kwargs.get("metric_key"),
        "claimed_value": kwargs.get("claimed_value"),
        "unit": kwargs.get("unit"),
        "display_unit": kwargs.get("display_unit"),
        "currency": kwargs.get("currency"),
        "period": kwargs.get("period"),
        "comparison_period": kwargs.get("comparison_period"),
        "claim_context": kwargs.get("sentence"),
        "source_document": kwargs.get("source_document"),
        "evidence_id": kwargs.get("evidence_id"),
        "source_page": kwargs.get("source_page"),
        "source_filing": kwargs.get("source_filing"),
        "filing_year": kwargs.get("filing_year"),
        # original = AR2024 filing; restated = AR2025 comparative FY2024. None = unset.
        "value_basis": kwargs.get("value_basis"),
        "extraction_confidence": kwargs.get("extraction_confidence", "high"),
        "verification_status": "pending",
        "sentence": kwargs.get("sentence"),
        "sentence_index": kwargs.get("sentence_index"),
        "span_in_sentence": kwargs.get("span_in_sentence"),
        "extraction_method": kwargs.get("extraction_method", "regex"),
    }
    return claim


def enrich_claims_with_provenance(
    claims: list[dict[str, Any]],
    cleaned: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Attach source_filing / value_basis from cleaned evidence when available.

    Does not invent a basis when evidence metadata is missing — leaves value_basis
    unset so verification can mark ambiguous FY2024 restatement metrics Unverifiable.
    """
    ctx = get_context()
    prior, cur_doc, prev_doc = ctx.prev, ctx.cur_doc, ctx.prev_doc
    if cleaned is None:
        clean_path = ctx.clean_path
        if clean_path.exists():
            cleaned = json.loads(clean_path.read_text(encoding="utf-8"))
    if not cleaned:
        return claims

    by_id = {
        r.get("evidence_id"): r
        for r in (cleaned.get("records") or [])
        if r.get("evidence_id")
    }
    # Also index nested fields (includes role / value_basis)
    for period, block in (cleaned.get("periods") or {}).items():
        for metric, field in (block.get("fields") or {}).items():
            eid = field.get("evidence_id")
            if eid:
                by_id[eid] = {**field, "period": period, "metric": metric}

    preferred_fy2024 = (
        ((cleaned.get("periods") or {}).get(prior) or {}).get("preferred_basis") or ""
    ) if prior else ""

    for claim in claims:
        if claim.get("value_basis"):
            continue
        eid = claim.get("evidence_id")
        fact = by_id.get(eid) if eid else None
        period = claim.get("period") or (fact or {}).get("period")
        if fact:
            role = str(fact.get("role") or "").lower()
            source = str(fact.get("source") or "")
            if fact.get("value_basis"):
                claim["value_basis"] = str(fact["value_basis"]).strip().lower()
            elif role == "restated_comparative" or "restated" in role:
                claim["value_basis"] = "restated"
            elif prior and period == prior and source.upper().startswith(cur_doc):
                claim["value_basis"] = "restated"
            elif prev_doc and prev_doc in source.upper() and "original" in source.lower():
                claim["value_basis"] = "original"
            if source:
                claim["source_filing"] = source
                year_match = re.search(r"(20\d{2})", source)
                if year_match:
                    claim["filing_year"] = int(year_match.group(1))
        elif prior and period == prior and "restated" in str(preferred_fy2024).lower():
            # Computed prior-period metrics in the generation store use restated inputs.
            claim["value_basis"] = "restated"
            claim["source_filing"] = claim.get("source_filing") or cur_doc
            claim["filing_year"] = claim.get("filing_year") or int(cur_doc[2:])
    return claims


def extract_cited_claims_from_sentence(sentence: str, sentence_index: int) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for match in CLAIM_RE.finditer(sentence):
        evidence_id = match.group("evidence_id")
        period_from_id, metric_key = _parse_evidence_id(evidence_id)

        if match.group("pkr"):
            claimed_value = float(match.group("pkr_num").replace(",", ""))
            scale = match.group("pkr_scale").lower()
            unit = f"PKR_{scale}"
            display_unit = "PKR billion" if scale == "billion" else "PKR million"
            kinds = {"money"}
            currency = "PKR"
        elif match.group("pct"):
            claimed_value = float(match.group("pct_num").replace(",", ""))
            unit = "%"
            display_unit = "%"
            kinds = {"percent"}
            currency = None
        else:
            claimed_value = float(match.group("ratio_num").replace(",", ""))
            unit = "x"
            display_unit = "x"
            kinds = {"ratio"}
            currency = None

        # Prefer evidence-id metric; local phrase only as fallback / cross-check
        phrase_key, phrase_label = nearest_metric(sentence, match.start(), kinds)
        if metric_key:
            metric = _normalize_metric_label(phrase_label, metric_key)
            confidence = "high"
            # If local phrase strongly disagrees with evidence id growth type, flag
            if (
                phrase_key
                and metric_key in {"RevenueGrowth", "NetProfitGrowth"}
                and phrase_key in {"RevenueGrowth", "NetProfitGrowth"}
                and phrase_key != metric_key
            ):
                confidence = "medium"
        else:
            metric_key = phrase_key
            metric = _normalize_metric_label(phrase_label, phrase_key)
            confidence = "medium" if metric_key else "low"

        period = period_from_id
        if period is None:
            periods = PERIOD_RE.findall(sentence[: match.start() + 1]) or PERIOD_RE.findall(sentence)
            period = periods[-1] if periods else None

        claims.append(
            _base_claim(
                claim_category="numerical",
                metric=metric,
                metric_key=metric_key,
                claimed_value=claimed_value,
                unit=unit,
                display_unit=display_unit,
                currency=currency,
                period=period,
                comparison_period=_comparison_period(sentence, period, match.start()),
                evidence_id=evidence_id,
                sentence=sentence,
                sentence_index=sentence_index,
                span_in_sentence={"start": match.start(), "end": match.end(), "text": match.group(0)},
                extraction_confidence=confidence,
                extraction_method="regex_cited",
            )
        )
    return claims


def extract_uncited_numerical_claims(
    sentence: str,
    sentence_index: int,
    *,
    default_period: str | None = None,
    entity: str | None = None,
    source_document: str | None = None,
) -> list[dict[str, Any]]:
    """Extract numerical claims that do not carry [Evidence-ID] citations."""
    # Skip if sentence already has cited claims covering the same spans heavily
    if CLAIM_RE.search(sentence):
        # Still allow uncited metrics in mixed sentences, but avoid duplicating cited spans
        cited_spans = [(m.start(), m.end()) for m in CLAIM_RE.finditer(sentence)]
    else:
        cited_spans = []

    def overlaps(start: int, end: int) -> bool:
        return any(not (end <= a or start >= b) for a, b in cited_spans)

    claims: list[dict[str, Any]] = []

    for m in UNCITED_MONEY_RE.finditer(sentence):
        if overlaps(m.start(), m.end()):
            continue
        key, label = nearest_metric(sentence, m.start(), {"money"})
        if not key:
            continue
        value = float(m.group("num").replace(",", ""))
        scale = (m.group("scale") or "").lower()
        if scale in {"billion", "bn"}:
            unit = "PKR_billion"
        elif scale in {"million", "mn"}:
            unit = "PKR_million"
        else:
            unit = "PKR"
        periods = PERIOD_RE.findall(sentence) or ([default_period] if default_period else [])
        period = periods[0] if periods else default_period
        claims.append(
            _base_claim(
                claim_category="numerical",
                metric=label,
                metric_key=key,
                claimed_value=value,
                unit=unit,
                display_unit=unit,
                currency="PKR",
                period=period,
                comparison_period=_comparison_period(sentence, period, m.start()),
                evidence_id=None,
                sentence=sentence,
                sentence_index=sentence_index,
                span_in_sentence={"start": m.start(), "end": m.end(), "text": m.group(0)},
                extraction_confidence="medium",
                extraction_method="regex_uncited",
                source_document=source_document,
            )
        )

    for m in UNCITED_PCT_RE.finditer(sentence):
        if overlaps(m.start(), m.end()):
            continue
        key, label = nearest_metric(sentence, m.start(), {"percent"})
        if not key:
            continue
        periods = PERIOD_RE.findall(sentence) or ([default_period] if default_period else [])
        period = periods[0] if periods else default_period
        comparison = _comparison_period(sentence, period, m.start())
        if key in {"RevenueGrowth", "NetProfitGrowth"} and not comparison and period and period.startswith("FY"):
            comparison = f"FY{int(period[2:]) - 1}"
        claims.append(
            _base_claim(
                claim_category="growth" if "Growth" in (key or "") else "numerical",
                metric=label,
                metric_key=key,
                claimed_value=float(m.group("num")),
                unit="%",
                display_unit="%",
                period=period,
                comparison_period=comparison,
                evidence_id=None,
                sentence=sentence,
                sentence_index=sentence_index,
                span_in_sentence={"start": m.start(), "end": m.end(), "text": m.group(0)},
                extraction_confidence="medium",
                extraction_method="regex_uncited",
                source_document=source_document,
            )
        )

    for m in UNCITED_RATIO_RE.finditer(sentence):
        if overlaps(m.start(), m.end()):
            continue
        key, label = nearest_metric(sentence, m.start(), {"ratio"})
        if not key:
            continue
        periods = PERIOD_RE.findall(sentence) or ([default_period] if default_period else [])
        period = periods[0] if periods else default_period
        claims.append(
            _base_claim(
                claim_category="ratio",
                metric=label,
                metric_key=key,
                claimed_value=float(m.group("num")),
                unit="x",
                display_unit="x",
                period=period,
                evidence_id=None,
                sentence=sentence,
                sentence_index=sentence_index,
                span_in_sentence={"start": m.start(), "end": m.end(), "text": m.group(0)},
                extraction_confidence="medium",
                extraction_method="regex_uncited",
                source_document=source_document,
            )
        )

    for c in claims:
        c["entity"] = entity
    return claims


def extract_qualitative_claims(
    sentence: str,
    sentence_index: int,
    *,
    source_document: str | None = None,
) -> list[dict[str, Any]]:
    if len(sentence) < 40:
        return []
    # Skip pure header lines
    if sentence.startswith(("GENERATED", "FINSIGHT", "Company:", "Basis:", "Currency:", "1.", "2.", "3.")):
        # Allow numbered analytical sections with substance
        if re.match(r"^\d+\.\s+\S+$", sentence.strip()):
            return []
    claims: list[dict[str, Any]] = []
    for category, pattern in QUALITATIVE_PATTERNS:
        match = pattern.search(sentence)
        if not match:
            continue
        # Avoid treating sentences that are only numerical citations as qualitative
        if CLAIM_RE.search(sentence) and category == "performance_qualitative":
            # still allow if qualitative adjective present near prose
            pass
        periods = PERIOD_RE.findall(sentence)
        claims.append(
            _base_claim(
                claim_category=category,
                metric=None,
                metric_key=None,
                claimed_value=None,
                unit=None,
                period=periods[0] if periods else None,
                comparison_period=periods[1] if len(periods) > 1 else None,
                evidence_id=None,
                sentence=sentence,
                sentence_index=sentence_index,
                span_in_sentence={"start": match.start(), "end": match.end(), "text": match.group(0)},
                extraction_confidence="medium",
                extraction_method="qualitative_regex",
                source_document=source_document,
            )
        )
        # one qualitative category hit per sentence is enough to avoid spam
        break
    return claims


def _llm_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and importlib.util.find_spec("anthropic") is not None


def llm_assist_claims(text: str, deterministic: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Optional LLM pass to propose additional structured claims; validated lightly."""
    if not _llm_available():
        return []
    import anthropic

    prompt = {
        "instructions": (
            "Extract additional financial claims not already listed. Return JSON list with keys: "
            "metric_key, metric, claimed_value, unit, period, comparison_period, sentence, "
            "claim_category, extraction_confidence. "
            "Do not invent numbers. Distinguish RevenueGrowth from NetProfitGrowth carefully."
        ),
        "existing_claim_count": len(deterministic),
        "text": text[:12000],
    }
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=os.getenv("FINSIGHT_MODEL", "claude-sonnet-4-5"),
        max_tokens=1500,
        system="Return ONLY a JSON array. No markdown.",
        messages=[{"role": "user", "content": json.dumps(prompt)}],
    )
    raw = "".join(block.text for block in msg.content if block.type == "text").strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        sentence = item.get("sentence") or ""
        if item.get("claimed_value") is None and item.get("claim_category") not in {
            "risk",
            "outlook",
            "performance_qualitative",
            "analytical_conclusion",
        }:
            continue
        out.append(
            _base_claim(
                claim_category=item.get("claim_category") or "numerical",
                metric=item.get("metric"),
                metric_key=item.get("metric_key"),
                claimed_value=item.get("claimed_value"),
                unit=item.get("unit"),
                display_unit=item.get("unit"),
                period=item.get("period"),
                comparison_period=item.get("comparison_period"),
                evidence_id=None,
                sentence=sentence,
                sentence_index=None,
                span_in_sentence={"start": 0, "end": len(sentence), "text": sentence[:180]},
                extraction_confidence=item.get("extraction_confidence") or "low",
                extraction_method="llm_assist",
            )
        )
    return out


def extract_claims(
    report_text: str,
    *,
    include_uncited: bool = True,
    include_qualitative: bool = True,
    use_llm_assist: bool = False,
    default_period: str | None = "FY2025",
    entity: str | None = "SYS",
    source_document: str | None = None,
) -> list[dict[str, Any]]:
    sentences = split_sentences(report_text)
    extracted: list[dict[str, Any]] = []

    for index, item in enumerate(sentences):
        sentence = item["text"]
        if sentence.startswith("GENERATED TEST REPORT"):
            continue
        if sentence.startswith("This document is a generated test report"):
            continue
        if sentence.startswith("Company:"):
            continue
        if sentence.startswith("Basis:"):
            continue
        if sentence.startswith("Currency:"):
            continue
        if sentence.startswith("Periods covered:") or sentence.startswith("Period covered:"):
            continue
        if sentence.startswith("Generation mode:"):
            continue

        for claim in extract_cited_claims_from_sentence(sentence, index):
            claim["source_document"] = source_document
            extracted.append(claim)

        if include_uncited:
            extracted.extend(
                extract_uncited_numerical_claims(
                    sentence,
                    index,
                    default_period=default_period,
                    entity=entity,
                    source_document=source_document,
                )
            )
        if include_qualitative:
            extracted.extend(
                extract_qualitative_claims(
                    sentence,
                    index,
                    source_document=source_document,
                )
            )

    if use_llm_assist:
        extracted.extend(llm_assist_claims(report_text, extracted))

    # Deduplicate by metric/period/value/unit/category/span text
    deduped: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for claim in extracted:
        sig = (
            claim.get("claim_category"),
            claim.get("metric_key"),
            claim.get("period"),
            claim.get("claimed_value"),
            claim.get("unit"),
            (claim.get("span_in_sentence") or {}).get("text"),
        )
        if sig in seen:
            continue
        seen.add(sig)
        deduped.append(claim)

    for i, claim in enumerate(deduped, start=1):
        claim["claim_id"] = f"C{i:03d}"
    return deduped


# Back-compat alias used by older callers
extract_claims_from_sentence = extract_cited_claims_from_sentence


def build_claims_document(
    report_text: str,
    *,
    report_path: Path,
    entity: str | None = None,
    include_uncited: bool = False,
    include_qualitative: bool = True,
    use_llm_assist: bool = False,
) -> dict[str, Any]:
    # For FinSight-generated reports, cited extraction is primary; qualitative optional.
    ctx = get_context()
    entity = entity or ctx.ticker
    claims = extract_claims(
        report_text,
        include_uncited=include_uncited,
        include_qualitative=include_qualitative,
        use_llm_assist=use_llm_assist,
        default_period=ctx.cur,
        entity=entity,
        source_document=str(report_path),
    )
    enrich_claims_with_provenance(claims)
    return {
        "entity": entity,
        "source_report": str(report_path),
        "extraction_method": "hybrid_regex_qualitative" + ("_llm" if use_llm_assist else ""),
        "claim_count": len(claims),
        "numerical_claim_count": sum(1 for c in claims if c.get("claimed_value") is not None),
        "qualitative_claim_count": sum(1 for c in claims if c.get("claimed_value") is None),
        "claims": claims,
        "note": (
            "Claims extracted from report text. Numerical verification is performed separately. "
            "Qualitative claims are marked pending/unverifiable unless linked evidence exists. "
            f"{ctx.prev or 'Prior-period'} claims may carry value_basis=restated|original "
            "when evidence metadata provides it."
        ),
    }


def save_claims(document: dict[str, Any], path: Path | None = None) -> Path:
    out = path or default_claims_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(document, fh, indent=2)
        fh.write("\n")
    return out


def run_extract(
    report_path: Path | None = None,
    claims_path: Path | None = None,
    *,
    include_qualitative: bool = True,
    use_llm_assist: bool = False,
) -> dict[str, Any]:
    src = report_path or default_report_path()
    text = load_report(src)
    document = build_claims_document(
        text,
        report_path=src,
        include_uncited=False,
        include_qualitative=include_qualitative,
        use_llm_assist=use_llm_assist,
    )
    out = save_claims(document, claims_path)
    document["_output_path"] = str(out)
    return document


if __name__ == "__main__":
    result = run_extract()
    print(f"Wrote {result['_output_path']}")
    print(f"Claims: {result['claim_count']} (numerical={result['numerical_claim_count']}, qualitative={result['qualitative_claim_count']})")
    for claim in result["claims"]:
        print(
            f"  {claim['claim_id']}: cat={claim.get('claim_category')} "
            f"{claim.get('metric')}={claim.get('claimed_value')} {claim.get('unit')} "
            f"{claim.get('period')} [{claim.get('evidence_id')}]"
        )
