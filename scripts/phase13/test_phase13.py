"""Phase 13 automated tests — run via: python -m pytest scripts/phase13/test_phase13.py -q"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.eligibility import load_canonical_eligibility  # noqa: E402
from phase13.io_util import read_csv  # noqa: E402
from phase13.prepare_inputs import prepare_derived_inputs  # noqa: E402


OUT = ROOT / "data" / "processed" / "phase13"


@pytest.fixture(scope="module")
def eligibility():
    return load_canonical_eligibility(ROOT)


def test_canonical_has_34_companies(eligibility):
    assert len(eligibility) == 34


def test_kapco_searl_peer_blocked_nrl_allowed(eligibility):
    assert eligibility["KAPCO"].participate_peer_relative is False
    assert eligibility["SEARL"].participate_peer_relative is False
    assert eligibility["NRL"].participate_peer_relative is True
    assert eligibility["KAPCO"].participate_cross_statement is True
    assert eligibility["SEARL"].participate_historical is True


def test_admm_fully_blocked(eligibility):
    e = eligibility["ADMM"]
    assert e.participate_peer_relative is False
    assert e.participate_cross_statement is False
    assert e.participate_historical is False
    assert e.participate_evidence_explanations is False


def test_derived_ratios_built():
    paths = prepare_derived_inputs(ROOT)
    ratios = read_csv(paths["ratios"])
    assert len(ratios) > 0
    available = [r for r in ratios if r.get("calculation_status") == "available"]
    assert len(available) > 0
    # Expansion industries should have some available ratios after rebuild
    sectors = {r["peer_sector"] for r in available}
    assert "cement" in sectors or "textile" in sectors or "textile_composite" in sectors


@pytest.mark.skipif(not (OUT / "validation_checks.csv").exists(), reason="Phase 13 not run yet")
def test_phase13_validation_all_pass():
    rows = read_csv(OUT / "validation_checks.csv")
    failed = [r for r in rows if r["status"] != "pass"]
    assert not failed, failed


@pytest.mark.skipif(not (OUT / "peer_anomaly_results.csv").exists(), reason="Phase 13 not run yet")
def test_peer_excludes_kapco_searl():
    rows = read_csv(OUT / "peer_anomaly_results.csv")
    cos = {r["company_id"] for r in rows}
    assert "KAPCO" not in cos
    assert "SEARL" not in cos
    assert "ADMM" not in cos


@pytest.mark.skipif(not (OUT / "phase13_run_summary.json").exists(), reason="Phase 13 not run yet")
def test_run_summary_has_detectors():
    summary = json.loads((OUT / "phase13_run_summary.json").read_text(encoding="utf-8"))
    assert "peer" in summary and "cross" in summary and "historical" in summary
    assert summary["validation_fail_count"] == 0


@pytest.mark.skipif(not (OUT / "finding_evidence.csv").exists(), reason="Phase 13 not run yet")
def test_evidence_has_pages_or_recorded_gaps():
    rows = read_csv(OUT / "finding_evidence.csv")
    assert len(rows) > 0
    # Majority should have pages; never invent — blank allowed only if source blank
    with_page = sum(1 for r in rows if str(r.get("pdf_page") or "").strip())
    assert with_page > 0
