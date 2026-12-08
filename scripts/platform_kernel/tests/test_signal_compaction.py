"""Phase 3 Step 4 — evidence-preserving signal compaction."""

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
from platform_kernel.dossier.scenario_synthesis import build_financial_scenarios  # noqa: E402
from platform_kernel.dossier.service import build_company_dossier  # noqa: E402
from platform_kernel.dossier.signal_compaction import compact_signals  # noqa: E402


def _metric(metric_id: str, period: str, value: float, fid: str, *, basis: str = "separate") -> dict:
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
        "extras": {"value_basis": basis},
    }


def _claim(
    metric_id: str,
    period: str,
    status: str,
    *,
    fully_verified: bool,
    fid: str,
    claim_id: str,
    basis: str = "separate",
) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "claim_verification",
        "source_module": "mid2_trust",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": metric_id,
        "title": f"Claim {claim_id}",
        "description": "test",
        "status": status,
        "extras": {
            "claim_id": claim_id,
            "fully_verified": fully_verified,
            "display_label": status,
            "value_basis": basis,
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
    peer_group_size: int = 5,
    basis: str = "standalone",
) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "peer_anomaly",
        "source_module": "ccai",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": f"ccai_{panel}",
        "title": f"Peer {panel}",
        "description": "test",
        "status": "informational",
        "observed_value": 1.0,
        "extras": {
            "panel_metric": panel,
            "anomaly_direction": direction,
            "evidence_available": evidence_available,
            "small_peer_group": small_peer_group,
            "peer_group_size": peer_group_size,
            "reporting_basis": basis,
        },
    }


def _temporal(metric_id: str, period: str, classification: str, direction: str, fid: str, aid: str) -> dict:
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
        "extras": {
            "anomaly_id": aid,
            "anomaly_classification": classification,
            "change_direction": direction,
            "reporting_basis": "separate",
        },
    }


def _explanation(metric_id: str, period: str, fid: str, aid: str) -> dict:
    return {
        "finding_id": fid,
        "finding_type": "cause_identification",
        "source_module": "cause_identification",
        "company_id": "TEST",
        "reporting_period": period,
        "metric_id": metric_id,
        "title": f"Explanation: {metric_id}",
        "description": "test",
        "status": "informational",
        "extras": {"anomaly_id": aid, "reporting_basis": "separate"},
    }


class SignalCompactionUnitTests(unittest.TestCase):
    def test_genuine_duplicate_claim_grouping(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.31, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c4",
                claim_id="C004",
            ),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c12",
                claim_id="C012",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        self.assertGreaterEqual(out["compact_group_count"], 1)
        group = next(g for g in out["groups"] if g["metric_id"] == "current_ratio")
        self.assertEqual(group["compaction_kind"], "same_observation")
        self.assertEqual(len(group["original_finding_ids"]), 3)
        self.assertIn("c4", group["original_finding_ids"])
        self.assertIn("c12", group["original_finding_ids"])

    def test_metric_versus_verified_claim_identity(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.31, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c4",
                claim_id="C004",
            ),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c12",
                claim_id="C012",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        group = next(g for g in out["groups"] if g["metric_id"] == "current_ratio")
        roles = {
            m["finding_id"]: m.get("evidence_role")
            for m in (group.get("supporting_findings") or [])
        }
        self.assertEqual(roles["m1"], "calculated_metric")
        self.assertEqual(roles["c4"], "supporting_report_claim")
        self.assertEqual(roles["c12"], "supporting_report_claim")
        blob = (
            (group.get("description") or "")
            + " "
            + (group.get("compaction_reason") or "")
        ).lower()
        self.assertIn("calculated", blob)
        self.assertIn("distinct", blob)
        self.assertIn("not duplicate evidence of the same kind", blob)
        # Identities remain separate finding_ids.
        self.assertEqual(len(set(group["original_finding_ids"])), 3)

    def test_different_periods_remain_separate(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "m25"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c25",
                claim_id="C25",
            ),
            _metric("current_ratio", "FY2024", 2.9, "m24", basis="restated"),
            _claim(
                "current_ratio",
                "FY2024",
                "supported",
                fully_verified=True,
                fid="c24",
                claim_id="C24",
                basis="restated",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        periods = {
            g["reporting_period"]
            for g in out["groups"]
            if g.get("metric_id") == "current_ratio"
            and g["compaction_kind"] in {"same_observation", "related_display"}
        }
        self.assertIn("FY2025", periods)
        self.assertIn("FY2024", periods)

    def test_incompatible_de_remain_separate_definitions(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.39, "d25"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c10",
                claim_id="C010",
            ),
            _peer("debt_to_equity", "FY2025", "lower", "pde", evidence_available=False),
        ]
        out = compact_signals(findings, company_id="TEST")
        incompat = [g for g in out["groups"] if g["group_id"].endswith("incompatible_de")]
        self.assertTrue(incompat)
        blob = (
            (incompat[0].get("evidence_quality") or "")
            + (incompat[0].get("compaction_reason") or "")
            + " ".join(incompat[0].get("verification_limitations") or [])
        ).lower()
        self.assertIn("incompatible", blob)
        # Must not create exact same_observation merging Trust D/E with peer D/E.
        for g in out["groups"]:
            if g["compaction_kind"] == "same_observation":
                modules = set(g.get("source_modules") or [])
                self.assertFalse(modules >= {"mid2_trust", "ccai"})

    def test_standalone_vs_consolidated_separation(self):
        findings = [
            _metric("current_ratio", "FY2025", 2.0, "m_sep", basis="separate"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c_sep",
                claim_id="Cs",
                basis="separate",
            ),
            _metric("current_ratio", "FY2025", 3.0, "m_con", basis="consolidated"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c_con",
                claim_id="Cc",
                basis="consolidated",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        groups = [
            g
            for g in out["groups"]
            if g.get("metric_id") == "current_ratio" and g["compaction_kind"] == "same_observation"
        ]
        self.assertEqual(len(groups), 2)
        id_sets = [set(g["original_finding_ids"]) for g in groups]
        self.assertTrue(any("m_sep" in s and "c_sep" in s for s in id_sets))
        self.assertTrue(any("m_con" in s and "c_con" in s for s in id_sets))

    def test_supported_and_inconclusive_not_merged(self):
        findings = [
            _metric("gross_profit_margin", "FY2025", 40.0, "m1"),
            _claim(
                "gross_profit_margin",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c_ok",
                claim_id="Cok",
            ),
            _claim(
                "gross_profit_margin",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c_bad",
                claim_id="Cbad",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        # Supported family bundles with metric; inconclusive claim remains out or separate.
        for g in out["groups"]:
            ids = set(g.get("original_finding_ids") or [])
            if "c_ok" in ids and "c_bad" in ids and g["compaction_kind"] == "same_observation":
                self.fail("Supported and inconclusive claims must not share a same_observation group")

    def test_conflict_theme_preserves_opposing_findings(self):
        findings = [
            _metric("revenue_growth", "FY2025", -2.5, "rg"),
            _metric("gross_profit_margin", "FY2025", 39.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 29.0, "g24"),
            _claim(
                "revenue_growth",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="crg",
                claim_id="Crg",
            ),
            _claim(
                "gross_profit_margin",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="cg",
                claim_id="Cg",
            ),
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t_gp", "aid_gp"),
            _temporal("long_term_borrowings", "FY2025", "ANOMALOUS", "INCREASE", "t_ltb", "aid_ltb"),
            _explanation("gross_profit", "FY2025", "e_gp", "aid_gp"),
            _explanation("long_term_borrowings", "FY2025", "e_ltb", "aid_ltb"),
        ]
        scenarios = build_financial_scenarios(findings, company_id="TEST")["scenarios"]
        out = compact_signals(findings, company_id="TEST", scenarios=scenarios)
        conflicts = [g for g in out["groups"] if g["compaction_kind"] == "conflict_theme"]
        self.assertTrue(conflicts)
        self.assertTrue(any(g.get("conflicting_findings") for g in conflicts))
        for g in conflicts:
            self.assertFalse(g.get("causation_claimed"))

    def test_inconclusive_not_upgraded(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.39, "d25"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c10",
                claim_id="C010",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        group = next(g for g in out["groups"] if "debt_to_equity_total_liabilities" in (g.get("metric_id") or ""))
        self.assertEqual(group["evidence_quality"], "verification_inconclusive")
        self.assertTrue(any("inconclusive" in x.lower() for x in group["verification_limitations"]))

    def test_attenuated_peer_not_upgraded(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
                claim_id="C1",
            ),
            _peer(
                "current_ratio",
                "FY2025",
                "higher",
                "p1",
                evidence_available=False,
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        themes = [g for g in out["groups"] if g["group_id"].startswith("compact::TEST::theme::")]
        self.assertTrue(themes)
        self.assertIn(themes[0]["evidence_quality"], {"mixed_evidence_quality", "attenuated_peer_evidence"})
        peer_members = [
            m
            for m in (themes[0].get("related_findings") or [])
            if m.get("finding_id") == "p1"
        ]
        self.assertTrue(peer_members)
        self.assertEqual(peer_members[0]["evidence_quality"], "attenuated_peer_evidence")

    def test_missing_modules_not_negative(self):
        findings = [
            _metric("current_ratio", "FY2025", 2.5, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
                claim_id="C1",
            ),
        ]
        out = compact_signals(findings, company_id="TEST")
        for g in out["groups"]:
            self.assertNotIn("ccai", g.get("source_modules") or [])
            self.assertNotIn("cause_identification", g.get("source_modules") or [])
            self.assertNotEqual(g.get("evidence_quality"), "definition_incompatible")

    def test_traceability_and_deterministic(self):
        findings = [
            _metric("net_profit_margin", "FY2025", 30.0, "m1"),
            _claim(
                "net_profit_margin",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
                claim_id="C1",
            ),
            _claim(
                "net_profit_margin",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c2",
                claim_id="C2",
            ),
            _temporal("revenue", "FY2024", "WATCH", "DECREASE", "t1", "aid1"),
            _explanation("revenue", "FY2024", "e1", "aid1"),
        ]
        a = compact_signals(copy.deepcopy(findings), company_id="TEST")
        b = compact_signals(copy.deepcopy(findings), company_id="TEST")
        self.assertEqual(a["groups"], b["groups"])
        self.assertEqual(a["counts"], b["counts"])
        all_ids = {f["finding_id"] for f in findings}
        for g in a["groups"]:
            for fid in g["original_finding_ids"]:
                self.assertIn(fid, all_ids)

    def test_unique_and_group_member_count_calculation(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
                claim_id="C1",
            ),
            _peer(
                "current_ratio",
                "FY2025",
                "higher",
                "p1",
                evidence_available=False,
            ),
            _temporal("gross_profit", "FY2025", "ANOMALOUS", "INCREASE", "t1", "aid1"),
            _explanation("gross_profit", "FY2025", "e1", "aid1"),
        ]
        scenarios = [
            {
                "scenario_id": "scenario::TEST::combo::demo::FY2025",
                "scenario_classification": "contradictory_signals",
                "title": "Demo conflict",
                "interpretation": "Opposing signals retained.",
                "metrics_involved": ["current_ratio", "gross_profit"],
                "reporting_period": "FY2025",
                "periods_involved": ["FY2024", "FY2025"],
                "supporting_finding_ids": ["m1", "t1"],
                "verification_limitations": [
                    "Signed-expense caveat for demo.",
                    "Missing evidence caveat.",
                ],
                "competing_explanations": ["A", "B"],
                "cannot_conclude": ["No causation."],
            }
        ]
        out = compact_signals(findings, company_id="TEST", scenarios=scenarios)
        slot_sum = sum(len(g.get("original_finding_ids") or []) for g in out["groups"])
        unique = set()
        for g in out["groups"]:
            unique.update(g.get("original_finding_ids") or [])
        self.assertEqual(out["group_member_count"], slot_sum)
        self.assertEqual(out["unique_findings_represented"], len(unique))
        self.assertEqual(out["findings_represented_in_groups"], len(unique))
        self.assertEqual(out["counts"]["group_member_count"], slot_sum)
        self.assertEqual(out["counts"]["unique_findings_represented"], len(unique))
        # Overlaps: Trust CR appears in theme + conflict; temporal may appear in causes + conflict.
        self.assertGreaterEqual(out["overlapping_finding_count"], 1)
        self.assertLess(
            out["unique_findings_represented"],
            out["group_member_count"],
        )
        self.assertNotEqual(
            out["group_member_count"],
            out["unique_findings_represented"],
            "Must not treat overlapping memberships as unique findings",
        )

    def test_overlapping_compact_groups_explicit(self):
        findings = [
            _metric("current_ratio", "FY2025", 3.3, "m1"),
            _claim(
                "current_ratio",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="c1",
                claim_id="C1",
            ),
            _peer("current_ratio", "FY2025", "higher", "p1", evidence_available=False),
        ]
        scenarios = [
            {
                "scenario_id": "scenario::TEST::combo::cr_conflict::FY2025",
                "scenario_classification": "contradictory_signals",
                "title": "CR conflict theme",
                "interpretation": "Conflict retained.",
                "metrics_involved": ["current_ratio"],
                "reporting_period": "FY2025",
                "periods_involved": ["FY2025"],
                "supporting_finding_ids": ["m1", "c1"],
                "verification_limitations": [],
                "competing_explanations": [],
                "cannot_conclude": [],
            }
        ]
        out = compact_signals(findings, company_id="TEST", scenarios=scenarios)
        appearances = {}
        for g in out["groups"]:
            for fid in g.get("original_finding_ids") or []:
                appearances.setdefault(fid, []).append(g["group_id"])
        self.assertGreaterEqual(len(appearances.get("m1") or []), 2)
        self.assertIn("m1", out["overlapping_finding_ids"])
        self.assertEqual(
            out["overlapping_finding_count"],
            len(out["overlapping_finding_ids"]),
        )

    def test_complete_limitation_visibility_and_traceability(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.39, "d25"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c10",
                claim_id="C010",
            ),
            _peer("debt_to_equity", "FY2022", "lower", "pde22", evidence_available=False),
            _peer("debt_to_equity", "FY2025", "lower", "pde25", evidence_available=False),
        ]
        out = compact_signals(findings, company_id="TEST")
        incompat = next(g for g in out["groups"] if g["group_id"].endswith("incompatible_de"))
        texts = incompat["verification_limitations"]
        items = incompat["verification_limitation_items"]
        self.assertEqual(len(texts), len(items))
        self.assertGreaterEqual(len(texts), 3)
        self.assertTrue(any("inconclusive" in t.lower() for t in texts))
        self.assertTrue(any("attenuated" in t.lower() for t in texts))
        self.assertTrue(any("incompatible" in t.lower() or "≠" in t for t in texts))
        # At least one limitation traces to the inconclusive claim finding.
        self.assertTrue(
            any("c10" in (item.get("finding_ids") or []) for item in items)
        )
        self.assertEqual(incompat["evidence_quality"], "definition_incompatible")

    def test_mixed_period_and_fy2022_guard_periods(self):
        findings = [
            _metric("debt_to_equity_total_liabilities", "FY2025", 0.39, "d25"),
            _metric("debt_to_equity_total_liabilities", "FY2022", 0.5, "d22"),
            _claim(
                "debt_to_equity_total_liabilities",
                "FY2025",
                "inconclusive",
                fully_verified=False,
                fid="c10",
                claim_id="C010",
            ),
            _peer("debt_to_equity", "FY2022", "lower", "pde22", evidence_available=False),
            _peer("debt_to_equity", "FY2025", "lower", "pde25", evidence_available=False),
            _metric("revenue_growth", "FY2025", -1.0, "rg"),
            _metric("gross_profit_margin", "FY2025", 40.0, "g25"),
            _metric("gross_profit_margin", "FY2024", 30.0, "g24"),
            _claim(
                "revenue_growth",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="crg",
                claim_id="Crg",
            ),
            _claim(
                "gross_profit_margin",
                "FY2025",
                "supported",
                fully_verified=True,
                fid="cg",
                claim_id="Cg",
            ),
        ]
        scenarios = build_financial_scenarios(findings, company_id="TEST")["scenarios"]
        out = compact_signals(findings, company_id="TEST", scenarios=scenarios)
        incompat = next(g for g in out["groups"] if g["group_id"].endswith("incompatible_de"))
        self.assertIn("FY2022", incompat["periods_involved"])
        self.assertIn("FY2025", incompat["periods_involved"])
        # Finding-specific periods remain on members (not relabeled).
        member_periods = {
            m.get("finding_id"): m.get("reporting_period")
            for m in (incompat.get("related_findings") or [])
        }
        self.assertEqual(member_periods.get("d22"), "FY2022")
        self.assertEqual(member_periods.get("d25"), "FY2025")

        mixed = [
            g
            for g in out["groups"]
            if g.get("compaction_kind") == "conflict_theme"
            and set(g.get("periods_involved") or []) >= {"FY2024", "FY2025"}
        ]
        # If scenario engine emitted a mixed-period conflict, compaction must preserve it.
        if mixed:
            self.assertTrue(all("FY2024" in g["periods_involved"] for g in mixed))
            self.assertTrue(all("FY2025" in g["periods_involved"] for g in mixed))

        for g in out["groups"]:
            self.assertIn("periods_involved", g)
            self.assertIsInstance(g["periods_involved"], list)


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold missing")
class SysCompactionRegressionTests(unittest.TestCase):
    def test_sys_preserves_trust_only(self):
        d = build_company_dossier("SYS")
        self.assertEqual(d["module_execution"]["mid2_trust"]["finding_count"], 33)
        self.assertEqual(len([f for f in d["findings"] if f.get("source_module") == "mid2_trust"]), 33)
        self.assertFalse(any(f.get("source_module") == "ccai" for f in d["findings"]))
        self.assertFalse(
            any(f.get("source_module") == "cause_identification" for f in d["findings"])
        )
        section = d["sections"]["compact_signals"]["content"]
        self.assertEqual(section["original_finding_count"], 33)
        self.assertEqual(section["unique_findings_represented"], 21)
        self.assertEqual(section["group_member_count"], 21)
        self.assertEqual(section["overlapping_finding_count"], 0)
        self.assertEqual(section["uncompacted_finding_count"], 12)
        self.assertGreater(section["compact_group_count"], 0)
        for g in section["groups"]:
            self.assertNotIn("ccai", g.get("source_modules") or [])
            self.assertNotIn("cause_identification", g.get("source_modules") or [])
            # No peer conclusions from missing peers.
            self.assertNotIn(
                "company_specific_candidate",
                str(g.get("compaction_kind")),
            )
            self.assertIn("periods_involved", g)


@unittest.skipUnless(
    mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Need triad artefacts",
)
class KohcCompactionRegressionTests(unittest.TestCase):
    def test_kohc_preserves_all_findings_and_conflicts(self):
        d = build_company_dossier("KOHC")
        self.assertEqual(d["module_execution"]["mid2_trust"]["finding_count"], 31)
        self.assertEqual(d["module_execution"]["cause_identification"]["finding_count"], 14)
        self.assertEqual(d["module_execution"]["ccai"]["finding_count"], 16)
        self.assertEqual(len(d["findings"]), 61)

        section = d["sections"]["compact_signals"]["content"]
        self.assertEqual(section["original_finding_count"], 61)
        self.assertEqual(section["unique_findings_represented"], 40)
        self.assertEqual(section["findings_represented_in_groups"], 40)
        self.assertEqual(section["group_member_count"], 61)
        self.assertEqual(section["overlapping_finding_count"], 14)
        self.assertEqual(section["uncompacted_finding_count"], 21)
        self.assertGreater(section["compact_group_count"], 0)
        self.assertLess(
            section["unique_findings_represented"],
            section["group_member_count"],
        )

        kinds = {g["compaction_kind"] for g in section["groups"]}
        self.assertIn("same_observation", kinds)
        self.assertIn("conflict_theme", kinds)

        titles = " ".join(g.get("title") or "" for g in section["groups"]).lower()
        self.assertTrue("revenue" in titles and "margin" in titles)
        # Inconclusive D/E retained somewhere.
        de_text = " ".join(
            " ".join(g.get("verification_limitations") or []) for g in section["groups"]
        ).lower()
        self.assertIn("inconclusive", de_text)
        # Attenuated peer retained.
        self.assertTrue(
            any(
                "attenuated" in (g.get("evidence_quality") or "")
                or any(
                    "attenuated" in (m.get("evidence_quality") or "")
                    for m in (g.get("related_findings") or [])
                )
                or any("evidence_available=False" in x for x in (g.get("verification_limitations") or []))
                for g in section["groups"]
            )
        )
        # Full limitation items retained (no silent drop); D/E guard has ≥4.
        incompat = next(
            g for g in section["groups"] if g["group_id"].endswith("incompatible_de")
        )
        self.assertGreaterEqual(len(incompat["verification_limitations"]), 4)
        self.assertEqual(
            len(incompat["verification_limitations"]),
            len(incompat["verification_limitation_items"]),
        )
        self.assertIn("FY2022", incompat["periods_involved"])
        self.assertIn("FY2025", incompat["periods_involved"])

        # Mixed FY2024/FY2025 conflict themes preserve periods_involved.
        mixed = [
            g
            for g in section["groups"]
            if g.get("compaction_kind") == "conflict_theme"
            and "FY2024" in (g.get("periods_involved") or [])
            and "FY2025" in (g.get("periods_involved") or [])
        ]
        self.assertTrue(mixed)

        # Metric vs claim wording on a Trust same_observation group.
        trust_so = next(
            g
            for g in section["groups"]
            if g["compaction_kind"] == "same_observation"
            and any(
                m.get("evidence_role") == "calculated_metric"
                for m in (g.get("supporting_findings") or [])
            )
        )
        self.assertIn("calculated", (trust_so.get("description") or "").lower())

        # Relationships/scenarios unchanged counts still present.
        rel = d["sections"]["combined_findings_and_relationships"]["content"]
        self.assertGreater(rel.get("relationship_count") or 0, 0)
        self.assertGreater(rel.get("scenario_count") or 0, 0)
        # Scenario classifications unchanged by compaction refinement.
        for s in rel.get("scenarios") or []:
            self.assertIn(
                s.get("scenario_classification"),
                {
                    "company_specific_candidate",
                    "peer_aligned_candidate",
                    "industry_wide",
                    "contradictory_signals",
                    "insufficient_evidence",
                },
            )


if __name__ == "__main__":
    unittest.main()
