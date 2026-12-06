"""Phase 19 tests: python -m pytest scripts/phase19/test_phase19.py -q"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.io_util import read_csv  # noqa: E402
from phase19.evaluate import (  # noqa: E402
    build_finding_relationships,
    metric_family,
    peer_quality_row,
    robustness_peer_threshold_experiment,
)

OUT = ROOT / "data" / "processed" / "phase19_research_evaluation"


def test_metric_family_links_ratio_to_inputs():
    fam = metric_family("gross_profit_margin")
    assert "gross_profit" in fam
    assert "revenue" in fam


def test_peer_quality_never_claims_fraud():
    row = peer_quality_row(
        {
            "anomaly_id": "T1",
            "company_id": "X",
            "financial_year": "2021",
            "financial_metric": "current_ratio",
            "observed_value": "1.0",
            "peer_group_median": "1.2",
            "peer_group_size": "5",
            "method_agreement_count": "2",
            "methods_flagged": "z_score;iqr",
            "source_observation_ids": "",
            "reporting_basis": "consolidated",
        },
        corpus="unit",
        obs_by_id={},
    )
    assert row["fraud_claim"] == "none_not_applicable"


def test_relationships_preserve_both():
    items = [
        {
            "finding_id": "A",
            "company_id": "C1",
            "year": "2021",
            "detector": "peer_relative",
            "metrics": {"revenue"},
            "oids": {"OID1"},
        },
        {
            "finding_id": "B",
            "company_id": "C1",
            "year": "2021",
            "detector": "historical",
            "metrics": {"revenue"},
            "oids": {"OID1"},
        },
    ]
    rows = build_finding_relationships(items)
    assert rows
    assert all(r["action"] == "preserve_both_findings" for r in rows)
    assert any(r["relationship_classification"] == "shared_observation_ids" for r in rows)


def test_threshold_experiment_baseline_replay_shape():
    rows = [
        {
            "anomaly_id": "A1",
            "is_anomaly": "yes",
            "observed_value": "10",
            "peer_group_mean": "5",
            "peer_group_median": "5",
            "peer_group_stdev": "1",
            "peer_group_mad": "0.5",
            "peer_group_q1": "4",
            "peer_group_q3": "6",
            "peer_group_size": "4",
        }
    ]
    out = robustness_peer_threshold_experiment(
        rows,
        experiment_id="t",
        z_threshold=2.0,
        modified_z_threshold=3.5,
        iqr_multiplier=1.5,
        baseline_anomaly_ids={"A1"},
    )
    assert out["experiment_flagged_count"]
    text = out["interpretation"].lower()
    assert "precision=" not in text
    assert "labelled precision/recall" in text or "not estimated" in text


@pytest.mark.skipif(not (OUT / "validation_checks.csv").exists(), reason="Phase 19 not run")
def test_phase19_validation_passes():
    rows = read_csv(OUT / "validation_checks.csv")
    failed = [r for r in rows if r["status"] != "pass"]
    assert not failed, failed


@pytest.mark.skipif(not (OUT / "peer_detection_quality.csv").exists(), reason="Phase 19 not run")
def test_required_artefacts_exist():
    required = [
        "phase19_architecture_audit.md",
        "peer_detection_quality.csv",
        "cross_statement_quality.csv",
        "historical_detection_quality.csv",
        "finding_relationships.csv",
        "duplicate_overlap_analysis.md",
        "severity_audit.csv",
        "evidence_quality_audit.csv",
        "robustness_experiments.csv",
        "evaluation_limitations.md",
        "validation_checks.csv",
        "phase19_completion_report.md",
    ]
    for name in required:
        assert (OUT / name).exists(), name
