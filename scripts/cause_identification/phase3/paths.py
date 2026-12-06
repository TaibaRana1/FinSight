"""Paths for Phase 3 (read Phase 1/2; write only phase3 derived)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PHASE1_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
PHASE2_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
PHASE3_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase3").resolve()
PHASE3_DOCS = (REPO_ROOT / "docs" / "cause_identification" / "phase3").resolve()

PHASE1_CHANGES_JSON = PHASE1_DERIVED / "financial_change_results.json"
PHASE1_SUMMARY_JSON = PHASE1_DERIVED / "summary.json"
PHASE2_ANOMALY_JSON = PHASE2_DERIVED / "anomaly_results.json"
PHASE2_SUMMARY_JSON = PHASE2_DERIVED / "summary.json"
PHASE1_FREEZE_MANIFEST = PHASE2_DERIVED / "phase1_freeze_manifest.json"
PHASE2_FREEZE_MANIFEST = PHASE3_DERIVED / "phase2_freeze_manifest.json"
