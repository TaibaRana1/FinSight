"""Mid-2 regression and feature tests using real SYS project data."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (
    ROOT,
    ROOT / "data_processing",
    ROOT / "data_ingestion",
    ROOT / "report_generation",
    ROOT / "claim_extraction",
    ROOT / "initial_verification",
    ROOT / "external_audit",
):
    sys.path.insert(0, str(path))


@pytest.fixture(scope="module")
def cleaned_and_metrics():
    from clean import clean_dataset, load_raw
    from metrics import calculate_metrics
    from validate import validate_dataset

    raw = load_raw(ROOT / "data" / "raw" / "SYS" / "SYS_annual.json")
    cleaned = clean_dataset(raw)
    report = validate_dataset(cleaned)
    assert report["passed"], report["errors"]
    metrics = calculate_metrics(cleaned)
    assert metrics["benchmarks"]["all_match"]
    return cleaned, metrics


def test_data_processing_records_and_headlines(cleaned_and_metrics):
    cleaned, metrics = cleaned_and_metrics
    assert len(cleaned["records"]) == 16
    assert metrics["headline_fy2025"]["RevenueGrowth"] == 19.15
    assert metrics["headline_fy2025"]["GrossProfitMargin"] == 27.88


def test_independent_reference_store_built_from_restatements(cleaned_and_metrics):
    from data_ingestion.reference_store import build_independent_reference

    cleaned, metrics = cleaned_and_metrics
    # write temp-less: build uses default cleaned on disk; ensure disk matches
    ref = build_independent_reference()
    assert ref["role"] == "independent_verification_reference"
    assert ref["independence_summary"]["fields_from_ar2024_original"] >= 1
    assert len(ref["cross_source_differences_vs_generation"]) >= 1


def test_report_generation_paths_resolve_to_final_iteration():
    from writer import default_clean_path, project_root, generate_report_bundle

    assert project_root() == ROOT
    assert default_clean_path() == ROOT / "data" / "clean" / "SYS_cleaned.json"
    assert default_clean_path().exists()


def test_multi_agent_report_has_required_sections(cleaned_and_metrics):
    from writer import generate_report_bundle

    cleaned, metrics = cleaned_and_metrics
    bundle = generate_report_bundle(cleaned, metrics, use_llm=False)
    text = bundle["report_text"]
    assert bundle["generation_mode"] == "multi_agent_deterministic"
    for section in (
        "## Executive Summary",
        "## Key Financial Indicators",
        "## Financial Performance",
        "## Important Findings",
        "## Verification and Trust Assessment",
        "## Limitations and Methodology",
        "## Evidence and References",
        "## Outlook (Historicals Only)",
    ):
        assert section in text
    assert "[" in text and "SYS-FY2025-Revenue" in text
    # Numbers stay claim-extractable: figure then [evidence_id] inside bold markers.
    assert "**" in text and "billion [" in text


def test_claim_extraction_cited_and_qualitative(cleaned_and_metrics):
    from extract import extract_claims
    from writer import generate_report_bundle

    cleaned, metrics = cleaned_and_metrics
    text = generate_report_bundle(cleaned, metrics, use_llm=False)["report_text"]
    claims = extract_claims(text, include_uncited=False, include_qualitative=True)
    numeric = [c for c in claims if c.get("claimed_value") is not None]
    qualitative = [c for c in claims if c.get("claimed_value") is None]
    assert len(numeric) >= 13
    assert any(c.get("metric_key") == "RevenueGrowth" for c in numeric)
    assert len(qualitative) >= 1


def test_metric_disambiguation_net_profit_vs_revenue_growth():
    from extract import extract_claims

    sentence = (
        "Systems Limited achieving a revenue growth of 19% and an impressive "
        "net profit growth of 48% over FY2024 in FY2025."
    )
    claims = extract_claims(
        sentence,
        include_uncited=True,
        include_qualitative=False,
        default_period="FY2025",
    )
    keys = {(c.get("metric_key"), c.get("claimed_value")) for c in claims}
    assert ("RevenueGrowth", 19.0) in keys
    assert ("NetProfitGrowth", 48.0) in keys


def test_external_extractor_net_profit_growth_not_revenue():
    from extract_external import extract_external_claims

    text = (
        "achieving a revenue growth of 19% and an impressive net profit growth of 48% over"
    )
    claims = extract_external_claims(text, default_period="FY2025", entity="SYS")
    by_value = {c["claimed_value"]: c["metric_key"] for c in claims}
    assert by_value.get(19.0) == "RevenueGrowth"
    assert by_value.get(48.0) == "NetProfitGrowth"


def test_verification_detects_bad_number_and_wrong_period(cleaned_and_metrics):
    import copy
    from extract import extract_claims
    from rules import STATUS_CONTRADICTED, STATUS_UNVERIFIABLE
    from verify import verify_claims_document
    from writer import generate_report_bundle

    cleaned, metrics = cleaned_and_metrics
    text = generate_report_bundle(cleaned, metrics, use_llm=False)["report_text"]
    claims = [c for c in extract_claims(text, include_qualitative=False) if c.get("claimed_value") is not None]
    doc = {"entity": "SYS", "claims": claims}

    bad = copy.deepcopy(doc)
    bad["claims"][0]["claimed_value"] = 12.0
    result = verify_claims_document(bad, cleaned, metrics)
    assert result["results"][0]["status"] == STATUS_CONTRADICTED

    temporal = copy.deepcopy(doc)
    growth = next(c for c in temporal["claims"] if c.get("metric_key") == "RevenueGrowth")
    growth["period"] = "FY2024"
    result = verify_claims_document(temporal, cleaned, metrics)
    status = next(r["status"] for r in result["results"] if r["claim_id"] == growth["claim_id"])
    assert status == STATUS_UNVERIFIABLE


def test_independent_verification_labels_modes(cleaned_and_metrics):
    from extract import extract_claims
    from independent import verify_against_independent_reference
    from data_ingestion.reference_store import build_independent_reference
    from writer import generate_report_bundle

    cleaned, metrics = cleaned_and_metrics
    build_independent_reference()
    text = generate_report_bundle(cleaned, metrics, use_llm=False)["report_text"]
    claims = {
        "entity": "SYS",
        "claims": [c for c in extract_claims(text, include_qualitative=False) if c.get("claimed_value") is not None],
    }
    document = verify_against_independent_reference(
        claims,
        generation_cleaned=cleaned,
        generation_metrics=metrics,
    )
    assert "verification_regime" in document
    assert document["summary"]["total_claims"] >= 13
    assert any(r.get("verification_mode") for r in document["results"])


def test_logical_consistency_growth_vs_levels(cleaned_and_metrics):
    from logical import check_logical_consistency

    issues = check_logical_consistency(
        [
            {
                "claim_id": "C1",
                "period": "FY2025",
                "metric_key": "RevenueGrowth",
                "claimed_value": 19.15,
                "status": "Supported",
            },
            {
                "claim_id": "C2",
                "period": "FY2025",
                "metric_key": "Revenue",
                "claimed_value": 50.0,
                "status": "Supported",
            },
            {
                "claim_id": "C3",
                "period": "FY2024",
                "metric_key": "Revenue",
                "claimed_value": 67.5,
                "status": "Supported",
            },
        ]
    )
    assert any(i["code"] == "growth_vs_levels" for i in issues)


def test_pdf_statement_extractor_runs_on_annual_report():
    from data_ingestion.pdf_statements import extract_statements_from_pdf

    pdf = ROOT / "data" / "reports" / "Systems Limited-Annual Report 2025.pdf"
    if not pdf.exists():
        pytest.skip("Annual report PDF not present")
    # Limit pages for test runtime — scanner still returns structure
    result = extract_statements_from_pdf(pdf, max_pages=30)
    assert result["ok"] is True
    assert result["page_count"] > 0
    assert "fields" in result
    # May or may not find high-confidence fields in first 30 pages; structure must exist
    assert isinstance(result["fields"], dict)


def test_missing_evidence_is_unverifiable(cleaned_and_metrics):
    from rules import STATUS_UNVERIFIABLE
    from verify import verify_claims_document

    cleaned, metrics = cleaned_and_metrics
    doc = {
        "entity": "SYS",
        "claims": [
            {
                "claim_id": "C999",
                "metric": "Revenue",
                "metric_key": "Revenue",
                "claimed_value": 80.4,
                "unit": "PKR_billion",
                "period": "FY2025",
                "evidence_id": "SYS-FY2025-DoesNotExist",
            }
        ],
    }
    result = verify_claims_document(doc, cleaned, metrics)
    assert result["results"][0]["status"] == STATUS_UNVERIFIABLE
