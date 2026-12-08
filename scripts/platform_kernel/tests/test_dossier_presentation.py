"""Phase 3 Step 5 — consolidated Financial Intelligence Dossier presentation."""

from __future__ import annotations

import copy
import re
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
from platform_kernel.dossier.presentation import (  # noqa: E402
    FORBIDDEN_CAUSAL_PHRASES,
    build_consolidated_presentation,
)
from platform_kernel.dossier.service import build_company_dossier  # noqa: E402


def _js_has_finding_links() -> bool:
    js = (REPO_ROOT / "static" / "dossier" / "dossier-app.js").read_text(encoding="utf-8")
    return "findingAnchor" in js and 'href="#finding-' in js


def _js_canonical_finding_ids_unique() -> tuple[bool, str]:
    """Canonical id=\"finding-...\" must appear only inside renderFindingsIndex."""
    js = (REPO_ROOT / "static" / "dossier" / "dossier-app.js").read_text(encoding="utf-8")
    # Split on function boundaries for render* helpers.
    marker = "function renderFindingsIndex"
    if marker not in js:
        return False, "renderFindingsIndex missing"
    before, _, after = js.partition(marker)
    # End of findings-index function: next top-level function render*
    end_match = re.search(r"\n  function render[A-Z]", after)
    index_body = after[: end_match.start()] if end_match else after
    outside = before + (after[end_match.start() :] if end_match else "")
    id_assign = re.compile(r'id=\\"finding-')
    outside_hits = id_assign.findall(outside)
    index_hits = id_assign.findall(index_body)
    if outside_hits:
        return False, f"non-index finding id assignments: {len(outside_hits)}"
    if len(index_hits) != 1:
        return False, f"expected exactly one canonical id assignment in index, got {len(index_hits)}"
    if 'href="#finding-' not in js:
        return False, "findingAnchor href targets missing"
    return True, "ok"


def _css_is_responsive() -> bool:
    css = (REPO_ROOT / "static" / "dossier" / "dossier.css").read_text(encoding="utf-8")
    return "@media (max-width: 800px)" in css and "dossier-stat-grid" in css


class PresentationUnitTests(unittest.TestCase):
    def test_canonical_finding_html_ids_only_on_findings_index(self):
        ok, detail = _js_canonical_finding_ids_unique()
        self.assertTrue(ok, detail)
        self.assertTrue(_js_has_finding_links())

    def test_deterministic_executive_summary_no_fabricated_metrics(self):
        company = {"company_id": "TEST", "display_name": "Test Co"}
        findings = [
            {
                "finding_id": "m1",
                "finding_type": "financial_metric",
                "source_module": "mid2_trust",
                "company_id": "TEST",
                "reporting_period": "FY2025",
                "metric_id": "current_ratio",
                "title": "CR",
                "description": "d",
                "status": "informational",
                "observed_value": 2.0,
                "extras": {},
            },
            {
                "finding_id": "c1",
                "finding_type": "claim_verification",
                "source_module": "mid2_trust",
                "company_id": "TEST",
                "reporting_period": "FY2025",
                "metric_id": "current_ratio",
                "title": "Claim",
                "description": "d",
                "status": "inconclusive",
                "extras": {"claim_id": "C1", "display_label": "Inconclusive"},
            },
        ]
        module_execution = {
            "mid2_trust": {
                "module_id": "mid2_trust",
                "label": "Trust",
                "state": "completed_with_findings",
                "detail": "ok",
                "finding_count": 2,
            },
            "cause_identification": {
                "module_id": "cause_identification",
                "label": "Causes",
                "state": "not_integrated",
                "detail": "not available",
                "finding_count": 0,
            },
            "ccai": {
                "module_id": "ccai",
                "label": "CCAI",
                "state": "not_integrated",
                "detail": "not available",
                "finding_count": 0,
            },
        }
        a = build_consolidated_presentation(
            company=company,
            findings=findings,
            module_execution=module_execution,
            interpretation={
                "company_level": {
                    "improving": ["current_ratio increasing"],
                    "cannot_currently_conclude": ["peer position unavailable"],
                }
            },
            scenarios=[
                {
                    "scenario_classification": "insufficient_evidence",
                    "title": "Demo",
                    "reporting_period": "FY2025",
                    "periods_involved": ["FY2024", "FY2025"],
                    "supporting_finding_ids": ["m1"],
                }
            ],
            compaction={
                "counts": {
                    "original_finding_count": 2,
                    "unique_findings_represented": 0,
                    "group_member_count": 0,
                    "overlapping_finding_count": 0,
                    "uncompacted_finding_count": 2,
                    "compact_group_count": 0,
                }
            },
        )
        b = build_consolidated_presentation(
            company=company,
            findings=copy.deepcopy(findings),
            module_execution=copy.deepcopy(module_execution),
            interpretation={
                "company_level": {
                    "improving": ["current_ratio increasing"],
                    "cannot_currently_conclude": ["peer position unavailable"],
                }
            },
            scenarios=[
                {
                    "scenario_classification": "insufficient_evidence",
                    "title": "Demo",
                    "reporting_period": "FY2025",
                    "periods_involved": ["FY2024", "FY2025"],
                    "supporting_finding_ids": ["m1"],
                }
            ],
            compaction={
                "counts": {
                    "original_finding_count": 2,
                    "unique_findings_represented": 0,
                    "group_member_count": 0,
                    "overlapping_finding_count": 0,
                    "uncompacted_finding_count": 2,
                    "compact_group_count": 0,
                }
            },
        )
        self.assertEqual(a, b)
        blob = " ".join(a["executive_intelligence"]["narrative_bullets"]).lower()
        for phrase in FORBIDDEN_CAUSAL_PHRASES:
            self.assertNotIn(phrase, blob)
        # No invented metric names beyond known finding metrics / interpretation strings.
        self.assertNotIn("ebitda_margin", blob)
        self.assertTrue(
            any(i["kind"] == "inconclusive_verification" for i in a["evidence_and_limitations"]["items"])
        )
        self.assertTrue(
            any(i["kind"] == "multi_period_comparison" for i in a["evidence_and_limitations"]["items"])
        )

    def test_ui_finding_links_and_responsive_css(self):
        self.assertTrue(_js_has_finding_links())
        ok, detail = _js_canonical_finding_ids_unique()
        self.assertTrue(ok, detail)
        self.assertTrue(_css_is_responsive())
        html = (REPO_ROOT / "templates" / "dossier" / "app.html").read_text(encoding="utf-8")
        self.assertIn("dossier-evidence-limitations", html)
        self.assertIn("dossier-findings-index", html)
        self.assertIn("dossier-toc", html)


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold missing")
class SysDossierPresentationTests(unittest.TestCase):
    def test_sys_trust_only_dossier_assembly(self):
        d = build_company_dossier("SYS")
        self.assertEqual(len(d["findings"]), 33)
        presentation = d["sections"]["consolidated_presentation"]["content"]
        self.assertTrue(presentation["research_coverage"]["trust_only"])
        states = {
            m["module_id"]: m["coverage"] for m in presentation["research_coverage"]["modules"]
        }
        self.assertEqual(states["mid2_trust"], "completed_with_findings")
        self.assertEqual(states["cause_identification"], "not_integrated")
        self.assertEqual(states["ccai"], "not_integrated")
        # No peer findings fabricated.
        self.assertFalse(any(f.get("finding_type") == "peer_anomaly" for f in d["findings"]))
        self.assertFalse(
            any(f.get("source_module") == "cause_identification" for f in d["findings"])
        )
        exec_blob = " ".join(
            presentation["executive_intelligence"]["narrative_bullets"]
        ).lower()
        self.assertIn("not integrated", exec_blob)
        self.assertTrue(
            "no peer" in exec_blob or "ccai not integrated" in exec_blob
        )
        # Missing module limitation present.
        kinds = {i["kind"] for i in presentation["evidence_and_limitations"]["items"]}
        self.assertIn("missing_module_coverage", kinds)
        # Compact / scenario preservation.
        self.assertIn("compact_signals", d["sections"])
        self.assertEqual(
            d["sections"]["compact_signals"]["content"]["original_finding_count"], 33
        )
        scenarios = d["sections"]["combined_findings_and_relationships"]["content"]["scenarios"]
        for s in scenarios:
            self.assertNotEqual(s.get("scenario_classification"), "industry_wide")
            self.assertNotEqual(s.get("scenario_classification"), "peer_aligned_candidate")


@unittest.skipUnless(
    mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Need triad artefacts",
)
class KohcDossierPresentationTests(unittest.TestCase):
    def test_kohc_complete_dossier_assembly(self):
        d = build_company_dossier("KOHC")
        self.assertEqual(len(d["findings"]), 61)
        presentation = d["sections"]["consolidated_presentation"]["content"]
        self.assertFalse(presentation["research_coverage"]["trust_only"])
        execu = presentation["executive_intelligence"]
        self.assertEqual(execu["finding_counts"]["original_finding_count"], 61)
        self.assertEqual(execu["finding_counts"]["unique_findings_represented"], 40)
        self.assertIn("contradictory_signals", execu["scenario_counts_by_classification"])
        self.assertIn("insufficient_evidence", execu["scenario_counts_by_classification"])

        # Original finding preservation.
        ids = {f["finding_id"] for f in d["findings"]}
        self.assertEqual(len(ids), 61)
        index_ids = {r["finding_id"] for r in presentation["finding_index"]}
        self.assertEqual(ids, index_ids)

        # Scenario + compact preservation.
        scenarios = d["sections"]["combined_findings_and_relationships"]["content"]["scenarios"]
        self.assertGreater(len(scenarios), 0)
        for s in scenarios:
            self.assertIn("scenario_classification", s)
            self.assertIn("periods_involved", s)
        compact = d["sections"]["compact_signals"]["content"]
        self.assertEqual(compact["original_finding_count"], 61)
        self.assertEqual(compact["overlapping_finding_count"], 14)

        # Evidence traceability / inconclusive / attenuated.
        evidence = presentation["evidence_and_limitations"]["items"]
        kinds = {i["kind"] for i in evidence}
        self.assertIn("inconclusive_verification", kinds)
        self.assertIn("attenuated_peer_evidence", kinds)
        self.assertIn("incompatible_metric_definitions", kinds)
        traced = [i for i in evidence if i.get("finding_ids")]
        self.assertTrue(traced)
        for item in traced:
            for fid in item["finding_ids"]:
                self.assertIn(fid, ids)

        # Multi-period scenario present in presentation limitations or scenarios.
        mixed = [
            s
            for s in scenarios
            if set(s.get("periods_involved") or []) >= {"FY2024", "FY2025"}
        ]
        self.assertTrue(mixed)
        fy22 = [
            s
            for s in scenarios
            if "FY2022" in (s.get("periods_involved") or [])
            and "FY2025" in (s.get("periods_involved") or [])
        ]
        self.assertTrue(fy22)

        # Deterministic narrative; no unsupported causal language.
        blob = " ".join(execu["narrative_bullets"]).lower()
        for phrase in FORBIDDEN_CAUSAL_PHRASES:
            self.assertNotIn(phrase, blob)
        self.assertNotRegex(blob, re.compile(r"\bcaused by\b"))
        self.assertIn("attenuated", blob)

        # Executive enrichment on dossier section.
        exec_section = d["sections"]["executive_summary"]["content"]
        self.assertEqual(
            exec_section["finding_counts"]["original_finding_count"], 61
        )
        self.assertTrue(exec_section.get("narrative_bullets"))


if __name__ == "__main__":
    unittest.main()
