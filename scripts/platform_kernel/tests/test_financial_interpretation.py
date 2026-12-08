"""Phase 3 Step 2 — company-level financial interpretation engine."""

from __future__ import annotations

import copy
import unittest

from platform_kernel.dossier.interpretation import (
    ASSESSMENTS,
    build_financial_interpretation,
)
from platform_kernel.dossier.service import build_company_dossier
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available


def _metric(metric_id: str, period: str, value: float, fid: str) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "financial_metric",
        "source_module": "mid2_trust",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": metric_id,
        "title": metric_id,
        "description": "test",
        "status": "informational",
        "observed_value": value,
        "extras": {},
    }


def _claim(
    metric_id: str,
    period: str,
    status: str,
    *,
    fully_verified: bool,
    fid: str,
) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "claim_verification",
        "source_module": "mid2_trust",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": metric_id,
        "title": metric_id,
        "description": "test",
        "status": status,
        "extras": {
            "claim_id": fid,
            "fully_verified": fully_verified,
            "display_label": status,
            "pdf_outcome": "Supported" if fully_verified else "Unverifiable",
            "agreement_status": "supported",
        },
    }


def _peer(
    panel: str,
    period: str,
    direction: str,
    fid: str,
    *,
    evidence_available: bool = True,
    small_peer_group: bool = False,
    peer_group_size: int | None = 5,
) -> dict:
    extras = {
        "panel_metric": panel,
        "anomaly_direction": direction,
        "evidence_available": evidence_available,
        "small_peer_group": small_peer_group,
    }
    if peer_group_size is not None:
        extras["peer_group_size"] = peer_group_size
    return {
        "finding_id": fid,
        "finding_type": "peer_anomaly",
        "source_module": "ccai",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": f"ccai_{panel}",
        "title": f"Peer anomaly: {panel} — {direction}",
        "description": "test",
        "status": "informational",
        "observed_value": 1.0,
        "extras": extras,
    }


def _temporal(metric_id: str, period: str, classification: str, direction: str, fid: str) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "temporal_anomaly",
        "source_module": "cause_identification",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": metric_id,
        "title": f"{classification}: {metric_id}",
        "description": "test",
        "status": "unresolved",
        "observed_value": 1.0,
        "reference_value": 0.5,
        "extras": {
            "anomaly_classification": classification,
            "change_direction": direction,
        },
    }


class InterpretationUnitTests(unittest.TestCase):
    def test_strong_liquidity_evidence(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "m1"),
            _metric("current_ratio", "FY2024", 2.9, "m0"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("current_ratio", "FY2025", "higher", "p1"),
            _peer("quick_ratio", "FY2025", "higher", "p2"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "completed_with_findings"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        liq = next(c for c in out["categories"] if c["category_id"] == "liquidity")
        self.assertEqual(liq["assessment"], "strong")
        self.assertTrue(liq["positive_signals"])

    def test_weak_liquidity_evidence(self):
        findings = [
            _metric("current_ratio", "FY2025", 0.7, "m1"),
            _metric("current_ratio", "FY2024", 1.2, "m0"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("current_ratio", "FY2025", "lower", "p1"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "completed_with_findings"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        liq = next(c for c in out["categories"] if c["category_id"] == "liquidity")
        self.assertEqual(liq["assessment"], "weak")

    def test_mixed_profitability_signals(self):
        findings = [
            _metric("gross_profit_margin", "FY2025", 40.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 30.0, "g24"),
            _metric("net_profit_margin", "FY2025", 10.0, "n25"),
            _metric("net_profit_margin", "FY2024", 20.0, "n24"),
            _metric("revenue_growth", "FY2025", -5.0, "rg"),
            _claim("gross_profit_margin", "FY2025", "supported", fully_verified=True, fid="c1"),
            _claim("net_profit_margin", "FY2025", "supported", fully_verified=True, fid="c2"),
            _claim("revenue_growth", "FY2025", "supported", fully_verified=True, fid="c3"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        prof = next(c for c in out["categories"] if c["category_id"] == "profitability")
        self.assertEqual(prof["assessment"], "mixed")

    def test_increasing_leverage(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.6, "d25"),
            _metric("debt_to_equity_total_liabilities", "FY2024", 0.4, "d24"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
            ),
            _temporal(
                "long_term_borrowings",
                "FY2025",
                "ANOMALOUS",
                "INCREASE",
                "t1",
            ),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "cause_identification": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
            },
        )
        sol = next(c for c in out["categories"] if c["category_id"] == "solvency_leverage")
        self.assertEqual(sol["assessment"], "weak")
        self.assertTrue(any("borrowings" in s.lower() for s in sol["negative_signals"]))

    def test_missing_cash_flow_evidence(self):
        out = build_financial_interpretation(
            company_id="TEST",
            findings=[],
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        eq = next(c for c in out["categories"] if c["category_id"] == "earnings_quality")
        self.assertEqual(eq["assessment"], "insufficient_evidence")
        self.assertTrue(any("cash-flow" in m.lower() for m in eq["missing_information"]))

    def test_inconclusive_trust_verification(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.39, "d25"),
            _metric("debt_to_equity_total_liabilities", "FY2024", 0.43, "d24"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c10",
            ),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        sol = next(c for c in out["categories"] if c["category_id"] == "solvency_leverage")
        self.assertTrue(sol["verification_limitations"])
        self.assertTrue(
            any("not fully PDF-verified" in x for x in sol["verification_limitations"])
        )
        rel = next(c for c in out["categories"] if c["category_id"] == "data_reliability")
        self.assertIn(rel["assessment"], {"mixed", "weak", "moderate"})

    def test_missing_peer_data(self):
        out = build_financial_interpretation(
            company_id="TEST",
            findings=[_metric("current_ratio", "FY2025", 2.0, "m1")],
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        peer = next(c for c in out["categories"] if c["category_id"] == "peer_relative_position")
        self.assertEqual(peer["assessment"], "insufficient_evidence")

    def test_missing_temporal_data(self):
        out = build_financial_interpretation(
            company_id="TEST",
            findings=[],
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        hist = next(
            c for c in out["categories"] if c["category_id"] == "historical_financial_changes"
        )
        self.assertEqual(hist["assessment"], "insufficient_evidence")

    def test_no_invented_metrics(self):
        out = build_financial_interpretation(
            company_id="TEST",
            findings=[],
            module_execution={
                "mid2_trust": {"state": "not_integrated"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        for cat in out["categories"]:
            for ev in cat["supporting_evidence"]:
                self.assertIsNotNone(ev.get("kind"))
            self.assertIn(cat["assessment"], ASSESSMENTS)

    def test_deterministic_repeated_runs(self):
        findings = [
            _metric("current_ratio", "FY2025", 2.5, "m1"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
        ]
        modules = {
            "mid2_trust": {"state": "completed_with_findings"},
            "ccai": {"state": "not_integrated"},
            "cause_identification": {"state": "not_integrated"},
        }
        a = build_financial_interpretation(
            company_id="TEST", findings=copy.deepcopy(findings), module_execution=modules
        )
        b = build_financial_interpretation(
            company_id="TEST", findings=copy.deepcopy(findings), module_execution=modules
        )
        self.assertEqual(a["categories"], b["categories"])
        self.assertEqual(a["company_level"], b["company_level"])
        self.assertTrue(a["deterministic"])
        self.assertFalse(a["llm_used"])

    def test_critical_negative_not_hidden_by_minor_positives(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.30, "d25"),
            _metric("debt_to_equity_total_liabilities", "FY2024", 0.40, "d24"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
            ),
            _temporal("long_term_borrowings", "FY2025", "ANOMALOUS", "INCREASE", "t1"),
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t2"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "cause_identification": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
            },
        )
        sol = next(c for c in out["categories"] if c["category_id"] == "solvency_leverage")
        # D/E decline (+1) cannot outweigh critical borrowings increase.
        self.assertEqual(sol["assessment"], "mixed")
        self.assertIn("critical negative", sol["assessment_reason"])

    def test_single_noncritical_negative_is_moderate_not_weak(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.55, "d25"),
            _metric("debt_to_equity_total_liabilities", "FY2024", 0.49, "d24"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c1",
            ),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        sol = next(c for c in out["categories"] if c["category_id"] == "solvency_leverage")
        self.assertEqual(sol["assessment"], "moderate")
        self.assertIn("Single non-critical", sol["assessment_reason"])

    def test_conflicting_historical_and_peer_signals(self):
        findings = [
            _metric("gross_profit_margin", "FY2025", 35.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 30.0, "g24"),
            _claim("gross_profit_margin", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("gross_profit_margin", "FY2025", "lower", "p1"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "completed_with_findings"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        prof = next(c for c in out["categories"] if c["category_id"] == "profitability")
        self.assertEqual(prof["assessment"], "mixed")
        self.assertTrue(prof["positive_signals"])
        self.assertTrue(prof["negative_signals"])

    def test_small_peer_sample_is_attenuated(self):
        findings = [
            _peer(
                "operating_cash_flow_to_net_profit",
                "FY2025",
                "lower",
                "p1",
                evidence_available=True,
                small_peer_group=True,
                peer_group_size=2,
            )
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "completed_with_findings"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        eq = next(c for c in out["categories"] if c["category_id"] == "earnings_quality")
        self.assertEqual(eq["assessment"], "insufficient_evidence")
        self.assertTrue(eq["verification_limitations"])
        self.assertTrue(any("[attenuated" in s for s in eq["negative_signals"]))

    def test_unavailable_peer_evidence_not_counted(self):
        findings = [
            _peer(
                "current_ratio",
                "FY2025",
                "higher",
                "p1",
                evidence_available=False,
                peer_group_size=5,
            ),
            _peer(
                "quick_ratio",
                "FY2025",
                "higher",
                "p2",
                evidence_available=False,
                peer_group_size=5,
            ),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "completed_with_findings"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        peer = next(c for c in out["categories"] if c["category_id"] == "peer_relative_position")
        self.assertEqual(peer["assessment"], "insufficient_evidence")
        self.assertIn("attenuated", peer["assessment_reason"].lower())
        liq = next(c for c in out["categories"] if c["category_id"] == "liquidity")
        # Liquidity without Mid-2 CR and only attenuated peers → insufficient.
        self.assertEqual(liq["assessment"], "insufficient_evidence")

    def test_watch_and_signed_expense_are_neutral(self):
        findings = [
            _temporal("cost_of_sales", "FY2025", "WATCH", "DECREASE", "t1"),
            _temporal("finance_cost", "FY2025", "ANOMALOUS", "INCREASE", "t2"),
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t3"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "not_integrated"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "completed_with_findings"},
            },
        )
        hist = next(
            c for c in out["categories"] if c["category_id"] == "historical_financial_changes"
        )
        self.assertEqual(hist["assessment"], "moderate")
        self.assertTrue(hist["neutral_signals"])
        self.assertFalse(
            any("cost_of_sales" in s and "[attenuated" not in s for s in hist["positive_signals"])
        )
        sol = next(c for c in out["categories"] if c["category_id"] == "solvency_leverage")
        self.assertTrue(sol["neutral_signals"])
        self.assertNotEqual(sol["assessment"], "weak")

    def test_every_category_has_assessment_reason(self):
        findings = [
            _metric("current_ratio", "FY2025", 2.0, "m1"),
            _claim("current_ratio", "FY2025", "inconclusive", fully_verified=False, fid="c1"),
        ]
        out = build_financial_interpretation(
            company_id="TEST",
            findings=findings,
            module_execution={
                "mid2_trust": {"state": "completed_with_findings"},
                "ccai": {"state": "not_integrated"},
                "cause_identification": {"state": "not_integrated"},
            },
        )
        for cat in out["categories"]:
            self.assertTrue(cat.get("assessment_reason"), msg=cat["category_id"])
            self.assertIn(cat["assessment"], ASSESSMENTS)


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold missing")
class SysTrustOnlyInterpretationTests(unittest.TestCase):
    def test_sys_missing_causes_ccai_are_insufficient_not_weak(self):
        dossier = build_company_dossier("SYS")
        section = (dossier.get("sections") or {}).get("financial_interpretation") or {}
        self.assertTrue(section.get("available"))
        content = section.get("content") or {}
        by_id = {c["category_id"]: c for c in content.get("categories") or []}
        self.assertEqual(by_id["historical_financial_changes"]["assessment"], "insufficient_evidence")
        self.assertEqual(by_id["peer_relative_position"]["assessment"], "insufficient_evidence")
        self.assertEqual(by_id["earnings_quality"]["assessment"], "insufficient_evidence")
        # Missing Causes/CCAI must not fabricate negative financial performance.
        for cid in (
            "historical_financial_changes",
            "peer_relative_position",
            "earnings_quality",
        ):
            self.assertNotEqual(by_id[cid]["assessment"], "weak")
            self.assertTrue(by_id[cid]["missing_information"])
        # Trust-backed categories should still assess from metrics.
        self.assertIn(by_id["liquidity"]["assessment"], ASSESSMENTS)
        self.assertNotEqual(by_id["liquidity"]["assessment"], "insufficient_evidence")
        self.assertIn(by_id["data_reliability"]["assessment"], ASSESSMENTS)
        for cat in content.get("categories") or []:
            self.assertTrue(cat.get("assessment_reason"))


@unittest.skipUnless(
    mid2_artefacts_available(),
    "Need Mid-2 artefacts",
)
class KohcInterpretationIntegrationTests(unittest.TestCase):
    def test_kohc_interpretation_covers_expected_signals(self):
        try:
            dossier = build_company_dossier("KOHC")
        except Exception as exc:  # pragma: no cover
            self.skipTest(str(exc))
        if dossier["module_execution"]["mid2_trust"]["state"] != "completed_with_findings":
            self.skipTest("KOHC Trust not available")
        content = (dossier["sections"]["financial_interpretation"] or {})["content"]
        by_id = {c["category_id"]: c for c in content["categories"]}
        # Liquidity should not be insufficient given CR Trust evidence.
        self.assertNotEqual(by_id["liquidity"]["assessment"], "insufficient_evidence")
        # Earnings quality must not be "weak" from attenuated-only peer OCF/NP.
        eq = by_id["earnings_quality"]
        if eq["assessment"] == "weak":
            self.fail(
                "WEAK earnings quality requires primary cash-flow evidence; "
                f"got reason={eq.get('assessment_reason')} signals={eq.get('negative_signals')}"
            )
        # Peer category may be insufficient when all peers are attenuated.
        if dossier["module_execution"]["ccai"]["state"] == "completed_with_findings":
            peer = by_id["peer_relative_position"]
            self.assertIn(peer["assessment"], ASSESSMENTS)
            if peer["assessment"] == "insufficient_evidence":
                self.assertTrue(peer["verification_limitations"] or peer["missing_information"])
        if dossier["module_execution"]["cause_identification"]["state"] == "completed_with_findings":
            hist = by_id["historical_financial_changes"]
            self.assertIn(hist["assessment"], ASSESSMENTS)
            # WATCH/COS must not become positive performance votes.
            self.assertFalse(
                any(
                    "WATCH" in s and "cost_of_sales" in s and "[attenuated" not in s
                    for s in hist.get("positive_signals") or []
                )
            )
        # D/E inconclusive must appear as verification limitation.
        sol = by_id["solvency_leverage"]
        self.assertTrue(
            any("PDF-verified" in x or "verification" in x.lower() for x in sol["verification_limitations"])
            or any("inconclusive" in x.lower() for x in (content["company_level"].get("cannot_currently_conclude") or []))
        )
        for cat in content["categories"]:
            self.assertTrue(cat.get("assessment_reason"), msg=cat["category_id"])
        # Module outputs unchanged: Causes/CCAI finding counts still present.
        self.assertGreater(dossier["module_execution"]["cause_identification"]["finding_count"], 0)
        self.assertGreater(dossier["module_execution"]["ccai"]["finding_count"], 0)


if __name__ == "__main__":
    unittest.main()
