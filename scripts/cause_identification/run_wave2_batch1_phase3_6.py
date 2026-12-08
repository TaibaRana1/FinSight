"""Run Causes Wave 2 Batch 1 Phases 3–6 into the isolated artefact tree.

Consumes wave2/batch1_strong_eligible/phase{1,2}/ only.
Writes wave2/batch1_strong_eligible/phase{3,4,5,6}/ only.
Never writes into frozen Tier A phase1–phase6 directories.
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

from cause_identification.phase3.contribution_analysis_service import (  # noqa: E402
    run_contribution_analysis,
)
from cause_identification.phase3.contribution_output_repository import (  # noqa: E402
    write_phase3_outputs,
)
from cause_identification.phase4.cross_statement_analysis_service import (  # noqa: E402
    run_phase4_analysis,
)
from cause_identification.phase4.relationship_output_repository import (  # noqa: E402
    write_phase4_outputs,
)
from cause_identification.phase5.explanation_assembly_service import (  # noqa: E402
    run_phase5_assembly,
)
from cause_identification.phase5.explanation_output_repository import (  # noqa: E402
    write_phase5_outputs,
)
from cause_identification.phase6.impact_interpretation_service import (  # noqa: E402
    run_phase6_interpretation,
)
from cause_identification.phase6.impact_output_repository import (  # noqa: E402
    write_phase6_outputs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WAVE2_ROOT = (
    REPO_ROOT / "data" / "cause_identification" / "wave2" / "batch1_strong_eligible"
).resolve()
FROZEN_ROOT = (REPO_ROOT / "data" / "cause_identification").resolve()

BATCH1_TRACKS = {
    "DGKC": "unconsolidated",
    "BWCL": "separate",
    "PIOC": "separate",
}

FINGERPRINT_FILES = (
    ("phase1", "summary.json"),
    ("phase1", "financial_change_results.json"),
    ("phase1", "phase1_full_results.json"),
    ("phase2", "summary.json"),
    ("phase2", "anomaly_results.json"),
    ("phase2", "phase2_full_results.json"),
    ("phase3", "summary.json"),
    ("phase3", "contribution_analyses.json"),
    ("phase4", "summary.json"),
    ("phase4", "relationship_results.json"),
    ("phase5", "summary.json"),
    ("phase5", "explanations.json"),
    ("phase6", "summary.json"),
    ("phase6", "interpretations.json"),
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint_frozen() -> dict[str, str]:
    out: dict[str, str] = {}
    for folder, name in FINGERPRINT_FILES:
        path = FROZEN_ROOT / folder / name
        if path.is_file():
            out[f"{folder}/{name}"] = _sha256(path)
    return out


def main() -> int:
    before = fingerprint_frozen()
    phase1_dir = WAVE2_ROOT / "phase1"
    phase2_dir = WAVE2_ROOT / "phase2"
    phase3_dir = WAVE2_ROOT / "phase3"
    phase4_dir = WAVE2_ROOT / "phase4"
    phase5_dir = WAVE2_ROOT / "phase5"
    phase6_dir = WAVE2_ROOT / "phase6"
    validation_dir = WAVE2_ROOT / "validation"
    for d in (phase3_dir, phase4_dir, phase5_dir, phase6_dir, validation_dir):
        d.mkdir(parents=True, exist_ok=True)

    p1_changes = phase1_dir / "financial_change_results.json"
    p2_anomaly = phase2_dir / "anomaly_results.json"
    if not p1_changes.is_file() or not p2_anomaly.is_file():
        raise SystemExit("Wave 2 Batch 1 phase1/phase2 artefacts missing; run run_wave2_batch1.py first")

    phase3 = run_contribution_analysis(
        verify_freeze=False,
        phase1_changes_path=p1_changes,
        phase2_anomaly_path=p2_anomaly,
    )
    phase3["wave2"] = {
        "batch": "batch1_strong_eligible",
        "company_tracks": BATCH1_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_phase3_outputs(phase3, output_dir=phase3_dir)

    phase4 = run_phase4_analysis(
        verify_freeze=False,
        company_tracks=BATCH1_TRACKS,
        phase1_changes_path=p1_changes,
        phase2_anomaly_path=p2_anomaly,
        phase3_analyses_path=phase3_dir / "contribution_analyses.json",
    )
    phase4["wave2"] = {
        "batch": "batch1_strong_eligible",
        "company_tracks": BATCH1_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_phase4_outputs(phase4, output_dir=phase4_dir)

    phase2_payload = json.loads(p2_anomaly.read_text(encoding="utf-8"))
    priority_n = sum(
        1
        for r in phase2_payload.get("records") or []
        if r.get("classification") in {"ANOMALOUS", "WATCH"}
        and r.get("company_id") in BATCH1_TRACKS
        and r.get("reporting_basis") == BATCH1_TRACKS.get(r.get("company_id"))
    )

    phase5 = run_phase5_assembly(
        verify_freeze=False,
        company_tracks=BATCH1_TRACKS,
        phase1_changes_path=p1_changes,
        phase2_anomaly_path=p2_anomaly,
        phase3_analyses_path=phase3_dir / "contribution_analyses.json",
        phase4_relationships_path=phase4_dir / "relationship_results.json",
        expected_priority_count=priority_n,
    )
    phase5["wave2"] = {
        "batch": "batch1_strong_eligible",
        "company_tracks": BATCH1_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_phase5_outputs(phase5, output_dir=phase5_dir)

    phase6 = run_phase6_interpretation(
        verify_freeze=False,
        company_tracks=BATCH1_TRACKS,
        phase5_dir=phase5_dir,
    )
    phase6["wave2"] = {
        "batch": "batch1_strong_eligible",
        "company_tracks": BATCH1_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_phase6_outputs(phase6, output_dir=phase6_dir)

    after = fingerprint_frozen()
    frozen_untouched = before == after

    validation = {
        "batch": "batch1_strong_eligible",
        "phases": "3-6",
        "companies": BATCH1_TRACKS,
        "priority_expected": priority_n,
        "phase3_summary": phase3.get("summary"),
        "phase4_summary": phase4.get("summary"),
        "phase5_summary": phase5.get("summary"),
        "phase6_summary": phase6.get("summary"),
        "phase5_validation_pass": bool((phase5.get("summary") or {}).get("validation_pass")),
        "phase6_validation_pass": bool((phase6.get("summary") or {}).get("validation_pass")),
        "frozen_tier_a_untouched": frozen_untouched,
        "frozen_fingerprints_before": before,
        "frozen_fingerprints_after": after,
        "artefact_roots": {
            "phase3": str(phase3_dir),
            "phase4": str(phase4_dir),
            "phase5": str(phase5_dir),
            "phase6": str(phase6_dir),
        },
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (validation_dir / "batch1_phase3_6_run.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation, indent=2))
    if not frozen_untouched:
        raise SystemExit("FATAL: frozen Tier A artefacts changed during Wave 2 Phase 3–6")
    if not validation["phase5_validation_pass"] or not validation["phase6_validation_pass"]:
        raise SystemExit("FATAL: Phase 5 or Phase 6 internal validation failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
