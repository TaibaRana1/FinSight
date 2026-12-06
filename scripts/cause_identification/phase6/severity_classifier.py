"""Documented severity rules — assigned only when defensible."""

from __future__ import annotations

from .impact_categories import (
    ADVERSE_CATEGORIES,
    RELIEF_CATEGORIES,
    SEVERITY_ELEVATED,
    SEVERITY_LIMITED,
    SEVERITY_MODERATE,
    SEVERITY_NOT_ASSIGNED,
)

STRONG_EXPLANATIONS = frozenset(
    {
        "MATHEMATICALLY_SUPPORTED",
        "PARTIALLY_SUPPORTED",
        "ASSOCIATION_SUPPORTED",
    }
)
WEAK_EXPLANATIONS = frozenset({"POSSIBLE_EXPLANATION", "UNRESOLVED"})
INSUFFICIENT_EXPLANATIONS = frozenset({"INSUFFICIENT_EVIDENCE"})


def assign_severity(
    *,
    anomaly_classification: str,
    explanation_classification: str,
    impact_category: str,
    has_conflict: bool,
) -> tuple[str, str]:
    """Return (severity, rule_reason).

    Documented thresholds:
    - NOT_ASSIGNED: insufficient evidence category/outcome, or no applicable rule
    - ELEVATED: Phase2 ANOMALOUS + adverse category + strong Phase5 class + no conflict
    - MODERATE: Phase2 WATCH + adverse + strong class; OR ANOMALOUS + adverse + POSSIBLE;
      OR ANOMALOUS + adverse + strong with conflict
    - LIMITED: relief categories; OR adverse with UNRESOLVED; OR WATCH + POSSIBLE
    """
    if impact_category in {"INSUFFICIENT_EVIDENCE", "NO_APPLICABLE_IMPACT_RULE"}:
        return (
            SEVERITY_NOT_ASSIGNED,
            "Severity withheld: insufficient evidence or no applicable impact rule.",
        )

    if explanation_classification in INSUFFICIENT_EXPLANATIONS:
        return (
            SEVERITY_NOT_ASSIGNED,
            "Severity withheld: Phase 5 explanation classified INSUFFICIENT_EVIDENCE.",
        )

    adverse = impact_category in ADVERSE_CATEGORIES
    relief = impact_category in RELIEF_CATEGORIES
    a_class = anomaly_classification
    e_class = explanation_classification

    if relief:
        return (
            SEVERITY_LIMITED,
            "Relief/improving implication — severity capped at LIMITED (not distress).",
        )

    if not adverse:
        return SEVERITY_NOT_ASSIGNED, "Non-adverse category without severity mapping."

    if a_class == "ANOMALOUS" and e_class in STRONG_EXPLANATIONS and not has_conflict:
        return (
            SEVERITY_ELEVATED,
            "ANOMALOUS + adverse impact + strong/partial/association Phase 5 support, no conflict.",
        )

    if a_class == "ANOMALOUS" and e_class in STRONG_EXPLANATIONS and has_conflict:
        return (
            SEVERITY_MODERATE,
            "ANOMALOUS + adverse impact + strong Phase 5 support, but conflicting evidence present.",
        )

    if a_class == "WATCH" and e_class in STRONG_EXPLANATIONS:
        return (
            SEVERITY_MODERATE,
            "WATCH + adverse impact + strong/partial/association Phase 5 support.",
        )

    if a_class == "ANOMALOUS" and e_class in WEAK_EXPLANATIONS:
        return (
            SEVERITY_MODERATE,
            "ANOMALOUS + adverse impact with only possible/unresolved Phase 5 support.",
        )

    if a_class == "WATCH" and e_class in WEAK_EXPLANATIONS:
        return (
            SEVERITY_LIMITED,
            "WATCH + adverse impact with only possible/unresolved Phase 5 support.",
        )

    return (
        SEVERITY_LIMITED,
        "Default limited severity for adverse impact without stronger threshold match.",
    )
