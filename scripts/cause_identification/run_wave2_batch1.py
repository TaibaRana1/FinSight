"""Execute Causes Wave 2 Batch 1 research into an isolated artefact tree.

Batch 1 (strong Stage B ELIGIBLE): DGKC, BWCL, PIOC
Writes ONLY under data/cause_identification/wave2/batch1_strong_eligible/
Does NOT modify frozen Tier A phase1–phase6 artefacts.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.engine import run_phase1_pipeline  # noqa: E402
from cause_identification.phase2.anomaly_detection_service import detect_anomalies  # noqa: E402
from cause_identification.phase2.anomaly_output_repository import (  # noqa: E402
    write_phase2_outputs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WAVE2_ROOT = (
    REPO_ROOT / "data" / "cause_identification" / "wave2" / "batch1_strong_eligible"
).resolve()
FROZEN_PHASE1 = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
FROZEN_PHASE2 = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()

BATCH1_TRACKS = {
    "DGKC": "unconsolidated",
    "BWCL": "separate",
    "PIOC": "separate",
}

FROZEN_FILES = (
    "summary.json",
    "financial_change_results.json",
    "phase1_full_results.json",
    "anomaly_results.json",
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint_frozen() -> dict[str, str]:
    out: dict[str, str] = {}
    for name in ("summary.json", "financial_change_results.json", "phase1_full_results.json"):
        out[f"phase1/{name}"] = _sha256(FROZEN_PHASE1 / name)
    for name in ("summary.json", "anomaly_results.json", "phase2_full_results.json"):
        path = FROZEN_PHASE2 / name
        if path.is_file():
            out[f"phase2/{name}"] = _sha256(path)
    return out


def main() -> int:
    before = fingerprint_frozen()
    phase1_dir = WAVE2_ROOT / "phase1"
    phase2_dir = WAVE2_ROOT / "phase2"
    validation_dir = WAVE2_ROOT / "validation"
    phase1_dir.mkdir(parents=True, exist_ok=True)
    phase2_dir.mkdir(parents=True, exist_ok=True)
    validation_dir.mkdir(parents=True, exist_ok=True)

    phase1 = run_phase1_pipeline(
        write_outputs=True,
        output_dir=phase1_dir,
        company_tracks=BATCH1_TRACKS,
        phase_label="cause_identification_wave2_batch1_phase1",
    )

    changes = phase1["financial_changes"]
    phase2_payload = detect_anomalies(changes, verify_freeze=False)
    phase2_payload["wave2"] = {
        "batch": "batch1_strong_eligible",
        "company_tracks": BATCH1_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Isolated Wave 2 research; Tier A frozen artefacts not used as write targets.",
    }
    # Align with repository writer expectations (records key).
    if "anomaly_records" in phase2_payload and "records" not in phase2_payload:
        phase2_payload["records"] = phase2_payload["anomaly_records"]
    write_phase2_outputs(phase2_payload, output_dir=phase2_dir)

    after = fingerprint_frozen()
    frozen_untouched = before == after

    by_company: dict[str, dict[str, int]] = {c: {} for c in BATCH1_TRACKS}
    for rec in phase2_payload.get("records") or phase2_payload.get("anomaly_records") or []:
        cid = rec.get("company_id")
        cls = rec.get("classification") or "UNKNOWN"
        if cid in by_company:
            by_company[cid][cls] = by_company[cid].get(cls, 0) + 1

    validation = {
        "batch": "batch1_strong_eligible",
        "companies": BATCH1_TRACKS,
        "phase1_summary": phase1["summary"],
        "phase2_classification_counts": phase2_payload.get("classification_counts"),
        "phase2_by_company": by_company,
        "frozen_tier_a_untouched": frozen_untouched,
        "frozen_fingerprints_before": before,
        "frozen_fingerprints_after": after,
        "artefact_roots": {
            "phase1": str(phase1_dir),
            "phase2": str(phase2_dir),
        },
        "next_steps": [
            "Parameterize Phase 3–6 loaders for Wave 2 input dirs",
            "Run Phase 3–6 into this batch tree",
            "Validate evidence then enable dossier Causes lanes for DGKC/BWCL/PIOC only",
        ],
        "dossier_integration": "not_yet — Causes lanes remain not_integrated until Phase 3–6 + validation gate",
    }
    (validation_dir / "batch1_phase1_phase2_validation.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation, indent=2))
    if not frozen_untouched:
        raise SystemExit("FATAL: frozen Tier A artefacts changed during Wave 2 Batch 1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
