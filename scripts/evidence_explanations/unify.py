"""Unify Phase 7 and Phase 8 findings into a stable explanation catalog."""
from __future__ import annotations

from evidence_explanations.concepts import concepts_for_p7, concepts_for_p8
from evidence_explanations.evidence import (
    peer_stats_block,
    retrieve_for_p7,
    retrieve_for_p8,
)


def select_p7_findings(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [r for r in rows if r.get("is_anomaly") == "yes"]


def select_p8_findings(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        r
        for r in rows
        if r.get("detection_status")
        in {"potential_inconsistency", "detected_inconsistency"}
    ]


def build_unified_findings(
    *,
    p7_rows: list[dict[str, str]],
    p8_rows: list[dict[str, str]],
    by_id: dict[str, dict[str, str]],
    by_key: dict[tuple[str, str, str, str], dict[str, str]],
    ratios_by_key: dict[tuple[str, str, str, str], dict[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], list[dict]]:
    """
    Returns unified_findings, evidence_rows, exclusions, internal_records
    (internal_records retain original finding dicts + concepts for relationship pass).
    """
    unified: list[dict[str, str]] = []
    evidence_rows: list[dict[str, str]] = []
    exclusions: list[dict[str, str]] = []
    internal: list[dict] = []
    seq = 0

    for finding in select_p7_findings(p7_rows):
        seq += 1
        explanation_id = f"EXP_{seq:05d}_P7_{finding['anomaly_id']}"
        ev, completeness, missing = retrieve_for_p7(
            explanation_id=explanation_id,
            finding=finding,
            by_id=by_id,
            by_key=by_key,
            ratios_by_key=ratios_by_key,
        )
        evidence_rows.extend(ev)
        explanation_status = {
            "complete": "explained",
            "partial": "partially_explained",
            "insufficient": "insufficient_evidence",
        }[completeness]
        concepts = concepts_for_p7(finding["financial_metric"])
        row = {
            "explanation_id": explanation_id,
            "source_finding_id": finding["anomaly_id"],
            "source_phase": "phase7",
            "company_id": finding["company_id"],
            "company_name": finding.get("company_name", ""),
            "sector": finding.get("sector", ""),
            "peer_sector": finding.get("peer_sector", ""),
            "financial_year": str(finding["financial_year"]),
            "reporting_basis": finding["reporting_basis"],
            "finding_type": "peer_relative_anomaly",
            "rule_or_metric_id": finding["financial_metric"],
            "metric_name": finding["financial_metric"],
            "detection_method": finding.get("methods_flagged", "")
            or finding.get("detection_method", ""),
            "original_status": finding.get("detection_status", ""),
            "original_severity": (
                "multi_method"
                if int(finding.get("method_agreement_count") or 0) >= 2
                else "single_or_unspecified"
            ),
            "method_agreement_count": finding.get("method_agreement_count", ""),
            "explanation_status": explanation_status,
            "evidence_completeness": completeness,
            "missing_evidence_notes": ";".join(missing),
            "is_multi_method_shortlist": (
                "yes" if int(finding.get("method_agreement_count") or 0) >= 2 else "no"
            ),
        }
        unified.append(row)
        internal.append(
            {
                "unified": row,
                "finding": finding,
                "concepts": concepts,
                "evidence": ev,
                "peer_stats": peer_stats_block(finding),
                "phase": "phase7",
            }
        )
        if completeness != "complete":
            exclusions.append(
                {
                    "exclusion_id": f"EXCL_{explanation_id}",
                    "source_finding_id": finding["anomaly_id"],
                    "source_phase": "phase7",
                    "company_id": finding["company_id"],
                    "financial_year": str(finding["financial_year"]),
                    "reporting_basis": finding["reporting_basis"],
                    "exclusion_reason": "incomplete_evidence_for_full_explanation",
                    "missing_evidence": ";".join(missing),
                    "partial_explanation_possible": "yes" if ev else "no",
                }
            )

    for finding in select_p8_findings(p8_rows):
        seq += 1
        explanation_id = f"EXP_{seq:05d}_P8_{finding['anomaly_id']}"
        ev, completeness, missing = retrieve_for_p8(
            explanation_id=explanation_id,
            finding=finding,
            by_id=by_id,
            by_key=by_key,
        )
        evidence_rows.extend(ev)
        explanation_status = {
            "complete": "explained",
            "partial": "partially_explained",
            "insufficient": "insufficient_evidence",
        }[completeness]
        concepts = concepts_for_p8(finding["rule_id"])
        row = {
            "explanation_id": explanation_id,
            "source_finding_id": finding["anomaly_id"],
            "source_phase": "phase8",
            "company_id": finding["company_id"],
            "company_name": finding.get("company_name", ""),
            "sector": finding.get("sector", ""),
            "peer_sector": finding.get("peer_sector", ""),
            "financial_year": str(finding["financial_year"]),
            "reporting_basis": finding["reporting_basis"],
            "finding_type": "cross_statement_inconsistency",
            "rule_or_metric_id": finding["rule_id"],
            "metric_name": finding.get("relevant_metric_names", ""),
            "detection_method": finding.get("rule_name", ""),
            "original_status": finding.get("detection_status", ""),
            "original_severity": finding.get("severity", ""),
            "method_agreement_count": "",
            "explanation_status": explanation_status,
            "evidence_completeness": completeness,
            "missing_evidence_notes": ";".join(missing),
            "is_multi_method_shortlist": "n/a",
        }
        unified.append(row)
        internal.append(
            {
                "unified": row,
                "finding": finding,
                "concepts": concepts,
                "evidence": ev,
                "peer_stats": {},
                "phase": "phase8",
            }
        )
        if completeness != "complete":
            exclusions.append(
                {
                    "exclusion_id": f"EXCL_{explanation_id}",
                    "source_finding_id": finding["anomaly_id"],
                    "source_phase": "phase8",
                    "company_id": finding["company_id"],
                    "financial_year": str(finding["financial_year"]),
                    "reporting_basis": finding["reporting_basis"],
                    "exclusion_reason": "incomplete_evidence_for_full_explanation",
                    "missing_evidence": ";".join(missing),
                    "partial_explanation_possible": "yes" if ev else "no",
                }
            )

    return unified, evidence_rows, exclusions, internal
