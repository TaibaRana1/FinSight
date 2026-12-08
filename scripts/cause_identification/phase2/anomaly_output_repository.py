"""Write versioned Phase 2 derived outputs (never into Phase 1 paths)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .metric_detection_config import config_payload
from .paths import PHASE2_DERIVED


def write_phase2_outputs(
    detection_payload: dict[str, Any],
    *,
    output_dir: Path | None = None,
) -> Path:
    out = Path(output_dir) if output_dir else PHASE2_DERIVED
    if "phase1" in out.parts and out.name == "phase1":
        raise ValueError("Refusing to write Phase 2 outputs into Phase 1 directory")
    out.mkdir(parents=True, exist_ok=True)

    generated = datetime.now(timezone.utc).isoformat()
    records = detection_payload["anomaly_records"]
    counts = detection_payload["classification_counts"]

    full = {
        "generated_at_utc": generated,
        **detection_payload,
        "metric_detection_config": config_payload(),
    }
    _write_json(out / "phase2_full_results.json", full)
    _write_json(
        out / "anomaly_results.json",
        {
            "generated_at_utc": generated,
            "count": len(records),
            "classification_counts": counts,
            "records": records,
        },
    )
    companies_evaluated = len({r.get("company_id") for r in records if r.get("company_id")})
    metrics_evaluated = len({r.get("canonical_metric") for r in records if r.get("canonical_metric")})
    _write_json(
        out / "summary.json",
        {
            "generated_at_utc": generated,
            "records_assessed": len(records),
            "classification_counts": counts,
            "companies_evaluated": companies_evaluated,
            "metrics_evaluated": metrics_evaluated,
            "detection_methods": sorted(
                {r.get("detection_method") for r in records if r.get("detection_method")}
            ),
        },
    )
    _write_json(out / "metric_detection_config.json", config_payload())

    # Split convenience views
    by_class: dict[str, list] = {}
    for r in records:
        by_class.setdefault(r["classification"], []).append(r)
    _write_json(
        out / "exclusions_and_insufficient.json",
        {
            "generated_at_utc": generated,
            "INSUFFICIENT_HISTORY": by_class.get("INSUFFICIENT_HISTORY", []),
            "NOT_EVALUABLE": by_class.get("NOT_EVALUABLE", []),
        },
    )
    _write_csv(out / "anomaly_results.csv", records)
    return out


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
    fields = [
        "company_id",
        "ticker",
        "financial_year",
        "previous_financial_year",
        "reporting_basis",
        "canonical_metric",
        "previous_value",
        "current_value",
        "absolute_change",
        "percentage_change",
        "classification",
        "anomaly_score",
        "detection_method",
        "confidence",
        "historical_observation_count",
        "detection_reason",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow({k: r.get(k) for k in fields})
