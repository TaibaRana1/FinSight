"""Historical baseline construction from frozen Phase 1 change records."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable


EVALUABLE_CALC_STATUSES = frozenset({"OK", "OK_NEGATIVE_PRIOR", "ABSOLUTE_ONLY_ZERO_PRIOR"})


@dataclass(frozen=True)
class SeriesKey:
    company_id: str
    reporting_basis: str
    canonical_metric: str

    @staticmethod
    def from_record(rec: dict[str, Any]) -> "SeriesKey":
        return SeriesKey(
            company_id=str(rec["company_id"]).upper(),
            reporting_basis=str(rec["reporting_basis"]).lower(),
            canonical_metric=str(rec["canonical_metric"]),
        )


def group_changes_by_series(
    changes: Iterable[dict[str, Any]],
) -> dict[SeriesKey, list[dict[str, Any]]]:
    grouped: dict[SeriesKey, list[dict[str, Any]]] = defaultdict(list)
    for rec in changes:
        grouped[SeriesKey.from_record(rec)].append(rec)
    for key in grouped:
        grouped[key].sort(key=lambda r: int(r["financial_year"]))
    return dict(grouped)


def prior_records(
    series: list[dict[str, Any]],
    *,
    financial_year: int,
) -> list[dict[str, Any]]:
    """Return earlier YoY change records in the same series (strictly before year)."""
    return [r for r in series if int(r["financial_year"]) < int(financial_year)]


def feature_value(rec: dict[str, Any], feature: str) -> float | None:
    if feature == "pct_change":
        # Do not treat negative-prior % as ordinary positive-base % features.
        if rec.get("calculation_status") == "OK_NEGATIVE_PRIOR":
            return None
        if rec.get("calculation_status") == "ABSOLUTE_ONLY_ZERO_PRIOR":
            return None
        pct = rec.get("percentage_change")
        return float(pct) if pct is not None else None
    if feature == "abs_change":
        abs_ch = rec.get("absolute_change")
        return float(abs_ch) if abs_ch is not None else None
    raise ValueError(f"Unknown feature: {feature}")


def historical_feature_sample(
    priors: list[dict[str, Any]],
    *,
    feature: str,
) -> list[float]:
    out: list[float] = []
    for rec in priors:
        if rec.get("calculation_status") not in EVALUABLE_CALC_STATUSES:
            continue
        val = feature_value(rec, feature)
        if val is None:
            continue
        out.append(val)
    return out


@dataclass
class HistoricalBaseline:
    feature: str
    sample: list[float]
    observation_count: int
    median: float | None
    mad: float | None
    method: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature": self.feature,
            "sample": list(self.sample),
            "observation_count": self.observation_count,
            "median": self.median,
            "mad": self.mad,
            "method": self.method,
        }
