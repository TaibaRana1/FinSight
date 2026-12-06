"""Structured records for Cause Identification Phase 1."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class StageBObservation:
    observation_id: str
    company_id: str
    ticker: str
    financial_year: int
    reporting_basis: str
    period_designation: str
    metric_name: str | None
    standardized_metric_name: str
    analysis_value_pkr: float | None
    unit: str | None
    currency: str | None
    is_missing: bool
    quarantine_flag: str | None
    availability_status: str | None
    is_restated_comparative: str | None
    source_pdf_relative_path: str | None
    source_pdf_page_number: int | None
    evidence_ref_id: str | None
    validation_status: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExclusionRecord:
    reason_code: str
    detail: str
    observation_id: str | None = None
    company_id: str | None = None
    metric: str | None = None
    financial_year: int | None = None
    reporting_basis: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MetricEligibilityResult:
    company_id: str
    ticker: str
    reporting_basis: str
    canonical_metric: str
    eligibility_status: str
    reasons: list[str] = field(default_factory=list)
    usable_years: list[int] = field(default_factory=list)
    consecutive_run_years: list[int] = field(default_factory=list)
    consecutive_run_length: int = 0
    evidence_status: str = "MISSING"  # COMPLETE | PARTIAL | MISSING (series-level summary)
    comparability_status: str = "NOT_COMPARABLE"
    observation_ids_by_year: dict[str, str] = field(default_factory=dict)
    duplicate_years: list[int] = field(default_factory=list)
    excluded: list[ExclusionRecord] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["excluded"] = [e.to_dict() if isinstance(e, ExclusionRecord) else e for e in self.excluded]
        return d


@dataclass
class CompanyEligibilityResult:
    company_id: str
    ticker: str
    reporting_basis: str
    in_tier_a_scope: bool
    company_eligibility_status: str
    reasons: list[str] = field(default_factory=list)
    metric_results: list[MetricEligibilityResult] = field(default_factory=list)
    metrics_eligible: list[str] = field(default_factory=list)
    metrics_partial: list[str] = field(default_factory=list)
    metrics_ineligible: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "company_id": self.company_id,
            "ticker": self.ticker,
            "reporting_basis": self.reporting_basis,
            "in_tier_a_scope": self.in_tier_a_scope,
            "company_eligibility_status": self.company_eligibility_status,
            "reasons": list(self.reasons),
            "metrics_eligible": list(self.metrics_eligible),
            "metrics_partial": list(self.metrics_partial),
            "metrics_ineligible": list(self.metrics_ineligible),
            "metric_results": [m.to_dict() for m in self.metric_results],
        }


@dataclass
class FinancialChangeRecord:
    company_id: str
    ticker: str
    financial_year: int
    previous_financial_year: int
    reporting_basis: str
    metric_name: str | None
    canonical_metric: str
    previous_value: float | None
    current_value: float | None
    absolute_change: float | None
    percentage_change: float | None
    change_direction: str
    unit: str | None
    currency: str | None
    eligibility_status: str
    comparability_status: str
    evidence_status: str
    source_reference: dict[str, Any]
    calculation_status: str
    previous_observation_id: str | None = None
    current_observation_id: str | None = None
    trend_window_years: list[int] = field(default_factory=list)
    trend_values: list[float | None] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
