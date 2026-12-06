"""Write Cause Identification Phase 4 derived outputs only."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import PHASE1_DERIVED, PHASE2_DERIVED, PHASE3_DERIVED, PHASE4_DERIVED


def write_phase4_outputs(payload: dict[str, Any], *, output_dir: Path | None = None) -> Path:
    out = Path(output_dir) if output_dir else PHASE4_DERIVED
    if out.resolve() in {PHASE1_DERIVED, PHASE2_DERIVED, PHASE3_DERIVED}:
        raise ValueError("Refusing to write Phase 4 outputs into prior phase directories")
    out.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()
    full = {"generated_at_utc": generated, **payload}
    _json(out / "phase4_full_results.json", full)
    _json(
        out / "relationship_results.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["relationships"]),
            "summary": payload["summary"],
            "relationships": payload["relationships"],
        },
    )
    _json(out / "relationship_registry.json", payload["registry"])
    _json(out / "summary.json", {"generated_at_utc": generated, **payload["summary"]})

    by_class: dict[str, list] = {}
    for r in payload["relationships"]:
        by_class.setdefault(r["classification"], []).append(r)
    _json(
        out / "insufficient_and_unsupported.json",
        {
            "generated_at_utc": generated,
            "INSUFFICIENT_HISTORY": by_class.get("INSUFFICIENT_HISTORY", []),
            "UNSUPPORTED": by_class.get("UNSUPPORTED", []),
        },
    )
    _csv(out / "relationship_results.csv", payload["relationships"])
    return out


def _json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "relationship_id",
        "company_id",
        "reporting_basis",
        "target_metric",
        "related_metric",
        "target_financial_year",
        "classification",
        "evidence_strength",
        "directional_relationship",
        "historical_observation_count",
        "persistence_indicator",
        "relationship_method",
        "currency",
        "unit",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})
