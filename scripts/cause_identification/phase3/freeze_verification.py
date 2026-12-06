"""Verify Phase 1 and Phase 2 derived outputs remain immutable baselines."""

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
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _digests_for(dir_path: Path, names: tuple[str, ...]) -> dict[str, str]:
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


def verify_phase1_freeze() -> dict:
    if not PHASE1_FREEZE_MANIFEST.is_file():
        raise FileNotFoundError(f"Missing Phase 1 freeze manifest: {PHASE1_FREEZE_MANIFEST}")
    frozen = json.loads(PHASE1_FREEZE_MANIFEST.read_text(encoding="utf-8"))
    expected = frozen.get("sha256") or {}
    current = _digests_for(PHASE1_DERIVED, PHASE1_FILES)
    mismatches = {
        k: {"expected": expected.get(k), "actual": current[k]}
        for k in current
        if expected.get(k) != current[k]
    }
    if mismatches:
        raise RuntimeError(f"Phase 1 outputs changed since freeze: {mismatches}")
    return frozen


def verify_or_create_phase2_freeze(*, allow_create: bool = True) -> dict:
    current = _digests_for(PHASE2_DERIVED, PHASE2_FILES)
    if PHASE2_FREEZE_MANIFEST.is_file():
        frozen = json.loads(PHASE2_FREEZE_MANIFEST.read_text(encoding="utf-8"))
        expected = frozen.get("sha256") or {}
        mismatches = {
            k: {"expected": expected.get(k), "actual": current[k]}
            for k in current
            if expected.get(k) != current[k]
        }
        if mismatches:
            raise RuntimeError(f"Phase 2 outputs changed since freeze: {mismatches}")
        return frozen
    if not allow_create:
        raise FileNotFoundError(f"Missing Phase 2 freeze manifest: {PHASE2_FREEZE_MANIFEST}")
    summary = json.loads((PHASE2_DERIVED / "summary.json").read_text(encoding="utf-8"))
    payload = {
        "phase": "cause_identification_phase2_freeze",
        "note": (
            "Immutable Phase 2 baseline. Phase 3 must only READ these artifacts. "
            "Do not regenerate or overwrite Phase 2 outputs."
        ),
        "phase2_dir": str(PHASE2_DERIVED),
        "records_assessed_expected": summary.get("records_assessed"),
        "classification_counts_expected": summary.get("classification_counts"),
        "sha256": current,
    }
    PHASE3_DERIVED.mkdir(parents=True, exist_ok=True)
    PHASE2_FREEZE_MANIFEST.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def verify_prior_phases() -> dict:
    p1 = verify_phase1_freeze()
    p2 = verify_or_create_phase2_freeze(allow_create=True)
    return {"phase1_freeze": p1, "phase2_freeze": p2}
