"""Paths for Cause Identification Phase 7."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PHASE1_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
PHASE2_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
PHASE3_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase3").resolve()
PHASE4_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase4").resolve()
PHASE5_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase5").resolve()
PHASE6_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase6").resolve()
PHASE7_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase7").resolve()

PHASE5_FREEZE = PHASE6_DERIVED / "phase5_freeze_manifest.json"
PHASE6_FREEZE = PHASE7_DERIVED / "phase6_freeze_manifest.json"

APPROVED_TRACKS = {
    "FCCL": "separate",
    "KML": "separate",
    "KOHC": "separate",
    "KTML": "separate",
    "MLCF": "consolidated",
    "NCL": "consolidated",
    "NML": "consolidated",
    "SFL": "unconsolidated",
}

# Wave 2 Batch 1 — isolated research tree; presentation overlays these after validation.
WAVE2_BATCH1_ROOT = (
    REPO_ROOT / "data" / "cause_identification" / "wave2" / "batch1_strong_eligible"
).resolve()
WAVE2_BATCH1_TRACKS = {
    "DGKC": "unconsolidated",
    "BWCL": "separate",
    "PIOC": "separate",
}

COMPANY_NAMES = {
    "FCCL": "Fauji Cement Company Limited",
    "KML": "KML",
    "KOHC": "Kohat Cement Company Limited",
    "KTML": "Kohinoor Textile Mills Limited",
    "MLCF": "Maple Leaf Cement Factory Limited",
    "NCL": "Nishat (Chunian) Limited",
    "NML": "Nishat Mills Limited",
    "SFL": "Sapphire Fibres Limited",
    "DGKC": "D.G. Khan Cement Company Limited",
    "BWCL": "Bestway Cement Limited",
    "PIOC": "Pioneer Cement Limited",
}


def wave2_batch1_artefacts_available() -> bool:
    required = (
        WAVE2_BATCH1_ROOT / "phase1" / "financial_change_results.json",
        WAVE2_BATCH1_ROOT / "phase2" / "anomaly_results.json",
        WAVE2_BATCH1_ROOT / "phase5" / "explanations.json",
        WAVE2_BATCH1_ROOT / "phase6" / "interpretations.json",
        WAVE2_BATCH1_ROOT / "phase5" / "explanation_contributions.csv",
        WAVE2_BATCH1_ROOT / "phase5" / "explanation_relationships.csv",
        WAVE2_BATCH1_ROOT / "phase5" / "explanation_evidence.csv",
    )
    return all(p.is_file() for p in required)


def active_presentation_tracks() -> dict[str, str]:
    tracks = dict(APPROVED_TRACKS)
    if wave2_batch1_artefacts_available():
        tracks.update(WAVE2_BATCH1_TRACKS)
    return tracks
