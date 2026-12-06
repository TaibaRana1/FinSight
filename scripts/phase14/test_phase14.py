"""Phase 14 tests: python -m pytest scripts/phase14/test_phase14.py -q"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.eligibility import load_canonical_eligibility  # noqa: E402
from phase13.io_util import read_csv  # noqa: E402
from phase14.basis import harmonize_basis_for_peer_key  # noqa: E402

OUT = ROOT / "data" / "processed" / "phase14"


def test_basis_harmonization_rules():
    assert harmonize_basis_for_peer_key("separate") == "standalone"
    assert harmonize_basis_for_peer_key("unconsolidated") == "standalone"
    assert harmonize_basis_for_peer_key("consolidated") == "consolidated"
    assert harmonize_basis_for_peer_key("CONSOLIDATED") == "consolidated"


def test_canonical_peer_blocked_unchanged():
    elig = load_canonical_eligibility(ROOT)
    assert elig["KAPCO"].participate_peer_relative is False
    assert elig["SEARL"].participate_peer_relative is False
    assert elig["DGKC"].participate_peer_relative is True


@pytest.mark.skipif(not (OUT / "validation_checks.csv").exists(), reason="Phase 14 not run")
def test_validation_passes():
    rows = read_csv(OUT / "validation_checks.csv")
    failed = [r for r in rows if r["status"] != "pass"]
    assert not failed, failed


@pytest.mark.skipif(not (OUT / "peer_anomaly_results.csv").exists(), reason="Phase 14 not run")
def test_expanded_company_count_and_gates():
    rows = read_csv(OUT / "peer_anomaly_results.csv")
    cos = {r["company_id"] for r in rows}
    assert len(cos) > 14
    assert "KAPCO" not in cos
    assert "SEARL" not in cos
    assert "ADMM" not in cos


@pytest.mark.skipif(not (OUT / "peer_anomaly_results.csv").exists(), reason="Phase 14 not run")
def test_n3_anomalies_require_multi_method():
    rows = read_csv(OUT / "peer_anomaly_results.csv")
    for r in rows:
        if r.get("is_anomaly") == "yes" and r.get("peer_track") == "extended_n3_strict":
            assert int(float(r.get("method_agreement_count") or 0)) >= 2


@pytest.mark.skipif(not (OUT / "phase14_run_summary.json").exists(), reason="Phase 14 not run")
def test_summary_has_new_companies():
    summary = json.loads((OUT / "phase14_run_summary.json").read_text(encoding="utf-8"))
    newly = set(filter(None, (summary.get("newly_evaluated") or "").split(";")))
    assert len(newly) >= 1
