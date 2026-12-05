"""Regression tests for audited PDF statement extraction (AR2024 / AR2025)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_ingestion.pdf_statements import (  # noqa: E402
    REQUIRED_FIELDS,
    _load_curated_values,
    _page_kind,
    extract_statements_from_pdf,
)

REPORTS = ROOT / "data" / "reports"
AR2024 = REPORTS / "Annual Report- 2024 - Systems Limited.pdf"
AR2025 = REPORTS / "Systems Limited-Annual Report 2025.pdf"


@pytest.mark.skipif(not AR2024.exists(), reason="AR2024 PDF missing")
def test_ar2024_extracts_all_required_fields_from_audited_pages():
    curated = _load_curated_values(prefer_ar2024_originals=True)
    result = extract_statements_from_pdf(AR2024)
    assert result["pages_used"]["pl"] == [181]
    assert result["pages_used"]["sofp"] == [180]
    assert result["missing_fields"] == []
    for metric in REQUIRED_FIELDS:
        field = result["fields"][metric]
        expected = curated[("FY2024", metric)]
        assert field["value"] is not None, metric
        assert abs(field["value"] - expected) / abs(expected) <= 0.005, (
            metric,
            field["value"],
            expected,
            field.get("review_reasons"),
        )
        assert field["needs_review"] is False
        assert field["confidence"] == "high"


@pytest.mark.skipif(not AR2025.exists(), reason="AR2025 PDF missing")
def test_ar2025_extracts_all_required_fields_from_audited_pages():
    curated = _load_curated_values(prefer_ar2024_originals=False)
    result = extract_statements_from_pdf(AR2025)
    assert result["pages_used"]["pl"] == [199]
    assert result["pages_used"]["sofp"] == [198]
    assert result["missing_fields"] == []
    for metric in REQUIRED_FIELDS:
        field = result["fields"][metric]
        expected = curated[("FY2025", metric)]
        assert field["value"] is not None, metric
        assert abs(field["value"] - expected) / abs(expected) <= 0.005, (
            metric,
            field["value"],
            expected,
            field.get("review_reasons"),
        )
        assert field["needs_review"] is False
        assert field["confidence"] == "high"


@pytest.mark.skipif(not AR2024.exists() or not AR2025.exists(), reason="PDFs missing")
def test_netincome_not_confused_with_revenue_regression():
    """Known failure: extractor previously kept Revenue 67,473,021,160 as NetIncome."""
    bogus_revenue_as_profit = 67_473_021_160.0
    for path, period, prefer_orig in (
        (AR2024, "FY2024", True),
        (AR2025, "FY2025", False),
    ):
        curated = _load_curated_values(prefer_ar2024_originals=prefer_orig)
        result = extract_statements_from_pdf(path)
        net = result["fields"]["NetIncome"]["value"]
        assert net != bogus_revenue_as_profit
        expected = curated[(period, "NetIncome")]
        assert abs(net - expected) / abs(expected) <= 0.005


def test_dupont_pages_are_analytical_not_audited():
    sample = (
        "Dupont Analysis Total assets Equity Equity multiplier ROE "
        "CONSOLIDATED STATEMENT OF PROFIT OR LOSS Revenue Cost of revenue"
    )
    assert _page_kind(sample) == "analytical"


def test_mismatch_sets_needs_review_not_high_confidence():
    curated = {("FY2025", "Revenue"): 1.0}
    # Use a tiny synthetic path by monkeypatching would be heavier; instead unit-check helper.
    from data_ingestion.pdf_statements import _apply_curated_confidence

    fields = {
        "Revenue": {
            "value": 999.0,
            "confidence": "high",
            "needs_review": False,
            "review_reasons": [],
        }
    }
    _apply_curated_confidence(fields, period="FY2025", curated=curated)
    assert fields["Revenue"]["needs_review"] is True
    assert fields["Revenue"]["confidence"] != "high"
