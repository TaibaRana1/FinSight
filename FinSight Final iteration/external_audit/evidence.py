"""Retrieve official filing evidence for a detected company/period."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def evidence_paths_for_entity(entity: str) -> dict[str, Path]:
    root = project_root()
    entity = entity.upper()
    if entity == "SYS":
        return {
            "cleaned": root / "data" / "clean" / "SYS_cleaned.json",
            "metrics": root / "data" / "metrics" / "SYS_metrics.json",
            "raw": root / "data" / "raw" / "SYS" / "SYS_annual.json",
        }
    return {
        "cleaned": root / "data" / "clean" / f"{entity}_cleaned.json",
        "metrics": root / "data" / "metrics" / f"{entity}_metrics.json",
        "raw": root / "data" / "raw" / entity / f"{entity}_annual.json",
    }


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_official_evidence(entity: str) -> dict[str, Any]:
    paths = evidence_paths_for_entity(entity)
    if not paths["cleaned"].exists() or not paths["metrics"].exists():
        raise FileNotFoundError(
            f"No official FinSight evidence store for {entity}. "
            f"Expected {paths['cleaned'].name} and {paths['metrics'].name}."
        )
    cleaned = load_json(paths["cleaned"])
    metrics = load_json(paths["metrics"])
    raw = load_json(paths["raw"]) if paths["raw"].exists() else None
    return {
        "entity": entity,
        "paths": {k: str(v) for k, v in paths.items()},
        "cleaned": cleaned,
        "metrics": metrics,
        "raw": raw,
        "available_periods": sorted((cleaned.get("periods") or {}).keys()),
        "currency": cleaned.get("currency"),
        "basis": cleaned.get("basis"),
    }


def list_supported_entities() -> list[str]:
    clean_dir = project_root() / "data" / "clean"
    return sorted({path.name.split("_")[0] for path in clean_dir.glob("*_cleaned.json")})
