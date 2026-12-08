"""Verification rules: unit conversion, tolerances, temporal/evidence helpers.

No LLM. No hardcoded company values.
"""
from __future__ import annotations

import math
import re
from typing import Any

STATUS_SUPPORTED = "Supported"
STATUS_CONTRADICTED = "Contradicted"
STATUS_UNVERIFIABLE = "Unverifiable"

# FY2024 comparative provenance (original AR2024 filing vs restated in AR2025)
VALUE_BASIS_ORIGINAL = "original"
VALUE_BASIS_RESTATED = "restated"
VALUE_BASIS_VALUES = {VALUE_BASIS_ORIGINAL, VALUE_BASIS_RESTATED}

# Metric keys used in cleaned / metrics JSON
SOURCE_FACT_KEYS = {
    "Revenue",
    "CostOfRevenue",
    "GrossProfit",
    "NetIncome",
    "CurrentAssets",
    "CurrentLiabilities",
    "TotalLiabilities",
    "TotalEquity",
}

COMPUTED_METRIC_KEYS = {
    "RevenueGrowth",
    "NetProfitGrowth",
    "GrossProfitMargin",
    "NetProfitMargin",
    "DebtToEquity",
    "CurrentRatio",
}

# Human labels / aliases -> canonical metric_key
METRIC_ALIASES = {
    "revenue": "Revenue",
    "net income": "NetIncome",
    "netincome": "NetIncome",
    "profit for the year": "NetIncome",
    "revenue growth": "RevenueGrowth",
    "revenuegrowth": "RevenueGrowth",
    "net profit growth": "NetProfitGrowth",
    "profit growth": "NetProfitGrowth",
    "earnings growth": "NetProfitGrowth",
    "netprofitgrowth": "NetProfitGrowth",
    "gross profit margin": "GrossProfitMargin",
    "grossprofitmargin": "GrossProfitMargin",
    "net profit margin": "NetProfitMargin",
    "netprofitmargin": "NetProfitMargin",
    "debt-to-equity": "DebtToEquity",
    "debt to equity": "DebtToEquity",
    "debttoequity": "DebtToEquity",
    "current ratio": "CurrentRatio",
    "currentratio": "CurrentRatio",
}

EVIDENCE_ID_RE = re.compile(
    r"^(?P<entity>[A-Z0-9]+)-(?P<period>FY\d{4}|Q[1-4]-\d{4})-(?P<metric>[A-Za-z0-9]+)$"
)


def normalize_metric_key(claim: dict[str, Any]) -> str | None:
    key = claim.get("metric_key")
    if isinstance(key, str) and key.strip():
        if key in SOURCE_FACT_KEYS or key in COMPUTED_METRIC_KEYS:
            return key
        aliased = METRIC_ALIASES.get(key.strip().lower())
        if aliased:
            return aliased
    label = claim.get("metric")
    if isinstance(label, str) and label.strip():
        return METRIC_ALIASES.get(label.strip().lower())
    return None


def parse_evidence_id(evidence_id: str | None) -> dict[str, str] | None:
    if not evidence_id or not isinstance(evidence_id, str):
        return None
    match = EVIDENCE_ID_RE.match(evidence_id.strip())
    if not match:
        return None
    return {
        "entity": match.group("entity"),
        "period": match.group("period"),
        "metric": match.group("metric"),
    }


def decimal_places(value: float, display_hint: str | None = None) -> int:
    """Infer displayed decimal places from claim span text when possible."""
    if display_hint:
        match = re.search(r"(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d+))?", display_hint)
        if match and match.group(2) is not None:
            return len(match.group(2))
        if match:
            return 0

    # Fall back to decimal digits in a fixed representation (preserves 11.0 → 1).
    text = format(float(value), ".10f").rstrip("0")
    if "." in text:
        decimals = text.split(".")[1]
        return len(decimals) if decimals else 0
    return 0


def tolerance_for_claim(
    claimed_value: float,
    unit: str,
    display_hint: str | None = None,
) -> float:
    """Unit-aware absolute tolerance in the claim's own unit space.

    Uses half of one unit in the last displayed decimal place.
    Falls back to sensible defaults when decimals cannot be inferred.
    """
    places = decimal_places(claimed_value, display_hint=display_hint)
    half_ulp = 0.5 * (10 ** (-places))

    normalized = (unit or "").strip().lower()
    if normalized in {"%", "percent", "pct"}:
        # e.g. 19.15 → ±0.005
        return max(half_ulp, 0.005) if places > 0 else 0.5
    if normalized in {"x", "ratio"}:
        # e.g. 0.55 → ±0.005
        return max(half_ulp, 0.005) if places > 0 else 0.5
    if normalized in {"pkr_billion", "pkr billion"}:
        # e.g. 80.4 / 11.0 → ±0.05 billion
        return max(half_ulp, 0.05) if places > 0 else 0.5
    if normalized in {"pkr_million", "pkr million"}:
        return max(half_ulp, 0.05) if places > 0 else 0.5
    if normalized == "pkr":
        return max(half_ulp, 1.0)
    return max(half_ulp, 1e-6)


def claim_to_canonical(claimed_value: float, unit: str) -> tuple[float, str]:
    """Convert claimed value into a canonical numeric space for comparison."""
    normalized = (unit or "").strip().lower()
    if normalized in {"%", "percent", "pct"}:
        return float(claimed_value), "percent"
    if normalized in {"x", "ratio"}:
        return float(claimed_value), "ratio"
    if normalized in {"pkr_billion", "pkr billion"}:
        return float(claimed_value) * 1_000_000_000.0, "PKR"
    if normalized in {"pkr_million", "pkr million"}:
        return float(claimed_value) * 1_000_000.0, "PKR"
    if normalized == "pkr":
        return float(claimed_value), "PKR"
    return float(claimed_value), normalized or "unknown"


def expected_to_claim_unit(expected_canonical: float, claim_unit: str, canonical_unit: str) -> float:
    """Present verified value in the same unit the claim used."""
    normalized = (claim_unit or "").strip().lower()
    if normalized in {"pkr_billion", "pkr billion"} and canonical_unit == "PKR":
        return expected_canonical / 1_000_000_000.0
    if normalized in {"pkr_million", "pkr million"} and canonical_unit == "PKR":
        return expected_canonical / 1_000_000.0
    return expected_canonical


def values_agree(claimed: float, expected: float, abs_tol: float) -> bool:
    if claimed is None or expected is None:
        return False
    if math.isnan(claimed) or math.isnan(expected):
        return False
    return abs(claimed - expected) <= abs_tol


def unit_compatible(claim_unit: str, expected_kind: str) -> bool:
    """expected_kind is percent | ratio | PKR."""
    normalized = (claim_unit or "").strip().lower()
    if expected_kind == "percent":
        return normalized in {"%", "percent", "pct"}
    if expected_kind == "ratio":
        return normalized in {"x", "ratio"}
    if expected_kind == "PKR":
        return normalized in {"pkr", "pkr_billion", "pkr billion", "pkr_million", "pkr million"}
    return False


def normalize_value_basis(raw: Any) -> str | None:
    """Map claim/evidence provenance labels to original | restated | None."""
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if not text:
        return None
    if text in VALUE_BASIS_VALUES:
        return text
    if text in {
        "ar2024_original",
        "ar2024-original",
        "original_filing",
        "independent_original_filing",
    }:
        return VALUE_BASIS_ORIGINAL
    if text in {
        "restated_comparative",
        "restated_comparative_in_ar2025",
        "ar2025_restated",
        "restated_in_ar2025",
        "restatement",
    }:
        return VALUE_BASIS_RESTATED
    if "original" in text and "restat" not in text:
        return VALUE_BASIS_ORIGINAL
    if "restat" in text:
        return VALUE_BASIS_RESTATED
    return None


def infer_value_basis_from_fact(fact: dict[str, Any] | None) -> str | None:
    """Infer original/restated basis from cleaned/reference fact metadata.

    Filing labels come from the active run context (AR2025 / AR2024 / FY2024 for SYS).
    """
    if not fact:
        return None
    from run_context import get_context  # local import: rules has no other project deps

    ctx = get_context()
    cur_doc, prev_doc, prior = ctx.cur_doc, ctx.prev_doc, ctx.prev
    for key in ("value_basis", "role", "independence", "note", "source"):
        basis = normalize_value_basis(fact.get(key))
        if basis:
            # source=<current filing> alone is not enough for current-year facts
            if key == "source" and str(fact.get("source") or "").upper() == cur_doc:
                role = normalize_value_basis(fact.get("role"))
                if role:
                    return role
                if prior and (fact.get("period") == prior or prior in str(fact.get("evidence_id") or "")):
                    return VALUE_BASIS_RESTATED
                return None
            if key == "source" and prev_doc and prev_doc in str(fact.get("source") or "").upper():
                return VALUE_BASIS_ORIGINAL
            if key != "source":
                return basis
    return None
