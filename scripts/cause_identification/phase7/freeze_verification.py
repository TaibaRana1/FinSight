"""Verify Cause Identification Phase 1–6 outputs remain immutable for Phase 7."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import (
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
    PHASE5_DERIVED,
    PHASE5_FREEZE,
    PHASE6_DERIVED,
    PHASE6_FREEZE,
    PHASE7_DERIVED,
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


PHASE6_FILES = (
    "summary.json",
    "interpretations.json",
    "interpretations.csv",
    "exclusions.csv",
    "validation_checks.csv",
    "coverage_summary.csv",
    "coverage_report.json",
    "phase6_full_results.json",
    "phase5_freeze_manifest.json",
)


def verify_or_create_phase6_freeze(*, allow_create: bool = True) -> dict:
    current = _digests(PHASE6_DERIVED, PHASE6_FILES)
    if PHASE6_FREEZE.is_file():
        frozen = json.loads(PHASE6_FREEZE.read_text(encoding="utf-8"))
        expected = frozen.get("sha256") or {}
        mismatches = {
            k: {"expected": expected.get(k), "actual": current[k]}
            for k in current
            if expected.get(k) != current[k]
        }
        if mismatches:
            raise RuntimeError(f"Phase 6 outputs changed since freeze: {mismatches}")
        return frozen
    if not allow_create:
        raise FileNotFoundError(f"Missing Phase 6 freeze: {PHASE6_FREEZE}")
    summary = json.loads((PHASE6_DERIVED / "summary.json").read_text(encoding="utf-8"))
    payload = {
        "phase": "cause_identification_phase6_freeze",
        "note": "Immutable Phase 6 baseline. Phase 7 must only READ these artifacts.",
        "phase6_dir": str(PHASE6_DERIVED),
        "summary_expected": {
            "interpretations_generated": summary.get("interpretations_generated"),
            "eligible_anomalies": summary.get("eligible_anomalies"),
        },
        "sha256": current,
    }
    PHASE7_DERIVED.mkdir(parents=True, exist_ok=True)
    PHASE6_FREEZE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def verify_phase5_freeze() -> dict:
    if not PHASE5_FREEZE.is_file():
        raise FileNotFoundError(f"Missing Phase 5 freeze: {PHASE5_FREEZE}")
    return json.loads(PHASE5_FREEZE.read_text(encoding="utf-8"))


def directory_fingerprint(directory: Path) -> dict[str, str]:
    return {
        p.name: sha256_file(p)
        for p in sorted(directory.glob("*"))
        if p.is_file()
    }


def verify_prior_phases() -> dict:
    """Confirm Phase 1–6 directories are readable; create Phase 6 freeze if needed."""
    fingerprints = {
        "phase1": directory_fingerprint(PHASE1_DERIVED),
        "phase2": directory_fingerprint(PHASE2_DERIVED),
        "phase3": directory_fingerprint(PHASE3_DERIVED),
        "phase4": directory_fingerprint(PHASE4_DERIVED),
        "phase5": directory_fingerprint(PHASE5_DERIVED),
        "phase6": directory_fingerprint(PHASE6_DERIVED),
    }
    return {
        "phase5_freeze": verify_phase5_freeze(),
        "phase6_freeze": verify_or_create_phase6_freeze(allow_create=True),
        "fingerprints": fingerprints,
    }
