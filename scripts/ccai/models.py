"""Shared CCAI Phase 2 DTOs (read-only views over research artefacts)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class FindingRecord:
    finding_id: str
    corpus: str
    finding_type: str
    company_id: str
    ticker: str
    company_name: str | None
    financial_year: int | None
    reporting_basis: str | None
    source_phase: str | None
    detector: str | None
    metric_name: str | None
    severity: str | None
    explanation: str | None
    explanation_id: str | None
    evidence_completeness: str | None
    evidence_available: bool
    observation_ids: tuple[str, ...]
    experimental: bool
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    finding_id: str
    corpus: str
    explanation_id: str | None
    observation_id: str | None
    company_id: str | None
    financial_year: int | None
    reporting_basis: str | None
    metric_name: str | None
    description: str | None
    financial_value: str | None
    unit: str | None
    currency: str | None
    pdf_relative_path: str | None
    pdf_page: int | None
    report_filename: str | None
    allowlisted: bool
    missing_fields: tuple[str, ...] = ()
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ObservationRecord:
    observation_id: str
    company_id: str
    ticker: str
    company_name: str | None
    metric_name: str | None
    standardized_metric_name: str | None
    financial_year: int | None
    reporting_period: str | None
    reporting_basis: str | None
    observed_value_text: str | None
    observed_value_numeric: float | None
    analysis_value_pkr: float | None
    unit: str | None
    currency: str | None
    is_missing: bool | None
    quarantine_flag: str | None
    source_pdf_relative_path: str | None
    source_pdf_page_number: int | None
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
