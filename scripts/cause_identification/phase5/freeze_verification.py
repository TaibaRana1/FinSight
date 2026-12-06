"""Verify Cause Identification Phase 1–4 outputs remain immutable."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import (
    PHASE1_DERIVED,
    PHASE1_FREEZE,
    PHASE2_DERIVED,
    PHASE2_FREEZE,
    PHASE3_DERIVED,
    PHASE3_FREEZE,
    PHASE4_DERIVED,
    PHASE4_FREEZE,
    PHASE5_DERIVED,
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _digests(dir_path: Path, names: tuple[str, ...]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in names:
        path = dir_path / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing frozen artifact: {path}")
        out[name] = sha256_file(path)
    return out


PHASE1_FILES = (
    "summary.json",
    "financial_change_results.json",
    "financial_changes.csv",
    "company_eligibility_results.json",
    "phase1_full_results.json",
)
PHASE2_FILES = (
    "summary.json",
    "anomaly_results.json",
    "anomaly_results.csv",
    "phase2_full_results.json",
    "metric_detection_config.json",
    "exclusions_and_insufficient.json",
    "phase1_freeze_manifest.json",
)
PHASE3_FILES = (
    "summary.json",
    "contribution_analyses.json",
    "component_contributions.json",
    "component_contributions.csv",
    "accounting_identity_registry.json",
    "phase3_full_results.json",
    "phase2_freeze_manifest.json",
)
PHASE4_FILES = (
    "summary.json",
    "relationship_results.json",
    "relationship_results.csv",
    "relationship_registry.json",
    "phase4_full_results.json",
    "insufficient_and_unsupported.json",
    "phase3_freeze_manifest.json",
)


def _verify(manifest: Path, directory: Path, files: tuple[str, ...], label: str) -> dict:
    if not manifest.is_file():
        raise FileNotFoundError(f"Missing {label} freeze manifest: {manifest}")
    frozen = json.loads(manifest.read_text(encoding="utf-8"))
    expected = frozen.get("sha256") or {}
    current = _digests(directory, files)
    mismatches = {
        k: {"expected": expected.get(k), "actual": current[k]}
        for k in current
        if expected.get(k) != current[k]
    }
    if mismatches:
        raise RuntimeError(f"{label} outputs changed since freeze: {mismatches}")
    return frozen


def verify_or_create_phase4_freeze(*, allow_create: bool = True) -> dict:
    current = _digests(PHASE4_DERIVED, PHASE4_FILES)
    if PHASE4_FREEZE.is_file():
        return _verify(PHASE4_FREEZE, PHASE4_DERIVED, PHASE4_FILES, "Phase 4")
    if not allow_create:
        raise FileNotFoundError(f"Missing Phase 4 freeze manifest: {PHASE4_FREEZE}")
    summary = json.loads((PHASE4_DERIVED / "summary.json").read_text(encoding="utf-8"))
    payload = {
        "phase": "cause_identification_phase4_freeze",
        "note": (
            "Immutable Cause Identification Phase 4 baseline. Phase 5 must only READ these "
            "artifacts. Distinct from CCAI Phase 4."
        ),
        "phase4_dir": str(PHASE4_DERIVED),
        "summary_expected": summary,
        "sha256": current,
    }
    PHASE5_DERIVED.mkdir(parents=True, exist_ok=True)
    PHASE4_FREEZE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def verify_prior_phases() -> dict:
    return {
        "phase1_freeze": _verify(PHASE1_FREEZE, PHASE1_DERIVED, PHASE1_FILES, "Phase 1"),
        "phase2_freeze": _verify(PHASE2_FREEZE, PHASE2_DERIVED, PHASE2_FILES, "Phase 2"),
        "phase3_freeze": _verify(PHASE3_FREEZE, PHASE3_DERIVED, PHASE3_FILES, "Phase 3"),
        "phase4_freeze": verify_or_create_phase4_freeze(allow_create=True),
    }
