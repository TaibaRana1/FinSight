"""Validate cleaned Systems Limited annual financial data.

Flags inconsistencies. Never silently rewrites original reported values.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from clean import REQUIRED_FIELDS, REQUIRED_PERIODS, default_clean_path, project_root

GROSS_PROFIT_TOLERANCE = 1.0  # PKR absolute tolerance for rounding


def default_validation_path() -> Path:
    return project_root() / "data" / "clean" / "SYS_validation.json"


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
    for required in REQUIRED_PERIODS:
        if required not in periods:
            _add(errors, "error", "missing_period", f"required period missing: {required}")

    # Duplicate evidence IDs / duplicate metric-period pairs
    evidence_ids: dict[str, str] = {}
    metric_period_keys: set[str] = set()

    for period_key, block in periods.items():
        if period_key not in REQUIRED_PERIODS:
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
            if missing:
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

            if field.get("pdf_page") is None:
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
            if delta > GROSS_PROFIT_TOLERANCE:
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
            if abs(expected - float(gross)) <= GROSS_PROFIT_TOLERANCE:
                _add(
                    infos,
                    "info",
                    "gross_profit_ok",
                    f"{period_key}: GrossProfit matches Revenue - CostOfRevenue",
                    period=period_key,
                )

    # Preserve FY2024 restatement metadata
    fy2024 = periods.get("FY2024") or {}
    restatement = fy2024.get("cross_check_vs_AR2024_original")
    if restatement:
        _add(
            infos,
            "info",
            "restatement_note_preserved",
            "FY2024 restatement cross-check metadata preserved from source dataset",
            decision=restatement.get("decision"),
            differences=list((restatement.get("differences") or {}).keys()),
        )
    else:
        _add(
            warnings,
            "warning",
            "restatement_note_missing",
            "FY2024 cross_check_vs_AR2024_original metadata not found",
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
            "periods_checked": [p for p in REQUIRED_PERIODS if p in periods],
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
