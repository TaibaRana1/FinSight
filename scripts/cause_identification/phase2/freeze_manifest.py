"""Verify Phase 1 derived outputs remain an immutable baseline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import PHASE1_DERIVED, PHASE2_DERIVED

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_phase1_digests(phase1_dir: Path | None = None) -> dict[str, str]:
    root = Path(phase1_dir) if phase1_dir else PHASE1_DERIVED
    out: dict[str, str] = {}
    for name in (
        "summary.json",
        "financial_change_results.json",
        "financial_changes.csv",
        "company_eligibility_results.json",
        "phase1_full_results.json",
    ):
        path = root / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing frozen Phase 1 artifact: {path}")
        out[name] = sha256_file(path)
    return out


def load_or_create_freeze_manifest(
    *,
    phase1_dir: Path | None = None,
    phase2_dir: Path | None = None,
    allow_create: bool = True,
) -> dict[str, object]:
    """Load Phase 1 freeze manifest from Phase 2 dir; create once if absent.

    Subsequent runs require exact digest match — Phase 1 outputs must not change.
    """
    out_dir = Path(phase2_dir) if phase2_dir else PHASE2_DERIVED
    manifest_path = out_dir / "phase1_freeze_manifest.json"
    current = compute_phase1_digests(phase1_dir)

    if manifest_path.is_file():
        frozen = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = frozen.get("sha256") or {}
        mismatches = {
            k: {"expected": expected.get(k), "actual": current.get(k)}
            for k in current
            if expected.get(k) != current.get(k)
        }
        if mismatches:
            raise RuntimeError(
                "Phase 1 derived outputs changed since freeze. "
                f"Refusing to run Phase 2. Mismatches: {mismatches}"
            )
        return frozen

    if not allow_create:
        raise FileNotFoundError(f"Missing freeze manifest: {manifest_path}")

    payload = {
        "phase": "cause_identification_phase1_freeze",
        "note": (
            "Immutable Phase 1 baseline. Phase 2 must only READ these artifacts. "
            "Do not regenerate or overwrite Phase 1 outputs."
        ),
        "phase1_dir": str((phase1_dir or PHASE1_DERIVED).resolve()),
        "approved_tracks": {
            "FCCL": "separate",
            "KML": "separate",
            "KOHC": "separate",
            "KTML": "separate",
            "MLCF": "consolidated",
            "NCL": "consolidated",
            "NML": "consolidated",
            "SFL": "unconsolidated",
        },
        "supported_metric_count": 15,
        "comparable_change_records_expected": 442,
        "sha256": current,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def assert_phase1_immutable(phase1_dir: Path | None = None, phase2_dir: Path | None = None) -> dict:
    return load_or_create_freeze_manifest(
        phase1_dir=phase1_dir, phase2_dir=phase2_dir, allow_create=True
    )
