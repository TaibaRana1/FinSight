"""Company and metric eligibility evaluation (metric-level)."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from .metric_dictionary import (
    ALLOWED_BASES,
    DEFAULT_COMPANY_TRACKS,
    OPTIONAL_COMPANIES,
    TIER_A_COMPANIES,
    is_stage_b_supported,
    phase1_canonical_names,
    resolve_canonical,
)
from .models import (
    CompanyEligibilityResult,
    ExclusionRecord,
    MetricEligibilityResult,
    StageBObservation,
)
from .stage_b_loader import evidence_status_for, is_numerically_usable


def longest_consecutive_run(years: Iterable[int]) -> list[int]:
    ys = sorted(set(int(y) for y in years))
    if not ys:
        return []
    best: list[int] = [ys[0]]
    cur: list[int] = [ys[0]]
    for y in ys[1:]:
        if y == cur[-1] + 1:
            cur.append(y)
        else:
            if len(cur) > len(best):
                best = cur
            cur = [y]
    if len(cur) > len(best):
        best = cur
    return best


def _pick_observation(candidates: list[StageBObservation]) -> tuple[StageBObservation, bool]:
    """Deterministic duplicate resolution. Returns (chosen, had_duplicates)."""
    had_dup = len(candidates) > 1

    def sort_key(o: StageBObservation) -> tuple:
        avail = 0 if (o.availability_status or "").lower() == "available" else 1
        evid = 0 if evidence_status_for(o) == "COMPLETE" else 1
        return (avail, evid, o.observation_id)

    chosen = sorted(candidates, key=sort_key)[0]
    return chosen, had_dup


def _series_evidence_status(obs_by_year: dict[int, StageBObservation]) -> str:
    if not obs_by_year:
        return "MISSING"
    statuses = {evidence_status_for(o) for o in obs_by_year.values()}
    if statuses == {"COMPLETE"}:
        return "COMPLETE"
    if "COMPLETE" in statuses or "PARTIAL" in statuses:
        return "PARTIAL"
    return "MISSING"


def evaluate_metric_eligibility(
    *,
    company_id: str,
    reporting_basis: str,
    canonical_metric: str,
    observations: Iterable[StageBObservation],
    ticker: str | None = None,
) -> MetricEligibilityResult:
    cid = company_id.upper()
    basis = reporting_basis.strip().lower()
    ticker_u = (ticker or cid).upper()
    reasons: list[str] = []
    excluded: list[ExclusionRecord] = []

    if not is_stage_b_supported(canonical_metric):
        return MetricEligibilityResult(
            company_id=cid,
            ticker=ticker_u,
            reporting_basis=basis,
            canonical_metric=canonical_metric,
            eligibility_status="INELIGIBLE",
            reasons=[f"Metric {canonical_metric} is not supported in Stage B / Phase 1 dictionary."],
            evidence_status="MISSING",
            comparability_status="NOT_COMPARABLE",
        )

    if basis not in ALLOWED_BASES:
        return MetricEligibilityResult(
            company_id=cid,
            ticker=ticker_u,
            reporting_basis=basis,
            canonical_metric=canonical_metric,
            eligibility_status="INCOMPATIBLE_BASIS",
            reasons=[f"Reporting basis '{basis}' is not an allowed Stage B basis."],
            evidence_status="MISSING",
            comparability_status="NOT_COMPARABLE",
        )

    by_year: dict[int, list[StageBObservation]] = defaultdict(list)
    for obs in observations:
        if obs.company_id.upper() != cid:
            continue
        if obs.reporting_basis != basis:
            # Track incompatible-basis rows touching this company/metric for transparency.
            if obs.standardized_metric_name == canonical_metric and obs.period_designation == "current":
                excluded.append(
                    ExclusionRecord(
                        reason_code="INCOMPATIBLE_BASIS",
                        detail=f"Observation basis '{obs.reporting_basis}' != requested '{basis}'.",
                        observation_id=obs.observation_id,
                        company_id=cid,
                        metric=canonical_metric,
                        financial_year=obs.financial_year or None,
                        reporting_basis=obs.reporting_basis,
                    )
                )
            continue
        if obs.standardized_metric_name != canonical_metric:
            continue
        ok, reason = is_numerically_usable(obs)
        if not ok:
            excluded.append(
                ExclusionRecord(
                    reason_code=reason or "UNUSABLE",
                    detail=f"Excluded from numerical series: {reason}",
                    observation_id=obs.observation_id,
                    company_id=cid,
                    metric=canonical_metric,
                    financial_year=obs.financial_year or None,
                    reporting_basis=obs.reporting_basis,
                )
            )
            continue
        by_year[obs.financial_year].append(obs)

    if not by_year:
        return MetricEligibilityResult(
            company_id=cid,
            ticker=ticker_u,
            reporting_basis=basis,
            canonical_metric=canonical_metric,
            eligibility_status="INELIGIBLE",
            reasons=["No usable current-period observations for this company/basis/metric."],
            evidence_status="MISSING",
            comparability_status="NOT_COMPARABLE",
            excluded=excluded,
        )

    chosen_by_year: dict[int, StageBObservation] = {}
    duplicate_years: list[int] = []
    for year, cands in sorted(by_year.items()):
        chosen, had_dup = _pick_observation(cands)
        chosen_by_year[year] = chosen
        if had_dup:
            duplicate_years.append(year)
            reasons.append(
                f"Duplicate observations for year {year}; selected {chosen.observation_id}."
            )
            for extra in cands:
                if extra.observation_id == chosen.observation_id:
                    continue
                excluded.append(
                    ExclusionRecord(
                        reason_code="DUPLICATE_OBSERVATION",
                        detail=f"Duplicate for {cid}/{basis}/{canonical_metric}/{year}; not selected.",
                        observation_id=extra.observation_id,
                        company_id=cid,
                        metric=canonical_metric,
                        financial_year=year,
                        reporting_basis=basis,
                    )
                )

    # Comparability uses analysis_value_pkr (absolute PKR). Original `unit` labels may
    # differ (thousand vs absolute) without affecting the analysis field. Flag only.
    original_units = {(o.unit or "").strip().lower() for o in chosen_by_year.values()}
    original_units.discard("")
    if len(original_units) > 1:
        reasons.append(
            f"Original unit labels differ across years {sorted(original_units)}; "
            "values compared via analysis_value_pkr only (no silent rescale)."
        )

    currencies = {(o.currency or "").upper() for o in chosen_by_year.values()}
    if currencies != {"PKR"}:
        return MetricEligibilityResult(
            company_id=cid,
            ticker=ticker_u,
            reporting_basis=basis,
            canonical_metric=canonical_metric,
            eligibility_status="INELIGIBLE",
            reasons=[f"Currency inconsistency or non-PKR: {sorted(currencies)}"],
            usable_years=sorted(chosen_by_year),
            evidence_status=_series_evidence_status(chosen_by_year),
            comparability_status="NOT_COMPARABLE",
            observation_ids_by_year={str(y): o.observation_id for y, o in chosen_by_year.items()},
            duplicate_years=duplicate_years,
            excluded=excluded,
        )

    run = longest_consecutive_run(chosen_by_year.keys())
    evid = _series_evidence_status(chosen_by_year)
    n = len(run)

    if n >= 5:
        status = "ELIGIBLE"
        comparability = "COMPARABLE_MULTI_YEAR"
    elif n >= 3:
        status = "PARTIALLY_ELIGIBLE"
        comparability = "COMPARABLE_MULTI_YEAR"
    elif n >= 2:
        status = "PARTIALLY_ELIGIBLE"
        comparability = "COMPARABLE_YOY"
    elif n == 1:
        status = "INSUFFICIENT_HISTORY"
        comparability = "NOT_COMPARABLE"
        reasons.append("Only one usable year; YoY change requires at least two consecutive years.")
    else:
        status = "INELIGIBLE"
        comparability = "NOT_COMPARABLE"

    if evid == "MISSING":
        reasons.append(
            "MISSING_EVIDENCE: numerical series may still be comparable; verification/evidence_status reflects gap."
        )
    elif evid == "PARTIAL":
        reasons.append("PARTIAL evidence coverage across years (page/path gaps).")

    return MetricEligibilityResult(
        company_id=cid,
        ticker=ticker_u,
        reporting_basis=basis,
        canonical_metric=canonical_metric,
        eligibility_status=status,
        reasons=reasons,
        usable_years=sorted(chosen_by_year),
        consecutive_run_years=run,
        consecutive_run_length=n,
        evidence_status=evid,
        comparability_status=comparability,
        observation_ids_by_year={str(y): o.observation_id for y, o in chosen_by_year.items()},
        duplicate_years=duplicate_years,
        excluded=excluded,
    )


def evaluate_company_eligibility(
    *,
    company_id: str,
    reporting_basis: str,
    observations: Iterable[StageBObservation],
    metrics: Iterable[str] | None = None,
    include_optional_scope: bool = False,
) -> CompanyEligibilityResult:
    cid = company_id.upper()
    basis = reporting_basis.strip().lower()
    obs_list = list(observations)
    ticker = next((o.ticker for o in obs_list if o.company_id.upper() == cid and o.ticker), cid)

    in_tier_a = cid in TIER_A_COMPANIES and DEFAULT_COMPANY_TRACKS.get(cid) == basis
    in_optional = cid in OPTIONAL_COMPANIES

    metric_names: list[str] = []
    for m in metrics or phase1_canonical_names():
        canon = resolve_canonical(m) or m
        if canon not in metric_names:
            metric_names.append(canon)

    metric_results = [
        evaluate_metric_eligibility(
            company_id=cid,
            reporting_basis=basis,
            canonical_metric=m,
            observations=obs_list,
            ticker=ticker,
        )
        for m in metric_names
    ]

    eligible = [m.canonical_metric for m in metric_results if m.eligibility_status == "ELIGIBLE"]
    partial = [
        m.canonical_metric
        for m in metric_results
        if m.eligibility_status == "PARTIALLY_ELIGIBLE"
    ]
    ineligible = [
        m.canonical_metric
        for m in metric_results
        if m.eligibility_status
        not in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"}
    ]

    reasons: list[str] = []
    if in_tier_a:
        reasons.append("Company/basis is a Phase 1 Tier A default track.")
    elif in_optional:
        reasons.append("Optional company — included only if metric eligibility passes.")
        if not include_optional_scope and not eligible and not partial:
            reasons.append("Optional company not auto-included without passing eligibility.")
    else:
        reasons.append("Outside Tier A default tracks.")

    if eligible:
        company_status = "ELIGIBLE"
    elif partial:
        company_status = "PARTIALLY_ELIGIBLE"
    elif any(m.eligibility_status == "INSUFFICIENT_HISTORY" for m in metric_results):
        company_status = "INSUFFICIENT_HISTORY"
    elif any(m.eligibility_status == "INCOMPATIBLE_BASIS" for m in metric_results):
        company_status = "INCOMPATIBLE_BASIS"
    else:
        company_status = "INELIGIBLE"

    # Metric-level: company is not rejected solely because some metrics fail.
    if eligible or partial:
        reasons.append(
            f"{len(eligible)} metric(s) ELIGIBLE, {len(partial)} PARTIALLY_ELIGIBLE, "
            f"{len(ineligible)} not comparable for YoY."
        )

    return CompanyEligibilityResult(
        company_id=cid,
        ticker=ticker,
        reporting_basis=basis,
        in_tier_a_scope=in_tier_a,
        company_eligibility_status=company_status,
        reasons=reasons,
        metric_results=metric_results,
        metrics_eligible=eligible,
        metrics_partial=partial,
        metrics_ineligible=ineligible,
    )


def evaluate_tier_a(
    observations: Iterable[StageBObservation],
) -> list[CompanyEligibilityResult]:
    return evaluate_company_tracks(observations, dict(DEFAULT_COMPANY_TRACKS))


def evaluate_company_tracks(
    observations: Iterable[StageBObservation],
    company_tracks: dict[str, str],
    *,
    include_optional_scope: bool = True,
) -> list[CompanyEligibilityResult]:
    """Evaluate an explicit company→basis map (Wave 2 batches / Tier A)."""
    obs_list = list(observations)
    return [
        evaluate_company_eligibility(
            company_id=cid,
            reporting_basis=basis,
            observations=obs_list,
            include_optional_scope=include_optional_scope,
        )
        for cid, basis in company_tracks.items()
    ]
