"""Paths for the Cause Identification engine (read Stage B; write only derived outputs)."""

from __future__ import annotations

from pathlib import Path

# scripts/cause_identification -> scripts -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]

STAGE_B_OBSERVATIONS = (
    REPO_ROOT
    / "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv"
)

DERIVED_ROOT = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
DOCS_PHASE1 = (REPO_ROOT / "docs" / "cause_identification" / "phase1").resolve()

# Expected Stage B headline stats (validated at load time; from data readiness audit recalc).
EXPECTED_STAGE_B_ROWS = 8154
EXPECTED_STANDARDIZED_METRIC_FLOOR = 28
