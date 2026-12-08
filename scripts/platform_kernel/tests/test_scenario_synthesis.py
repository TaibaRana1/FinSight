"""Phase 3 Step 3 — scenario-aware cross-module synthesis."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from platform_kernel.adapters.ccai_peer import ccai_artefacts_available  # noqa: E402
from platform_kernel.adapters.cause_identification import (  # noqa: E402
    causes_artefacts_available,
)
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available  # noqa: E402
from platform_kernel.dossier.scenario_synthesis import (  # noqa: E402
    SCENARIO_CLASSIFICATIONS,
    build_financial_scenarios,
)
from platform_kernel.dossier.service import build_company_dossier  # noqa: E402
from platform_kernel.dossier.synthesis import synthesize_relationships  # noqa: E402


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


def _claim(metric_id: str, period: str, status: str, *, fully_verified: bool, fid: str) -> dict:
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


class ScenarioUnitTests(unittest.TestCase):
    def test_company_increase_versus_peer_higher_usable(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.0, "m25"),
            _metric("current_ratio", "FY2024", 2.0, "m24"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("current_ratio", "FY2025", "higher", "p1", evidence_available=True),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        exact = [
            s
            for s in out["scenarios"]
            if s["scenario_id"].startswith("scenario::TEST::exact::current_ratio")
        ]
        self.assertTrue(exact)
        self.assertEqual(exact[0]["company_direction"], "increasing")
        self.assertEqual(exact[0]["peer_direction"], "company_higher_vs_peers")
        self.assertEqual(exact[0]["scenario_classification"], "company_specific_candidate")
        self.assertFalse(exact[0]["causation_claimed"])

    def test_company_increase_versus_peer_lower(self):
        findings = [
            _metric("gross_profit_margin", "FY2025", 40.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 30.0, "g24"),
            _claim("gross_profit_margin", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("gross_profit_margin", "FY2025", "lower", "p1", evidence_available=True),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        exact = [
            s
            for s in out["scenarios"]
            if "exact::gross_profit_margin" in s["scenario_id"]
        ]
        self.assertTrue(exact)
        self.assertEqual(exact[0]["peer_direction"], "company_lower_vs_peers")
        self.assertEqual(exact[0]["scenario_classification"], "company_specific_candidate")

    def test_company_increase_insufficient_peer_evidence(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.0, "m25"),
            _metric("current_ratio", "FY2024", 2.0, "m24"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer(
                "current_ratio",
                "FY2025",
                "higher",
                "p1",
                evidence_available=False,
                peer_group_size=4,
            ),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        exact = [
            s
            for s in out["scenarios"]
            if "exact::current_ratio" in s["scenario_id"] and "p1" in s["scenario_id"]
        ]
        self.assertTrue(exact)
        self.assertEqual(exact[0]["scenario_classification"], "insufficient_evidence")
        self.assertEqual(exact[0]["peer_direction"], "attenuated_peer_signal")
        self.assertEqual(exact[0]["evidence_quality"], "attenuated_peer_evidence")

    def test_conflicting_financial_indicators(self):
        findings = [
            _metric("revenue_growth", "FY2025", -2.5, "rg"),
            _metric("gross_profit_margin", "FY2025", 39.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 29.0, "g24"),
            _metric("net_profit_margin", "FY2025", 30.0, "n25"),
            _metric("net_profit_margin", "FY2024", 20.0, "n24"),
            _claim("revenue_growth", "FY2025", "supported", fully_verified=True, fid="c1"),
            _claim("gross_profit_margin", "FY2025", "supported", fully_verified=True, fid="c2"),
            _claim("net_profit_margin", "FY2025", "supported", fully_verified=True, fid="c3"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        combos = [
            s
            for s in out["scenarios"]
            if "revenue_decline_margin_expansion" in s["scenario_id"]
        ]
        self.assertEqual(len(combos), 1)
        self.assertEqual(combos[0]["scenario_classification"], "contradictory_signals")
        self.assertTrue(combos[0]["competing_explanations"])

    def test_incompatible_de_definitions(self):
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
            _peer("debt_to_equity", "FY2025", "lower", "pde", evidence_available=True),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        guards = [s for s in out["scenarios"] if "incompatible_de" in s["scenario_id"]]
        self.assertTrue(guards)
        self.assertEqual(guards[0]["evidence_quality"], "definition_incompatible")
        self.assertEqual(guards[0]["scenario_classification"], "insufficient_evidence")
        # Must not create exact D/E peer join as company_specific.
        for s in out["scenarios"]:
            if "debt_to_equity_total_liabilities" in (s.get("metrics_involved") or []):
                if s.get("compatibility") == "exact_definition":
                    self.fail("Incompatible D/E must not be exact-joined")

    def test_inconclusive_trust_verification_retained(self):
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
            _temporal("long_term_borrowings", "FY2025", "ANOMALOUS", "INCREASE", "t1"),
            _temporal("finance_cost", "FY2025", "WATCH", "INCREASE", "t2"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        finance = [
            s for s in out["scenarios"] if "finance_cost_leverage" in s["scenario_id"]
        ]
        self.assertTrue(finance)
        self.assertTrue(
            any("inconclusive" in x.lower() for x in finance[0]["verification_limitations"])
        )

    def test_missing_ccai_and_small_peer_sample(self):
        findings = [
            _metric("current_ratio", "FY2025", 2.5, "m25"),
            _metric("current_ratio", "FY2024", 2.0, "m24"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        exact = [s for s in out["scenarios"] if "exact::current_ratio" in s["scenario_id"]]
        self.assertTrue(exact)
        self.assertEqual(exact[0]["peer_direction"], "no_comparable_evidence")
        self.assertEqual(exact[0]["scenario_classification"], "insufficient_evidence")
        self.assertNotIn(
            "peer_aligned_candidate",
            {s["scenario_classification"] for s in out["scenarios"]},
        )
        self.assertNotIn(
            "industry_wide_candidate",
            {s["scenario_classification"] for s in out["scenarios"]},
        )

        findings2 = findings + [
            _peer(
                "current_ratio",
                "FY2025",
                "higher",
                "p1",
                evidence_available=True,
                small_peer_group=True,
                peer_group_size=2,
            )
        ]
        out2 = build_financial_scenarios(findings2, company_id="TEST")
        small = [
            s
            for s in out2["scenarios"]
            if "exact::current_ratio" in s["scenario_id"] and "p1" in s["scenario_id"]
        ]
        self.assertTrue(small)
        self.assertEqual(small[0]["peer_direction"], "insufficient_sample")
        self.assertEqual(small[0]["scenario_classification"], "insufficient_evidence")

    def test_missing_peer_data_not_industry_normal(self):
        findings = [
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t1"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        related = [
            s
            for s in out["scenarios"]
            if s.get("compatibility") == "related_family_not_equivalent"
        ]
        self.assertTrue(related)
        self.assertTrue(
            any(
                "industry" in c.lower()
                for s in related
                for c in (s.get("cannot_conclude") or [])
            )
        )
        self.assertFalse(
            any(s.get("industry_inferred_from_missing_anomaly") for s in related)
        )

    def test_deterministic_scenario_generation(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.0, "m25"),
            _metric("current_ratio", "FY2024", 2.5, "m24"),
            _claim("current_ratio", "FY2025", "supported", fully_verified=True, fid="c1"),
            _peer("current_ratio", "FY2025", "higher", "p1"),
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t1"),
            _temporal("long_term_borrowings", "FY2025", "ANOMALOUS", "INCREASE", "t2"),
        ]
        a = build_financial_scenarios(copy.deepcopy(findings), company_id="TEST")
        b = build_financial_scenarios(copy.deepcopy(findings), company_id="TEST")
        self.assertEqual(a["scenarios"], b["scenarios"])
        self.assertTrue(a["methodology"]["deterministic"])
        self.assertFalse(a["methodology"]["llm_used"])

        synth = synthesize_relationships(copy.deepcopy(findings), company_id="TEST")
        self.assertIn("scenarios", synth)
        self.assertGreater(synth["scenario_count"], 0)
        # Existing relationship schema preserved.
        self.assertIn("relationships", synth)
        self.assertIn("relationship_count", synth)

    def test_scenario_fields_present(self):
        findings = [
            _metric("revenue_growth", "FY2025", -1.0, "rg"),
            _metric("gross_profit_margin", "FY2025", 35.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 30.0, "g24"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        for s in out["scenarios"]:
            self.assertIn(s["scenario_classification"], SCENARIO_CLASSIFICATIONS)
            self.assertIn("company_direction", s)
            self.assertIn("peer_direction", s)
            self.assertIn("supporting_finding_ids", s)
            self.assertIn("verification_limitations", s)
            self.assertIn("interpretation", s)
            self.assertIn("evidence_quality", s)
            self.assertIn("periods_involved", s)
            self.assertFalse(s.get("causation_claimed"))

    def test_liquidity_wording_does_not_claim_margin_deterioration(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "cr25"),
            _metric("current_ratio", "FY2024", 2.9, "cr24"),
            _metric("gross_profit_margin", "FY2025", 39.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 29.0, "g24"),
            _metric("net_profit_margin", "FY2025", 30.0, "n25"),
            _metric("net_profit_margin", "FY2024", 20.0, "n24"),
            _metric("revenue_growth", "FY2025", -2.5, "rg"),
        ]
        out = build_financial_scenarios(findings, company_id="TEST")
        liq = [
            s
            for s in out["scenarios"]
            if "liquidity_up_profit_pressure" in s["scenario_id"]
        ]
        self.assertEqual(len(liq), 1)
        text = (liq[0]["title"] + " " + liq[0]["interpretation"]).lower()
        self.assertIn("revenue", text)
        self.assertIn("margins not deteriorating", text)
        self.assertIn("margins not deteriorating", liq[0]["title"].lower() + " " + liq[0]["interpretation"].lower())
        self.assertNotIn("profitability/revenue pressure", text)
        self.assertNotIn("offset profitability concerns", text)
        self.assertEqual(liq[0]["periods_involved"], ["FY2024", "FY2025"])

    def test_finance_cost_leverage_distinguishes_measures(self):
        findings = [
            _temporal("finance_cost", "FY2025", "WATCH", "INCREASE", "t_fc"),
            _temporal("long_term_borrowings", "FY2025", "ANOMALOUS", "INCREASE", "t_ltb"),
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
        out = build_financial_scenarios(findings, company_id="TEST")
        fin = [s for s in out["scenarios"] if "finance_cost_leverage" in s["scenario_id"]]
        self.assertEqual(len(fin), 1)
        text = (fin[0]["title"] + " " + fin[0]["interpretation"]).lower()
        self.assertIn("distinct", text)
        self.assertIn("finance_cost", text)
        self.assertIn("long_term_borrowings", text)
        self.assertIn("totalliabilities/equity", text)
        self.assertTrue(
            any("not interchangeable" in x.lower() for x in fin[0]["verification_limitations"])
        )
        self.assertEqual(fin[0]["periods_involved"], ["FY2024", "FY2025"])


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold missing")
class SysScenarioControlTests(unittest.TestCase):
    def test_sys_trust_only_no_peer_scenario_classes(self):
        dossier = build_company_dossier("SYS")
        content = dossier["sections"]["combined_findings_and_relationships"]["content"]
        scenarios = content.get("scenarios") or []
        classes = {s["scenario_classification"] for s in scenarios}
        self.assertNotIn("peer_aligned_candidate", classes)
        self.assertNotIn("industry_wide_candidate", classes)
        self.assertNotIn("company_specific_candidate", classes)
        for s in scenarios:
            self.assertEqual(s.get("peer_direction"), "no_comparable_evidence")
            self.assertEqual(s["scenario_classification"], "insufficient_evidence")
            self.assertIn(
                s.get("evidence_quality"),
                {
                    "company_only",
                    "verification_inconclusive",
                    "module_missing",
                    "definition_incompatible",
                    "attenuated_peer_evidence",
                    "insufficient_sample",
                    "fully_supported",  # Trust claim may be PDF-supported; peers still missing
                },
            )


@unittest.skipUnless(
    mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Need triad artefacts",
)
class KohcScenarioIntegrationTests(unittest.TestCase):
    def test_kohc_scenarios_cover_key_patterns(self):
        dossier = build_company_dossier("KOHC")
        content = dossier["sections"]["combined_findings_and_relationships"]["content"]
        scenarios = content.get("scenarios") or []
        self.assertGreater(len(scenarios), 0)
        # Existing relationships still present.
        self.assertGreater(content.get("relationship_count") or 0, 0)

        ids = " ".join(s["scenario_id"] for s in scenarios)
        self.assertIn("revenue_decline_margin_expansion", ids)
        self.assertIn("profit_up_borrowings_up", ids)
        self.assertIn("incompatible_de", ids)
        # Wording / period refinements for analyst-facing scenarios.
        by_sid = {s["scenario_id"]: s for s in scenarios}
        liq = by_sid.get("scenario::KOHC::combo::liquidity_up_profit_pressure::FY2025")
        fin = by_sid.get("scenario::KOHC::combo::finance_cost_leverage::FY2025")
        self.assertIsNotNone(liq)
        self.assertIsNotNone(fin)
        self.assertIn("margins not deteriorating", (liq["title"] + liq["interpretation"]).lower())
        self.assertIn("distinct", (fin["title"] + fin["interpretation"]).lower())
        self.assertIn("FY2024", liq.get("periods_involved") or [])
        self.assertIn("FY2025", liq.get("periods_involved") or [])
        self.assertTrue(any(s.get("periods_involved") for s in scenarios))

        # Attenuated peers must not yield peer_aligned / industry_wide.
        classes = {s["scenario_classification"] for s in scenarios}
        self.assertNotIn("peer_aligned_candidate", classes)
        self.assertNotIn("industry_wide_candidate", classes)

        # D/E verification limitation visible somewhere.
        de_related = [
            s
            for s in scenarios
            if "debt_to_equity" in " ".join(s.get("metrics_involved") or [])
            or "incompatible_de" in s["scenario_id"]
            or "finance_cost_leverage" in s["scenario_id"]
        ]
        self.assertTrue(
            any(
                any("inconclusive" in (x or "").lower() for x in (s.get("verification_limitations") or []))
                for s in de_related
            )
        )

        # Causation never claimed; Trust/Causes/CCAI finding counts unchanged by scenarios.
        for s in scenarios:
            self.assertFalse(s.get("causation_claimed"))
        self.assertGreater(dossier["module_execution"]["cause_identification"]["finding_count"], 0)
        self.assertGreater(dossier["module_execution"]["ccai"]["finding_count"], 0)
        self.assertGreater(dossier["module_execution"]["mid2_trust"]["finding_count"], 0)


if __name__ == "__main__":
    unittest.main()
