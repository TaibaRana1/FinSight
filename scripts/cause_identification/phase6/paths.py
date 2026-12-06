"""Paths for Cause Identification Phase 6 (Financial Impact Interpretation)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PHASE1_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
PHASE2_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
PHASE3_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase3").resolve()
PHASE4_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase4").resolve()
PHASE5_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase5").resolve()
PHASE6_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase6").resolve()

PHASE5_EXPLANATIONS_JSON = PHASE5_DERIVED / "explanations.json"
PHASE5_RELATIONSHIPS_CSV = PHASE5_DERIVED / "explanation_relationships.csv"
PHASE5_CONTRIBUTIONS_CSV = PHASE5_DERIVED / "explanation_contributions.csv"
PHASE5_SUMMARY_JSON = PHASE5_DERIVED / "summary.json"

PHASE1_FREEZE = PHASE2_DERIVED / "phase1_freeze_manifest.json"
PHASE2_FREEZE = PHASE3_DERIVED / "phase2_freeze_manifest.json"
PHASE3_FREEZE = PHASE4_DERIVED / "phase3_freeze_manifest.json"
PHASE4_FREEZE = PHASE5_DERIVED / "phase4_freeze_manifest.json"
PHASE5_FREEZE = PHASE6_DERIVED / "phase5_freeze_manifest.json"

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
