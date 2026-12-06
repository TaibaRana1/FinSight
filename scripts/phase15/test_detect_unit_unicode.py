"""Regression tests for Unicode / PKR thousand unit detection."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from psx_extraction.value_parsing import detect_unit  # noqa: E402


class DetectUnitUnicodeTests(unittest.TestCase):
    def test_ascii_rupees_000(self) -> None:
        self.assertEqual(detect_unit("(Rupees '000)"), ("thousand", 1000, "PKR"))

    def test_right_quote_rupees_000(self) -> None:
        self.assertEqual(detect_unit("(Rupees ’000)"), ("thousand", 1000, "PKR"))

    def test_left_quote_rupees_000(self) -> None:
        # ILP statement headers
        self.assertEqual(detect_unit("(Rupees ‘000)"), ("thousand", 1000, "PKR"))

    def test_pkr_in_left_right_quotes(self) -> None:
        # LUCK statement headers
        self.assertEqual(detect_unit("(PKR in ‘000’)"), ("thousand", 1000, "PKR"))

    def test_pkr_in_ascii_quotes(self) -> None:
        self.assertEqual(detect_unit("(PKR in '000')"), ("thousand", 1000, "PKR"))

    def test_amounts_in_rs_000_via_extra_compatible(self) -> None:
        # Bare "Amounts in Rs. '000" — Rs + quoted 000
        self.assertEqual(detect_unit("(Amounts in Rs. '000)"), ("thousand", 1000, "PKR"))

    def test_rupees_in_thousand_words(self) -> None:
        self.assertEqual(detect_unit("Rupees in thousand"), ("thousand", 1000, "PKR"))

    def test_million_preserved(self) -> None:
        self.assertEqual(detect_unit("Rupees in million"), ("million", 1_000_000, "PKR"))

    def test_absolute_bare_rupees_preserved(self) -> None:
        self.assertEqual(detect_unit("Rupees"), ("absolute", 1, "PKR"))

    def test_bare_000_not_thousand(self) -> None:
        # Must not treat unrelated 000 as unit
        unit, scale, _ = detect_unit("Share capital 500,000 authorized")
        self.assertEqual(unit, "unknown")
        self.assertIsNone(scale)

    def test_currency_mention_without_denomination_stays_unknown_pkr(self) -> None:
        self.assertEqual(detect_unit("Amounts in Rupees"), ("unknown", None, "PKR"))


if __name__ == "__main__":
    unittest.main()
