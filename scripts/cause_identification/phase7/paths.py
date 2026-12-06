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

COMPANY_NAMES = {
    "FCCL": "Fauji Cement Company Limited",
    "KML": "KML",
    "KOHC": "Kohat Cement Company Limited",
    "KTML": "Kohinoor Textile Mills Limited",
    "MLCF": "Maple Leaf Cement Factory Limited",
    "NCL": "Nishat (Chunian) Limited",
    "NML": "Nishat Mills Limited",
    "SFL": "Sapphire Fibres Limited",
}
