"""Classify assembled explanations from Phase 2–4 evidence (no confidence %)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


CLASS_MATH = "MATHEMATICALLY_SUPPORTED"
CLASS_PARTIAL = "PARTIALLY_SUPPORTED"
CLASS_ASSOC = "ASSOCIATION_SUPPORTED"
CLASS_POSSIBLE = "POSSIBLE_EXPLANATION"
CLASS_UNRESOLVED = "UNRESOLVED"
CLASS_INSUFFICIENT = "INSUFFICIENT_EVIDENCE"

SUPPORTIVE_P4 = frozenset(
    {"STRONG_ASSOCIATION", "MODERATE_ASSOCIATION", "TEMPORAL_ASSOCIATION", "POSSIBLE_EXPLANATION"}
)
STRONG_P4 = frozenset({"STRONG_ASSOCIATION", "MODERATE_ASSOCIATION"})


@dataclass
class ExplanationClassResult:
    classification: str
    evidence_strength: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.classification,
            "evidence_strength": self.evidence_strength,
            "reason": self.reason,
        }


def classify_explanation(
    *,
    phase3_class: str | None,
    supportive_relationships: list[dict[str, Any]],
    unsupported_relationships: list[dict[str, Any]],
    has_conflict: bool,
) -> ExplanationClassResult:
    """Documented rules:

    MATHEMATICALLY_SUPPORTED — Phase 3 DIRECT_MATHEMATICAL (reconciled identity).
    PARTIALLY_SUPPORTED — Phase 3 PARTIAL_MATHEMATICAL, or DIRECT absent but
      PARTIAL evidence plus supportive Phase 4 context.
    ASSOCIATION_SUPPORTED — no math bridge; Phase 4 STRONG or MODERATE present.
    POSSIBLE_EXPLANATION — Phase 4 TEMPORAL/POSSIBLE or Phase 3 ASSOCIATIVE_ONLY
      without stronger evidence.
    UNRESOLVED — Phase 3 NOT_SUPPORTED / only UNSUPPORTED Phase 4 / conflicts dominate.
    INSUFFICIENT_EVIDENCE — Phase 3 INSUFFICIENT_DATA or no usable Phase 3/4 evidence.
    """
    p3 = phase3_class or "MISSING"

    if p3 == "INSUFFICIENT_DATA":
        return ExplanationClassResult(
            CLASS_INSUFFICIENT,
            "none",
            "Phase 3 reported INSUFFICIENT_DATA for the anomaly metric.",
        )

    if p3 == "DIRECT_MATHEMATICAL":
        strength = "mathematical"
        if has_conflict:
            return ExplanationClassResult(
                CLASS_PARTIAL,
                "mathematical_with_conflict",
                "Direct identity exists but contradictory cross-statement signals were also observed.",
            )
        return ExplanationClassResult(
            CLASS_MATH,
            strength,
            "Phase 3 DIRECT_MATHEMATICAL reconciled contribution supports the explanation.",
        )

    if p3 == "PARTIAL_MATHEMATICAL":
        return ExplanationClassResult(
            CLASS_PARTIAL,
            "partial_mathematical",
            "Phase 3 PARTIAL_MATHEMATICAL bridge is incomplete by design.",
        )

    strong = [r for r in supportive_relationships if r.get("classification") in STRONG_P4]
    weak = [
        r
        for r in supportive_relationships
        if r.get("classification") in {"TEMPORAL_ASSOCIATION", "POSSIBLE_EXPLANATION"}
    ]

    if strong and not has_conflict:
        return ExplanationClassResult(
            CLASS_ASSOC,
            "association",
            "Phase 4 STRONG/MODERATE association(s) provide contextual support without mathematical causation.",
        )

    if strong and has_conflict:
        return ExplanationClassResult(
            CLASS_PARTIAL,
            "association_with_conflict",
            "Supportive associations exist alongside contradictory relationship signals.",
        )

    if p3 == "ASSOCIATIVE_ONLY" or weak:
        return ExplanationClassResult(
            CLASS_POSSIBLE,
            "limited",
            "Only associative/temporal/possible evidence is available; not a mathematical cause.",
        )

    if p3 in {"NOT_SUPPORTED", "MISSING"} and not supportive_relationships:
        if unsupported_relationships:
            return ExplanationClassResult(
                CLASS_UNRESOLVED,
                "contradicted_or_absent",
                "No supportive contribution or association; related Phase 4 evaluations are unsupported or absent.",
            )
        return ExplanationClassResult(
            CLASS_INSUFFICIENT,
            "none",
            "No Phase 3/4 supportive evidence linked to this anomaly.",
        )

    if has_conflict:
        return ExplanationClassResult(
            CLASS_UNRESOLVED,
            "conflicted",
            "Conflicting financial signals prevent a defensible single explanation.",
        )

    return ExplanationClassResult(
        CLASS_UNRESOLVED,
        "unresolved",
        "Available evidence does not establish a defensible explanation.",
    )
