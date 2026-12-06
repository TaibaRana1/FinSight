"""Retrieve Phase 6 evidence for Phase 7/8 findings without altering source values."""
from __future__ import annotations

from typing import Any


def split_ids(text: str | None) -> list[str]:
    if not text:
        return []
    return [p.strip() for p in str(text).replace(",", ";").split(";") if p.strip()]


def exact_source_value(row: dict[str, str]) -> str:
    """Preserve exact source representation; prefer analysis_value_pkr then originals."""
    for key in (
        "analysis_value_pkr",
        "normalized_value_pkr",
        "original_value_numeric",
        "original_value_text",
    ):
        val = row.get(key)
        if val is not None and str(val).strip() != "":
            return str(val)
    return ""


def observation_to_evidence(
    *,
    explanation_id: str,
    source_finding_id: str,
    row: dict[str, str],
    retrieval_method: str,
) -> dict[str, str]:
    return {
        "explanation_id": explanation_id,
        "source_finding_id": source_finding_id,
        "metric_name": row.get("metric_name", ""),
        "original_statement_label": row.get("original_reported_label", ""),
        "financial_value": exact_source_value(row),
        "financial_value_display_rounded": _display_round(exact_source_value(row)),
        "currency": row.get("currency", ""),
        "unit": row.get("unit", ""),
        "financial_year": str(row.get("financial_year", "")),
        "reporting_basis": row.get("reporting_basis", ""),
        "source_observation_id": row.get("observation_id", ""),
        "report_filename": row.get("source_report_filename", ""),
        "pdf_relative_path": row.get("source_pdf_relative_path", ""),
        "pdf_page": str(row.get("source_pdf_page_number", "")),
        "extraction_status": row.get("extraction_method", ""),
        "extraction_confidence": row.get("extraction_confidence", ""),
        "validation_status": row.get("validation_status", ""),
        "availability_status": row.get("availability_status", ""),
        "retrieval_method": retrieval_method,
        "period_designation": row.get("period_designation", ""),
    }


def _display_round(value: str) -> str:
    if value is None or str(value).strip() == "":
        return ""
    try:
        v = float(value)
    except ValueError:
        return value
    # Display helper only; exact value retained separately
    if abs(v) >= 1_000_000:
        return f"{v:.2f}"
    return f"{v:.6g}"


def retrieve_for_p7(
    *,
    explanation_id: str,
    finding: dict[str, str],
    by_id: dict[str, dict[str, str]],
    by_key: dict[tuple[str, str, str, str], dict[str, str]],
    ratios_by_key: dict[tuple[str, str, str, str], dict[str, str]],
) -> tuple[list[dict[str, str]], str, list[str]]:
    """
    Returns (evidence_rows, evidence_completeness, missing_notes).
    """
    evidence: list[dict[str, str]] = []
    missing: list[str] = []
    fid = finding["anomaly_id"]

    obs_ids = split_ids(finding.get("source_observation_ids"))
    for oid in obs_ids:
        row = by_id.get(oid)
        if row:
            evidence.append(
                observation_to_evidence(
                    explanation_id=explanation_id,
                    source_finding_id=fid,
                    row=row,
                    retrieval_method="phase7_source_observation_id",
                )
            )
        else:
            missing.append(f"observation_id_not_found:{oid}")

    # Ratio numerator/denominator via Phase 6 ratios
    rkey = (
        finding["company_id"],
        str(finding["financial_year"]),
        finding["reporting_basis"],
        finding["financial_metric"],
    )
    ratio = ratios_by_key.get(rkey)
    if ratio:
        for side, mkey in (
            ("numerator", ratio.get("numerator_metric")),
            ("denominator", ratio.get("denominator_metric")),
        ):
            if not mkey:
                continue
            already = {e["metric_name"] for e in evidence}
            if mkey in already:
                continue
            okey = (
                finding["company_id"],
                str(finding["financial_year"]),
                finding["reporting_basis"],
                mkey,
            )
            row = by_key.get(okey)
            if row:
                evidence.append(
                    observation_to_evidence(
                        explanation_id=explanation_id,
                        source_finding_id=fid,
                        row=row,
                        retrieval_method=f"phase6_ratio_{side}_metric",
                    )
                )
            else:
                missing.append(f"ratio_{side}_metric_unavailable:{mkey}")
    else:
        missing.append("phase6_ratio_row_not_found")

    # Peer statistics are not Phase 6 observations; completeness based on obs + peer fields
    peer_ok = bool(finding.get("peer_group_median")) and bool(finding.get("peer_group_size"))
    if not peer_ok:
        missing.append("missing_peer_statistics")

    has_page = any(e.get("pdf_page") for e in evidence)
    if evidence and not has_page:
        missing.append("missing_pdf_page_on_retrieved_evidence")

    if evidence and peer_ok and not missing:
        completeness = "complete"
    elif evidence:
        completeness = "partial"
    else:
        completeness = "insufficient"

    return evidence, completeness, missing


def retrieve_for_p8(
    *,
    explanation_id: str,
    finding: dict[str, str],
    by_id: dict[str, dict[str, str]],
    by_key: dict[tuple[str, str, str, str], dict[str, str]],
) -> tuple[list[dict[str, str]], str, list[str]]:
    evidence: list[dict[str, str]] = []
    missing: list[str] = []
    fid = finding["anomaly_id"]

    obs_ids = split_ids(finding.get("source_observation_ids"))
    for oid in obs_ids:
        row = by_id.get(oid)
        if row:
            evidence.append(
                observation_to_evidence(
                    explanation_id=explanation_id,
                    source_finding_id=fid,
                    row=row,
                    retrieval_method="phase8_source_observation_id",
                )
            )
        else:
            missing.append(f"observation_id_not_found:{oid}")

    # Fallback by metric names if IDs empty
    metrics = split_ids(finding.get("relevant_metric_names"))
    have = {e["metric_name"] for e in evidence}
    for m in metrics:
        if m in have:
            continue
        okey = (
            finding["company_id"],
            str(finding["financial_year"]),
            finding["reporting_basis"],
            m,
        )
        row = by_key.get(okey)
        if row and row.get("availability_status") == "available":
            evidence.append(
                observation_to_evidence(
                    explanation_id=explanation_id,
                    source_finding_id=fid,
                    row=row,
                    retrieval_method="phase6_key_fallback",
                )
            )
        else:
            missing.append(f"metric_unavailable:{m}")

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


def peer_stats_block(finding: dict[str, str]) -> dict[str, Any]:
    return {
        "observed_value": finding.get("observed_value", ""),
        "peer_group_median": finding.get("peer_group_median", ""),
        "peer_group_mean": finding.get("peer_group_mean", ""),
        "peer_group_stdev": finding.get("peer_group_stdev", ""),
        "peer_group_mad": finding.get("peer_group_mad", ""),
        "peer_group_q1": finding.get("peer_group_q1", ""),
        "peer_group_q3": finding.get("peer_group_q3", ""),
        "peer_group_size": finding.get("peer_group_size", ""),
        "peer_company_ids": finding.get("peer_company_ids", ""),
        "methods_flagged": finding.get("methods_flagged", ""),
        "method_agreement_count": finding.get("method_agreement_count", ""),
        "anomaly_direction": finding.get("anomaly_direction", ""),
        "z_score": finding.get("z_score", ""),
        "modified_z_score": finding.get("modified_z_score", ""),
    }
