"""Paths for Phase 2 (read Phase 1; write only phase2 derived)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PHASE1_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
PHASE1_CHANGES_JSON = PHASE1_DERIVED / "financial_change_results.json"
PHASE1_SUMMARY_JSON = PHASE1_DERIVED / "summary.json"
PHASE1_ELIGIBILITY_JSON = PHASE1_DERIVED / "company_eligibility_results.json"

PHASE2_DERIVED = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
PHASE2_DOCS = (REPO_ROOT / "docs" / "cause_identification" / "phase2").resolve()
