"""Contribution calculator and reconciliation for accounting identities."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .accounting_identity_registry import AccountingIdentity


@dataclass
class LevelPoint:
    metric: str
    year: int
    value: float
    observation_id: str | None = None
    unit: str | None = None
    currency: str | None = None
    reporting_basis: str | None = None


@dataclass
class ComponentContribution:
    component_metric: str
    previous_value: float
    current_value: float
    absolute_change: float
    delta_coefficient: float
    signed_contribution: float
    contribution_direction: str  # INCREASES_TARGET | DECREASES_TARGET | NEUTRAL
    contribution_percentage: float | None
    role: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IdentityContributionResult:
    identity_id: str
    target_metric: str
    previous_target_value: float
    current_target_value: float
    actual_target_change: float
    components: list[ComponentContribution] = field(default_factory=list)
    reconstructed_change: float | None = None
    reconciliation_residual: float | None = None
    reconciliation_status: str = "NOT_ATTEMPTED"
    contribution_classification: str = "NOT_SUPPORTED"
    reasons: list[str] = field(default_factory=list)
    missing_metrics: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["components"] = [c.to_dict() if hasattr(c, "to_dict") else c for c in self.components]
        return d


def _direction(signed_contribution: float) -> str:
    if signed_contribution > 0:
        return "INCREASES_TARGET"
    if signed_contribution < 0:
        return "DECREASES_TARGET"
    return "NEUTRAL"


def reconcile(
    *,
    actual_change: float,
    reconstructed_change: float,
    abs_tol: float,
    rel_tol: float,
) -> tuple[str, float]:
    residual = actual_change - reconstructed_change
    scale = max(abs(actual_change), abs(reconstructed_change), 1.0)
    if abs(residual) <= abs_tol or abs(residual) <= rel_tol * scale:
        return "RECONCILED", residual
    return "NOT_RECONCILED", residual


def calculate_identity_contribution(
    identity: AccountingIdentity,
    *,
    previous_levels: Mapping[str, LevelPoint],
    current_levels: Mapping[str, LevelPoint],
) -> IdentityContributionResult:
    """Compute component contributions for one identity and year pair."""
    target = identity.target_metric
    result = IdentityContributionResult(
        identity_id=identity.identity_id,
        target_metric=target,
        previous_target_value=0.0,
        current_target_value=0.0,
        actual_target_change=0.0,
    )

    if identity.completeness == "unsupported":
        result.contribution_classification = "NOT_SUPPORTED"
        result.reconciliation_status = "NOT_APPLICABLE"
        result.reasons.append(identity.notes or "Identity unsupported with available metrics.")
        result.missing_metrics = list(identity.missing_when_absent)
        return result

    # Basis / currency / unit checks across available points
    points = [previous_levels[m] for m in identity.required_metrics if m in previous_levels] + [
        current_levels[m] for m in identity.required_metrics if m in current_levels
    ]
    bases = {p.reporting_basis for p in points if p.reporting_basis}
    currencies = {p.currency for p in points if p.currency}
    units = {p.unit for p in points if p.unit}
    if len(bases) > 1:
        result.contribution_classification = "NOT_SUPPORTED"
        result.reconciliation_status = "REJECTED_BASIS_MISMATCH"
        result.reasons.append(f"Reporting basis mismatch across components: {sorted(bases)}")
        return result
    if len(currencies) > 1:
        result.contribution_classification = "NOT_SUPPORTED"
        result.reconciliation_status = "REJECTED_CURRENCY_MISMATCH"
        result.reasons.append(f"Currency mismatch: {sorted(currencies)}")
        return result

    missing = [m for m in identity.required_metrics if m not in previous_levels or m not in current_levels]
    if missing:
        result.contribution_classification = "INSUFFICIENT_DATA"
        result.reconciliation_status = "MISSING_COMPONENTS"
        result.missing_metrics = missing
        result.reasons.append(
            f"Missing required metrics (never imputed as zero): {missing}"
        )
        return result

    prev_t = previous_levels[target]
    cur_t = current_levels[target]
    result.previous_target_value = float(prev_t.value)
    result.current_target_value = float(cur_t.value)
    actual = float(cur_t.value) - float(prev_t.value)
    result.actual_target_change = actual

    components: list[ComponentContribution] = []
    reconstructed = 0.0
    for spec in identity.components:
        prev = previous_levels[spec.metric]
        cur = current_levels[spec.metric]
        abs_ch = float(cur.value) - float(prev.value)
        signed = spec.delta_coefficient * abs_ch
        reconstructed += signed
        pct: float | None = None  # filled after reconciliation decision
        components.append(
            ComponentContribution(
                component_metric=spec.metric,
                previous_value=float(prev.value),
                current_value=float(cur.value),
                absolute_change=abs_ch,
                delta_coefficient=spec.delta_coefficient,
                signed_contribution=signed,
                contribution_direction=_direction(signed),
                contribution_percentage=pct,
                role=spec.role,
            )
        )

    status, residual = reconcile(
        actual_change=actual,
        reconstructed_change=reconstructed,
        abs_tol=identity.rounding_abs_tolerance,
        rel_tol=identity.rounding_rel_tolerance,
    )
    result.reconstructed_change = reconstructed
    result.reconciliation_residual = residual
    result.reconciliation_status = status

    if identity.completeness == "complete":
        if status == "RECONCILED":
            result.contribution_classification = "DIRECT_MATHEMATICAL"
            if actual != 0.0:
                for c in components:
                    c.contribution_percentage = (c.signed_contribution / actual) * 100.0
            else:
                result.reasons.append(
                    "Actual target change is zero; contribution percentages undefined."
                )
        else:
            # Complete identity that fails to reconcile → reject as direct
            result.contribution_classification = "NOT_SUPPORTED"
            result.reasons.append(
                f"Declared-complete identity failed reconciliation (residual={residual})."
            )
    elif identity.completeness == "partial":
        result.contribution_classification = "PARTIAL_MATHEMATICAL"
        result.reasons.append(
            "Partial accounting bridge; residual includes unavailable line items. "
            "Contribution percentages omitted because identity does not fully reconcile by design."
        )
        if status == "RECONCILED":
            # Unexpected full reconcile on partial — still mark partial (missing items may be zero by chance)
            result.reasons.append(
                "Residual within tolerance, but identity remains PARTIAL due to missing known line items."
            )
    else:
        result.contribution_classification = "NOT_SUPPORTED"

    result.components = components
    if units and len(units) > 1:
        result.reasons.append(
            f"Original unit labels differ {sorted(units)}; values compared via analysis_value_pkr only."
        )
    return result
