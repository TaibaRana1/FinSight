"""Write versioned Phase 3 derived outputs (never into Phase 1/2 paths)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import PHASE1_DERIVED, PHASE2_DERIVED, PHASE3_DERIVED


def write_phase3_outputs(
    payload: dict[str, Any],
    *,
    output_dir: Path | None = None,
) -> Path:
    out = Path(output_dir) if output_dir else PHASE3_DERIVED
    resolved = out.resolve()
    if resolved in {PHASE1_DERIVED.resolve(), PHASE2_DERIVED.resolve()}:
        raise ValueError("Refusing to write Phase 3 outputs into Phase 1/2 directories")
    out.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()
    full = {"generated_at_utc": generated, **payload}
    _write_json(out / "phase3_full_results.json", full)
    _write_json(
        out / "contribution_analyses.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["analyses"]),
            "summary": payload["summary"],
            "analyses": payload["analyses"],
        },
    )
    _write_json(
        out / "component_contributions.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["component_contribution_rows"]),
            "rows": payload["component_contribution_rows"],
        },
    )
    _write_json(out / "accounting_identity_registry.json", payload["registry"])
    _write_json(out / "summary.json", {"generated_at_utc": generated, **payload["summary"]})
    _write_components_csv(out / "component_contributions.csv", payload["component_contribution_rows"])
    return out


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_components_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "company_id",
        "ticker",
        "financial_year",
        "previous_financial_year",
        "reporting_basis",
        "target_metric",
        "component_metric",
        "previous_component_value",
        "current_component_value",
        "component_absolute_change",
        "signed_contribution",
        "contribution_percentage",
        "contribution_direction",
        "contribution_classification",
        "accounting_identity_id",
        "reconciliation_residual",
        "reconciliation_status",
        "phase2_classification",
        "currency",
        "unit",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})
