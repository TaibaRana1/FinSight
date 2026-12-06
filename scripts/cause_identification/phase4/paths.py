"""Paths for Cause Identification Phase 4."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PHASE1_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
PHASE2_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
PHASE3_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase3").resolve()
PHASE4_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase4").resolve()

PHASE1_CHANGES_JSON = PHASE1_DERIVED / "financial_change_results.json"
PHASE2_ANOMALY_JSON = PHASE2_DERIVED / "anomaly_results.json"
PHASE3_ANALYSES_JSON = PHASE3_DERIVED / "contribution_analyses.json"

PHASE1_FREEZE_MANIFEST = PHASE2_DERIVED / "phase1_freeze_manifest.json"
PHASE2_FREEZE_MANIFEST = PHASE3_DERIVED / "phase2_freeze_manifest.json"
PHASE3_FREEZE_MANIFEST = PHASE4_DERIVED / "phase3_freeze_manifest.json"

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
