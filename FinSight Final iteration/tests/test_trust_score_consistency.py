"""Platform-wide Report Trust Score consistency (Mid-2).

Unit tests use synthetic verification records; regression tests recompute the score of every
generated company-year report from its own records. No network access.

Run: python -m unittest tests.test_trust_score_consistency -v   (from "FinSight Final iteration")
"""
from __future__ import annotations

import inspect
import re
import sys
import unittest
from pathlib import Path

FFI = Path(__file__).resolve().parents[1]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import mid2_web as W  # noqa: E402

FULL = {"coverage_pct": 100.0, "direct_coverage_pct": 100.0, "derived_coverage_pct": 0.0,
        "missing": 0, "inconsistent": 0, "derived": 0, "slots": 16, "available": 16,
        "gaps_in_reported_periods": 0}


def claim(i, status="Supported", independence="independent_pdf", outcome=None):
    outcome = outcome or {"independent_pdf": "Supported"}.get(independence, "Unverifiable")
    if status == "Contradicted" and independence == "independent_pdf":
        outcome = "Contradicted"
    return {"claim_id": f"C{i}", "metric": "Revenue", "period": "FY2025", "status": status,
            "independence": independence, "pdf_verification": {"outcome": outcome}}


def external(*rows):
    return {"source": {"available": True}, "providers": [{"name": "SBP FSA", "available": True}],
            "results": [{"scope": "report", "status": s, "reason_code": c, "metric": f"M{i}"}
                        for i, (s, c) in enumerate(rows)]}


def trust(results, coverage=FULL, ext=None, prior="FY2024"):
    return W._trust({}, coverage, prior=prior, independent_prior=True, legacy=False,
                    results=results, external=ext)


def recompute(t):
    """Recompute the score from the exposed components only (the reconciliation rule)."""
    c = t["components"]
    if not c["total_claims"]:
        return None
    factor = (1 - 0.5 * c["independent_unexplained_mismatches"] / c["independent_compared"]
              if c["independent_compared"] else 1.0)
    cov = (c["available_figure_slots"] / c["required_figure_slots"]
           if c["required_figure_slots"] else c["evidence_coverage_fraction"])
    return round((c["pdf_confirmed_claims"] + 0.5 * c["limited_independence_claims"])
                 / c["total_claims"] * cov * factor * 100, 1)


def label_is_honest(t):
    """'Fully supported' only when nothing in the records contradicts that claim."""
    c, d = t["components"], t["dimensions"]
    if t["status_label"].startswith("Fully supported"):
        return (c["pdf_confirmed_claims"] == c["total_claims"] > 0
                and not c["contradicted_claims"] and not c["unverifiable_claims"]
                and not c["independent_unexplained_mismatches"]
                and not t["checks_not_performed"] and not d["evidence_coverage"]["missing_or_inconsistent"])
    return True


class TrustFormulaTests(unittest.TestCase):
    def test_all_claims_pdf_confirmed_with_full_coverage(self):
        t = trust([claim(i) for i in range(4)])
        self.assertEqual(t["trust_score"], 100.0)
        self.assertEqual(t["status_label"], "Fully supported by available evidence")
        self.assertTrue(t["headline"].startswith("All 4 claims confirmed by re-reading the annual-report PDF"))
        self.assertEqual(recompute(t), t["trust_score"])

    def test_missing_evidence_lowers_score_and_blocks_full_label(self):
        cov = dict(FULL, available=8, coverage_pct=50.0, missing=8, gaps_in_reported_periods=8)
        t = trust([claim(i) for i in range(4)], coverage=cov)
        self.assertEqual(t["trust_score"], 50.0)
        self.assertEqual(t["status_label"], "Partially supported by available evidence")
        self.assertIn("required figures are missing", t["headline"])
        self.assertIn("8/16 required figures", t["calculation"])

    def test_same_source_only_is_never_called_confirmed(self):
        t = trust([claim(i, independence="limited_independence") for i in range(4)])
        self.assertEqual(t["trust_score"], 50.0)
        self.assertEqual(t["status_label"],
                         "Supported by the same extracted data only (not confirmed by the PDF)")
        self.assertIn("none was confirmed", t["headline"])
        self.assertEqual(t["dimensions"]["primary_source"]["same_source_only"], 4)
        self.assertEqual(t["dimensions"]["primary_source"]["pdf_confirmed"], 0)

    def test_mixed_pdf_and_same_source_is_partial(self):
        t = trust([claim(0), claim(1), claim(2, independence="limited_independence")])
        self.assertEqual(t["status_label"], "Partially supported by available evidence")
        self.assertIn("2 of 3 claims confirmed", t["headline"])
        self.assertIn("1 supported only by the same extracted data", t["headline"])
        self.assertEqual(t["trust_score"], round(2.5 / 3 * 100, 1))

    def test_contradiction_earns_no_credit_and_is_labelled(self):
        t = trust([claim(0), claim(1, status="Contradicted")])
        self.assertEqual(t["trust_score"], 50.0)
        self.assertEqual(t["status_label"], "Contradictions found")
        self.assertIn("1 of 2 claims contradicted", t["headline"])

    def test_unverifiable_claim_is_reported(self):
        t = trust([claim(0), claim(1, status="Unverifiable", independence="unverifiable")])
        self.assertEqual(t["trust_score"], 50.0)
        self.assertEqual(t["status_label"], "Partially supported by available evidence")
        self.assertIn("1 could not be confirmed", t["headline"])

    def test_independent_verification_confirms_without_raising(self):
        t = trust([claim(i) for i in range(2)], ext=external(("Verified", "within_tolerance")))
        self.assertEqual(t["trust_score"], 100.0)
        self.assertIn("1 of 1 comparable report figure(s) agree", t["headline"])

    def test_unexplained_independent_mismatch_lowers_score_and_label(self):
        t = trust([claim(i) for i in range(2)],
                  ext=external(("Verified", "within_tolerance"), ("Mismatch", "beyond_tolerance")))
        self.assertEqual(t["trust_score"], 75.0)
        self.assertEqual(t["status_label"], "Independent sources disagree on some figures")
        self.assertIn("1 disagree without an explanation", t["headline"])
        self.assertIn("(1 - 0.5 x 1/2)", t["calculation"])

    def test_explained_mismatch_and_not_comparable_rows_do_not_penalise(self):
        t = trust([claim(i) for i in range(2)],
                  ext=external(("Mismatch", "definition_may_differ"), ("Basis Mismatch", "basis_differ"),
                               ("Insufficient Evidence", None), ("Unavailable", None)))
        self.assertEqual(t["trust_score"], 100.0)
        self.assertEqual(t["status_label"], "Fully supported by available evidence")
        self.assertEqual(t["dimensions"]["independent_source"]["not_comparable"], 2)

    def test_no_claims_is_not_a_zero_score(self):
        t = trust([])
        self.assertIsNone(t["trust_score"])
        self.assertEqual(t["status_label"], "No numeric claims to check")
        self.assertEqual(t["calculation"], "Not computed: no numeric claims.")
        self.assertIsNone(W._summary_from_verification({"results": [], "summary": {}})["trust_score"])

    def test_single_period_is_partial(self):
        cov = dict(FULL, available=8, coverage_pct=50.0, missing=8)
        t = trust([claim(i) for i in range(3)], coverage=cov, prior=None)
        self.assertNotEqual(t["status_label"], "Fully supported by available evidence")
        self.assertTrue(t["checks_not_performed"])

    def test_score_uses_exact_coverage_not_the_rounded_display(self):
        cov = dict(FULL, available=13, coverage_pct=81.2, missing=3)
        t = trust([claim(i) for i in range(13)] + [claim(13, independence="limited_independence")],
                  coverage=cov)
        self.assertEqual(t["trust_score"], round((13.5 / 14) * (13 / 16) * 100, 1))
        self.assertEqual(recompute(t), t["trust_score"])

    def test_three_dimensions_are_separate(self):
        t = trust([claim(0)], ext=external(("Verified", None)))
        self.assertEqual(set(t["dimensions"]),
                         {"evidence_coverage", "primary_source", "independent_source"})
        self.assertIn("not an independent publisher", t["dimensions"]["primary_source"]["description"])

    def test_scoring_does_not_depend_on_generation_mode(self):
        params = set(inspect.signature(W._trust).parameters)
        self.assertFalse({p for p in params if "mode" in p or "llm" in p})

    def test_claim_support_rate_is_labelled_as_such(self):
        s = W._summary_from_verification({"results": [{}, {}], "summary": {"total_claims": 2, "supported": 1}})
        self.assertEqual((s["trust_score"], s["claim_support_pct"], s["score_kind"]),
                         (50.0, 50.0, "claim_support_rate"))


class PresentationTests(unittest.TestCase):
    def test_report_banner_never_overclaims(self):
        js = (REPO / "static" / "mid2_report.js").read_text(encoding="utf-8")
        self.assertNotIn("Every figure matches", js)
        self.assertNotIn("Every claim matches", js)
        # The claim support rate is never shown as the Trust Score fallback, and no score is 0%.
        self.assertNotRegex(js, r"trust\.trust_score \?\? sum\.trust_score")
        self.assertNotRegex(js, r"trust_score \?\? [^;]*\?\? 0")


class AllReportsRegressionTests(unittest.TestCase):
    """Every generated company-year: score reproducible, label and headline honest."""

    @classmethod
    def setUpClass(cls):
        cls.reports = sorted({(t, p) for t, p, _ in W._generated_reports()})
        if not cls.reports:
            raise unittest.SkipTest("no generated reports on disk")
        cls.bundles = {key: W.load_bundle(*key) for key in cls.reports}

    def test_more_than_one_company_and_period_are_covered(self):
        self.assertGreater(len({t for t, _ in self.reports}), 1)
        self.assertGreater(len({p for _, p in self.reports}), 1)

    def test_every_score_reconciles_with_its_records(self):
        for key, bundle in self.bundles.items():
            t = bundle["trust"]
            with self.subTest(report=key):
                self.assertEqual(recompute(t), t["trust_score"])
                self.assertTrue(t["calculation"].endswith(f"= {t['trust_score']}"))
                results = (bundle.get("verification") or [])
                c = t["components"]
                self.assertEqual(c["total_claims"],
                                 c["pdf_confirmed_claims"] + c["limited_independence_claims"]
                                 + c["contradicted_claims"] + c["unverifiable_claims"])
                self.assertTrue(results is not None)

    def test_labels_and_headlines_are_supported_by_the_records(self):
        for key, bundle in self.bundles.items():
            t = bundle["trust"]
            c = t["components"]
            with self.subTest(report=key):
                self.assertTrue(label_is_honest(t), t["status_label"])
                self.assertNotRegex(t["headline"], re.compile(r"every figure", re.I))
                if c["limited_independence_claims"]:
                    self.assertIn("same extracted data", t["headline"])
                if c["independent_unexplained_mismatches"]:
                    self.assertIn("disagree", t["headline"])
                if c["contradicted_claims"]:
                    self.assertEqual(t["status_label"], "Contradictions found")

    def test_same_rule_across_generation_modes(self):
        by_mode = {}
        for key, bundle in self.bundles.items():
            by_mode.setdefault(bundle["report"].get("generation_mode"), []).append(bundle["trust"])
        for mode, trusts in by_mode.items():
            for t in trusts:
                with self.subTest(mode=mode):
                    self.assertEqual(recompute(t), t["trust_score"])


if __name__ == "__main__":
    unittest.main()
