"""Validation helpers for FindingEnvelope and related structures."""

from __future__ import annotations

from typing import Any

from .constants import (
    FINDING_STATUSES,
    FINDING_TYPES,
    MODULE_EXECUTION_STATES,
    SCORE_REGIMES,
    SOURCE_MODULES,
)
from .finding_envelope import EvidenceReference, FindingEnvelope
from .identity import get_company


class KernelValidationError(ValueError):
    """Raised when a kernel object fails validation."""


def _require_str(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise KernelValidationError(f"{field} must be a non-empty string")
    return value.strip()


def validate_evidence_reference(ref: EvidenceReference | dict[str, Any]) -> EvidenceReference:
    if isinstance(ref, dict):
        eid = ref.get("evidence_id")
        if not isinstance(eid, str) or not eid.strip():
            raise KernelValidationError("evidence_references[].evidence_id is required")
        page = ref.get("pdf_page")
        if page is not None and not isinstance(page, int):
            raise KernelValidationError("evidence_references[].pdf_page must be int or null")
        return EvidenceReference(
            evidence_id=eid.strip(),
            kind=ref.get("kind"),
            source=ref.get("source"),
            pdf_page=page,
            period=ref.get("period"),
            value_basis=ref.get("value_basis"),
            note=ref.get("note"),
        )
    if not isinstance(ref, EvidenceReference):
        raise KernelValidationError("evidence reference must be EvidenceReference or dict")
    if not ref.evidence_id or not str(ref.evidence_id).strip():
        raise KernelValidationError("evidence_references[].evidence_id is required")
    return ref


def validate_optional_number(value: Any, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise KernelValidationError(f"{field} must be a number or null (missing ≠ 0)")
    if value != value:  # NaN
        raise KernelValidationError(f"{field} must not be NaN")
    return float(value)


def validate_finding(finding: FindingEnvelope | dict[str, Any]) -> FindingEnvelope:
    if isinstance(finding, dict):
        refs = [validate_evidence_reference(r) for r in (finding.get("evidence_references") or [])]
        finding = FindingEnvelope(
            finding_id=_require_str(finding.get("finding_id"), "finding_id"),
            finding_type=_require_str(finding.get("finding_type"), "finding_type"),
            source_module=_require_str(finding.get("source_module"), "source_module"),
            company_id=_require_str(finding.get("company_id"), "company_id"),
            title=_require_str(finding.get("title"), "title"),
            description=_require_str(finding.get("description"), "description"),
            status=_require_str(finding.get("status"), "status"),
            company_name=finding.get("company_name"),
            reporting_period=finding.get("reporting_period"),
            metric_id=finding.get("metric_id"),
            observed_value=validate_optional_number(finding.get("observed_value"), "observed_value"),
            reference_value=validate_optional_number(finding.get("reference_value"), "reference_value"),
            unit=finding.get("unit"),
            severity=finding.get("severity"),
            confidence=validate_optional_number(finding.get("confidence"), "confidence"),
            evidence_references=refs,
            methodology=finding.get("methodology"),
            limitations=list(finding.get("limitations") or []),
            created_at=finding.get("created_at"),
            analysis_run_id=finding.get("analysis_run_id"),
            score_regime=finding.get("score_regime"),
            extras=dict(finding.get("extras") or {}),
        )

    if not isinstance(finding, FindingEnvelope):
        raise KernelValidationError("finding must be FindingEnvelope or dict")

    _require_str(finding.finding_id, "finding_id")
    if finding.finding_type not in FINDING_TYPES:
        raise KernelValidationError(f"invalid finding_type: {finding.finding_type}")
    if finding.source_module not in SOURCE_MODULES:
        raise KernelValidationError(f"invalid source_module: {finding.source_module}")
    if finding.status not in FINDING_STATUSES:
        raise KernelValidationError(f"invalid status: {finding.status}")
    if finding.score_regime is not None and finding.score_regime not in SCORE_REGIMES:
        raise KernelValidationError(f"invalid score_regime: {finding.score_regime}")
    if finding.confidence is not None and not (0.0 <= float(finding.confidence) <= 1.0):
        raise KernelValidationError("confidence must be in [0, 1] when provided")

    finding.evidence_references = [
        validate_evidence_reference(r) for r in finding.evidence_references
    ]
    finding.observed_value = validate_optional_number(finding.observed_value, "observed_value")
    finding.reference_value = validate_optional_number(finding.reference_value, "reference_value")
    return finding


def validate_company_reference(company_id: str) -> str:
    cid = _require_str(company_id, "company_id")
    if get_company(cid) is None:
        raise KernelValidationError(f"unknown company_id: {cid}")
    return cid


def validate_module_execution_state(state: str) -> str:
    value = _require_str(state, "module_execution_state")
    if value not in MODULE_EXECUTION_STATES:
        raise KernelValidationError(f"invalid module_execution_state: {value}")
    return value
