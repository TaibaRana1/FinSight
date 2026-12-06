"""Financial change detection and year-over-year calculations."""

from __future__ import annotations

from typing import Iterable

from .eligibility import evaluate_metric_eligibility, longest_consecutive_run
from .models import FinancialChangeRecord, MetricEligibilityResult, StageBObservation
from .stage_b_loader import evidence_status_for, is_numerically_usable


def _direction(absolute_change: float | None) -> str:
    if absolute_change is None:
        return "UNDEFINED"
    if absolute_change > 0:
        return "INCREASE"
    if absolute_change < 0:
        return "DECREASE"
    return "UNCHANGED"


def _pair_evidence(prev: StageBObservation, cur: StageBObservation) -> str:
    statuses = {evidence_status_for(prev), evidence_status_for(cur)}
    if statuses == {"COMPLETE"}:
        return "COMPLETE"
    if "MISSING" in statuses and statuses <= {"MISSING"}:
        return "MISSING"
    if "COMPLETE" in statuses or "PARTIAL" in statuses:
        return "PARTIAL"
    return "MISSING"


def compute_change(
    *,
    previous: StageBObservation,
    current: StageBObservation,
    eligibility_status: str,
    comparability_status: str,
    trend_window_years: list[int] | None = None,
    trend_values: list[float | None] | None = None,
) -> FinancialChangeRecord:
    """Compute a structured YoY change between two usable observations."""
    notes: list[str] = []

    if previous.company_id != current.company_id:
        raise ValueError("company_id mismatch")
    if previous.reporting_basis != current.reporting_basis:
        return FinancialChangeRecord(
            company_id=current.company_id,
            ticker=current.ticker,
            financial_year=current.financial_year,
            previous_financial_year=previous.financial_year,
            reporting_basis=current.reporting_basis,
            metric_name=current.metric_name,
            canonical_metric=current.standardized_metric_name,
            previous_value=previous.analysis_value_pkr,
            current_value=current.analysis_value_pkr,
            absolute_change=None,
            percentage_change=None,
            change_direction="UNDEFINED",
            unit=current.unit,
            currency=current.currency,
            eligibility_status="INCOMPATIBLE_BASIS",
            comparability_status="NOT_COMPARABLE",
            evidence_status=_pair_evidence(previous, current),
            source_reference={
                "previous_observation_id": previous.observation_id,
                "current_observation_id": current.observation_id,
            },
            calculation_status="REJECTED_INCOMPATIBLE_BASIS",
            previous_observation_id=previous.observation_id,
            current_observation_id=current.observation_id,
            notes=["Reporting bases differ; change not calculated."],
        )

    if previous.standardized_metric_name != current.standardized_metric_name:
        raise ValueError("metric mismatch")

    if current.financial_year != previous.financial_year + 1:
        notes.append(
            f"Years are not consecutive ({previous.financial_year} -> {current.financial_year})."
        )
        return FinancialChangeRecord(
            company_id=current.company_id,
            ticker=current.ticker,
            financial_year=current.financial_year,
            previous_financial_year=previous.financial_year,
            reporting_basis=current.reporting_basis,
            metric_name=current.metric_name,
            canonical_metric=current.standardized_metric_name,
            previous_value=previous.analysis_value_pkr,
            current_value=current.analysis_value_pkr,
            absolute_change=None,
            percentage_change=None,
            change_direction="UNDEFINED",
            unit=current.unit,
            currency=current.currency,
            eligibility_status="INSUFFICIENT_HISTORY",
            comparability_status="NOT_COMPARABLE",
            evidence_status=_pair_evidence(previous, current),
            source_reference={
                "previous_observation_id": previous.observation_id,
                "current_observation_id": current.observation_id,
                "previous_source_pdf": previous.source_pdf_relative_path,
                "previous_source_page": previous.source_pdf_page_number,
                "current_source_pdf": current.source_pdf_relative_path,
                "current_source_page": current.source_pdf_page_number,
            },
            calculation_status="REJECTED_NON_CONSECUTIVE_YEARS",
            previous_observation_id=previous.observation_id,
            current_observation_id=current.observation_id,
            notes=notes,
        )

    prev_v = previous.analysis_value_pkr
    cur_v = current.analysis_value_pkr
    if prev_v is None or cur_v is None:
        return FinancialChangeRecord(
            company_id=current.company_id,
            ticker=current.ticker,
            financial_year=current.financial_year,
            previous_financial_year=previous.financial_year,
            reporting_basis=current.reporting_basis,
            metric_name=current.metric_name,
            canonical_metric=current.standardized_metric_name,
            previous_value=prev_v,
            current_value=cur_v,
            absolute_change=None,
            percentage_change=None,
            change_direction="UNDEFINED",
            unit=current.unit,
            currency=current.currency,
            eligibility_status=eligibility_status,
            comparability_status="NOT_COMPARABLE",
            evidence_status=_pair_evidence(previous, current),
            source_reference={
                "previous_observation_id": previous.observation_id,
                "current_observation_id": current.observation_id,
            },
            calculation_status="REJECTED_NULL_VALUE",
            previous_observation_id=previous.observation_id,
            current_observation_id=current.observation_id,
            notes=["Null analysis_value_pkr; absolute/percentage change not calculated."],
        )

    absolute = cur_v - prev_v
    direction = _direction(absolute)

    if prev_v == 0.0:
        pct = None
        calc_status = "ABSOLUTE_ONLY_ZERO_PRIOR"
        notes.append(
            "Percentage change undefined because previous value is zero; absolute change retained."
        )
    else:
        pct = (absolute / prev_v) * 100.0
        calc_status = "OK"
        if prev_v < 0:
            notes.append(
                "Previous value is negative; percentage uses signed previous as denominator "
                "and may be counterintuitive — interpret with absolute change."
            )
            calc_status = "OK_NEGATIVE_PRIOR"

    # Restatement note: CMP rows are not used; flag if either CUR row marked restated.
    if (previous.is_restated_comparative or "").lower() == "yes" or (
        current.is_restated_comparative or ""
    ).lower() == "yes":
        notes.append(
            "Restatement flag present on a current-period row; values used as stored without silent correction."
        )

    return FinancialChangeRecord(
        company_id=current.company_id,
        ticker=current.ticker,
        financial_year=current.financial_year,
        previous_financial_year=previous.financial_year,
        reporting_basis=current.reporting_basis,
        metric_name=current.metric_name,
        canonical_metric=current.standardized_metric_name,
        previous_value=prev_v,
        current_value=cur_v,
        absolute_change=absolute,
        percentage_change=pct,
        change_direction=direction,
        unit="analysis_value_pkr",
        currency=current.currency or previous.currency,
        eligibility_status=eligibility_status,
        comparability_status=comparability_status,
        evidence_status=_pair_evidence(previous, current),
        source_reference={
            "previous_observation_id": previous.observation_id,
            "current_observation_id": current.observation_id,
            "previous_source_pdf": previous.source_pdf_relative_path,
            "previous_source_page": previous.source_pdf_page_number,
            "current_source_pdf": current.source_pdf_relative_path,
            "current_source_page": current.source_pdf_page_number,
            "previous_evidence_ref_id": previous.evidence_ref_id,
            "current_evidence_ref_id": current.evidence_ref_id,
            "previous_original_unit": previous.unit,
            "current_original_unit": current.unit,
            "value_field": "analysis_value_pkr",
        },
        calculation_status=calc_status,
        previous_observation_id=previous.observation_id,
        current_observation_id=current.observation_id,
        trend_window_years=list(trend_window_years or []),
        trend_values=list(trend_values or []),
        notes=notes,
    )


def _obs_index(
    observations: Iterable[StageBObservation],
) -> dict[str, StageBObservation]:
    return {o.observation_id: o for o in observations}


def changes_for_metric(
    *,
    metric_eligibility: MetricEligibilityResult,
    observations: Iterable[StageBObservation],
) -> list[FinancialChangeRecord]:
    """Emit YoY change records along the longest consecutive eligible run."""
    if metric_eligibility.eligibility_status not in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"}:
        return []
    run = metric_eligibility.consecutive_run_years
    if len(run) < 2:
        return []

    by_id = _obs_index(observations)
    # Also allow lookup via observation_ids_by_year
    year_to_obs: dict[int, StageBObservation] = {}
    for y_str, oid in metric_eligibility.observation_ids_by_year.items():
        y = int(y_str)
        obs = by_id.get(oid)
        if obs is None:
            continue
        year_to_obs[y] = obs

    trend_years = list(run)
    trend_vals = [
        year_to_obs[y].analysis_value_pkr if y in year_to_obs else None for y in trend_years
    ]

    out: list[FinancialChangeRecord] = []
    for prev_y, cur_y in zip(run, run[1:]):
        prev = year_to_obs.get(prev_y)
        cur = year_to_obs.get(cur_y)
        if prev is None or cur is None:
            continue
        out.append(
            compute_change(
                previous=prev,
                current=cur,
                eligibility_status=metric_eligibility.eligibility_status,
                comparability_status=metric_eligibility.comparability_status,
                trend_window_years=trend_years,
                trend_values=trend_vals,
            )
        )
    return out


def detect_changes_for_company_metric(
    *,
    company_id: str,
    reporting_basis: str,
    canonical_metric: str,
    observations: Iterable[StageBObservation],
) -> tuple[MetricEligibilityResult, list[FinancialChangeRecord]]:
    obs_list = list(observations)
    elig = evaluate_metric_eligibility(
        company_id=company_id,
        reporting_basis=reporting_basis,
        canonical_metric=canonical_metric,
        observations=obs_list,
    )
    return elig, changes_for_metric(metric_eligibility=elig, observations=obs_list)


def collect_exclusions_summary(
    company_results: list,
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for cre in company_results:
        for mr in cre.metric_results:
            for ex in mr.excluded:
                counts[ex.reason_code] = counts.get(ex.reason_code, 0) + 1
    return dict(sorted(counts.items()))
