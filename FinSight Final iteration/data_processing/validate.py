"""Validate a company's cleaned annual financial data (active run context).

Flags inconsistencies. Never silently rewrites original reported values.

A required field whose value is null is an error, unless the curated input declared it
missing (``missing_declared``, set by the Stage B loader with a reason). Declared gaps
are warnings, so a partial (Tier 3) company-year can still be processed, and the gap is
shown in the report. Revenue and NetIncome for the current period are always mandatory.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from clean import REQUIRED_FIELDS, default_clean_path, project_root, required_periods
from run_context import get_context

GROSS_PROFIT_TOLERANCE = 1.0  # PKR absolute tolerance for rounding
# Fields that must be present for the current period even when declared missing.
MANDATORY_CURRENT_FIELDS = ("Revenue", "NetIncome")


def _gp_tolerance(*fields: dict[str, Any]) -> float:
    """1 PKR, or one unit of the reporting scale when figures were printed in thousands."""
    scales = [float(f.get("unit_scale_factor") or 1) for f in fields if isinstance(f, dict)]
    return max([GROSS_PROFIT_TOLERANCE] + scales)


def default_validation_path() -> Path:
    return get_context().validation_path


def load_cleaned(path: Path | None = None) -> dict[str, Any]:
    clean_path = path or default_clean_path()
    with clean_path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _add(issue_list: list[dict[str, Any]], level: str, code: str, message: str, **extra: Any) -> None:
    item = {"level": level, "code": code, "message": message}
    item.update(extra)
    issue_list.append(item)


def validate_dataset(cleaned: dict[str, Any]) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    if cleaned.get("currency") != "PKR":
        _add(errors, "error", "currency", f"currency must be PKR, got {cleaned.get('currency')}")

    if cleaned.get("period_kind") != "annual":
        _add(errors, "error", "period_kind", f"period_kind must be annual, got {cleaned.get('period_kind')}")

    periods = cleaned.get("periods") or {}
    periods_needed = required_periods()
    current_period = get_context().cur
    for required in periods_needed:
        if required not in periods:
            _add(errors, "error", "missing_period", f"required period missing: {required}")

    # Duplicate evidence IDs / duplicate metric-period pairs
    evidence_ids: dict[str, str] = {}
    metric_period_keys: set[str] = set()

    for period_key, block in periods.items():
        if period_key not in periods_needed:
            _add(warnings, "warning", "extra_period", f"unexpected period present: {period_key}")
            continue

        if block.get("period") != period_key:
            _add(
                errors,
                "error",
                "period_label",
                f"period label mismatch for {period_key}: {block.get('period')}",
            )

        fields = block.get("fields") or {}
        for field_name in REQUIRED_FIELDS:
            field = fields.get(field_name)
            if field is None:
                _add(
                    errors,
                    "error",
                    "missing_field",
                    f"{period_key}.{field_name} is missing",
                    period=period_key,
                    metric=field_name,
                )
                continue

            key = f"{period_key}:{field_name}"
            if key in metric_period_keys:
                _add(errors, "error", "duplicate_record", f"duplicate record for {key}")
            metric_period_keys.add(key)

            value = field.get("value")
            missing = field.get("missing") or value is None
            declared = bool(field.get("missing_declared"))
            mandatory = period_key == current_period and field_name in MANDATORY_CURRENT_FIELDS
            if missing and declared and not mandatory:
                _add(
                    warnings,
                    "warning",
                    "declared_missing",
                    f"{period_key}.{field_name} not available: "
                    f"{field.get('missing_reason') or 'declared missing in source data'}",
                    period=period_key,
                    metric=field_name,
                    provenance=field.get("provenance") or "missing",
                )
            elif missing:
                _add(
                    errors,
                    "error",
                    "null_value",
                    f"{period_key}.{field_name} value is null",
                    period=period_key,
                    metric=field_name,
                )
            elif field_name == "Revenue" and not (isinstance(value, (int, float)) and value > 0):
                _add(
                    errors,
                    "error",
                    "revenue_positive",
                    f"{period_key}.Revenue must be > 0, got {value}",
                    period=period_key,
                    metric="Revenue",
                )
            elif isinstance(value, (int, float)) and value < 0:
                _add(
                    warnings,
                    "warning",
                    "negative_value",
                    f"{period_key}.{field_name} is negative: {value}",
                    period=period_key,
                    metric=field_name,
                )

            if field.get("unit") != "PKR":
                _add(
                    errors,
                    "error",
                    "unit",
                    f"{period_key}.{field_name} unit must be PKR, got {field.get('unit')}",
                    period=period_key,
                    metric=field_name,
                )

            evidence_id = field.get("evidence_id")
            if not evidence_id:
                _add(
                    errors,
                    "error",
                    "evidence_id",
                    f"{period_key}.{field_name} missing evidence_id",
                    period=period_key,
                    metric=field_name,
                )
            else:
                if evidence_id in evidence_ids:
                    _add(
                        errors,
                        "error",
                        "duplicate_evidence_id",
                        f"duplicate evidence_id '{evidence_id}' for {key} and {evidence_ids[evidence_id]}",
                    )
                else:
                    evidence_ids[evidence_id] = key

            if field.get("pdf_page") is None and not missing:
                _add(
                    warnings,
                    "warning",
                    "pdf_page",
                    f"{period_key}.{field_name} missing pdf_page",
                    period=period_key,
                    metric=field_name,
                )

        # Gross profit identity: do not rewrite source values; only flag.
        revenue = (fields.get("Revenue") or {}).get("value")
        cogs = (fields.get("CostOfRevenue") or {}).get("value")
        gross = (fields.get("GrossProfit") or {}).get("value")
        if None not in (revenue, cogs, gross):
            expected = float(revenue) - float(cogs)
            delta = abs(expected - float(gross))
            tolerance = _gp_tolerance(
                fields.get("Revenue"), fields.get("CostOfRevenue"), fields.get("GrossProfit")
            )
            if delta > tolerance:
                _add(
                    errors,
                    "error",
                    "gross_profit_identity",
                    (
                        f"{period_key}: GrossProfit ({gross}) != Revenue - CostOfRevenue "
                        f"({expected}); delta={delta}"
                    ),
                    period=period_key,
                    reported=gross,
                    expected=expected,
                    delta=delta,
                )

    infos: list[dict[str, Any]] = []
    for period_key, block in periods.items():
        fields = block.get("fields") or {}
        revenue = (fields.get("Revenue") or {}).get("value")
        cogs = (fields.get("CostOfRevenue") or {}).get("value")
        gross = (fields.get("GrossProfit") or {}).get("value")
        if None not in (revenue, cogs, gross):
            expected = float(revenue) - float(cogs)
            tolerance = _gp_tolerance(
                fields.get("Revenue"), fields.get("CostOfRevenue"), fields.get("GrossProfit")
            )
            if abs(expected - float(gross)) <= tolerance:
                _add(
                    infos,
                    "info",
                    "gross_profit_ok",
                    f"{period_key}: GrossProfit matches Revenue - CostOfRevenue",
                    period=period_key,
                )

    # Preserve prior-period restatement metadata
    prior_period = get_context().prev
    prior_block = periods.get(prior_period) or {} if prior_period else {}
    restatement = prior_block.get("cross_check_vs_AR2024_original")
    if restatement:
        _add(
            infos,
            "info",
            "restatement_note_preserved",
            f"{prior_period} restatement cross-check metadata preserved from source dataset",
            decision=restatement.get("decision"),
            differences=list((restatement.get("differences") or {}).keys()),
        )
    elif prior_period:
        _add(
            warnings,
            "warning",
            "restatement_note_missing",
            f"{prior_period} cross_check_vs_AR2024_original metadata not found "
            "(no original prior-year filing to cross-check against)",
        )
    else:
        _add(
            warnings,
            "warning",
            "single_period",
            f"Only {current_period} is available: no comparative period, so growth and "
            "temporal checks are unavailable",
        )

    # Cleaning flags carried forward
    for flag in cleaned.get("cleaning_flags") or []:
        _add(warnings, "warning", "cleaning_flag", flag)

    passed = len(errors) == 0
    return {
        "entity": cleaned.get("entity"),
        "passed": passed,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "info_count": len(infos),
        "errors": errors,
        "warnings": warnings,
        "infos": infos,
        "restatement_metadata": restatement,
        "summary": {
            "periods_checked": [p for p in periods_needed if p in periods],
            "fields_checked": list(REQUIRED_FIELDS),
            "currency": cleaned.get("currency"),
            "basis": cleaned.get("basis"),
        },
    }


def save_validation(report: dict[str, Any], path: Path | None = None) -> Path:
    out = path or default_validation_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
        fh.write("\n")
    return out


def run_validate(clean_path: Path | None = None, validation_path: Path | None = None) -> dict[str, Any]:
    cleaned = load_cleaned(clean_path)
    report = validate_dataset(cleaned)
    out = save_validation(report, validation_path)
    report["_output_path"] = str(out)
    return report


if __name__ == "__main__":
    report = run_validate()
    print(f"Wrote {report['_output_path']}")
    print(f"Passed: {report['passed']}")
    print(f"Errors: {report['error_count']} | Warnings: {report['warning_count']}")
    for err in report["errors"]:
        print(f"  ERROR [{err['code']}] {err['message']}")
    for warn in report["warnings"]:
        print(f"  WARN  [{warn['code']}] {warn['message']}")
    for info in report["infos"]:
        print(f"  INFO  [{info['code']}] {info['message']}")
