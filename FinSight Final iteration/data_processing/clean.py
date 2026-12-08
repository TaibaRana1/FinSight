"""Load and standardize a company's curated annual financial JSON.

The company and periods come from the active run context (run_context.py); the default
context is Systems Limited (SYS) FY2025 vs FY2024. Does not invent or zero-fill missing
values. Preserves evidence and provenance metadata.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import sys as _sys

_FFI_ROOT = str(Path(__file__).resolve().parents[1])
if _FFI_ROOT not in _sys.path:
    _sys.path.insert(0, _FFI_ROOT)

from run_context import get_context  # noqa: E402

REQUIRED_FIELDS = (
    "Revenue",
    "CostOfRevenue",
    "GrossProfit",
    "NetIncome",
    "CurrentAssets",
    "CurrentLiabilities",
    "TotalLiabilities",
    "TotalEquity",
)

# Optional statement lines used only for extended ratios (operating margin, ROA, ROE).
OPTIONAL_FIELDS = ("TotalAssets", "OperatingProfit")

# Legacy constant (SYS default). Use required_periods() for the active run.
REQUIRED_PERIODS = ("FY2024", "FY2025")
ALLOWED_CURRENCY = "PKR"

# Provenance metadata copied through unchanged when present (Stage B loader output).
PROVENANCE_KEYS = (
    "provenance",
    "derived",
    "formula",
    "derived_from_observations",
    "missing_declared",
    "missing_reason",
    "withheld_value",
    "observation_id",
    "report_id",
    "pdf_path",
    "original_value_text",
    "original_unit",
    "unit_scale_factor",
    "value_source",
    "validation_status",
    "sign_normalized",
    "sign_note",
)


def required_periods() -> tuple[str, ...]:
    """Periods required for the active run (prior first, then current)."""
    return get_context().periods

# Canonical field names used throughout FinSight
FIELD_ALIASES = {
    "revenue": "Revenue",
    "cost_of_revenue": "CostOfRevenue",
    "costofrevenue": "CostOfRevenue",
    "gross_profit": "GrossProfit",
    "grossprofit": "GrossProfit",
    "net_income": "NetIncome",
    "netincome": "NetIncome",
    "profit_for_the_year": "NetIncome",
    "current_assets": "CurrentAssets",
    "currentassets": "CurrentAssets",
    "current_liabilities": "CurrentLiabilities",
    "currentliabilities": "CurrentLiabilities",
    "total_liabilities": "TotalLiabilities",
    "totalliabilities": "TotalLiabilities",
    "total_equity": "TotalEquity",
    "totalequity": "TotalEquity",
}


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_raw_path() -> Path:
    return get_context().raw_path


def default_clean_path() -> Path:
    return get_context().clean_path


def load_raw(path: Path | None = None) -> dict[str, Any]:
    raw_path = path or default_raw_path()
    with raw_path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{raw_path.name} must be a JSON object")
    return data


def _to_number_or_null(value: Any) -> float | None:
    """Convert to float. Missing values stay null — never coerced to 0."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError("boolean is not a valid financial value")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if text == "" or text.lower() in {"null", "none", "nan"}:
            return None
        return float(text)
    raise TypeError(f"unsupported value type: {type(value).__name__}")


def _standardize_field_name(name: str) -> str:
    if name in REQUIRED_FIELDS:
        return name
    key = name.strip().lower().replace(" ", "_")
    return FIELD_ALIASES.get(key, name)


def _clean_field(field_name: str, payload: Any, flags: list[str]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        flags.append(f"{field_name}: field payload is not an object")
        return {
            "metric": field_name,
            "value": None,
            "unit": None,
            "evidence_id": None,
            "source": None,
            "pdf_page": None,
            "printed_page": None,
            "statement": None,
            "label_in_source": None,
            "missing": True,
        }

    value = _to_number_or_null(payload.get("value"))
    unit = payload.get("unit")
    evidence_id = payload.get("evidence_id")
    source = payload.get("source")
    pdf_page = payload.get("pdf_page")
    printed_page = payload.get("printed_page")

    missing = value is None
    if missing:
        flags.append(f"{field_name}: missing value kept as null")

    if unit is not None and str(unit).upper() != ALLOWED_CURRENCY:
        flags.append(f"{field_name}: unexpected unit '{unit}' (expected {ALLOWED_CURRENCY})")

    cleaned = {
        "metric": field_name,
        "value": value,
        "unit": ALLOWED_CURRENCY if unit is None else str(unit).upper(),
        "evidence_id": evidence_id,
        "source": source,
        "pdf_page": pdf_page,
        "printed_page": printed_page,
        "statement": payload.get("statement"),
        "label_in_source": payload.get("label_in_source"),
        "missing": missing,
    }

    # Preserve optional derivation metadata without altering values.
    if "components" in payload:
        cleaned["components"] = payload["components"]
    if "derivation" in payload:
        cleaned["derivation"] = payload["derivation"]
    if "role" in payload:
        cleaned["role"] = payload["role"]
    for key in PROVENANCE_KEYS:
        if key in payload:
            cleaned[key] = payload[key]

    # Explicit original vs restated provenance for FY comparative figures.
    role = str(payload.get("role") or "").lower()
    if role == "restated_comparative" or "restated" in role:
        cleaned["value_basis"] = "restated"
    elif payload.get("value_basis"):
        cleaned["value_basis"] = str(payload.get("value_basis")).strip().lower()

    return cleaned


def clean_period(period_key: str, block: dict[str, Any], flags: list[str]) -> dict[str, Any]:
    period_label = block.get("period", period_key)
    if period_label not in required_periods():
        flags.append(f"{period_key}: unexpected period label '{period_label}'")

    raw_fields = block.get("fields") or {}
    if not isinstance(raw_fields, dict):
        raise ValueError(f"{period_key}: fields must be an object")

    # Map any aliases to canonical names first.
    normalized_raw: dict[str, Any] = {}
    for name, payload in raw_fields.items():
        canonical = _standardize_field_name(name)
        if canonical in normalized_raw:
            flags.append(f"{period_key}: duplicate field after standardization: {canonical}")
        normalized_raw[canonical] = payload

    cleaned_fields: dict[str, Any] = {}
    for required in REQUIRED_FIELDS:
        if required not in normalized_raw:
            flags.append(f"{period_key}: required field missing: {required}")
            cleaned_fields[required] = _clean_field(required, {}, flags)
        else:
            cleaned_fields[required] = _clean_field(
                f"{period_key}.{required}", normalized_raw[required], flags
            )
            cleaned_fields[required]["metric"] = required

    for optional in OPTIONAL_FIELDS:
        if optional in normalized_raw:
            cleaned_fields[optional] = _clean_field(
                f"{period_key}.{optional}", normalized_raw[optional], flags
            )
            cleaned_fields[optional]["metric"] = optional

    unknown = sorted(set(normalized_raw) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS))
    if unknown:
        flags.append(f"{period_key}: ignored non-required fields: {', '.join(unknown)}")

    return {
        "period": period_label,
        "period_end": block.get("period_end"),
        "preferred_basis": block.get("preferred_basis"),
        "fields": cleaned_fields,
        "integrity_checks_from_source": block.get("integrity_checks"),
        "cross_check_vs_AR2024_original": block.get("cross_check_vs_AR2024_original"),
    }


def clean_dataset(raw: dict[str, Any]) -> dict[str, Any]:
    flags: list[str] = []

    currency = str(raw.get("currency", "")).upper()
    if currency != ALLOWED_CURRENCY:
        flags.append(f"currency is '{raw.get('currency')}', expected {ALLOWED_CURRENCY}")

    period_kind = raw.get("period_kind")
    if period_kind != "annual":
        flags.append(f"period_kind is '{period_kind}', expected 'annual'")

    periods_raw = raw.get("periods") or {}
    if not isinstance(periods_raw, dict):
        raise ValueError("periods must be an object")

    periods_needed = required_periods()
    for required_period in periods_needed:
        if required_period not in periods_raw:
            flags.append(f"required period missing: {required_period}")

    cleaned_periods: dict[str, Any] = {}
    for period_key, block in periods_raw.items():
        if period_key not in periods_needed:
            flags.append(
                f"skipping non-target period '{period_key}' (annual {'/'.join(periods_needed)} only)"
            )
            continue
        if not isinstance(block, dict):
            raise ValueError(f"{period_key}: period block must be an object")
        cleaned_periods[period_key] = clean_period(period_key, block, flags)

    # Flatten records for downstream modules while keeping nested view.
    records: list[dict[str, Any]] = []
    for period_key, block in cleaned_periods.items():
        for field_name, field in block["fields"].items():
            record = {
                "entity": raw.get("entity"),
                "period": period_key,
                "period_end": block.get("period_end"),
                "metric": field_name,
                "value": field.get("value"),
                "unit": field.get("unit"),
                "evidence_id": field.get("evidence_id"),
                "source": field.get("source"),
                "pdf_page": field.get("pdf_page"),
                "printed_page": field.get("printed_page"),
                "statement": field.get("statement"),
                "label_in_source": field.get("label_in_source"),
                "missing": field.get("missing", False),
            }
            if field.get("role") is not None:
                record["role"] = field.get("role")
            if field.get("value_basis") is not None:
                record["value_basis"] = field.get("value_basis")
            for key in ("provenance", "derived", "missing_declared", "missing_reason",
                        "observation_id", "pdf_path", "unit_scale_factor"):
                if key in field:
                    record[key] = field[key]
            records.append(record)

    result = {
        "entity": raw.get("entity"),
        "name": raw.get("name"),
        "exchange": raw.get("exchange"),
        "currency": ALLOWED_CURRENCY,
        "basis": raw.get("basis", "consolidated"),
        "period_kind": "annual",
        "notes": list(raw.get("notes") or []),
        "sources": raw.get("sources") or {},
        "periods": cleaned_periods,
        "records": records,
        "cleaning_flags": flags,
        "required_fields": list(REQUIRED_FIELDS),
        "required_periods": list(periods_needed),
    }
    for key in ("sector", "data_source"):
        if raw.get(key) is not None:
            result[key] = raw[key]
    return result


def save_cleaned(cleaned: dict[str, Any], path: Path | None = None) -> Path:
    out = path or default_clean_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(cleaned, fh, indent=2)
        fh.write("\n")
    return out


def run_clean(raw_path: Path | None = None, clean_path: Path | None = None) -> dict[str, Any]:
    raw = load_raw(raw_path)
    cleaned = clean_dataset(raw)
    out = save_cleaned(cleaned, clean_path)
    cleaned["_output_path"] = str(out)
    return cleaned


if __name__ == "__main__":
    result = run_clean()
    print(f"Wrote {result['_output_path']}")
    print(f"Records: {len(result['records'])}")
    print(f"Cleaning flags: {len(result['cleaning_flags'])}")
    for flag in result["cleaning_flags"]:
        print(f"  - {flag}")
