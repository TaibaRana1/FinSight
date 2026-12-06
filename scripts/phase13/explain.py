"""Phase 13 explanations — reuse Phase 9 evidence retrieval + templates; add historical."""
from __future__ import annotations

from typing import Any

from evidence_explanations.evidence import (
    observation_to_evidence,
    retrieve_for_p7,
    retrieve_for_p8,
    split_ids,
)
from evidence_explanations.explain_templates import explain_cross, explain_peer
from evidence_explanations.loaders import (
    index_observations_by_id,
    index_observations_by_key,
    index_ratios,
)
from evidence_explanations.relationships import build_relationships, company_year_summaries
from evidence_explanations.unify import build_unified_findings

from phase13.eligibility import CompanyEligibility

VERIFICATION = "automated_provenance_match_only_no_visual_pdf_audit"


def _retrieve_for_hist(
    *,
    explanation_id: str,
    finding: dict[str, str],
    by_id: dict[str, dict[str, str]],
) -> tuple[list[dict[str, str]], str, list[str]]:
    evidence: list[dict[str, str]] = []
    missing: list[str] = []
    fid = finding["anomaly_id"]
    for oid in split_ids(finding.get("source_observation_ids")):
        row = by_id.get(oid)
        if row:
            evidence.append(
                observation_to_evidence(
                    explanation_id=explanation_id,
                    source_finding_id=fid,
                    row=row,
                    retrieval_method="phase13_historical_observation_id",
                )
            )
        else:
            missing.append(f"observation_id_not_found:{oid}")
    has_page = any(e.get("pdf_page") for e in evidence)
    if evidence and not has_page:
        missing.append("missing_pdf_page_on_retrieved_evidence")
    if evidence and not missing:
        completeness = "complete"
    elif evidence:
        completeness = "partial"
    else:
        completeness = "insufficient"
    return evidence, completeness, missing


def _explain_hist(item: dict[str, Any]) -> dict[str, str]:
    u = item["unified"]
    f = item["finding"]
    text = f.get("explanation") or (
        f"Historical YoY anomaly for {u['company_id']} FY{u['financial_year']} "
        f"on {u.get('metric_name','')}. Not a fraud classification."
    )
    pages = ";".join(
        sorted({e.get("pdf_page", "") for e in item["evidence"] if e.get("pdf_page")})
    )
    files = ";".join(
        sorted(
            {
                e.get("report_filename", "")
                for e in item["evidence"]
                if e.get("report_filename")
            }
        )
    )
    return {
        "explanation_id": u["explanation_id"],
        "source_finding_id": u["source_finding_id"],
        "source_phase": "phase13_historical",
        "company_id": u["company_id"],
        "financial_year": u["financial_year"],
        "reporting_basis": u["reporting_basis"],
        "anomaly_category": "historical_yoy_anomaly",
        "detection_rule": f.get("detection_method", "historical_yoy_change_pool_loo_stats"),
        "explanation_text": text,
        "supporting_figures_summary": (
            f"prior={f.get('prior_value_pkr','')};current={f.get('current_value_pkr','')};"
            f"pct={f.get('percent_change','')};methods={f.get('methods_flagged','')}"
        ),
        "source_pdf_filenames": files,
        "source_pdf_pages": pages,
        "evidence_availability": u.get("evidence_completeness", ""),
        "evidence_verification_status": VERIFICATION,
        "related_explanation_ids": "",
        "combined_with_note": "",
        "investigation_suggestion": (
            "Compare consecutive annual report notes for one-off items, "
            "restatements, or basis changes before inferring distress."
        ),
    }


def _enrich(exp: dict[str, str], *, category: str, rule: str, phase: str) -> dict[str, str]:
    exp = dict(exp)
    exp["source_phase"] = phase
    exp["anomaly_category"] = category
    exp["detection_rule"] = rule or exp.get("detection_rule", "")
    exp["evidence_verification_status"] = VERIFICATION
    return exp


def run_phase13_explanations(
    *,
    observations: list[dict[str, str]],
    ratios: list[dict[str, str]],
    peer_results: list[dict[str, str]],
    cross_results: list[dict[str, str]],
    hist_anomalies: list[dict[str, str]],
    eligibility: dict[str, CompanyEligibility],
) -> dict[str, Any]:
    by_id = index_observations_by_id(observations)
    by_key = index_observations_by_key(observations)
    ratios_by_key = index_ratios(ratios)

    evid_ok = {
        cid for cid, e in eligibility.items() if e.participate_evidence_explanations
    }

    peer_f = [
        r for r in peer_results if r.get("is_anomaly") == "yes" and r["company_id"] in evid_ok
    ]
    cross_f = [
        r
        for r in cross_results
        if r.get("detection_status")
        in {"potential_inconsistency", "detected_inconsistency"}
        and r["company_id"] in evid_ok
    ]
    hist_f = [r for r in hist_anomalies if r["company_id"] in evid_ok]

    unified, evidence_rows, exclusions, internal = build_unified_findings(
        p7_rows=peer_f,
        p8_rows=cross_f,
        by_id=by_id,
        by_key=by_key,
        ratios_by_key=ratios_by_key,
    )
    for u in unified:
        if u["source_phase"] == "phase7":
            u["source_phase"] = "phase13_peer"
        elif u["source_phase"] == "phase8":
            u["source_phase"] = "phase13_cross"

    seq = len(unified)
    for finding in hist_f:
        seq += 1
        explanation_id = f"EXP_{seq:05d}_HIST_{finding['anomaly_id']}"
        ev, completeness, missing = _retrieve_for_hist(
            explanation_id=explanation_id,
            finding=finding,
            by_id=by_id,
        )
        evidence_rows.extend(ev)
        explanation_status = {
            "complete": "explained",
            "partial": "partially_explained",
            "insufficient": "insufficient_evidence",
        }[completeness]
        row = {
            "explanation_id": explanation_id,
            "source_finding_id": finding["anomaly_id"],
            "source_phase": "phase13_historical",
            "company_id": finding["company_id"],
            "company_name": finding.get("company_name", ""),
            "sector": finding.get("sector", ""),
            "peer_sector": finding.get("peer_sector", ""),
            "financial_year": str(finding["financial_year"]),
            "reporting_basis": finding["reporting_basis"],
            "finding_type": "historical_yoy_anomaly",
            "rule_or_metric_id": finding.get("financial_metric", ""),
            "metric_name": finding.get("financial_metric", ""),
            "detection_method": finding.get("methods_flagged", ""),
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
                "concepts": {finding.get("financial_metric", "historical")},
                "evidence": ev,
                "peer_stats": {},
                "phase": "phase13_historical",
            }
        )
        if completeness != "complete":
            exclusions.append(
                {
                    "exclusion_id": f"EXCL_{explanation_id}",
                    "source_finding_id": finding["anomaly_id"],
                    "source_phase": "phase13_historical",
                    "company_id": finding["company_id"],
                    "financial_year": str(finding["financial_year"]),
                    "reporting_basis": finding["reporting_basis"],
                    "exclusion_reason": "incomplete_evidence_for_full_explanation",
                    "missing_evidence": ";".join(missing),
                    "partial_explanation_possible": "yes" if ev else "no",
                }
            )

    relationships, combined = build_relationships(internal)

    explanations: list[dict[str, str]] = []
    for item in internal:
        phase = item["phase"]
        if phase == "phase7":
            exp = _enrich(
                explain_peer(item),
                category="peer_relative_anomaly",
                rule=item["finding"].get("methods_flagged", ""),
                phase="phase13_peer",
            )
            explanations.append(exp)
        elif phase == "phase8":
            exp = _enrich(
                explain_cross(item),
                category="cross_statement_inconsistency",
                rule=item["finding"].get("rule_id", ""),
                phase="phase13_cross",
            )
            explanations.append(exp)
        elif phase == "phase13_historical":
            explanations.append(_explain_hist(item))

    explanations.extend(combined)
    summaries = company_year_summaries(unified, relationships)
    with_page = sum(1 for e in evidence_rows if str(e.get("pdf_page") or "").strip())

    return {
        "unified_findings": unified,
        "finding_evidence": evidence_rows,
        "finding_relationships": relationships,
        "explanations": explanations,
        "company_year_explanation_summary": summaries,
        "explanation_exclusions": exclusions,
        "meta": {
            "peer_findings_explained": len(peer_f),
            "cross_findings_explained": len(cross_f),
            "hist_findings_explained": len(hist_f),
            "evidence_rows": len(evidence_rows),
            "evidence_rows_with_pdf_page": with_page,
        },
    }
