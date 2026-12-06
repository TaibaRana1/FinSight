"""Deterministic explanation templates (no LLM; no invented facts)."""
from __future__ import annotations

from evidence_explanations.concepts import P7_INVESTIGATION, P8_INVESTIGATION


def _fmt(value: str | float | None, digits: int = 4) -> str:
    if value is None:
        return "unavailable"
    text = str(value).strip()
    if text == "":
        return "unavailable"
    try:
        v = float(text)
    except ValueError:
        return text
    return f"{v:.{digits}f}".rstrip("0").rstrip(".")


def _evidence_cite(evidence: list[dict[str, str]], limit: int = 6) -> str:
    parts = []
    for e in evidence[:limit]:
        page = e.get("pdf_page") or "unknown"
        label = e.get("original_statement_label") or e.get("metric_name")
        fname = e.get("report_filename") or "unknown report"
        parts.append(
            f"{e.get('metric_name')}={e.get('financial_value')} "
            f"(label '{label}', {fname}, page {page})"
        )
    return "; ".join(parts) if parts else "no Phase 6 observations retrieved"


def explain_peer(internal: dict) -> dict[str, str]:
    u = internal["unified"]
    f = internal["finding"]
    stats = internal["peer_stats"]
    evidence = internal["evidence"]
    metric = f.get("financial_metric", "")
    methods = stats.get("methods_flagged") or f.get("methods_flagged") or "unspecified"
    agreement = stats.get("method_agreement_count") or f.get("method_agreement_count") or "0"
    direction = stats.get("anomaly_direction") or f.get("anomaly_direction") or "unspecified"

    if u["evidence_completeness"] == "insufficient":
        text = (
            f"{u['company_name']} ({u['company_id']}) FY{u['financial_year']} "
            f"({u['reporting_basis']}) has a Phase 7 peer-relative flag on {metric}, "
            f"but supporting financial-statement observations could not be retrieved "
            f"({u.get('missing_evidence_notes') or 'unspecified'}). "
            f"This is not a fraud classification."
        )
        recommendation = "Re-link provenance before relying on this peer finding."
        limitations = "insufficient_evidence"
    else:
        text = (
            f"{u['company_name']} ({u['company_id']}) reported {metric} of "
            f"{_fmt(stats.get('observed_value'))} in FY{u['financial_year']} on a "
            f"{u['reporting_basis']} reporting basis. "
            f"Among {stats.get('peer_group_size') or 'n/a'} leave-one-out peers "
            f"({stats.get('peer_company_ids') or 'peer list unavailable'}), "
            f"the peer median was {_fmt(stats.get('peer_group_median'))} "
            f"(mean {_fmt(stats.get('peer_group_mean'))}, "
            f"stdev {_fmt(stats.get('peer_group_stdev'))}, "
            f"MAD {_fmt(stats.get('peer_group_mad'))}). "
            f"Direction relative to peers: {direction}. "
            f"Flagged by method(s): {methods} "
            f"(method agreement count={agreement}). "
            f"Supporting statement evidence: {_evidence_cite(evidence)}. "
            f"This indicates unusual peer-relative performance that warrants review; "
            f"it is not a fraud classification. "
            f"Multi-method shortlist membership does not confirm an anomaly."
        )
        recommendation = P7_INVESTIGATION.get(
            metric,
            "Compare the metric and related disclosures with reporting-basis-matched peers.",
        )
        limitations = (
            "Peer unusualness is statistical only; peer groups are leave-one-out and "
            "reporting-basis matched. No fraud inference."
        )
        if u["evidence_completeness"] == "partial":
            limitations += f" Partial evidence: {u.get('missing_evidence_notes')}."

    supporting = (
        f"observed={stats.get('observed_value')};"
        f"peer_median={stats.get('peer_group_median')};"
        f"peer_size={stats.get('peer_group_size')};"
        f"methods={methods};agreement={agreement}"
    )
    return {
        "explanation_id": u["explanation_id"],
        "company_id": u["company_id"],
        "company_name": u["company_name"],
        "sector": u["sector"],
        "financial_year": u["financial_year"],
        "reporting_basis": u["reporting_basis"],
        "finding_category": "peer_relative",
        "explanation_text": text,
        "supporting_values": supporting,
        "detection_methods": methods,
        "evidence_completeness": u["evidence_completeness"],
        "investigation_recommendation": recommendation,
        "limitations": limitations,
        "source_finding_ids": u["source_finding_id"],
        "related_explanation_ids": "",
        "combined_with_note": "",
    }


def explain_cross(internal: dict) -> dict[str, str]:
    u = internal["unified"]
    f = internal["finding"]
    evidence = internal["evidence"]
    rule = f.get("rule_id", "")
    rule_name = f.get("rule_name", "")
    condition = f.get("detection_condition", "")
    direction = f.get("direction_of_deviation", "")
    observed = f.get("observed_financial_values", "")
    historical = f.get("historical_comparison_values", "")
    calcs = f.get("calculated_growth_rates_and_ratios", "")

    if u["evidence_completeness"] == "insufficient":
        text = (
            f"{u['company_name']} ({u['company_id']}) FY{u['financial_year']} "
            f"({u['reporting_basis']}) was flagged under Phase 8 {rule} ({rule_name}), "
            f"but required statement evidence could not be retrieved "
            f"({u.get('missing_evidence_notes') or 'unspecified'}). "
            f"This is not a fraud classification."
        )
        recommendation = "Obtain missing statement items before investigation."
        limitations = "insufficient_evidence"
    else:
        text = (
            f"{u['company_name']} ({u['company_id']}) FY{u['financial_year']} "
            f"({u['reporting_basis']}) triggered Phase 8 rule {rule} ({rule_name}). "
            f"Observed values: {observed or 'see evidence records'}. "
            f"Historical comparison values: {historical or 'unavailable'}. "
            f"Calculated growth rates/ratios: {calcs or 'unavailable'}. "
            f"Detection condition: {condition}; direction: {direction}. "
            f"Supporting statement evidence: {_evidence_cite(evidence)}. "
            f"Possible investigation areas are suggestions only and are not established causes. "
            f"This identifies an unusual cross-statement relationship, not fraud."
        )
        recommendation = P8_INVESTIGATION.get(
            rule, "Review the cited statement pages and related notes."
        )
        limitations = (
            "Cross-statement flags are relationship unusualness signals only; "
            "growth rules require same-basis priors; no fraud ground truth."
        )
        if u["evidence_completeness"] == "partial":
            limitations += f" Partial evidence: {u.get('missing_evidence_notes')}."

    return {
        "explanation_id": u["explanation_id"],
        "company_id": u["company_id"],
        "company_name": u["company_name"],
        "sector": u["sector"],
        "financial_year": u["financial_year"],
        "reporting_basis": u["reporting_basis"],
        "finding_category": "cross_statement",
        "explanation_text": text,
        "supporting_values": f"observed={observed};calcs={calcs};condition={condition}",
        "detection_methods": rule_name or rule,
        "evidence_completeness": u["evidence_completeness"],
        "investigation_recommendation": recommendation,
        "limitations": limitations,
        "source_finding_ids": u["source_finding_id"],
        "related_explanation_ids": "",
        "combined_with_note": "",
    }


def explain_combined(
    *,
    peer_internal: dict,
    cross_internal: dict,
    relationship_type: str,
    shared_concept: str,
    reason: str,
) -> dict[str, str]:
    """Combined narrative for genuinely related findings — not independent confirmation."""
    pu = peer_internal["unified"]
    cu = cross_internal["unified"]
    pf = peer_internal["finding"]
    cf = cross_internal["finding"]
    pstats = peer_internal["peer_stats"]

    text = (
        f"Related review brief for {pu['company_name']} ({pu['company_id']}) "
        f"FY{pu['financial_year']} ({pu['reporting_basis']}). "
        f"Shared financial concept: {shared_concept or 'unspecified'} "
        f"(relationship={relationship_type}). "
        f"Phase 7 peer-relative finding {pu['source_finding_id']} concerns "
        f"{pf.get('financial_metric')} "
        f"(observed {_fmt(pstats.get('observed_value'))} vs peer median "
        f"{_fmt(pstats.get('peer_group_median'))}; methods "
        f"{pstats.get('methods_flagged') or 'unspecified'}). "
        f"Phase 8 cross-statement finding {cu['source_finding_id']} concerns "
        f"{cf.get('rule_id')} ({cf.get('rule_name')}) with condition "
        f"{cf.get('detection_condition')}. "
        f"These detections come from independent engines and must not be counted as "
        f"two independent confirmations of the same issue; they share conceptual overlap "
        f"({reason}). "
        f"Peer evidence: {_evidence_cite(peer_internal['evidence'], 4)}. "
        f"Cross-statement evidence: {_evidence_cite(cross_internal['evidence'], 4)}. "
        f"This combined brief is for analyst review only and is not a fraud classification."
    )
    recommendation = (
        f"{P7_INVESTIGATION.get(pf.get('financial_metric', ''), '')} "
        f"{P8_INVESTIGATION.get(cf.get('rule_id', ''), '')}"
    ).strip()
    return {
        "explanation_id": f"COMB_{pu['explanation_id']}__{cu['explanation_id']}",
        "company_id": pu["company_id"],
        "company_name": pu["company_name"],
        "sector": pu["sector"],
        "financial_year": pu["financial_year"],
        "reporting_basis": pu["reporting_basis"],
        "finding_category": "combined_related_peer_and_cross_statement",
        "explanation_text": text,
        "supporting_values": (
            f"shared_concept={shared_concept};relationship={relationship_type};"
            f"peer_metric={pf.get('financial_metric')};cross_rule={cf.get('rule_id')}"
        ),
        "detection_methods": (
            f"phase7:{pstats.get('methods_flagged')};phase8:{cf.get('rule_name')}"
        ),
        "evidence_completeness": (
            "complete"
            if pu["evidence_completeness"] == "complete"
            and cu["evidence_completeness"] == "complete"
            else "partial"
        ),
        "investigation_recommendation": recommendation
        or "Review both peer and cross-statement evidence packages together.",
        "limitations": (
            "Combined narrative links conceptually overlapping findings only; "
            "engines remain independent; overlap is not double confirmation."
        ),
        "source_finding_ids": f"{pu['source_finding_id']};{cu['source_finding_id']}",
        "related_explanation_ids": f"{pu['explanation_id']};{cu['explanation_id']}",
        "combined_with_note": reason,
    }
