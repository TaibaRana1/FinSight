"""
POC Trust Intelligence pipeline tests (pytest).

Asserts template-mode generation, controlled revenue inflation metadata,
and that verification catches the deliberate revenue mismatch.
No API keys or network required.
"""

import pytest

from data.sample_data import list_companies, get_company
from finance_engine import compute_all_metrics, LEGACY_POC as FINANCE_LEGACY
from report_generator import (
    generate_report,
    LEGACY_POC,
    INTENTIONAL_REVENUE_INFLATION,
    POC_INFLATION_FACTOR,
)
from claim_extractor import extract_claims
from verification_engine import verify_all
from temporal_checker import check_temporal_consistency
from trust_score import compute_trust_score


def test_legacy_poc_markers_present():
    """Root Apple POC must stay explicitly marked so it is not confused with Mid-1/2."""
    assert LEGACY_POC is True
    assert FINANCE_LEGACY is True
    assert INTENTIONAL_REVENUE_INFLATION is True
    assert POC_INFLATION_FACTOR == pytest.approx(1.08)


def _run_company(company_id: str):
    company = get_company(company_id)
    metrics = compute_all_metrics(company)
    latest_period = company["latest_period"]
    report, mode, errors = generate_report(company, metrics, latest_period)
    claims = extract_claims(report)
    numeric, evaluative = verify_all(claims, company, metrics, latest_period)
    flags = check_temporal_consistency(claims["numeric_claims"], company, latest_period)
    score = compute_trust_score(numeric, evaluative, flags)
    return {
        "company": company,
        "mode": mode,
        "errors": errors,
        "numeric": numeric,
        "evaluative": evaluative,
        "flags": flags,
        "score": score,
    }


def test_list_companies_nonempty():
    companies = list_companies()
    assert len(companies) >= 1
    assert all("id" in c and "name" in c for c in companies)


def test_template_mode_and_controlled_injection():
    for item in list_companies():
        result = _run_company(item["id"])
        assert result["mode"] == "template"
        assert len(result["errors"]) >= 1
        assert any(e.get("error_type") == "controlled_revenue_inflation" for e in result["errors"])


def test_revenue_mismatch_detected():
    for item in list_companies():
        result = _run_company(item["id"])
        revenue_claims = [
            c
            for c in result["numeric"]
            if str(c.get("metric", "")).lower() in ("revenue", "total revenue", "net sales")
            or "revenue" in str(c.get("metric", "")).lower()
        ]
        # At least one numeric claim should be flagged as mismatch from the inflation.
        statuses = {c.get("status") for c in result["numeric"]}
        assert "MISMATCH" in statuses or result["score"]["mismatch_count"] >= 1, (
            f"{item['id']}: expected a verification MISMATCH from controlled inflation; "
            f"statuses={statuses}; revenue_claims={len(revenue_claims)}"
        )


def test_trust_score_shape_and_bounds():
    for item in list_companies():
        score = _run_company(item["id"])["score"]
        assert "score" in score
        assert 0 <= float(score["score"]) <= 100
        assert score["mismatch_count"] >= 1
        assert score["total_numeric_claims"] >= 1


def test_pipeline_smoke_prints_ok(capsys):
    """Keep a human-readable smoke path for local debugging."""
    for item in list_companies():
        result = _run_company(item["id"])
        print("COMPANY:", result["company"]["name"])
        print("MODE:", result["mode"])
        print("TRUST SCORE:", result["score"]["score"])
        print("MISMATCHES:", result["score"]["mismatch_count"])
    captured = capsys.readouterr()
    assert "TRUST SCORE:" in captured.out
