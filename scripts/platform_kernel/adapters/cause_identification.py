"""Cause Identification adapter → FindingEnvelope (Milestone 2).

Reads frozen Phase 1–6 artefacts via PresentationDataService.
Does not re-run Phases 1–7, recalculate anomalies, or assert causation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from platform_kernel.finding_envelope import EvidenceReference, FindingEnvelope
from platform_kernel.identity import require_company
from platform_kernel.validation import KernelValidationError, validate_finding

REPO_ROOT = Path(__file__).resolve().parents[3]
CAUSES_DATA = REPO_ROOT / "data" / "cause_identification"

# Presentation priority artefacts (same files Phase 7 serves).
REQUIRED_ARTEFACTS = (
    CAUSES_DATA / "phase1" / "financial_change_results.json",
    CAUSES_DATA / "phase2" / "anomaly_results.json",
    CAUSES_DATA / "phase5" / "explanations.json",
    CAUSES_DATA / "phase6" / "interpretations.json",
    CAUSES_DATA / "phase5" / "explanation_contributions.csv",
    CAUSES_DATA / "phase5" / "explanation_relationships.csv",
    CAUSES_DATA / "phase5" / "explanation_evidence.csv",
)

ANOMALY_CLASSIFICATIONS = frozenset({"ANOMALOUS", "WATCH"})

COMMON_LIMITATIONS = (
    "Association is not causation. Phase 5 explanations are suggested, not confirmed causes.",
    "Phase 6 impact categories are potential interpretations; causation_asserted remains false.",
    "Adapter copies frozen research outputs; it does not recompute anomaly scores or contributions.",
    "Cause Identification Tier A does not include SYS (Mid-2 Trust company).",
    "Wave 2 Batch 1 companies (DGKC/BWCL/PIOC) are served from isolated wave2 artefacts overlaid onto the presentation index.",
)


def causes_artefacts_available() -> bool:
    return all(p.is_file() for p in REQUIRED_ARTEFACTS)


def missing_artefacts() -> list[str]:
    return [str(p.relative_to(REPO_ROOT)).replace("\\", "/") for p in REQUIRED_ARTEFACTS if not p.is_file()]


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rel(path: Path | str | None) -> str | None:
    if not path:
        return None
    p = Path(str(path))
    try:
        return str(p.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except Exception:
        # Prefer observation IDs over leaking absolute machine paths.
        text = str(path).replace("\\", "/")
        if ":/" in text or text.startswith("/") or (len(text) > 2 and text[1] == ":"):
            return Path(text).name
        return text


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _get_presentation_service():
    # Import lazily so Mid-2-only environments without Causes still import the kernel.
    from cause_identification.phase7.presentation_data_service import get_service

    return get_service()


def _status_for_anomaly(classification: str | None) -> str:
    if classification == "WATCH":
        return "watch"
    if classification == "ANOMALOUS":
        return "unresolved"
    return "informational"


def _period_label(fy: Any) -> str | None:
    if fy is None or fy == "":
        return None
    try:
        return f"FY{int(fy)}"
    except (TypeError, ValueError):
        return str(fy)


def _evidence_from_detail(detail: dict[str, Any]) -> list[EvidenceReference]:
    refs: list[EvidenceReference] = []
    seen: set[str] = set()

    def add(evidence_id: str, **kwargs: Any) -> None:
        eid = str(evidence_id).strip()
        if not eid or eid in seen:
            return
        seen.add(eid)
        refs.append(EvidenceReference(evidence_id=eid, **kwargs))

    anomaly = detail.get("anomaly") or {}
    if anomaly.get("anomaly_id"):
        add(
            anomaly["anomaly_id"],
            kind="phase2_anomaly_record",
            source="data/cause_identification/phase2/anomaly_results.json",
            period=_period_label(anomaly.get("financial_year")),
            note=f"classification={anomaly.get('anomaly_classification')}",
        )
    if anomaly.get("explanation_id"):
        add(
            anomaly["explanation_id"],
            kind="phase5_explanation",
            source="data/cause_identification/phase5/explanations.json",
            period=_period_label(anomaly.get("financial_year")),
        )

    for ev in detail.get("evidence") or []:
        eid = ev.get("evidence_id")
        if not eid:
            continue
        add(
            eid,
            kind=ev.get("evidence_type") or "explanation_evidence",
            source=ev.get("evidence_source"),
            period=_period_label(ev.get("financial_year")),
            note=ev.get("notes"),
        )

    for src in detail.get("source_references") or []:
        oid = src.get("observation_id")
        if not oid:
            continue
        page = src.get("source_page")
        try:
            page_i = int(page) if page not in (None, "") else None
        except (TypeError, ValueError):
            page_i = None
        add(
            oid,
            kind="source_observation",
            source=_rel(src.get("source_document")),
            pdf_page=page_i,
            period=_period_label(src.get("financial_period")),
            note=src.get("period_role"),
        )
    return refs


def _phase2_detection_method(
    service: Any,
    *,
    company_id: str,
    reporting_basis: str | None,
    financial_year: Any,
    metric: str | None,
) -> str | None:
    """Copy Phase 2 detection_method exactly when the frozen record exists."""
    if not metric or reporting_basis is None or financial_year in (None, ""):
        return None
    try:
        fy = int(financial_year)
    except (TypeError, ValueError):
        return None
    key = (company_id, reporting_basis, fy, metric)
    record = (getattr(service, "phase2_by_key", None) or {}).get(key)
    if not isinstance(record, dict):
        return None
    method = record.get("detection_method")
    if method is None or method == "":
        return None
    return method


def _map_one(
    detail: dict[str, Any],
    *,
    analysis_run_id: str,
    created_at: str,
    service: Any | None = None,
) -> list[FindingEnvelope]:
    anomaly = detail.get("anomaly") or {}
    explanation = detail.get("explanation") or {}
    classification = anomaly.get("anomaly_classification")
    if classification not in ANOMALY_CLASSIFICATIONS:
        # Presentation set is ANOMALOUS/WATCH only; skip anything else defensively.
        return []

    ticker = (anomaly.get("ticker") or "").upper()
    if not ticker:
        raise KernelValidationError("Causes anomaly missing ticker")
    company = require_company(ticker)
    metric = anomaly.get("target_metric")
    period = _period_label(anomaly.get("financial_year"))
    prev = _period_label(anomaly.get("previous_financial_year"))
    evidence = _evidence_from_detail(detail)
    current_v = _num(anomaly.get("current_value"))
    previous_v = _num(anomaly.get("previous_value"))
    pct = _num(anomaly.get("percentage_change"))
    direction = anomaly.get("change_direction")
    anomaly_id = anomaly.get("anomaly_id") or explanation.get("explanation_id")
    explanation_id = explanation.get("explanation_id") or anomaly.get("explanation_id")
    detection_method = None
    if service is not None:
        detection_method = _phase2_detection_method(
            service,
            company_id=anomaly.get("ticker") or company.company_id,
            reporting_basis=anomaly.get("reporting_basis"),
            financial_year=anomaly.get("financial_year"),
            metric=metric,
        )

    change_bits = []
    if previous_v is not None and current_v is not None:
        change_bits.append(f"value {previous_v} → {current_v}")
    if direction:
        change_bits.append(str(direction))
    if pct is not None and anomaly.get("percentage_change_valid"):
        change_bits.append(f"{pct:.4g}%")
    change_desc = "; ".join(change_bits) if change_bits else "observed YoY movement recorded in frozen outputs"

    temporal = FindingEnvelope(
        finding_id=f"causes::{anomaly_id}::temporal_anomaly",
        finding_type="temporal_anomaly",
        source_module="cause_identification",
        company_id=company.company_id,
        company_name=company.display_name,
        title=f"{classification}: {metric} ({period})",
        description=(
            f"Phase 2 historical pattern flagged {classification} for {company.company_id} "
            f"{metric} in {period}"
            + (f" vs {prev}" if prev else "")
            + f". Observed change: {change_desc}. "
            "This is an own-history temporal anomaly signal, not a Mid-2 claim consistency check "
            "and not a confirmed cause."
        ),
        status=_status_for_anomaly(classification),
        reporting_period=period,
        metric_id=metric,
        observed_value=current_v,
        reference_value=previous_v,
        unit=anomaly.get("unit") or anomaly.get("currency"),
        evidence_references=evidence,
        methodology=(
            "Copied from Cause Identification Phase 2 anomaly_results via Phase 7 "
            "PresentationDataService; detection_method and scores are not recomputed."
        ),
        limitations=list(COMMON_LIMITATIONS),
        created_at=created_at,
        analysis_run_id=analysis_run_id,
        score_regime="none",
        extras={
            "anomaly_id": anomaly_id,
            "explanation_id": explanation_id,
            "anomaly_classification": classification,
            "anomaly_score": _num(anomaly.get("anomaly_score")),
            "change_direction": direction,
            "absolute_change": _num(anomaly.get("absolute_change")),
            "percentage_change": pct,
            "percentage_change_valid": anomaly.get("percentage_change_valid"),
            "reporting_basis": anomaly.get("reporting_basis"),
            "previous_financial_year": anomaly.get("previous_financial_year"),
            "concept": "detected_historical_anomaly",
            **(
                {"detection_method": detection_method}
                if detection_method is not None
                else {}
            ),
        },
    )

    narrative = explanation.get("narrative") or ""
    exp_class = explanation.get("classification")
    contributions = detail.get("contributions") or []
    relationships = detail.get("relationships") or []
    impacts = detail.get("impacts") or []
    # Strip any accidental causation claims if present; preserve flags as-is from source.
    possible_factors = [
        {
            "component_metric": c.get("component_metric"),
            "contribution_classification": c.get("contribution_classification"),
            "contribution_percentage": c.get("contribution_percentage"),
            "signed_contribution": c.get("signed_contribution"),
            "accounting_identity_id": c.get("accounting_identity_id"),
            "reconciliation_status": c.get("reconciliation_status"),
            "limitation": c.get("limitation"),
            "is_direct_mathematical": c.get("is_direct_mathematical"),
            "is_associative_only": c.get("is_associative_only"),
            "concept": "possible_contributing_factor",
        }
        for c in contributions
    ]
    associations = [
        {
            "relationship_id": r.get("relationship_id"),
            "relationship_name": r.get("relationship_name"),
            "related_metric": r.get("related_metric"),
            "classification": r.get("classification"),
            "interpretation": r.get("interpretation"),
            "causation_asserted": bool(r.get("causation_asserted")),
            "association_not_causation": True,
            "concept": "statistical_association",
        }
        for r in relationships
    ]
    possible_impacts = [
        {
            "interpretation_id": i.get("interpretation_id"),
            "impact_category": i.get("impact_category"),
            "impact_severity": i.get("impact_severity"),
            "severity_reason": i.get("severity_reason"),
            "explanation": i.get("explanation"),
            "limitations": i.get("limitations"),
            "causation_asserted": bool(i.get("causation_asserted")),
            "is_insufficient_evidence": i.get("is_insufficient_evidence"),
            "concept": "potential_impact_not_confirmed_cause",
        }
        for i in impacts
    ]

    cause_finding = FindingEnvelope(
        finding_id=f"causes::{explanation_id}::cause_identification",
        finding_type="cause_identification",
        source_module="cause_identification",
        company_id=company.company_id,
        company_name=company.display_name,
        title=f"Suggested explanation: {metric} ({period})",
        description=(
            (narrative.strip() if narrative.strip() else f"Phase 5 explanation {explanation_id}")
            + f" Classification={exp_class or 'n/a'}; evidence_strength="
            f"{explanation.get('evidence_strength') or 'n/a'}. "
            "This is a suggested explanation / possible factor analysis — not a confirmed cause."
        ),
        status="informational",
        reporting_period=period,
        metric_id=metric,
        observed_value=current_v,
        reference_value=previous_v,
        unit=anomaly.get("unit") or anomaly.get("currency"),
        evidence_references=evidence,
        methodology=(
            "Phase 5 deterministic explanation templates joined with Phase 3 contributions, "
            "Phase 4 associations, and Phase 6 potential impacts via PresentationDataService. "
            "No LLM rewrite."
        ),
        limitations=[
            *COMMON_LIMITATIONS,
            str(explanation.get("limitations") or "").strip()
            or "See Phase 5 explanation limitations in frozen artefacts.",
            str(explanation.get("unresolved_questions") or "").strip()
            or "Unresolved questions: none beyond classification limits.",
        ],
        created_at=created_at,
        analysis_run_id=analysis_run_id,
        score_regime="none",
        extras={
            "explanation_id": explanation_id,
            "anomaly_id": anomaly_id,
            "phase5_classification": exp_class,
            "evidence_strength": explanation.get("evidence_strength"),
            "classification_reason": explanation.get("classification_reason"),
            "phase3_classification": explanation.get("phase3_classification"),
            "anomaly_classification": classification,
            "narrative": narrative,
            "possible_contributing_factors": possible_factors,
            "statistical_associations": associations,
            "potential_impacts": possible_impacts,
            "safeguards": detail.get("safeguards") or {},
            "concept": "suggested_explanation_not_confirmed_cause",
        },
    )

    return [validate_finding(temporal), validate_finding(cause_finding)]


def adapt_cause_identification(
    *,
    company_id: str | None = None,
    financial_year: int | None = None,
) -> dict[str, Any]:
    """Adapt frozen Causes presentation outputs to FindingEnvelope list.

    company_id=None → all Tier A companies in the presentation set.
    """
    if not causes_artefacts_available():
        raise FileNotFoundError(
            "Cause Identification frozen artefacts are missing: " + ", ".join(missing_artefacts())
        )

    if company_id:
        require_company(company_id)

    service = _get_presentation_service()
    service.ensure_loaded()
    cards = service.list_anomalies(
        ticker=company_id.upper() if company_id else None,
        financial_year=financial_year,
    )

    created_at = _now_iso()
    analysis_run_id = f"causes-adapter::{created_at}"
    findings: list[dict[str, Any]] = []
    skipped = 0
    for card in cards:
        eid = card.get("explanation_id")
        if not eid:
            skipped += 1
            continue
        detail = service.anomaly_detail(eid)
        if not detail:
            skipped += 1
            continue
        try:
            for env in _map_one(
                detail,
                analysis_run_id=analysis_run_id,
                created_at=created_at,
                service=service,
            ):
                findings.append(env.to_dict())
        except KernelValidationError:
            skipped += 1

    health = service.health()
    coverage = {
        "periods": service.coverage().get("periods"),
        "metrics": service.coverage().get("metrics"),
        "phase5_summary": service.coverage().get("phase5_summary"),
        "phase6_summary": service.coverage().get("phase6_summary"),
    }

    return {
        "analysis_run_id": analysis_run_id,
        "findings": findings,
        "summaries": {
            "cards_considered": len(cards),
            "findings_emitted": len(findings),
            "skipped": skipped,
            "company_filter": company_id.upper() if company_id else None,
            "financial_year_filter": financial_year,
            "health": health,
            "coverage": coverage,
        },
        "provenance": {
            "source_module": "cause_identification",
            "adapter": "platform_kernel.adapters.cause_identification",
            "presentation_service": "cause_identification.phase7.presentation_data_service",
            "artefacts": [str(p.relative_to(REPO_ROOT)).replace("\\", "/") for p in REQUIRED_ARTEFACTS],
            "read_only": True,
            "recomputed": False,
            "causation_asserted": False,
        },
    }


def causes_module_status_for_company(company_id: str) -> dict[str, Any]:
    """Module execution block for a company dossier."""
    cid = company_id.upper()
    if not causes_artefacts_available():
        return {
            "module_id": "cause_identification",
            "label": "Temporal Anomaly Intelligence (Cause Identification)",
            "state": "integrated_not_run",
            "detail": "Causes adapter is present but frozen artefacts are unavailable.",
            "finding_count": 0,
        }
    company = require_company(cid)
    if not company.lanes.get("cause_identification"):
        return {
            "module_id": "cause_identification",
            "label": "Temporal Anomaly Intelligence (Cause Identification)",
            "state": "not_integrated",
            "detail": (
                "Causes analysis is not available for this company because it is "
                "outside the current Tier A research coverage."
            ),
            "finding_count": 0,
        }
    adapted = adapt_cause_identification(company_id=cid)
    count = len(adapted["findings"])
    return {
        "module_id": "cause_identification",
        "label": "Temporal Anomaly Intelligence (Cause Identification)",
        "state": "completed_with_findings" if count else "completed_no_findings",
        "detail": (
            "Adapted from Cause Identification Phase 1–6 presentation outputs "
            "(Tier A freeze and/or validated Wave 2 Batch 1 overlay)."
        ),
        "finding_count": count,
        "analysis_run_id": adapted["analysis_run_id"],
    }
