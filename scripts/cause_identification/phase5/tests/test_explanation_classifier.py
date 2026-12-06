"""Unit tests for explanation classification rules."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase5.explanation_classifier import (  # noqa: E402
    CLASS_ASSOC,
    CLASS_INSUFFICIENT,
    CLASS_MATH,
    CLASS_PARTIAL,
    CLASS_POSSIBLE,
    CLASS_UNRESOLVED,
    classify_explanation,
)


class TestExplanationClassifier(unittest.TestCase):
    def test_direct_mathematical(self) -> None:
        r = classify_explanation(
            phase3_class="DIRECT_MATHEMATICAL",
            supportive_relationships=[],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_MATH)

    def test_partial_mathematical(self) -> None:
        r = classify_explanation(
            phase3_class="PARTIAL_MATHEMATICAL",
            supportive_relationships=[],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_PARTIAL)

    def test_strong_association(self) -> None:
        r = classify_explanation(
            phase3_class="ASSOCIATIVE_ONLY",
            supportive_relationships=[{"classification": "STRONG_ASSOCIATION"}],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_ASSOC)

    def test_moderate_association(self) -> None:
        r = classify_explanation(
            phase3_class="NOT_SUPPORTED",
            supportive_relationships=[{"classification": "MODERATE_ASSOCIATION"}],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_ASSOC)

    def test_temporal_association(self) -> None:
        r = classify_explanation(
            phase3_class="ASSOCIATIVE_ONLY",
            supportive_relationships=[{"classification": "TEMPORAL_ASSOCIATION"}],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_POSSIBLE)

    def test_possible_explanation(self) -> None:
        r = classify_explanation(
            phase3_class="ASSOCIATIVE_ONLY",
            supportive_relationships=[{"classification": "POSSIBLE_EXPLANATION"}],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_POSSIBLE)

    def test_unsupported_relationship(self) -> None:
        r = classify_explanation(
            phase3_class="NOT_SUPPORTED",
            supportive_relationships=[],
            unsupported_relationships=[{"classification": "UNSUPPORTED"}],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_UNRESOLVED)

    def test_insufficient_data(self) -> None:
        r = classify_explanation(
            phase3_class="INSUFFICIENT_DATA",
            supportive_relationships=[],
            unsupported_relationships=[],
            has_conflict=False,
        )
        self.assertEqual(r.classification, CLASS_INSUFFICIENT)

    def test_conflict_with_strong(self) -> None:
        r = classify_explanation(
            phase3_class="ASSOCIATIVE_ONLY",
            supportive_relationships=[{"classification": "STRONG_ASSOCIATION"}],
            unsupported_relationships=[{"classification": "UNSUPPORTED"}],
            has_conflict=True,
        )
        self.assertEqual(r.classification, CLASS_PARTIAL)

    def test_direct_with_conflict_downgrades(self) -> None:
        r = classify_explanation(
            phase3_class="DIRECT_MATHEMATICAL",
            supportive_relationships=[],
            unsupported_relationships=[{"classification": "UNSUPPORTED"}],
            has_conflict=True,
        )
        self.assertEqual(r.classification, CLASS_PARTIAL)


if __name__ == "__main__":
    unittest.main()
