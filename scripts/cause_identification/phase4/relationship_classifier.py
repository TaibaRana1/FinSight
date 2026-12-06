"""Classify cross-statement relationships without claiming causation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .relationship_analyzer import YearPairAssessment, persistence_count
from .relationship_registry import RelationshipSpec

CLASS_DIRECT = "DIRECT_MATHEMATICAL"
CLASS_STRONG = "STRONG_ASSOCIATION"
CLASS_MODERATE = "MODERATE_ASSOCIATION"
CLASS_TEMPORAL = "TEMPORAL_ASSOCIATION"
CLASS_POSSIBLE = "POSSIBLE_EXPLANATION"
CLASS_UNSUPPORTED = "UNSUPPORTED"
CLASS_INSUFFICIENT = "INSUFFICIENT_HISTORY"


@dataclass
class ClassificationOutcome:
    classification: str
    evidence_strength: str
    interpretation: str
    persistence_indicator: int
    historical_support_count: int
    historical_observation_count: int
    method: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.classification,
            "evidence_strength": self.evidence_strength,
            "interpretation": self.interpretation,
            "persistence_indicator": self.persistence_indicator,
            "historical_support_count": self.historical_support_count,
            "historical_observation_count": self.historical_observation_count,
            "method": self.method,
            "reason": self.reason,
        }


def classify_relationship(
    spec: RelationshipSpec,
    *,
    current: YearPairAssessment,
    history_including_current: list[YearPairAssessment],
    phase3_direct_link: bool = False,
) -> ClassificationOutcome:
    """Apply documented criteria.

    Criteria (no arbitrary % confidence scores):
    - DIRECT_MATHEMATICAL: only if Phase 3 established a complete identity linking the pair
      (cross-statement Phase 4 pairs are generally not complete identities).
    - INSUFFICIENT_HISTORY: fewer than 1 evaluable overlapping year, or current undefined.
    - UNSUPPORTED: current year contradicts hypothesis.
    - STRONG_ASSOCIATION: current supports; ≥3 historical years (incl. current) support;
      support rate among evaluable history ≥ 2/3; persistence ≥ 2.
    - MODERATE_ASSOCIATION: current supports; ≥2 evaluable years; support rate ≥ 1/2.
    - TEMPORAL_ASSOCIATION: current supports; history too thin or mixed for association.
    - POSSIBLE_EXPLANATION: current weakly supportive edge cases / single-year only with caveats.
    """
    method = f"directional_{spec.support_mode}"
    evaluable = [h for h in history_including_current if h.supports_hypothesis is not None]
    n = len(evaluable)
    support = sum(1 for h in evaluable if h.supports_hypothesis is True)
    persist = persistence_count(history_including_current)

    if phase3_direct_link:
        return ClassificationOutcome(
            CLASS_DIRECT,
            "identity_backed",
            spec.acceptable_interpretation,
            persist,
            support,
            n,
            method + "+phase3_identity",
            "Phase 3 DIRECT_MATHEMATICAL identity links these metrics.",
        )

    if n == 0 or current.supports_hypothesis is None:
        return ClassificationOutcome(
            CLASS_INSUFFICIENT,
            "none",
            "Insufficient compatible observations to evaluate this relationship.",
            persist,
            support,
            n,
            method,
            "No evaluable directional year-pairs for this company/relationship.",
        )

    if current.supports_hypothesis is False:
        return ClassificationOutcome(
            CLASS_UNSUPPORTED,
            "contradicted",
            (
                f"Observed pattern ({current.pattern_label}) does not support the hypothesized "
                f"relationship. {current.detail}"
            ),
            persist,
            support,
            n,
            method,
            "Current-year directions contradict the registered hypothesis.",
        )

    # current supports
    rate = support / n if n else 0.0
    if n >= 3 and rate >= (2 / 3) and persist >= 2:
        return ClassificationOutcome(
            CLASS_STRONG,
            "strong_historical",
            spec.acceptable_interpretation,
            persist,
            support,
            n,
            method,
            (
                f"Current year supports hypothesis; {support}/{n} evaluable years support; "
                f"persistence={persist}."
            ),
        )
    if n >= 2 and rate >= 0.5:
        return ClassificationOutcome(
            CLASS_MODERATE,
            "moderate_historical",
            spec.acceptable_interpretation,
            persist,
            support,
            n,
            method,
            f"Current year supports hypothesis; {support}/{n} evaluable years support.",
        )
    if n >= 2:
        return ClassificationOutcome(
            CLASS_TEMPORAL,
            "temporal_only",
            spec.acceptable_interpretation,
            persist,
            support,
            n,
            method,
            (
                f"Current year is temporally consistent, but historical support is limited "
                f"({support}/{n})."
            ),
        )
    # n == 1
    return ClassificationOutcome(
        CLASS_POSSIBLE,
        "single_period",
        spec.acceptable_interpretation + " Additional periods are needed to strengthen this reading.",
        persist,
        support,
        n,
        method,
        "Only one evaluable overlapping year supports a possible explanation.",
    )
