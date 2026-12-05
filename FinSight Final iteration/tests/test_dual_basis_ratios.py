"""Dual-basis FY2024 ratio calculation and verification regressions."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (
    ROOT,
    ROOT / "data_processing",
    ROOT / "data_ingestion",
    ROOT / "initial_verification",
):
    sys.path.insert(0, str(path))

from clean import clean_dataset, load_raw  # noqa: E402
from metrics import (  # noqa: E402
    calculate_metrics,
    compute_dual_basis_fy2024_ratios,
    current_ratio,
    debt_to_equity,
    fy2024_basis_field_values,
    gross_profit_margin,
)
from rules import STATUS_CONTRADICTED, STATUS_SUPPORTED, STATUS_UNVERIFIABLE  # noqa: E402
from verify import EvidenceIndex, verify_claim  # noqa: E402
from data_ingestion.reference_store import build_independent_reference  # noqa: E402
from independent import reference_as_evidence_stores, load_reference  # noqa: E402

RATIOS = ("DebtToEquity", "CurrentRatio", "GrossProfitMargin")


@pytest.fixture(scope="module")
def cleaned_metrics():
    raw = load_raw(ROOT / "data" / "raw" / "SYS" / "SYS_annual.json")
    cleaned = clean_dataset(raw)
    metrics = calculate_metrics(cleaned)
    return cleaned, metrics


@pytest.fixture(scope="module")
def gen_index(cleaned_metrics):
    cleaned, metrics = cleaned_metrics
    return EvidenceIndex(cleaned, metrics)


@pytest.fixture(scope="module")
def ref_index(cleaned_metrics):
    cleaned, _ = cleaned_metrics
    # Ensure reference is rebuilt from current cleaned/raw
    build_independent_reference()
    reference = load_reference()
    ref_cleaned, ref_metrics = reference_as_evidence_stores(reference)
    return EvidenceIndex(ref_cleaned, ref_metrics), reference


def _expected_from_inputs(metric: str, vals: dict[str, float]) -> float:
    if metric == "GrossProfitMargin":
        return gross_profit_margin(vals["GrossProfit"], vals["Revenue"])
    if metric == "DebtToEquity":
        return debt_to_equity(vals["TotalLiabilities"], vals["TotalEquity"])
    if metric == "CurrentRatio":
        return current_ratio(vals["CurrentAssets"], vals["CurrentLiabilities"])
    raise AssertionError(metric)


def test_dual_basis_calculations_match_inputs(cleaned_metrics):
    cleaned, metrics = cleaned_metrics
    bases = fy2024_basis_field_values(cleaned)
    dual = metrics["dual_basis_fy2024_ratios"]
    recomputed = compute_dual_basis_fy2024_ratios(cleaned)

    for basis in ("original", "restated"):
        for metric in RATIOS:
            variant = dual[basis][metric]
            assert variant.get("available") is not False
            assert variant.get("value_basis") == basis
            assert variant.get("formula")
            assert variant.get("input_values")
            expected = _expected_from_inputs(metric, variant["input_values"])
            assert variant["value"] == pytest.approx(expected)
            assert recomputed[basis][metric]["value"] == pytest.approx(variant["value"])
            # Inputs must come from the matching basis field set
            for field, value in variant["input_values"].items():
                assert value == pytest.approx(bases[basis][field])


def test_original_and_restated_ratios_are_independent(cleaned_metrics):
    _, metrics = cleaned_metrics
    dual = metrics["dual_basis_fy2024_ratios"]
    for metric in RATIOS:
        o = dual["original"][metric]["value"]
        r = dual["restated"][metric]["value"]
        assert o != pytest.approx(r, abs=1e-12)
        assert dual["original"][metric]["input_values"] != dual["restated"][metric]["input_values"]


def test_generation_primary_fy2024_ratios_are_restated(cleaned_metrics):
    _, metrics = cleaned_metrics
    for metric in RATIOS:
        primary = metrics["metrics_by_period"]["FY2024"][metric]
        assert primary.get("value_basis") == "restated"
        assert "by_basis" in primary
        assert primary["value"] == pytest.approx(primary["by_basis"]["restated"]["value"])


def test_reference_primary_fy2024_ratios_are_original(ref_index):
    _, reference = ref_index
    for metric in RATIOS:
        primary = reference["metrics_by_period"]["FY2024"][metric]
        assert primary.get("value_basis") == "original"
        assert primary["value"] == pytest.approx(
            reference["dual_basis_fy2024_ratios"]["original"][metric]["value"]
        )


@pytest.mark.parametrize("metric", RATIOS)
def test_original_claim_supported_only_on_original(gen_index, ref_index, metric):
    ref_idx, reference = ref_index
    original_val = reference["dual_basis_fy2024_ratios"]["original"][metric]["rounded"]
    unit = "%" if metric == "GrossProfitMargin" else "x"
    claim = {
        "claim_id": "T-ORIG",
        "metric": metric,
        "metric_key": metric,
        "claimed_value": original_val,
        "unit": unit,
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": "original",
    }
    assert verify_claim(claim, gen_index)["status"] == STATUS_SUPPORTED
    assert verify_claim(claim, ref_idx)["status"] == STATUS_SUPPORTED


@pytest.mark.parametrize("metric", RATIOS)
def test_restated_claim_supported_only_on_restated(gen_index, ref_index, metric):
    ref_idx, reference = ref_index
    restated_val = reference["dual_basis_fy2024_ratios"]["restated"][metric]["rounded"]
    unit = "%" if metric == "GrossProfitMargin" else "x"
    claim = {
        "claim_id": "T-REST",
        "metric": metric,
        "metric_key": metric,
        "claimed_value": restated_val,
        "unit": unit,
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": "restated",
    }
    assert verify_claim(claim, gen_index)["status"] == STATUS_SUPPORTED
    assert verify_claim(claim, ref_idx)["status"] == STATUS_SUPPORTED


@pytest.mark.parametrize("metric", RATIOS)
def test_cross_basis_cannot_be_supported(gen_index, ref_index, metric):
    ref_idx, reference = ref_index
    dual = reference["dual_basis_fy2024_ratios"]
    unit = "%" if metric == "GrossProfitMargin" else "x"

    # Restated number claimed as original
    claim_a = {
        "claim_id": "T-X1",
        "metric_key": metric,
        "metric": metric,
        "claimed_value": dual["restated"][metric]["rounded"],
        "unit": unit,
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": "original",
    }
    # Original number claimed as restated
    claim_b = {
        "claim_id": "T-X2",
        "metric_key": metric,
        "metric": metric,
        "claimed_value": dual["original"][metric]["rounded"],
        "unit": unit,
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": "restated",
    }
    for claim in (claim_a, claim_b):
        for index in (gen_index, ref_idx):
            status = verify_claim(claim, index)["status"]
            assert status != STATUS_SUPPORTED, (metric, claim["claim_id"], status)


@pytest.mark.parametrize("metric", RATIOS)
def test_incorrect_value_matching_basis_is_contradicted(gen_index, metric):
    unit = "%" if metric == "GrossProfitMargin" else "x"
    claim = {
        "claim_id": "T-BAD",
        "metric_key": metric,
        "metric": metric,
        "claimed_value": 99.99,
        "unit": unit,
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": "restated",
    }
    assert verify_claim(claim, gen_index)["status"] == STATUS_CONTRADICTED


@pytest.mark.parametrize("metric", RATIOS)
def test_missing_basis_is_unverifiable(gen_index, metric):
    claim = {
        "claim_id": "T-AMB",
        "metric_key": metric,
        "metric": metric,
        "claimed_value": 0.49 if metric == "DebtToEquity" else (2.51 if metric == "CurrentRatio" else 23.95),
        "unit": "%" if metric == "GrossProfitMargin" else "x",
        "period": "FY2024",
        "evidence_id": f"SYS-FY2024-{metric}",
        "value_basis": None,
    }
    result = verify_claim(claim, gen_index)
    assert result["status"] == STATUS_UNVERIFIABLE
    assert result["status"] != STATUS_SUPPORTED


def test_fy2025_ratios_still_verify(gen_index, cleaned_metrics):
    _, metrics = cleaned_metrics
    for metric, unit in (
        ("GrossProfitMargin", "%"),
        ("DebtToEquity", "x"),
        ("CurrentRatio", "x"),
    ):
        payload = metrics["metrics_by_period"]["FY2025"][metric]
        claim = {
            "claim_id": f"T-25-{metric}",
            "metric_key": metric,
            "metric": metric,
            "claimed_value": payload["rounded"],
            "unit": unit,
            "period": "FY2025",
            "evidence_id": f"SYS-FY2025-{metric}",
        }
        assert verify_claim(claim, gen_index)["status"] == STATUS_SUPPORTED


def test_report_values_for_documentation(cleaned_metrics):
    """Print-stable assertions of the three dual-basis ratio pairs used in the completion report."""
    _, metrics = cleaned_metrics
    dual = metrics["dual_basis_fy2024_ratios"]
    assert dual["restated"]["DebtToEquity"]["rounded"] == 0.49
    assert dual["original"]["DebtToEquity"]["rounded"] == 0.48
    assert dual["restated"]["CurrentRatio"]["rounded"] == 2.51
    assert dual["original"]["CurrentRatio"]["rounded"] == 2.52
    assert dual["restated"]["GrossProfitMargin"]["rounded"] == 23.95
    assert dual["original"]["GrossProfitMargin"]["rounded"] == 23.77
