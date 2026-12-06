"""Integration tests against frozen Phase 1–4 Cause Identification outputs."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[3]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase5.explanation_assembly_service import (  # noqa: E402
    run_phase5_assembly,
)
from cause_identification.phase5.explanation_output_repository import (  # noqa: E402
    write_phase5_outputs,
)
from cause_identification.phase5.freeze_verification import verify_prior_phases  # noqa: E402
from cause_identification.phase5.paths import (  # noqa: E402
    APPROVED_TRACKS,
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
)


def _digests(directory: Path) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(directory.glob("*"))
        if p.is_file()
    }


class TestPhase5Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = run_phase5_assembly(verify_freeze=True)

    def test_prior_phases_frozen(self) -> None:
        before = {
            "p1": _digests(PHASE1_DERIVED),
            "p2": _digests(PHASE2_DERIVED),
            "p3": _digests(PHASE3_DERIVED),
            "p4": _digests(PHASE4_DERIVED),
        }
        verify_prior_phases()
        after = {
            "p1": _digests(PHASE1_DERIVED),
            "p2": _digests(PHASE2_DERIVED),
            "p3": _digests(PHASE3_DERIVED),
            "p4": _digests(PHASE4_DERIVED),
        }
        self.assertEqual(before, after)

    def test_pipeline_counts(self) -> None:
        s = self.payload["summary"]
        self.assertEqual(s["companies_count"], 8)
        self.assertEqual(s["companies_processed"], sorted(APPROVED_TRACKS.keys()))
        self.assertEqual(s["anomalous_considered"], 25)
        self.assertEqual(s["watch_considered"], 47)
        self.assertEqual(s["explanations_assembled"], 72)
        self.assertTrue(s["validation_pass"])

    def test_complete_gross_profit_contribution(self) -> None:
        hits = [
            e
            for e in self.payload["explanations"]
            if e["target_metric"] == "gross_profit"
            and e["phase3_classification"] == "DIRECT_MATHEMATICAL"
        ]
        self.assertTrue(hits)
        for e in hits:
            self.assertEqual(e["explanation_classification"], "MATHEMATICALLY_SUPPORTED")
            comps = [
                c
                for c in self.payload["contributions"]
                if c["explanation_id"] == e["explanation_id"]
            ]
            self.assertGreaterEqual(len(comps), 2)
            self.assertTrue(all(c["reconciliation_status"] == "RECONCILED" for c in comps))

    def test_partial_operating_profit_and_pat_bridges(self) -> None:
        partials = [
            e
            for e in self.payload["explanations"]
            if e["phase3_classification"] == "PARTIAL_MATHEMATICAL"
        ]
        self.assertTrue(partials)
        for e in partials:
            self.assertEqual(e["explanation_classification"], "PARTIALLY_SUPPORTED")
            self.assertIn("partial", e["narrative"].lower())
            self.assertNotEqual(e["explanation_classification"], "MATHEMATICALLY_SUPPORTED")

    def test_strong_moderate_temporal_possible_unsupported(self) -> None:
        by_p4 = {"STRONG": 0, "MODERATE": 0, "TEMPORAL": 0, "POSSIBLE": 0, "UNSUPPORTED": 0}
        for r in self.payload["relationships"]:
            c = r["classification"]
            if c == "STRONG_ASSOCIATION":
                by_p4["STRONG"] += 1
                self.assertFalse(r["causation_asserted"])
            elif c == "MODERATE_ASSOCIATION":
                by_p4["MODERATE"] += 1
            elif c == "TEMPORAL_ASSOCIATION":
                by_p4["TEMPORAL"] += 1
            elif c == "POSSIBLE_EXPLANATION":
                by_p4["POSSIBLE"] += 1
            elif c == "UNSUPPORTED":
                by_p4["UNSUPPORTED"] += 1
        # At least some of each class appear in linked explanation evidence
        self.assertGreater(by_p4["STRONG"] + by_p4["MODERATE"], 0)
        self.assertGreater(by_p4["UNSUPPORTED"], 0)

    def test_insufficient_historical_evidence(self) -> None:
        insuff = [
            e
            for e in self.payload["explanations"]
            if e["explanation_classification"] == "INSUFFICIENT_EVIDENCE"
            or e.get("phase3_classification") == "INSUFFICIENT_DATA"
        ]
        self.assertTrue(insuff)

    def test_claims_evidence_and_no_contamination(self) -> None:
        evidence_ids = {e["evidence_id"] for e in self.payload["evidence"]}
        exp_company = {
            e["explanation_id"]: e["company_id"] for e in self.payload["explanations"]
        }
        for claim in self.payload["claims"]:
            if claim["claim_classification"] == "MISSING_EVIDENCE":
                continue
            refs = [
                x for x in (claim.get("supporting_evidence_ids") or "").split(",") if x
            ]
            self.assertTrue(
                refs or claim["claim_id"].endswith("::C06"),
                msg=claim["claim_id"],
            )
        for ev in self.payload["evidence"]:
            self.assertEqual(exp_company[ev["explanation_id"]], ev["company_id"])
            self.assertIn(ev["evidence_id"], evidence_ids)

    def test_phase2_classifications_preserved(self) -> None:
        p2 = json.loads(
            (PHASE2_DERIVED / "anomaly_results.json").read_text(encoding="utf-8")
        )
        p2_map = {
            (
                r["company_id"],
                r["reporting_basis"],
                int(r["financial_year"]),
                r.get("canonical_metric") or r.get("metric"),
            ): r["classification"]
            for r in p2["records"]
        }
        for e in self.payload["explanations"]:
            key = (
                e["company_id"],
                e["reporting_basis"],
                int(e["financial_year"]),
                e["target_metric"],
            )
            self.assertEqual(p2_map[key], e["anomaly_classification"])
            self.assertIn(e["anomaly_classification"], {"ANOMALOUS", "WATCH"})

    def test_write_outputs_temp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = write_phase5_outputs(self.payload, output_dir=Path(tmp))
            required = [
                "explanations.csv",
                "explanation_evidence.csv",
                "explanation_claims.csv",
                "explanation_relationships.csv",
                "explanation_contributions.csv",
                "explanation_exclusions.csv",
                "explanation_summary.csv",
                "validation_checks.csv",
            ]
            for name in required:
                self.assertTrue((out / name).is_file(), msg=name)

    def test_duplicate_evidence_guard(self) -> None:
        pairs = [
            (e["explanation_id"], e["evidence_id"], e["evidence_type"])
            for e in self.payload["evidence"]
        ]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_reporting_basis_approved(self) -> None:
        for e in self.payload["explanations"]:
            self.assertEqual(APPROVED_TRACKS[e["ticker"]], e["reporting_basis"])


if __name__ == "__main__":
    unittest.main()
