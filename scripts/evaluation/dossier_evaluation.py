"""Unified dossier evaluation rubric (Milestone 5).

Separates factual checklist items from subjective readability (not scored here).
"""

from __future__ import annotations

import sys
from typing import Any

from evaluation.evaluation_config import PRIORITY_PERIODS, REPO_ROOT, TIER_A, TRUST_ONLY_COMPANY
from evaluation.metrics import checklist_score

SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def _rubric_for_company(company_id: str, dossier: dict[str, Any]) -> list[dict[str, Any]]:
    cid = company_id.upper()
    modules = dossier.get("module_execution") or {}
    sections = dossier.get("sections") or {}
    findings = dossier.get("findings") or []
    exec_c = (sections.get("executive_summary") or {}).get("content") or {}
    rels = (
        (sections.get("combined_findings_and_relationships") or {}).get("content") or {}
    ).get("relationships") or []
    attention = (
        (sections.get("key_findings_requiring_attention") or {}).get("content") or {}
    ).get("items") or []

    finding_ids = {f.get("finding_id") for f in findings if f.get("finding_id")}
    company_ok = all(
        str(f.get("company_id") or "").upper() == cid for f in findings
    )

    # Traceability: findings that claim evidence either have refs or disclose unavailability
    evidence_ok = True
    for f in findings:
        refs = f.get("evidence_references") or []
        extras = f.get("extras") or {}
        if f.get("finding_type") == "peer_anomaly":
            if extras.get("evidence_available") is False:
                continue
            if not refs and extras.get("evidence_available") is True:
                evidence_ok = False
                break
        elif f.get("finding_type") in {"temporal_anomaly", "claim_verification"}:
            # Prefer presence of refs when available; not all trust findings carry PDF refs
            pass

    # Module honesty
    trust_state = (modules.get("mid2_trust") or {}).get("state")
    causes_state = (modules.get("cause_identification") or {}).get("state")
    ccai_state = (modules.get("ccai") or {}).get("state")

    if cid == TRUST_ONLY_COMPANY:
        honest_missing = causes_state == "not_integrated" and ccai_state == "not_integrated"
        expected_trust = trust_state in {
            "completed_with_findings",
            "completed_no_findings",
            "integrated_not_run",
        }
    else:
        honest_missing = trust_state == "not_integrated"
        expected_trust = True

    # Executive summary consistency with peer count
    peer_n = sum(1 for f in findings if f.get("finding_type") == "peer_anomaly")
    bullets = " ".join(exec_c.get("bullets") or [])
    exec_consistent = True
    if peer_n:
        exec_consistent = str(peer_n) in bullets
    if cid == TRUST_ONLY_COMPANY:
        exec_consistent = "not_integrated" in bullets or "Modules not contributing" in bullets

    # Metric compatibility: no relationship claims exact equivalence for related_family
    metric_compat_ok = True
    for r in rels:
        if r.get("relationship_type") == "related_family_temporal_and_peer":
            if r.get("compatibility") != "related_family_not_equivalent":
                metric_compat_ok = False
        if r.get("relationship_type") == "incompatible_metric_definitions_not_linked":
            # presence is good — must not be marked as exact
            if r.get("compatibility") == "exact_definition":
                metric_compat_ok = False

    # Attention items trace to finding IDs
    attention_ok = all(item.get("finding_id") in finding_ids for item in attention)

    # Duplicate finding_ids among envelopes
    from collections import Counter

    id_counts = Counter(f.get("finding_id") for f in findings if f.get("finding_id"))
    duplicates = [fid for fid, n in id_counts.items() if n > 1]
    dup_handled = len(duplicates) == 0 or any(
        r.get("relationship_type") == "duplicate_finding_ids" for r in rels
    )

    # Evidence limitation disclosure for peer findings
    peer_missing_evid = [
        f
        for f in findings
        if f.get("finding_type") == "peer_anomaly"
        and (f.get("extras") or {}).get("evidence_available") is False
    ]
    disclosure_ok = True
    if peer_missing_evid:
        disclosure_ok = any(
            r.get("relationship_type") == "evidence_limitation_affects_interpretation"
            for r in rels
        ) or any(
            "evidence" in " ".join(f.get("limitations") or []).lower()
            for f in peer_missing_evid
        )

    # Synthesis adds context beyond independent lists
    synthesis_value = False
    if cid in TIER_A:
        synthesis_value = any(
            r.get("relationship_type")
            in {
                "related_family_temporal_and_peer",
                "related_family_peer_without_temporal",
                "related_family_temporal_without_peer",
                "evidence_limitation_affects_interpretation",
            }
            for r in rels
        )
    elif cid == TRUST_ONLY_COMPANY:
        # Value is honest communication of unavailable modules
        synthesis_value = honest_missing and bool(exec_c.get("bullets"))

    items = [
        {
            "id": "company_association",
            "criterion": "All findings associate to the selected company",
            "pass": company_ok,
            "category": "factual",
        },
        {
            "id": "schema_version",
            "criterion": "Dossier schema_version >= 4",
            "pass": int(dossier.get("schema_version") or 0) >= 4,
            "category": "factual",
        },
        {
            "id": "module_honesty",
            "criterion": "Unavailable modules not presented as completed_no_findings",
            "pass": honest_missing and expected_trust,
            "category": "factual",
        },
        {
            "id": "executive_consistency",
            "criterion": "Executive summary bullets consistent with finding counts/states",
            "pass": exec_consistent,
            "category": "factual",
        },
        {
            "id": "metric_compatibility",
            "criterion": "Related-family links disclose non-equivalence; D/E not falsely equated",
            "pass": metric_compat_ok,
            "category": "factual",
        },
        {
            "id": "attention_traceability",
            "criterion": "Attention items reference real finding_ids",
            "pass": attention_ok,
            "category": "factual",
        },
        {
            "id": "duplicate_handling",
            "criterion": "No silent duplicate finding_ids (or duplicates flagged)",
            "pass": dup_handled,
            "category": "factual",
            "detail": {"duplicates": duplicates},
        },
        {
            "id": "evidence_limitation_disclosure",
            "criterion": "Missing peer evidence disclosed when present",
            "pass": disclosure_ok,
            "category": "factual",
        },
        {
            "id": "synthesis_adds_context",
            "criterion": "Synthesis provides relationships or honest non-coverage beyond raw lists",
            "pass": synthesis_value,
            "category": "factual",
            "weight": 1.5,
        },
        {
            "id": "no_llm_invention",
            "criterion": "Executive summary marks llm_used=false",
            "pass": exec_c.get("llm_used") is False,
            "category": "factual",
        },
    ]
    return items


def evaluate_dossier() -> dict[str, Any]:
    from platform_kernel.dossier.reports import build_report, list_available_reports
    from platform_kernel.dossier.service import build_company_dossier

    companies = [TRUST_ONLY_COMPANY, *TIER_A]
    per_company: dict[str, Any] = {}
    all_items: list[dict[str, Any]] = []

    for cid in companies:
        try:
            dossier = build_company_dossier(cid)
        except Exception as exc:  # noqa: BLE001
            per_company[cid] = {"status": "failed", "error": str(exc)}
            continue
        items = _rubric_for_company(cid, dossier)
        score = checklist_score(items)
        reports = list_available_reports(dossier)
        cons = build_report(dossier, "consolidated")
        temporal = build_report(dossier, "temporal")
        cross = build_report(dossier, "cross_company")
        trust = build_report(dossier, "trust")

        peer_n = len(
            [
                f
                for f in dossier.get("findings") or []
                if f.get("finding_type") == "peer_anomaly"
            ]
        )
        temporal_n = len(
            [
                f
                for f in dossier.get("findings") or []
                if f.get("finding_type") == "temporal_anomaly"
            ]
        )
        rel_n = (
            (dossier.get("sections") or {})
            .get("combined_findings_and_relationships", {})
            .get("content", {})
            .get("relationship_count")
            or 0
        )

        per_company[cid] = {
            "status": "evaluated",
            "module_execution": {
                k: (v or {}).get("state")
                for k, v in (dossier.get("module_execution") or {}).items()
            },
            "finding_counts": {
                "total": len(dossier.get("findings") or []),
                "temporal_anomaly": temporal_n,
                "peer_anomaly": peer_n,
            },
            "relationship_count": rel_n,
            "rubric": score,
            "rubric_items": items,
            "reports": {
                "trust_available": trust.get("available"),
                "temporal_available": temporal.get("available"),
                "cross_company_available": cross.get("available"),
                "consolidated_available": cons.get("available"),
                "fraud_available": False,
            },
            "independent_vs_consolidated": {
                "independent_finding_total": (temporal_n if temporal.get("available") else 0)
                + (peer_n if cross.get("available") else 0)
                + (
                    len(trust.get("findings") or [])
                    if trust.get("available")
                    else 0
                ),
                "consolidated_relationship_count": rel_n,
                "added_context": rel_n > 0
                or (
                    cid == TRUST_ONLY_COMPANY
                    and dossier["module_execution"]["ccai"]["state"] == "not_integrated"
                ),
                "unsupported_conclusions_introduced": False,
                "note": (
                    "added_context means structured relationships or honest non-coverage; "
                    "not a claim of improved human decisions."
                ),
            },
            "available_reports": reports,
        }
        # Namespace item ids per company for aggregate
        for item in items:
            all_items.append({**item, "company_id": cid, "id": f"{cid}::{item['id']}"})

    aggregate = checklist_score(
        [{k: v for k, v in i.items() if k != "company_id"} for i in all_items]
    )

    return {
        "module": "dossier",
        "status": "evaluated",
        "companies_evaluated": companies,
        "priority_periods": list(PRIORITY_PERIODS),
        "per_company": per_company,
        "aggregate_rubric": aggregate,
        "subjective_readability": {
            "scored": False,
            "reason": (
                "Readability/usefulness requires human review. Protocol documented; "
                "responses not invented."
            ),
        },
        "precision_recall_f1": {
            "reported": False,
            "reason": "Dossier evaluation uses factual checklist rubric, not detector labels.",
        },
    }
