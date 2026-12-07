"""Temporal Intelligence (Causes) evaluation (Milestone 5).

Evaluates frozen Causes Phase 2 outputs and platform-adapter evidence coverage.
Does not fabricate anomaly ground-truth labels or precision/recall.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from evaluation.evaluation_config import (
    CAUSES_PHASE2,
    PRIORITY_PERIODS,
    REPO_ROOT,
    TIER_A,
)
from evaluation.metrics import classification_counts

SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def _load_phase2() -> list[dict[str, str]]:
    with CAUSES_PHASE2.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def evaluate_temporal() -> dict[str, Any]:
    if not CAUSES_PHASE2.is_file():
        return {
            "module": "temporal_causes",
            "status": "artefacts_missing",
            "missing": [str(CAUSES_PHASE2)],
            "precision_recall_f1": None,
        }

    rows = _load_phase2()
    # Restrict to Tier A companies in platform integration.
    tier_rows = [r for r in rows if (r.get("company_id") or "").upper() in TIER_A]
    classes = classification_counts(r.get("classification") or "" for r in tier_rows)

    by_company: dict[str, Counter] = defaultdict(Counter)
    by_period: dict[str, Counter] = defaultdict(Counter)
    flagged = []
    for r in tier_rows:
        cid = (r.get("company_id") or "").upper()
        cls = r.get("classification") or "UNKNOWN"
        by_company[cid][cls] += 1
        fy = r.get("financial_year") or ""
        period = f"FY{fy}" if fy and not str(fy).startswith("FY") else str(fy)
        by_period[period][cls] += 1
        if cls in {"ANOMALOUS", "WATCH"}:
            flagged.append(r)

    priority = [
        r
        for r in flagged
        if f"FY{r.get('financial_year')}" in PRIORITY_PERIODS
        or str(r.get("financial_year")) in {"2024", "2025"}
    ]

    # Platform adapter evidence coverage (read-only adapt).
    evidence_stats: dict[str, Any] = {"companies": {}}
    try:
        from platform_kernel.adapters.cause_identification import (
            adapt_cause_identification,
            causes_artefacts_available,
        )

        if causes_artefacts_available():
            total_findings = 0
            with_evidence = 0
            for cid in TIER_A:
                adapted = adapt_cause_identification(company_id=cid)
                findings = [
                    f
                    for f in adapted.get("findings") or []
                    if f.get("finding_type") == "temporal_anomaly"
                ]
                ev = sum(1 for f in findings if f.get("evidence_references"))
                total_findings += len(findings)
                with_evidence += ev
                evidence_stats["companies"][cid] = {
                    "temporal_anomaly_findings": len(findings),
                    "with_evidence_references": ev,
                }
            evidence_stats["totals"] = {
                "temporal_anomaly_findings": total_findings,
                "with_evidence_references": with_evidence,
                "evidence_coverage_rate": (
                    with_evidence / total_findings if total_findings else None
                ),
            }
        else:
            evidence_stats["note"] = "Causes artefacts unavailable to adapter."
    except Exception as exc:  # noqa: BLE001
        evidence_stats["error"] = str(exc)

    # Detection consistency: companies with both FY2024 and FY2025 flagged metrics
    fy_flags: dict[str, set[str]] = defaultdict(set)
    for r in flagged:
        period = f"FY{r.get('financial_year')}"
        if period in PRIORITY_PERIODS:
            fy_flags[period].add(
                f"{(r.get('company_id') or '').upper()}::{r.get('canonical_metric')}"
            )
    both_periods = fy_flags.get("FY2024", set()) & fy_flags.get("FY2025", set())

    return {
        "module": "temporal_causes",
        "status": "evaluated",
        "canonical_source": str(CAUSES_PHASE2),
        "scope": {
            "tier_a_companies": list(TIER_A),
            "phase2_rows_total": len(rows),
            "tier_a_rows": len(tier_rows),
            "priority_periods": list(PRIORITY_PERIODS),
        },
        "classification_distribution": classes,
        "flagged_anomalous_or_watch": len(flagged),
        "priority_period_flagged": len(priority),
        "by_company": {k: dict(v) for k, v in sorted(by_company.items())},
        "by_period_flag_counts": {
            p: {
                "ANOMALOUS": c.get("ANOMALOUS", 0),
                "WATCH": c.get("WATCH", 0),
                "NORMAL": c.get("NORMAL", 0),
            }
            for p, c in sorted(by_period.items())
            if c.get("ANOMALOUS") or c.get("WATCH")
        },
        "detection_consistency": {
            "company_metric_flagged_both_fy2024_and_fy2025": sorted(both_periods),
            "count": len(both_periods),
            "note": (
                "Consistency here means repeated detector flags across adjacent years, "
                "not labelled true-positive stability."
            ),
        },
        "adapter_evidence_coverage": evidence_stats,
        "precision_recall_f1": {
            "reported": False,
            "reason": (
                "Causes classifications (ANOMALOUS/WATCH/NORMAL) are statistical-threshold "
                "outputs, not expert-reviewed anomaly ground truth. Reporting P/R/F1 against "
                "the detector's own labels would be circular."
            ),
        },
        "false_positive_risk_notes": [
            "Small-base YoY % changes can inflate WATCH/ANOMALOUS flags.",
            "Threshold methodology is disclosed in Causes Phase 2 docs; not labelled FP rate.",
            "Suggested explanations (Phase 5) are associations, not confirmed causes.",
        ],
        "limitations": [
            "Tier A only (8 companies).",
            "No expert-reviewed temporal anomaly labels in repository.",
            "Separate from CCAI historical detector corpus — do not sum counts.",
        ],
    }
