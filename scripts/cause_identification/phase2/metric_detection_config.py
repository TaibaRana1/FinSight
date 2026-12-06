"""Metric-specific anomaly detection configuration for Phase 2.

Threshold justification
-----------------------
Primary detector: modified Z-score on historical company-specific YoY changes
(Iglewicz & Hoaglin, 1993). Common outlier cutoff |M| > 3.5.

We do NOT use absolute percentage-change cutoffs (e.g. |pct| > 50%) as anomaly
rules — large moves can be ordinary relative to a volatile company history.

History requirements
--------------------
- < 2 prior comparable change observations → INSUFFICIENT_HISTORY
- 2 prior observations → evaluate, but classification capped at WATCH
  (MAD with n=2 is weak; avoid claiming ANOMALOUS)
- ≥ 3 prior observations → full NORMAL / WATCH / ANOMALOUS

Metric families adjust watch/anomaly cutoffs for typical volatility differences
observed in the Tier A Phase 1 change set (cash/debt/inventory more volatile
than revenue/gross profit series).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricDetectionConfig:
    canonical_metric: str
    primary_feature: str  # pct_change | abs_change
    fallback_feature: str
    watch_modified_z: float
    anomaly_modified_z: float
    min_prior_for_eval: int = 2
    min_prior_for_anomalous: int = 3
    naturally_volatile: bool = False
    interpretation_note: str = ""


# Default robust cutoffs (Iglewicz–Hoaglin outlier ≈ 3.5).
_DEFAULT_WATCH = 2.0
_DEFAULT_ANOMALY = 3.5
_VOLATILE_WATCH = 2.5
_VOLATILE_ANOMALY = 4.0
_SENSITIVE_WATCH = 1.8
_SENSITIVE_ANOMALY = 3.0

PHASE2_METRICS: tuple[str, ...] = (
    "revenue",
    "cost_of_sales",
    "gross_profit",
    "administrative_expenses",
    "finance_cost",
    "operating_profit",
    "profit_after_tax",
    "trade_receivables",
    "inventory",
    "cash_and_cash_equivalents",
    "current_assets",
    "current_liabilities",
    "short_term_borrowings",
    "long_term_borrowings",
    "operating_cash_flow",
)

_CONFIGS: dict[str, MetricDetectionConfig] = {
    "revenue": MetricDetectionConfig(
        "revenue",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
        interpretation_note="Revenue moves may be favorable or unfavorable depending on context; stats ≠ judgment.",
    ),
    "cost_of_sales": MetricDetectionConfig(
        "cost_of_sales",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
        interpretation_note="Cost rises often track revenue; unusual only relative to own history.",
    ),
    "gross_profit": MetricDetectionConfig(
        "gross_profit",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
    ),
    "administrative_expenses": MetricDetectionConfig(
        "administrative_expenses",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
    ),
    "finance_cost": MetricDetectionConfig(
        "finance_cost",
        "pct_change",
        "abs_change",
        _SENSITIVE_WATCH,
        _SENSITIVE_ANOMALY,
        interpretation_note="Unusual finance-cost moves may indicate financing pressure — statistical flag only.",
    ),
    "operating_profit": MetricDetectionConfig(
        "operating_profit",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
        interpretation_note="Negative levels are common; prefer abs_change when prior is negative.",
    ),
    "profit_after_tax": MetricDetectionConfig(
        "profit_after_tax",
        "pct_change",
        "abs_change",
        _DEFAULT_WATCH,
        _DEFAULT_ANOMALY,
        interpretation_note="Signed earnings can flip; negative-prior % not treated as ordinary positive-base %.",
    ),
    "trade_receivables": MetricDetectionConfig(
        "trade_receivables",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
        interpretation_note="Receivables growth may suggest collection pressure; does not prove unpaid bills.",
    ),
    "inventory": MetricDetectionConfig(
        "inventory",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
        interpretation_note="Inventory growth may suggest accumulation; does not prove unsold stock.",
    ),
    "cash_and_cash_equivalents": MetricDetectionConfig(
        "cash_and_cash_equivalents",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
    ),
    "current_assets": MetricDetectionConfig(
        "current_assets",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
    ),
    "current_liabilities": MetricDetectionConfig(
        "current_liabilities",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
    ),
    "short_term_borrowings": MetricDetectionConfig(
        "short_term_borrowings",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
        interpretation_note="Debt increases indicate greater obligations — not automatically adverse fraud.",
    ),
    "long_term_borrowings": MetricDetectionConfig(
        "long_term_borrowings",
        "pct_change",
        "abs_change",
        _VOLATILE_WATCH,
        _VOLATILE_ANOMALY,
        naturally_volatile=True,
    ),
    "operating_cash_flow": MetricDetectionConfig(
        "operating_cash_flow",
        "pct_change",
        "abs_change",
        2.2,
        _DEFAULT_ANOMALY,
        interpretation_note="OCF declines may indicate liquidity pressure; signed series often need abs_change.",
    ),
}


def get_metric_config(canonical_metric: str) -> MetricDetectionConfig:
    if canonical_metric not in _CONFIGS:
        raise KeyError(f"Unsupported Phase 2 metric: {canonical_metric}")
    return _CONFIGS[canonical_metric]


def config_payload() -> dict:
    return {
        "methodology_refs": [
            "Iglewicz & Hoaglin (1993) modified Z-score; outlier guideline |M|>3.5",
            "Company-specific historical baseline only (no peer pooling in Phase 2)",
            "No absolute |percentage_change| cutoff as anomaly rule",
        ],
        "metrics": {
            k: {
                "primary_feature": v.primary_feature,
                "fallback_feature": v.fallback_feature,
                "watch_modified_z": v.watch_modified_z,
                "anomaly_modified_z": v.anomaly_modified_z,
                "min_prior_for_eval": v.min_prior_for_eval,
                "min_prior_for_anomalous": v.min_prior_for_anomalous,
                "naturally_volatile": v.naturally_volatile,
                "interpretation_note": v.interpretation_note,
            }
            for k, v in _CONFIGS.items()
        },
    }
