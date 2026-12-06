"""Regression tests for Phase 15 Stage B remediation artefacts and rules."""
from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from phase15.unit_evidence import is_note_reference_value  # noqa: E402
from psx_extraction.value_parsing import detect_unit  # noqa: E402

STAGE_B = ROOT / "data/processed/phase15_dataset_remediation/stage_b"
EXPANDED = ROOT / "data/processed/expanded/financial_observations.csv"


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@unittest.skipUnless(STAGE_B.exists(), "Stage B artefacts not generated yet")
class StageBArtefactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.after = _read(STAGE_B / "corrected_observations.csv")
        cls.before = _read(EXPANDED)
        cls.quarantine = _read(STAGE_B / "luck_misextraction_quarantine.csv")
        cls.checks = _read(STAGE_B / "validation_checks.csv")
        cls.manifest = json.loads((STAGE_B / "remediation_manifest.json").read_text(encoding="utf-8"))

    def test_all_validation_checks_pass(self) -> None:
        fails = [c for c in self.checks if c["status"] != "pass"]
        self.assertEqual(fails, [])

    def test_note_reference_not_scaled(self) -> None:
        for r in self.after:
            if (r.get("original_value_text") or "").strip() in {"31.1", "31.2", "29.2"}:
                if r.get("is_phase15_rebind_row") == "yes":
                    continue
                self.assertEqual(r.get("quarantine_flag"), "yes")
                self.assertFalse((r.get("remediation_analysis_value_pkr") or "").strip())

    def test_original_observation_ids_retained(self) -> None:
        before_ids = {r["observation_id"] for r in self.before}
        after_ids = {r["observation_id"] for r in self.after}
        self.assertTrue(before_ids.issubset(after_ids))

    def test_pso_not_added(self) -> None:
        self.assertFalse(any(r["company_id"] == "PSO" for r in self.after))

    def test_admm_zero_observations(self) -> None:
        self.assertEqual(sum(1 for r in self.after if r["company_id"] == "ADMM"), 0)

    def test_ilp_corrections_present(self) -> None:
        n = sum(
            1
            for r in self.after
            if r["company_id"] == "ILP" and r.get("remediation_status") == "corrected_unit_thousand"
        )
        self.assertGreater(n, 0)
        self.assertEqual(n, self.manifest["counts"]["ilp_unit_corrected"])

    def test_luck_revenue_quarantine_at_least_four(self) -> None:
        n = sum(
            1
            for q in self.quarantine
            if q["metric"] == "revenue" and "note_reference" in q["quarantine_reason"]
        )
        self.assertGreaterEqual(n, 4)

    def test_corrected_have_evidence_and_page(self) -> None:
        for r in self.after:
            if r.get("remediation_status") not in {
                "corrected_unit_thousand",
                "corrected_value_rebind",
            }:
                continue
            self.assertTrue(r.get("evidence_ref_id"))
            self.assertTrue(r.get("source_pdf_page_number"))

    def test_frozen_inputs_not_claimed_modified(self) -> None:
        self.assertFalse(self.manifest["safety"]["phase4_14_modified"])
        self.assertFalse(self.manifest["safety"]["original_observation_csvs_modified"])
        self.assertFalse(self.manifest["safety"]["pso_added_to_universe"])


class UnitHelperTests(unittest.TestCase):
    def test_note_reference_helper(self) -> None:
        self.assertTrue(is_note_reference_value("31.1", 31.1))
        self.assertFalse(is_note_reference_value("54,962,265", 54962265.0))

    def test_detect_unit_regression_pair(self) -> None:
        self.assertEqual(detect_unit("(Rupees ‘000)")[0], "thousand")
        self.assertEqual(detect_unit("(PKR in ‘000’)")[0], "thousand")


if __name__ == "__main__":
    unittest.main()
