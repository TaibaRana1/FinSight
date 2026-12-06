"""Phase 18 tests: python -m pytest scripts/phase18/test_phase18.py -q"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from peer_anomaly.detect import (  # noqa: E402
    index_observations,
    observation_lookup_bases,
    provenance_for_ratio,
)
from phase13.io_util import read_csv  # noqa: E402
from phase14.basis import annotate_ratios_for_peer_grouping  # noqa: E402
from phase18.lineage import (  # noqa: E402
    affected_peer_findings,
    remediate_finding,
    ratio_member_for_finding,
)

OUT = ROOT / "data" / "processed" / "phase18_evidence_lineage"
P17 = ROOT / "data" / "processed" / "phase17_experimental_evaluation"


def test_observation_lookup_bases_prefers_original():
    bases = observation_lookup_bases(
        {
            "reporting_basis": "standalone",
            "reporting_basis_original": "unconsolidated",
        }
    )
    assert bases == ["unconsolidated"]


def test_provenance_recovers_after_harmonization():
    obs = read_csv(P17 / "derived" / "experimental_observations.csv")
    ratios = annotate_ratios_for_peer_grouping(
        read_csv(P17 / "derived" / "financial_ratios.csv")
    )
    idx = index_observations(obs)
    member = next(
        r
        for r in ratios
        if r.get("ratio_id") == "LUCK_2021_unconsolidated_gross_profit_margin"
    )
    assert member["reporting_basis"] == "standalone"
    assert member["reporting_basis_original"] == "unconsolidated"

    # Pre-fix behaviour: standalone-only lookup is empty.
    from peer_anomaly.detect import _rows_for_metric

    empty = _rows_for_metric(idx, "LUCK", 2021, ["standalone"], "gross_profit")
    assert empty == []

    fixed = provenance_for_ratio(member, idx)
    assert "LUCK_FY2021_UNCONSOL_PL_gross_profit_CUR_2021" in fixed["source_observation_ids"]
    assert "LUCK_FY2021_UNCONSOL_PL_revenue_CUR_2021" in fixed["source_observation_ids"]
    assert fixed["source_pdf_page_numbers"]


def test_multi_company_peer_and_years_affected_set():
    findings = read_csv(P17 / "new_findings.csv")
    affected = affected_peer_findings(findings)
    assert len(affected) == 15
    companies = {r["company_id"] for r in affected}
    years = {r["financial_year"] for r in affected}
    assert companies == {"ILP", "LUCK"}
    assert years >= {"2021", "2022", "2023", "2024", "2025"} or years >= {
        "2021",
        "2022",
        "2023",
        "2024",
    }
    assert all(r["reporting_basis"] == "standalone" for r in affected)


def test_insufficient_peer_and_missing_obs_do_not_invent_ids():
    idx = index_observations([])
    member = {
        "company_id": "ZZZZ",
        "financial_year": "2099",
        "reporting_basis": "standalone",
        "reporting_basis_original": "separate",
        "ratio_name": "gross_profit_margin",
    }
    prov = provenance_for_ratio(member, idx)
    assert prov["source_observation_ids"] == ""
    assert prov["source_pdf_page_numbers"] == ""


def test_remediate_preserves_stats_and_fills_oids():
    findings = read_csv(P17 / "new_findings.csv")
    obs = read_csv(P17 / "derived" / "experimental_observations.csv")
    ratios = annotate_ratios_for_peer_grouping(
        read_csv(P17 / "derived" / "financial_ratios.csv")
    )
    idx = index_observations(obs)
    finding = next(
        r
        for r in findings
        if r.get("finding_id") == "ANOM_00031_LUCK_2021_standalone_gross_profit_margin"
    )
    member = ratio_member_for_finding(finding, ratios)
    assert member is not None
    rem = remediate_finding(finding, member, idx)
    assert rem["observed_value"] == finding["observed_value"]
    assert rem["peer_group_median"] == finding["peer_group_median"]
    assert rem["z_score"] == finding["z_score"]
    assert rem["source_observation_ids"]
    assert rem["source_pdf_page_numbers"]
    assert "unavailable" not in rem["explanation"]


@pytest.mark.skipif(not (OUT / "validation_checks.csv").exists(), reason="Phase 18 not run")
def test_phase18_validation_passes():
    rows = read_csv(OUT / "validation_checks.csv")
    failed = [r for r in rows if r["status"] != "pass"]
    assert not failed, failed


@pytest.mark.skipif(not (OUT / "affected_findings.csv").exists(), reason="Phase 18 not run")
def test_phase18_all_15_recovered():
    rows = read_csv(OUT / "affected_findings.csv")
    assert len(rows) == 15
    assert all(r["phase18_source_observation_ids"] for r in rows)
    assert all(r["phase18_source_pdf_page_numbers"] for r in rows)
    assert all(r["evidence_status"] == "complete" for r in rows)


@pytest.mark.skipif(not (OUT / "observation_mapping.csv").exists(), reason="Phase 18 not run")
def test_phase18_pdf_attribution_and_no_invention():
    rows = read_csv(OUT / "observation_mapping.csv")
    subject = [r for r in rows if r["role"] == "subject"]
    assert subject
    assert all(r["invented"] == "no" for r in rows)
    assert all(r["source_pdf_page_number"] for r in subject)
    assert all(r["pdf_file_exists"] == "yes" for r in subject)
