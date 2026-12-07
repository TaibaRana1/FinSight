"""Smoke tests for Milestone 5 evaluation harness."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = Path(__file__).resolve().parent
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(EVAL_DIR), str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from evaluation.ccai_evaluation import evaluate_ccai  # noqa: E402
from evaluation.dossier_evaluation import evaluate_dossier  # noqa: E402
from evaluation.metrics import nearly_equal, precision_recall_f1  # noqa: E402
from evaluation.temporal_evaluation import evaluate_temporal  # noqa: E402
from evaluation.trust_evaluation import evaluate_trust  # noqa: E402


class MetricsHelpersTests(unittest.TestCase):
    def test_tolerance(self):
        self.assertTrue(nearly_equal(1.0, 1.0 + 1e-9, rel_tol=1e-6, abs_tol=1e-9))
        self.assertFalse(nearly_equal(1.0, 1.01, rel_tol=1e-6, abs_tol=1e-9))

    def test_prf1_helper_exists_but_unused_without_labels(self):
        scores = precision_recall_f1({"tp": 1, "fp": 0, "fn": 0, "tn": 0})
        self.assertEqual(scores["precision"], 1.0)


class ModuleEvaluationSmokeTests(unittest.TestCase):
    def test_trust_evaluated_or_missing_explicit(self):
        result = evaluate_trust()
        self.assertIn(result["status"], {"evaluated", "artefacts_missing"})
        self.assertFalse(result.get("precision_recall_f1", {}).get("reported", True))

    def test_temporal_no_fabricated_prf1(self):
        result = evaluate_temporal()
        self.assertEqual(result["status"], "evaluated")
        self.assertFalse(result["precision_recall_f1"]["reported"])

    def test_ccai_reuses_phase19(self):
        result = evaluate_ccai()
        self.assertEqual(result["status"], "evaluated")
        self.assertTrue(result.get("phase19_reused"))
        self.assertFalse(result["precision_recall_f1"]["reported"])

    def test_dossier_rubric(self):
        result = evaluate_dossier()
        self.assertEqual(result["status"], "evaluated")
        self.assertIn("SYS", result["per_company"])
        self.assertIn("KOHC", result["per_company"])
        sys_block = result["per_company"]["SYS"]
        self.assertEqual(sys_block["module_execution"]["ccai"], "not_integrated")
        kohc = result["per_company"]["KOHC"]
        self.assertGreater(kohc["relationship_count"], 0)


if __name__ == "__main__":
    unittest.main()
