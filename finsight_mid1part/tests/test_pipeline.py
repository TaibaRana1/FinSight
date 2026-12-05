import copy, json, pytest
from pydantic import ValidationError
from src import ingest, clean, align
from src.pipeline import build_store
from src.writer import template_report
from src.verify import verify_report
from src.demo_tools import inject_numeric_error, inject_temporal_error
from src.extract import extract_claims


@pytest.fixture(scope="module")
def store():
    return build_store("AAPL", "sample", save=False)[0]


def test_pipeline_is_reproducible():
    a = build_store("AAPL", "sample", save=False)[0].all()
    b = build_store("AAPL", "sample", save=False)[0].all()
    strip = lambda fs: [f.model_dump(exclude={"retrieved_at"}) for f in fs]
    assert strip(a) == strip(b)


def test_sample_ingestion_archives_original_raw_json(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "RAW", tmp_path)
    raw = ingest.load_raw("AAPL", "sample")
    archived = json.loads((tmp_path / "sample" / "AAPL_companyfacts.json").read_text())
    assert archived == raw


def test_alignment_resolves_duplicate_ids_with_latest_record_winning(store):
    original = store.get("AAPL", "Revenue", "FY2024")
    duplicate = original.model_copy(update={"value": original.value + 1})
    aligned = align.align([original, duplicate])
    assert len([fact for fact in aligned if fact.id == original.id]) == 1
    assert next(fact for fact in aligned if fact.id == original.id).value == duplicate.value


def test_latest_filing_wins_and_units_normalised(store):
    f = store.get("AAPL", "Revenue", "FY2024")
    assert f.value == 391035 and f.unit == "USD_millions"
    assert f.source.startswith("Sample fixture:")


def test_periods_attached(store):
    assert store.get("AAPL", "Revenue", "Q3-2024").period_end.isoformat() == "2024-06-29"


def test_missing_field_detected(store):
    d = store.get("AAPL", "Revenue", "FY2024").model_dump()
    d.pop("period")
    with pytest.raises(ValidationError):
        type(store.get("AAPL", "Revenue", "FY2024")).model_validate(d)


def test_invalid_data_detected(store):
    facts = [f.model_copy() for f in store.all() if f.entity == "AAPL" and f.period.startswith("FY")]
    bad = [f.model_copy(update={"value": f.value * 1.5}) if f.id == "AAPL-FY2024-TotalAssets" else f for f in facts]
    # Balance-sheet mismatches are warnings (real SEC tag mixes can disagree on older years).
    assert any("assets != liabilities" in w for w in align.validate(bad)["warnings"])
    neg = [f.model_copy(update={"value": -1}) if f.id == "AAPL-FY2024-Revenue" else f for f in facts]
    with pytest.raises(ValueError):
        align.assert_valid(neg)


def test_clean_report_fully_supported(store):
    text = template_report(store, "AAPL", "FY2024")
    v = verify_report(text, store, "AAPL")
    assert v.counts["Contradicted"] == 0 and v.counts["Unverifiable"] == 0
    assert v.trust_score == 100.0


def test_template_writer_produces_three_paragraphs_with_evidence_citations(store):
    text = template_report(store, "AAPL", "FY2024")
    paragraphs = text.split("\n\n")
    assert len(paragraphs) == 3
    assert all("[" in paragraph and "]" in paragraph for paragraph in paragraphs)


def test_every_metric_extracted(store):
    got = {c.metric for c in extract_claims(template_report(store, "AAPL", "FY2024"))}
    assert {"Revenue", "RevenueGrowth", "EPS", "GrossMargin", "NetMargin", "DebtToEquity", "CurrentRatio"} <= got


def test_deliberate_numeric_error_is_caught(store):
    text = inject_numeric_error(template_report(store, "AAPL", "FY2024"), "RevenueGrowth", "18.0%")
    v = verify_report(text, store, "AAPL")
    bad = [r for r in v.results if r.verdict == "Contradicted"]
    assert len(bad) == 1 and bad[0].claim.metric == "RevenueGrowth"
    assert bad[0].evidence_id == "AAPL-FY2024-RevenueGrowth" and v.trust_score < 100


def test_temporal_mismatch_is_flagged(store):
    text = inject_temporal_error(template_report(store, "AAPL", "FY2024"), store, "AAPL")
    v = verify_report(text, store, "AAPL")
    flagged = [r for r in v.results if r.temporal_flag]
    assert len(flagged) == 1
    assert "Q3-2024" in flagged[0].issues[0]
    assert "FY2024" in flagged[0].issues[0]


def test_wrong_period_cited_is_flagged(store):
    text = template_report(store, "AAPL", "FY2024").replace("[AAPL-FY2024-Revenue]", "[AAPL-Q3-2024-Revenue]")
    v = verify_report(text, store, "AAPL")
    assert v.counts["TemporalFlags"] == 1
    assert v.trust_score == 100.0


def test_trust_score_uses_supported_over_verifiable_claims(store):
    text = (
        "In FY2024, AAPL reported revenue of $391.0 billion [AAPL-Q3-2024-Revenue]. "
        "In FY2024, AAPL gross margin was 18.0% [AAPL-FY2024-GrossMargin]. "
        "In FY2024, AAPL market share rose 5%."
    )
    verification = verify_report(text, store, "AAPL")
    assert verification.counts["Supported"] == 1
    assert verification.counts["Contradicted"] == 1
    assert verification.counts["Unverifiable"] == 1
    assert verification.counts["TemporalFlags"] == 1
    assert verification.counts["TrustworthySupported"] == 0
    # Claim Support Rate = Supported / all claims (1/3), not Supported / verifiable.
    assert verification.trust_score == pytest.approx(33.3, abs=0.1)


def test_trust_score_requires_citation_to_link_to_claim_evidence(store):
    text = "In FY2024, AAPL reported revenue of $391.0 billion [MADE-UP-EVIDENCE-ID]."
    verification = verify_report(text, store, "AAPL")
    assert verification.results[0].verdict == "Supported"
    assert verification.counts["EvidenceFlags"] == 1
    assert verification.trust_score == 100.0


def test_unsupported_claim_is_unverifiable(store):
    v = verify_report("In FY2024, AAPL market share rose 5%.", store, "AAPL")
    assert v.results[0].verdict == "Unverifiable"


def test_fy2023_number_passed_off_as_fy2024(store):
    text = "In FY2024, AAPL reported revenue of $383.3 billion [AAPL-FY2024-Revenue]."
    r = verify_report(text, store, "AAPL").results[0]
    assert r.verdict == "Contradicted" and r.temporal_flag
