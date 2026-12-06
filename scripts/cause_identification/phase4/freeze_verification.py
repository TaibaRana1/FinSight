"""Verify Phase 1–3 derived outputs remain immutable."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import (
    PHASE1_DERIVED,
    PHASE1_FREEZE_MANIFEST,
    PHASE2_DERIVED,
    PHASE2_FREEZE_MANIFEST,
    PHASE3_DERIVED,
    PHASE3_FREEZE_MANIFEST,
    PHASE4_DERIVED,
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


def _verify_manifest(manifest_path: Path, dir_path: Path, files: tuple[str, ...], label: str) -> dict:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing {label} freeze manifest: {manifest_path}")
    frozen = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = frozen.get("sha256") or {}
    current = _digests(dir_path, files)
    mismatches = {
        k: {"expected": expected.get(k), "actual": current[k]}
        for k in current
        if expected.get(k) != current[k]
    }
    if mismatches:
        raise RuntimeError(f"{label} outputs changed since freeze: {mismatches}")
    return frozen


def verify_or_create_phase3_freeze(*, allow_create: bool = True) -> dict:
    current = _digests(PHASE3_DERIVED, PHASE3_FILES)
    if PHASE3_FREEZE_MANIFEST.is_file():
        return _verify_manifest(PHASE3_FREEZE_MANIFEST, PHASE3_DERIVED, PHASE3_FILES, "Phase 3")
    if not allow_create:
        raise FileNotFoundError(f"Missing Phase 3 freeze manifest: {PHASE3_FREEZE_MANIFEST}")
    summary = json.loads((PHASE3_DERIVED / "summary.json").read_text(encoding="utf-8"))
    payload = {
        "phase": "cause_identification_phase3_freeze",
        "note": (
            "Immutable Phase 3 baseline. Cause Identification Phase 4 must only READ these "
            "artifacts. Distinct from CCAI Phase 4."
        ),
        "phase3_dir": str(PHASE3_DERIVED),
        "summary_expected": summary,
        "sha256": current,
    }
    PHASE4_DERIVED.mkdir(parents=True, exist_ok=True)
    PHASE3_FREEZE_MANIFEST.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def verify_prior_phases() -> dict:
    p1 = _verify_manifest(PHASE1_FREEZE_MANIFEST, PHASE1_DERIVED, PHASE1_FILES, "Phase 1")
    p2 = _verify_manifest(PHASE2_FREEZE_MANIFEST, PHASE2_DERIVED, PHASE2_FILES, "Phase 2")
    p3 = verify_or_create_phase3_freeze(allow_create=True)
    return {"phase1_freeze": p1, "phase2_freeze": p2, "phase3_freeze": p3}
