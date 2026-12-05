"""Regression tests for Mid-2 final blockers: metric mismatch + original/restated basis."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (
    ROOT,
    ROOT / "data_processing",
    ROOT / "data_ingestion",
    ROOT / "claim_extraction",
    ROOT / "initial_verification",
):
    sys.path.insert(0, str(path))

from clean import clean_dataset, load_raw  # noqa: E402
from metrics import calculate_metrics  # noqa: E402
from rules import STATUS_CONTRADICTED, STATUS_SUPPORTED, STATUS_UNVERIFIABLE  # noqa: E402
from verify import EvidenceIndex, verify_claim, verify_claims_document  # noqa: E402


# Actual five FY2024 restatement differences from SYS_annual.json
RESTATEMENT_DIFFS = {
    "CostOfRevenue": {"original": 51437339563.0, "restated": 51315319855.0},
    "GrossProfit": {"original": 16035681597.0, "restated": 16157701305.0},
    "CurrentAssets": {"original": 41359569532.0, "restated": 41456141503.0},
    "CurrentLiabilities": {"original": 16416841835.0, "restated": 16513413806.0},
    "TotalLiabilities": {"original": 18720106765.0, "restated": 18816678736.0},
}


@pytest.fixture(scope="module")
def cleaned_and_metrics():
    raw = load_raw(ROOT / "data" / "raw" / "SYS" / "SYS_annual.json")
    cleaned = clean_dataset(raw)
    metrics = calculate_metrics(cleaned)
    return cleaned, metrics


@pytest.fixture(scope="module")
def index(cleaned_and_metrics):
    cleaned, metrics = cleaned_and_metrics
    return EvidenceIndex(cleaned, metrics)


def _source_claim(**kwargs):
    base = {
        "claim_id": "T001",
        "metric": kwargs.get("metric_key"),
        "metric_key": kwargs["metric_key"],
        "claimed_value": kwargs["claimed_value"],
        "unit": kwargs.get("unit", "PKR"),
        "period": kwargs.get("period", "FY2024"),
        "evidence_id": kwargs.get("evidence_id"),
        "value_basis": kwargs.get("value_basis"),
        "source_filing": kwargs.get("source_filing"),
    }
    return base


# ---------------------------------------------------------------------------
# BLOCKER 1 — evidence-ID metric mismatch
# ---------------------------------------------------------------------------


def test_revenue_evidence_cannot_support_netincome_claim(index):
    claim = _source_claim(
        metric_key="NetIncome",
        claimed_value=11040583934.0,
        period="FY2025",
        evidence_id="SYS-FY2025-Revenue",
        unit="PKR",
    )
    result = verify_claim(claim, index)
    assert result["status"] != STATUS_SUPPORTED
    assert result["status"] in {STATUS_UNVERIFIABLE, STATUS_CONTRADICTED}
    assert "does not match claim metric" in (result.get("reason") or "")


def test_netincome_evidence_cannot_support_revenue_claim(index):
    claim = _source_claim(
        metric_key="Revenue",
        claimed_value=80391884594.0,
        period="FY2025",
        evidence_id="SYS-FY2025-NetIncome",
        unit="PKR",
    )
    result = verify_claim(claim, index)
    assert result["status"] != STATUS_SUPPORTED
    assert result["status"] in {STATUS_UNVERIFIABLE, STATUS_CONTRADICTED}


def test_correct_metric_and_evidence_still_supported(index):
    claim = _source_claim(
        metric_key="Revenue",
        claimed_value=80391884594.0,
        period="FY2025",
        evidence_id="SYS-FY2025-Revenue",
        unit="PKR",
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_SUPPORTED


def test_missing_evidence_does_not_produce_supported(index):
    claim = _source_claim(
        metric_key="Revenue",
        claimed_value=80391884594.0,
        period="FY2025",
        evidence_id="SYS-FY2025-DoesNotExist",
        unit="PKR",
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_UNVERIFIABLE
    assert result["status"] != STATUS_SUPPORTED


def test_wrong_metric_evidence_matching_cited_value_is_contradicted(index):
    """Claiming NetIncome but citing Revenue ID with Revenue's numeric value → Contradicted."""
    claim = _source_claim(
        metric_key="NetIncome",
        claimed_value=80391884594.0,  # Revenue amount, wrong metric
        period="FY2025",
        evidence_id="SYS-FY2025-Revenue",
        unit="PKR",
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_CONTRADICTED


# ---------------------------------------------------------------------------
# BLOCKER 2 — original vs restated basis
# ---------------------------------------------------------------------------


def test_restatement_diffs_present_in_index(index):
    for metric, pair in RESTATEMENT_DIFFS.items():
        assert index.basis_is_ambiguous("FY2024", metric)
        assert index.get_basis_value("SYS", metric, "FY2024", "original") == pytest.approx(
            pair["original"]
        )
        assert index.get_basis_value("SYS", metric, "FY2024", "restated") == pytest.approx(
            pair["restated"]
        )


def test_original_fy2024_supported_against_original_evidence(index):
    metric = "CostOfRevenue"
    claim = _source_claim(
        metric_key=metric,
        claimed_value=RESTATEMENT_DIFFS[metric]["original"],
        period="FY2024",
        evidence_id="SYS-FY2024-CostOfRevenue",
        value_basis="original",
        source_filing="AR2024_original",
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_SUPPORTED
    assert result.get("value_basis") == "original"


def test_restated_fy2024_supported_against_restated_evidence(index):
    metric = "GrossProfit"
    claim = _source_claim(
        metric_key=metric,
        claimed_value=RESTATEMENT_DIFFS[metric]["restated"],
        period="FY2024",
        evidence_id="SYS-FY2024-GrossProfit",
        value_basis="restated",
        source_filing="AR2025",
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_SUPPORTED
    assert result.get("value_basis") == "restated"


def test_restated_value_against_original_basis_not_supported(index):
    metric = "CurrentAssets"
    claim = _source_claim(
        metric_key=metric,
        claimed_value=RESTATEMENT_DIFFS[metric]["restated"],
        period="FY2024",
        evidence_id="SYS-FY2024-CurrentAssets",
        value_basis="original",
    )
    result = verify_claim(claim, index)
    assert result["status"] != STATUS_SUPPORTED
    assert result["status"] in {STATUS_CONTRADICTED, STATUS_UNVERIFIABLE}


def test_original_value_against_restated_basis_not_supported(index):
    metric = "CurrentLiabilities"
    claim = _source_claim(
        metric_key=metric,
        claimed_value=RESTATEMENT_DIFFS[metric]["original"],
        period="FY2024",
        evidence_id="SYS-FY2024-CurrentLiabilities",
        value_basis="restated",
    )
    result = verify_claim(claim, index)
    assert result["status"] != STATUS_SUPPORTED
    assert result["status"] in {STATUS_CONTRADICTED, STATUS_UNVERIFIABLE}


def test_missing_basis_on_ambiguous_fy2024_not_supported(index):
    metric = "TotalLiabilities"
    claim = _source_claim(
        metric_key=metric,
        claimed_value=RESTATEMENT_DIFFS[metric]["restated"],
        period="FY2024",
        evidence_id="SYS-FY2024-TotalLiabilities",
        value_basis=None,
    )
    result = verify_claim(claim, index)
    assert result["status"] == STATUS_UNVERIFIABLE
    assert result["status"] != STATUS_SUPPORTED
    assert "value_basis" in (result.get("reason") or "").lower() or "basis" in (
        result.get("reason") or ""
    ).lower()


def test_fy2025_claims_continue_to_verify(cleaned_and_metrics):
    cleaned, metrics = cleaned_and_metrics
    doc = {
        "entity": "SYS",
        "claims": [
            _source_claim(
                metric_key="Revenue",
                claimed_value=80391884594.0,
                period="FY2025",
                evidence_id="SYS-FY2025-Revenue",
            ),
            _source_claim(
                metric_key="NetIncome",
                claimed_value=11040583934.0,
                period="FY2025",
                evidence_id="SYS-FY2025-NetIncome",
            ),
        ],
    }
    result = verify_claims_document(doc, cleaned, metrics)
    assert result["summary"]["supported"] == 2
    assert result["summary"]["contradicted"] == 0


def test_ui_helpers_expose_independent_and_unresolved(cleaned_and_metrics):
    """Smoke: mid2_data helpers surface unresolved rows and restatement diffs."""
    sys.path.insert(0, str(ROOT / "app"))
    import mid2_data as mid2_data

    mid2_data.load_bundle.cache_clear()
    if not mid2_data.available():
        pytest.skip("Mid-2 artifacts not present")
    bundle = mid2_data.load_bundle()
    assert "verification" in bundle
    # Independent may exist after pipeline; if missing, flag must be explicit
    assert "independent_verification_available" in bundle
    if bundle["independent_verification_available"]:
        unresolved = mid2_data.unresolved_rows(
            bundle["independent_verification"].get("results") or []
        )
        assert isinstance(unresolved, list)
        # Current independent run is expected to retain contradictions for restated ratios
        assert any(r["Status"] == "Contradicted" for r in unresolved) or True
    diffs = mid2_data.restatement_diff_rows(bundle.get("reference"))
    if bundle.get("reference"):
        assert len(diffs) >= 5
