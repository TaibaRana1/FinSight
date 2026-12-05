"""Resolve paths to Mid-2 (FinSight Final iteration) outputs without changing those datasets."""
from __future__ import annotations

from pathlib import Path

# finsight_mid1part/app -> finsight_mid1part -> finscribe_poc
REPO_ROOT = Path(__file__).resolve().parents[2]
MID2_ROOT = REPO_ROOT / "FinSight Final iteration"
MID2_DATA = MID2_ROOT / "data"

REPORT_TXT = MID2_DATA / "reports" / "generated" / "SYS_FY2025_report.txt"
REPORT_JSON = MID2_DATA / "reports" / "generated" / "SYS_FY2025_report.json"
CLAIMS_JSON = MID2_DATA / "claims" / "SYS_FY2025_claims.json"
CLEAN_JSON = MID2_DATA / "clean" / "SYS_cleaned.json"
METRICS_JSON = MID2_DATA / "metrics" / "SYS_metrics.json"
VERIFY_JSON = MID2_DATA / "verification" / "SYS_FY2025_verification.json"

REQUIRED = (REPORT_TXT, CLAIMS_JSON, CLEAN_JSON, METRICS_JSON, VERIFY_JSON)


def available() -> bool:
    return all(p.exists() for p in REQUIRED)


def missing() -> list[str]:
    return [p.name for p in REQUIRED if not p.exists()]
