"""Map robust scores to Phase 2 anomaly classifications."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .metric_detection_config import MetricDetectionConfig
from .robust_statistics import mad, median


CLASS_NORMAL = "NORMAL"
CLASS_WATCH = "WATCH"
CLASS_ANOMALOUS = "ANOMALOUS"
CLASS_INSUFFICIENT = "INSUFFICIENT_HISTORY"
CLASS_NOT_EVALUABLE = "NOT_EVALUABLE"


def _effective_mad(sample: list[float], *, feature_name: str) -> tuple[float, float, float]:
    """Return (median, raw_mad, effective_mad) with a materiality floor.

    Near-zero historical MAD on short, almost-identical series otherwise produces
    extreme modified Z-scores for ordinary tiny differences. Floors are feature-aware:
    - pct_change: at least 1.0 percentage point
    - abs_change: at least 1% of |median| (minimum 1.0 in analysis PKR units)
    """
    med = median(sample)
    raw = mad(sample, center=med)
    if feature_name == "pct_change":
        floor = 1.0
    else:
        floor = max(1.0, 0.01 * abs(med))
    return med, raw, max(raw, floor)


def modified_z_with_floor(
    sample: list[float], *, x: float, feature_name: str
) -> tuple[float | None, float, float, float]:
    """Return (modified_z_or_None_if_raw_zero_and_x_equals_med, med, raw_mad, eff_mad)."""
    med, raw, eff = _effective_mad(sample, feature_name=feature_name)
    if raw == 0.0 and float(x) == med:
        return 0.0, med, raw, eff
    if eff == 0.0:
        return None, med, raw, eff
    mz = 0.6745 * (float(x) - med) / eff
    return mz, med, raw, eff


@dataclass
class ClassificationResult:
    classification: str
    anomaly_score: float | None
    detection_method: str
    detection_reason: str
    confidence: str  # HIGH | MEDIUM | LOW | NONE
    historical_baseline: dict[str, Any]
    historical_observation_count: int
    modified_z: float | None = None
    baseline_median: float | None = None
    baseline_mad: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.classification,
            "anomaly_score": self.anomaly_score,
            "detection_method": self.detection_method,
            "detection_reason": self.detection_reason,
            "confidence": self.confidence,
            "historical_baseline": self.historical_baseline,
            "historical_observation_count": self.historical_observation_count,
            "modified_z": self.modified_z,
            "baseline_median": self.baseline_median,
            "baseline_mad": self.baseline_mad,
        }


def classify_from_sample(
    *,
    observed_feature: float,
    sample: list[float],
    config: MetricDetectionConfig,
    feature_name: str,
) -> ClassificationResult:
    n = len(sample)
    method = f"modified_z_{feature_name}_mad"

    if n < config.min_prior_for_eval:
        return ClassificationResult(
            classification=CLASS_INSUFFICIENT,
            anomaly_score=None,
            detection_method=method,
            detection_reason=(
                f"Only {n} prior {feature_name} observation(s); "
                f"need ≥{config.min_prior_for_eval} for historical anomaly assessment."
            ),
            confidence="NONE",
            historical_baseline={
                "feature": feature_name,
                "sample": sample,
                "observation_count": n,
                "median": None,
                "mad": None,
                "method": method,
            },
            historical_observation_count=n,
        )

    mz, med, raw_mad, eff_mad = modified_z_with_floor(
        sample, x=observed_feature, feature_name=feature_name
    )
    baseline = {
        "feature": feature_name,
        "sample": sample,
        "observation_count": n,
        "median": med,
        "mad": raw_mad,
        "mad_effective": eff_mad,
        "mad_floor_applied": eff_mad > raw_mad,
        "method": method,
    }

    if mz is None:
        score = abs(observed_feature - med)
        cls = CLASS_WATCH if n < config.min_prior_for_anomalous else CLASS_ANOMALOUS
        return ClassificationResult(
            classification=cls,
            anomaly_score=score,
            detection_method=method + "_zero_mad",
            detection_reason=(
                f"Historical {feature_name} dispersion collapsed and effective MAD is 0; "
                f"current {observed_feature} differs from median {med}."
            ),
            confidence="LOW",
            historical_baseline=baseline,
            historical_observation_count=n,
            modified_z=None,
            baseline_median=med,
            baseline_mad=raw_mad,
        )

    abs_m = abs(mz)
    if abs_m < config.watch_modified_z:
        cls = CLASS_NORMAL
        reason = (
            f"|modified_z|={abs_m:.3f} < watch threshold {config.watch_modified_z} "
            f"on historical {feature_name} (n={n}, median={med:.6g}, "
            f"MAD={raw_mad:.6g}, MAD_eff={eff_mad:.6g})."
        )
    elif abs_m < config.anomaly_modified_z:
        cls = CLASS_WATCH
        reason = (
            f"|modified_z|={abs_m:.3f} in WATCH band "
            f"[{config.watch_modified_z}, {config.anomaly_modified_z}) "
            f"on historical {feature_name} (n={n})."
        )
    else:
        cls = CLASS_ANOMALOUS
        reason = (
            f"|modified_z|={abs_m:.3f} ≥ anomaly threshold {config.anomaly_modified_z} "
            f"on historical {feature_name} (n={n})."
        )

    # Cap ANOMALOUS when history is thin.
    if cls == CLASS_ANOMALOUS and n < config.min_prior_for_anomalous:
        cls = CLASS_WATCH
        reason += (
            f" Reclassified WATCH because prior n={n} < "
            f"min_prior_for_anomalous={config.min_prior_for_anomalous}."
        )

    if n >= 4:
        confidence = "HIGH"
    elif n >= 3:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    return ClassificationResult(
        classification=cls,
        anomaly_score=abs_m,
        detection_method=method,
        detection_reason=reason,
        confidence=confidence,
        historical_baseline=baseline,
        historical_observation_count=n,
        modified_z=mz,
        baseline_median=med,
        baseline_mad=raw_mad,
    )
