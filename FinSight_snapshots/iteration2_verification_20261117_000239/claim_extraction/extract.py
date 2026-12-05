"""Extract numerical claims from a FinSight-generated report.

Rule-based (regex) extraction only. Does not calculate or verify values.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Number + unit, with optional short period phrase before the evidence citation.
# Handles both:
#   "19.15% [SYS-FY2025-RevenueGrowth]"
#   "27.88% in FY2025 [SYS-FY2025-GrossProfitMargin]"
#   "PKR 67.5 billion in FY2024 [SYS-FY2024-Revenue]"
CLAIM_RE = re.compile(
    r"""
    (?:
        (?P<pkr>PKR)\s+(?P<pkr_num>\d[\d,]*(?:\.\d+)?)\s+(?P<pkr_scale>billion|million)
      | (?P<pct_num>\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)
      | (?P<ratio_num>\d[\d,]*(?:\.\d+)?)\s*(?P<ratio>x)
    )
    (?:
        \s+in\s+FY\d{4}
      | \s+for\s+FY\d{4}
      | \s+during\s+FY\d{4}
    )?
    \s*\[(?P<evidence_id>[A-Z0-9-]+)\]
    """,
    re.IGNORECASE | re.VERBOSE,
)

PERIOD_RE = re.compile(r"\bFY\d{4}\b")
COMPARE_RE = re.compile(
    r"(?:versus|vs\.?|compared with|compared to)\s+(FY\d{4})",
    re.IGNORECASE,
)

# Map evidence-id metric suffix / nearby phrases -> human-readable metric label
EVIDENCE_METRIC_LABELS = {
    "Revenue": "Revenue",
    "NetIncome": "Net income",
    "RevenueGrowth": "Revenue growth",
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

METRIC_PHRASE_RE = re.compile(
    r"(?P<label>"
    r"revenue growth|"
    r"gross profit margin|"
    r"net profit margin|"
    r"debt-to-equity ratio|"
    r"debt-to-equity|"
    r"current ratio|"
    r"profit for the year|"
    r"consolidated revenue|"
    r"revenue"
    r")",
    re.IGNORECASE,
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_report_path() -> Path:
    return project_root() / "data" / "reports" / "generated" / "SYS_FY2025_report.txt"


def default_claims_path() -> Path:
    return project_root() / "data" / "claims" / "SYS_FY2025_claims.json"


def load_report(path: Path | None = None) -> str:
    report_path = path or default_report_path()
    return report_path.read_text(encoding="utf-8")


def split_sentences(text: str) -> list[dict[str, Any]]:
    """Split report text into sentences with character offsets."""
    results: list[dict[str, Any]] = []
    start = 0
    for match in re.finditer(r"(?<=[.!?])\s+|\n+", text):
        if match.start() > start:
            sentence = text[start : match.start()].strip()
            if sentence:
                results.append(
                    {
                        "start": start,
                        "end": match.start(),
                        "text": sentence,
                    }
                )
        start = match.end()
    tail = text[start:].strip()
    if tail:
        results.append({"start": start, "end": len(text), "text": tail})
    return results


def _parse_evidence_id(evidence_id: str) -> tuple[str | None, str | None]:
    """SYS-FY2025-RevenueGrowth -> (FY2025, RevenueGrowth)."""
    parts = evidence_id.split("-")
    if len(parts) < 3:
        return None, None
    period = parts[1]
    metric_key = "-".join(parts[2:])
    if not period.startswith("FY"):
        # handle unexpected shapes gracefully
        return None, metric_key
    return period, metric_key


def _nearest_metric_phrase(sentence: str, claim_start: int) -> str | None:
    best = None
    for match in METRIC_PHRASE_RE.finditer(sentence):
        if match.end() <= claim_start:
            cand = (match.end(), match.group("label"))
            if best is None or cand[0] > best[0]:
                best = cand
    return best[1] if best else None


def _normalize_metric_label(phrase: str | None, metric_key: str | None) -> str:
    if metric_key and metric_key in EVIDENCE_METRIC_LABELS:
        return EVIDENCE_METRIC_LABELS[metric_key]
    if phrase:
        cleaned = phrase.strip().lower()
        mapping = {
            "consolidated revenue": "Revenue",
            "revenue": "Revenue",
            "profit for the year": "Net income",
            "revenue growth": "Revenue growth",
            "gross profit margin": "Gross profit margin",
            "net profit margin": "Net profit margin",
            "debt-to-equity ratio": "Debt-to-equity",
            "debt-to-equity": "Debt-to-equity",
            "current ratio": "Current ratio",
        }
        return mapping.get(cleaned, phrase.strip())
    return metric_key or "Unknown"


def _comparison_period(
    sentence: str,
    claim_period: str | None,
    claim_start: int,
) -> str | None:
    """Attach comparison_period only to the leading/current claim in a comparison."""
    # "versus FY2024" / "vs FY2024"
    match = COMPARE_RE.search(sentence)
    if match and claim_period and claim_period != match.group(1):
        return match.group(1)

    # "..., compared with ... in FY2024" — only claims before that phrase get the compare period
    compared = re.search(r"compared with|compared to", sentence, re.I)
    if compared and claim_start < compared.start():
        after = sentence[compared.end() :]
        periods_after = PERIOD_RE.findall(after)
        if periods_after and claim_period and periods_after[0] != claim_period:
            return periods_after[0]
    return None


def extract_claims_from_sentence(sentence: str, sentence_index: int) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []

    for match in CLAIM_RE.finditer(sentence):
        evidence_id = match.group("evidence_id")
        period_from_id, metric_key = _parse_evidence_id(evidence_id)

        if match.group("pkr"):
            claimed_value = float(match.group("pkr_num").replace(",", ""))
            scale = match.group("pkr_scale").lower()
            unit = f"PKR_{scale}"
            display_unit = "PKR billion" if scale == "billion" else "PKR million"
        elif match.group("pct"):
            claimed_value = float(match.group("pct_num").replace(",", ""))
            unit = "%"
            display_unit = "%"
        else:
            claimed_value = float(match.group("ratio_num").replace(",", ""))
            unit = "x"
            display_unit = "x"

        phrase = _nearest_metric_phrase(sentence, match.start())
        metric = _normalize_metric_label(phrase, metric_key)

        # Prefer period encoded in evidence ID; fall back to nearest FY in sentence.
        period = period_from_id
        if period is None:
            periods = PERIOD_RE.findall(sentence[: match.start() + 1]) or PERIOD_RE.findall(sentence)
            period = periods[-1] if periods else None

        claim = {
            "metric": metric,
            "metric_key": metric_key,
            "claimed_value": claimed_value,
            "unit": unit,
            "display_unit": display_unit,
            "period": period,
            "comparison_period": _comparison_period(sentence, period, match.start()),
            "evidence_id": evidence_id,
            "sentence": sentence,
            "sentence_index": sentence_index,
            "span_in_sentence": {
                "start": match.start(),
                "end": match.end(),
                "text": match.group(0),
            },
        }
        claims.append(claim)

    return claims


def extract_claims(report_text: str) -> list[dict[str, Any]]:
    sentences = split_sentences(report_text)
    extracted: list[dict[str, Any]] = []

    for index, item in enumerate(sentences):
        sentence = item["text"]
        # Skip header / disclaimer lines that are not financial narrative.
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
        if sentence.startswith("Periods covered:"):
            continue
        if sentence.startswith("Generation mode:"):
            continue

        for claim in extract_claims_from_sentence(sentence, index):
            extracted.append(claim)

    # Assign claim IDs after full extraction order is known.
    for i, claim in enumerate(extracted, start=1):
        claim["claim_id"] = f"C{i:03d}"

    return extracted


def build_claims_document(
    report_text: str,
    *,
    report_path: Path,
    entity: str = "SYS",
) -> dict[str, Any]:
    claims = extract_claims(report_text)
    return {
        "entity": entity,
        "source_report": str(report_path),
        "extraction_method": "regex",
        "claim_count": len(claims),
        "claims": claims,
        "note": (
            "Claims are extracted from the generated report only. "
            "No calculation or verification is performed in this module."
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
) -> dict[str, Any]:
    src = report_path or default_report_path()
    text = load_report(src)
    document = build_claims_document(text, report_path=src)
    out = save_claims(document, claims_path)
    document["_output_path"] = str(out)
    return document


if __name__ == "__main__":
    result = run_extract()
    print(f"Wrote {result['_output_path']}")
    print(f"Claims: {result['claim_count']}")
    for claim in result["claims"]:
        print(
            f"  {claim['claim_id']}: {claim['metric']}={claim['claimed_value']} "
            f"{claim['unit']} {claim['period']} [{claim['evidence_id']}]"
        )
