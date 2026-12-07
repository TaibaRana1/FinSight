"""Cross-Company Intelligence evaluation (Milestone 5).

Reuses frozen Phase 14 results and Phase 19 quality/robustness artefacts.
Does not recalculate peer benchmarks or claim labelled detection accuracy.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from evaluation.evaluation_config import (
    PHASE14_PEER,
    PHASE19_EVIDENCE,
    PHASE19_PEER_QUALITY,
    PHASE19_ROBUSTNESS,
    PHASE19_SUMMARY,
    PRIORITY_PERIODS,
    REPO_ROOT,
    TIER_A,
)

SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _yes(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"yes", "true", "1", "y"}


def evaluate_ccai() -> dict[str, Any]:
    missing = [
        name
        for name, path in {
            "phase14": PHASE14_PEER,
            "phase19_peer_quality": PHASE19_PEER_QUALITY,
            "phase19_evidence": PHASE19_EVIDENCE,
            "phase19_robustness": PHASE19_ROBUSTNESS,
        }.items()
        if not path.is_file()
    ]
    if missing:
        return {
            "module": "ccai_peer",
            "status": "artefacts_missing",
            "missing": missing,
            "precision_recall_f1": None,
        }

    phase14 = _read_csv(PHASE14_PEER)
    anomalies = [r for r in phase14 if _yes(r.get("is_anomaly"))]
    tier_anomalies = [
        r for r in anomalies if (r.get("company_id") or "").upper() in TIER_A
    ]

    peer_sizes = []
    for r in anomalies:
        try:
            peer_sizes.append(int(float(r.get("peer_group_size") or 0)))
        except (TypeError, ValueError):
            pass
    small = [n for n in peer_sizes if n and n < 3]
    size_hist = Counter(peer_sizes)

    # Source observation availability on Phase 14
    with_oid = 0
    without_oid = 0
    for r in anomalies:
        oids = (r.get("source_observation_ids") or "").strip()
        if oids:
            with_oid += 1
        else:
            without_oid += 1

    quality = _read_csv(PHASE19_PEER_QUALITY)
    # Prefer phase14 corpus rows when present
    q14 = [r for r in quality if "phase14" in str(r.get("corpus") or "").lower()] or quality
    method_agree = Counter()
    evid_status = Counter()
    for r in q14:
        try:
            method_agree[int(float(r.get("method_agreement_count") or 0))] += 1
        except (TypeError, ValueError):
            pass
        evid_status[str(r.get("evidence_status") or "unknown")] += 1

    evidence_audit = _read_csv(PHASE19_EVIDENCE)
    complete = sum(
        1
        for r in evidence_audit
        if str(r.get("evidence_complete") or "").lower() in {"true", "yes", "1"}
    )

    robustness = _read_csv(PHASE19_ROBUSTNESS)
    summary = {}
    if PHASE19_SUMMARY.is_file():
        summary = json.loads(PHASE19_SUMMARY.read_text(encoding="utf-8"))

    # Platform adapter Tier A coverage
    adapter: dict[str, Any] = {"companies": {}}
    try:
        from platform_kernel.adapters.ccai_peer import (
            adapt_ccai_peer,
            ccai_artefacts_available,
        )

        if ccai_artefacts_available():
            for cid in TIER_A:
                findings = adapt_ccai_peer(company_id=cid).get("findings") or []
                fy_priority = [
                    f
                    for f in findings
                    if str(f.get("reporting_period")) in PRIORITY_PERIODS
                ]
                evid_missing = sum(
                    1
                    for f in findings
                    if not (f.get("extras") or {}).get("evidence_available")
                )
                small_peer = sum(
                    1 for f in findings if (f.get("extras") or {}).get("small_peer_group")
                )
                adapter["companies"][cid] = {
                    "peer_findings": len(findings),
                    "fy2024_fy2025_findings": len(fy_priority),
                    "evidence_unavailable": evid_missing,
                    "small_peer_group": small_peer,
                }
    except Exception as exc:  # noqa: BLE001
        adapter["error"] = str(exc)

    return {
        "module": "ccai_peer",
        "status": "evaluated",
        "canonical_source": str(PHASE14_PEER),
        "phase19_reused": True,
        "phase14": {
            "scored_rows": len(phase14),
            "is_anomaly_yes": len(anomalies),
            "tier_a_anomalies": len(tier_anomalies),
            "with_source_observation_ids": with_oid,
            "without_source_observation_ids": without_oid,
            "evidence_id_coverage_rate": (with_oid / len(anomalies)) if anomalies else None,
            "peer_group_size_histogram": {str(k): v for k, v in sorted(size_hist.items())},
            "anomalies_with_peer_group_size_lt_3": len(small),
        },
        "phase19_peer_quality": {
            "rows_used": len(q14),
            "method_agreement_histogram": {
                str(k): v for k, v in sorted(method_agree.items())
            },
            "evidence_status_histogram": dict(evid_status),
        },
        "phase19_evidence_audit": {
            "rows": len(evidence_audit),
            "evidence_complete_rows": complete,
            "evidence_complete_rate": (complete / len(evidence_audit))
            if evidence_audit
            else None,
            "note": (
                "Phase 19 evidence_complete refers to observation-record completeness "
                "audits; visual PDF re-inspection is not claimed."
            ),
        },
        "robustness_experiments": {
            "count": len(robustness),
            "experiments": [
                {
                    "experiment_id": r.get("experiment_id"),
                    "baseline_anomaly_count": r.get("baseline_anomaly_count"),
                    "experiment_flagged_count": r.get("experiment_flagged_count"),
                    "interpretation": r.get("interpretation"),
                }
                for r in robustness
            ],
            "note": (
                "Threshold sensitivity only. Phase 19 explicitly does not estimate "
                "labelled precision/recall."
            ),
        },
        "phase19_run_summary": {
            "validation_passed": summary.get("validation_passed"),
            "frozen_unchanged": summary.get("frozen_unchanged"),
        },
        "platform_adapter_tier_a": adapter,
        "precision_recall_f1": {
            "reported": False,
            "reason": (
                "No labelled fraudulent vs non-fraudulent peer observations in repository. "
                "See data/processed/phase19_research_evaluation/evaluation_limitations.md."
            ),
        },
        "false_positive_risk_factors": [
            "Small peer groups (n<3 or extended n=3 tracks).",
            "Single-method peer flags (weaker statistical agreement).",
            "Industry heterogeneity within peer sectors.",
            "Reporting-basis harmonization (standalone grouping).",
            "Missing source observation IDs on many Phase 14 anomaly rows.",
        ],
        "limitations": [
            "Statistical unusualness ≠ fraud or misstatement.",
            "CCAI peer D/E definition may differ from Mid-2 TotalLiabilities/Equity.",
            "Phase 17 experimental overlays excluded from canonical dossier findings.",
        ],
    }
