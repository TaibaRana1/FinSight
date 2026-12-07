"""Evaluation configuration — dataset paths, seeds, tolerances (Milestone 5).

Read-only with respect to frozen research corpora. Does not regenerate research.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Reproducibility
RANDOM_SEED = 42
EVALUATION_VERSION = "m5-v1"
MILESTONE = 5

# Relative numerical tolerance for Mid-2 metric vs reference comparisons.
# Documented: not exact string match of rounded displays.
RELATIVE_TOLERANCE = 1e-6
ABSOLUTE_TOLERANCE = 1e-9

TIER_A = ("FCCL", "KML", "KOHC", "KTML", "MLCF", "NCL", "NML", "SFL")
TRUST_ONLY_COMPANY = "SYS"
PRIORITY_PERIODS = ("FY2024", "FY2025")

# Paths — Mid-2 Trust
MID2_ROOT = REPO_ROOT / "FinSight Final iteration"
MID2_REFERENCE = MID2_ROOT / "data" / "reference" / "SYS_independent_reference.json"
MID2_METRICS = MID2_ROOT / "data" / "metrics" / "SYS_metrics.json"
MID2_INDEPENDENT_VERIFICATION = (
    MID2_ROOT / "data" / "verification" / "SYS_FY2025_independent_verification.json"
)
MID2_GENERATION_VERIFICATION = (
    MID2_ROOT / "data" / "verification" / "SYS_FY2025_verification.json"
)
MID2_CLEAN = MID2_ROOT / "data" / "clean" / "SYS_cleaned.json"

# Causes
CAUSES_PHASE2 = REPO_ROOT / "data" / "cause_identification" / "phase2" / "anomaly_results.csv"
CAUSES_FREEZE_VERIFY = (
    REPO_ROOT / "scripts" / "cause_identification" / "_verify_finalization.py"
)

# CCAI / Phase 14 / Phase 19 (reuse; do not regenerate)
PHASE14_PEER = REPO_ROOT / "data" / "processed" / "phase14" / "peer_anomaly_results.csv"
PHASE19_DIR = REPO_ROOT / "data" / "processed" / "phase19_research_evaluation"
PHASE19_PEER_QUALITY = PHASE19_DIR / "peer_detection_quality.csv"
PHASE19_EVIDENCE = PHASE19_DIR / "evidence_quality_audit.csv"
PHASE19_ROBUSTNESS = PHASE19_DIR / "robustness_experiments.csv"
PHASE19_LIMITATIONS = PHASE19_DIR / "evaluation_limitations.md"
PHASE19_SUMMARY = PHASE19_DIR / "phase19_run_summary.json"

# Outputs
OUTPUT_DIR = REPO_ROOT / "data" / "evaluation" / "milestone5"
RESULTS_JSON = OUTPUT_DIR / "evaluation_results.json"
RESULTS_MD = OUTPUT_DIR / "evaluation_results.md"
INVENTORY_MD = OUTPUT_DIR / "evaluation_inventory.md"
ERROR_ANALYSIS_MD = OUTPUT_DIR / "error_analysis.md"
HUMAN_PROTOCOL_MD = OUTPUT_DIR / "human_review_protocol.md"
RESEARCH_REPORT_MD = REPO_ROOT / "docs" / "research_report" / "FinSight_Milestone5_Evaluation_Report.md"
