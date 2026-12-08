"""Phase 1: Controlled Trust-only company expansion (8 Mid-2 gold companies)."""

from __future__ import annotations

import hashlib
import json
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
from platform_kernel.adapters.cause_identification import causes_artefacts_available  # noqa: E402
from platform_kernel.adapters.mid2_sys_trust import (  # noqa: E402
    adapt_mid2_trust,
    default_trust_period,
    mid2_artefacts_available,
    mid2_artefacts_available_for,
)
from platform_kernel.dossier.assembler import validate_dossier  # noqa: E402
from platform_kernel.dossier.service import build_company_dossier, dossier_catalog  # noqa: E402
from platform_kernel.identity import get_company, list_companies  # noqa: E402
from platform_kernel.validation import validate_finding  # noqa: E402

PHASE1_TRUST_ONLY = (
    "HCAR",
    "HUBC",
    "ILP",
    "INDU",
    "KAPCO",
    "LUCK",
    "PRL",
    "SEARL",
)

EXPECTED_DEFAULT_PERIOD = {
    "HCAR": "FY2024",
    "HUBC": "FY2024",
    "ILP": "FY2025",
    "INDU": "FY2024",
    "KAPCO": "FY2023",
    "LUCK": "FY2024",
    "PRL": "FY2024",
    "SEARL": "FY2024",
}

LEGACY_DOSSIER = (
    "SYS",
    "FCCL",
    "KML",
    "KOHC",
    "KTML",
    "MLCF",
    "NCL",
    "NML",
    "SFL",
)


def _phase1_artefacts_ready() -> bool:
    return all(
        mid2_artefacts_available_for(cid, EXPECTED_DEFAULT_PERIOD[cid])
        for cid in PHASE1_TRUST_ONLY
    )


@unittest.skipUnless(_phase1_artefacts_ready(), "Phase 1 Mid-2 gold artefacts missing")
class Phase1CatalogAndApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import app

        cls.client = app.test_client()
        cls.catalog = dossier_catalog()

    def test_all_eight_in_catalog_as_trust_only(self):
        by_id = {c["company_id"]: c for c in self.catalog["companies"]}
        for cid in PHASE1_TRUST_ONLY:
            self.assertIn(cid, by_id)
            row = by_id[cid]
            self.assertTrue(row["dossier_supported"])
            self.assertEqual(row["coverage_class"], "trust_only")
            self.assertTrue(row["mid2_trust_available"])
            self.assertEqual(row["mid2_trust_period"], EXPECTED_DEFAULT_PERIOD[cid])
            self.assertFalse(row["cause_identification_available"])
            self.assertFalse(row["ccai_available"])
            self.assertTrue(row["lanes"].get("mid2_trust"))
            self.assertFalse(row["lanes"].get("cause_identification"))
            self.assertFalse(row["lanes"].get("ccai"))

    def test_no_duplicate_catalog_entries(self):
        ids = [c["company_id"] for c in self.catalog["companies"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), len(LEGACY_DOSSIER) + len(PHASE1_TRUST_ONLY))

    def test_legacy_catalog_companies_intact(self):
        by_id = {c["company_id"]: c for c in self.catalog["companies"]}
        for cid in LEGACY_DOSSIER:
            self.assertIn(cid, by_id)
            self.assertTrue(by_id[cid]["dossier_supported"])
        self.assertEqual(by_id["SYS"]["coverage_class"], "trust_only")
        self.assertEqual(by_id["KOHC"]["coverage_class"], "complete")

    def test_api_selects_each_phase1_company(self):
        for cid in PHASE1_TRUST_ONLY:
            response = self.client.get(f"/api/dossier/{cid}")
            self.assertEqual(response.status_code, 200, cid)
            body = response.get_json()
            dossier = body.get("dossier") or body
            self.assertEqual(dossier["company"]["company_id"], cid)
            self.assertGreater(len(dossier["findings"]), 0)

    def test_api_companies_returns_all_seventeen_supported(self):
        response = self.client.get("/api/dossier/companies")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        catalog = (body.get("catalog") or {}).get("companies") or []
        self.assertEqual(len(catalog), 17)
        ids = [c["company_id"] for c in catalog]
        self.assertEqual(len(ids), len(set(ids)))
        for cid in PHASE1_TRUST_ONLY:
            self.assertIn(cid, ids)
        for row in catalog:
            self.assertIsNot(row.get("dossier_supported"), False, row["company_id"])
            self.assertIn(row.get("coverage_class"), {"trust_only", "complete", "partial"})
        # Frontend filter contract: dossier_supported !== false keeps all 17.
        eligible = [c for c in catalog if c.get("dossier_supported") is not False]
        self.assertEqual(len(eligible), 17)

    def test_dossier_page_dropdown_renders_all_seventeen(self):
        response = self.client.get("/dossier")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        # Server-rendered picker options from canonical catalog.
        option_ids = re.findall(
            r'<option value="([A-Z0-9]+)">',
            html.split('id="dossier-company"', 1)[1].split("</select>", 1)[0],
        )
        self.assertEqual(len(option_ids), 17)
        self.assertEqual(len(option_ids), len(set(option_ids)))
        for cid in PHASE1_TRUST_ONLY:
            self.assertIn(cid, option_ids)
        self.assertIn("SYS", option_ids)
        self.assertIn("KOHC", option_ids)
        for cid in PHASE1_TRUST_ONLY:
            self.assertIn(f"{cid} — ", html)
            self.assertRegex(html, rf'{cid} — [^<]*\[Trust-only\]')
        self.assertIn("SYS — Systems Limited [Trust-only]", html)
        self.assertIn("KOHC — Kohat Cement Company Limited (Trust, Causes, CCAI)", html)
        # Client refresh still uses the canonical catalog endpoint (static JS).
        js_path = REPO_ROOT / "static" / "dossier" / "dossier-app.js"
        js = js_path.read_text(encoding="utf-8")
        self.assertIn('/api/dossier/companies', js)
        self.assertIn("body.catalog", js)
        self.assertIn("[Trust-only]", js)
        self.assertNotIn("body.companies && body.companies.companies", js)


@unittest.skipUnless(_phase1_artefacts_ready(), "Phase 1 Mid-2 gold artefacts missing")
class Phase1ResearchIntegrationTests(unittest.TestCase):
    def test_each_company_produces_valid_trust_envelopes(self):
        for cid in PHASE1_TRUST_ONLY:
            period = EXPECTED_DEFAULT_PERIOD[cid]
            adapted = adapt_mid2_trust(
                company_id=cid,
                period=period,
                created_at="2026-03-08T00:00:00+00:00",
            )
            self.assertEqual(adapted["company"]["company_id"], cid)
            self.assertEqual(adapted["reporting_period"], period)
            self.assertGreater(len(adapted["findings"]), 0)
            for finding in adapted["findings"]:
                validate_finding(finding)
                self.assertEqual(finding["company_id"], cid)
                self.assertEqual(finding.get("source_module"), "mid2_trust")

    def test_finding_ids_unique_and_stable(self):
        for cid in PHASE1_TRUST_ONLY:
            period = default_trust_period(cid)
            a = adapt_mid2_trust(
                company_id=cid,
                period=period,
                analysis_run_id=f"mid2-trust::{cid}::{period}",
                created_at="artefact-adapted",
            )
            b = adapt_mid2_trust(
                company_id=cid,
                period=period,
                analysis_run_id=f"mid2-trust::{cid}::{period}",
                created_at="artefact-adapted",
            )
            ids_a = [f["finding_id"] for f in a["findings"]]
            ids_b = [f["finding_id"] for f in b["findings"]]
            self.assertEqual(ids_a, ids_b, cid)
            self.assertEqual(len(ids_a), len(set(ids_a)), cid)

    def test_evidence_references_resolve(self):
        for cid in PHASE1_TRUST_ONLY:
            adapted = adapt_mid2_trust(
                company_id=cid,
                period=EXPECTED_DEFAULT_PERIOD[cid],
                created_at="2026-03-08T00:00:00+00:00",
            )
            evidence_ids = set()
            for finding in adapted["findings"]:
                refs = finding.get("evidence_references") or []
                self.assertIsInstance(refs, list)
                for ref in refs:
                    self.assertIsInstance(ref, dict)
                    eid = ref.get("evidence_id")
                    self.assertTrue(
                        eid,
                        msg=f"{cid} missing evidence_id on {finding.get('finding_id')}",
                    )
                    evidence_ids.add(eid)
                    # Provenance must retain at least id + kind (source/page optional for metric inputs).
                    self.assertTrue(ref.get("kind"), msg=f"{cid} missing evidence kind")
            self.assertGreater(len(evidence_ids), 0, cid)
            # Claim/verification artefacts must retain source path provenance.
            sourced = [
                ref
                for finding in adapted["findings"]
                for ref in (finding.get("evidence_references") or [])
                if ref.get("source")
            ]
            self.assertGreater(len(sourced), 0, cid)

    def test_identity_period_basis_preserved(self):
        for cid in PHASE1_TRUST_ONLY:
            company = get_company(cid)
            self.assertIsNotNone(company)
            adapted = adapt_mid2_trust(
                company_id=cid,
                period=EXPECTED_DEFAULT_PERIOD[cid],
                created_at="2026-03-08T00:00:00+00:00",
            )
            self.assertEqual(adapted["company"]["company_id"], cid)
            self.assertEqual(adapted["company"]["display_name"], company.display_name)
            basis = adapted["summaries"].get("basis") or company.default_basis
            self.assertEqual(basis, company.default_basis)
            self.assertEqual(adapted["reporting_period"], EXPECTED_DEFAULT_PERIOD[cid])

    def test_no_fabricated_causes_or_ccai_findings(self):
        for cid in PHASE1_TRUST_ONLY:
            dossier = build_company_dossier(cid)
            for finding in dossier["findings"]:
                self.assertEqual(finding.get("source_module"), "mid2_trust")
                self.assertNotEqual(finding.get("finding_type"), "peer_anomaly")
                self.assertNotIn(
                    finding.get("finding_type"),
                    {"temporal_anomaly", "cause_identification"},
                )


@unittest.skipUnless(_phase1_artefacts_ready(), "Phase 1 Mid-2 gold artefacts missing")
class Phase1CoverageInterpretationTests(unittest.TestCase):
    def test_trust_only_coverage_and_missing_modules(self):
        for cid in PHASE1_TRUST_ONLY:
            dossier = build_company_dossier(cid)
            validate_dossier(dossier)
            modules = dossier["module_execution"]
            self.assertEqual(modules["mid2_trust"]["state"], "completed_with_findings")
            self.assertEqual(modules["cause_identification"]["state"], "not_integrated")
            self.assertEqual(modules["ccai"]["state"], "not_integrated")

            presentation = dossier["sections"]["consolidated_presentation"]["content"]
            coverage = presentation["research_coverage"]
            self.assertTrue(coverage["trust_only"], cid)
            by_mid = {m["module_id"]: m for m in coverage["modules"]}
            self.assertEqual(by_mid["mid2_trust"]["coverage"], "completed_with_findings")
            self.assertEqual(by_mid["cause_identification"]["coverage"], "not_integrated")
            self.assertEqual(by_mid["ccai"]["coverage"], "not_integrated")
            self.assertTrue(by_mid["cause_identification"]["trust_only_gap"])
            self.assertTrue(by_mid["ccai"]["trust_only_gap"])

            narrative = " ".join(
                presentation["executive_intelligence"]["narrative_bullets"]
            ).lower()
            self.assertIn("not integrated", narrative)
            self.assertNotIn("no anomalies", narrative)
            self.assertNotIn("no financial risk", narrative)
            self.assertNotIn("good financial performance", narrative)
            self.assertNotIn("verified financial health", narrative)

            # No unsupported peer/industry scenario classes when CCAI absent.
            scenarios = dossier["sections"]["combined_findings_and_relationships"]["content"][
                "scenarios"
            ]
            for scenario in scenarios:
                self.assertNotEqual(scenario.get("scenario_classification"), "industry_wide")
                self.assertNotEqual(
                    scenario.get("scenario_classification"), "peer_aligned_candidate"
                )


@unittest.skipUnless(
    _phase1_artefacts_ready()
    and mid2_artefacts_available()
    and causes_artefacts_available()
    and ccai_artefacts_available(),
    "Need Phase 1 gold + SYS + triad artefacts",
)
class Phase1RegressionControlsTests(unittest.TestCase):
    def test_sys_remains_trust_only(self):
        dossier = build_company_dossier("SYS")
        self.assertEqual(len(dossier["findings"]), 33)
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(dossier["module_execution"]["cause_identification"]["state"], "not_integrated")
        self.assertEqual(dossier["module_execution"]["ccai"]["state"], "not_integrated")
        self.assertTrue(
            dossier["sections"]["consolidated_presentation"]["content"]["research_coverage"][
                "trust_only"
            ]
        )

    def test_kohc_remains_multi_module_with_attenuated_peers(self):
        dossier = build_company_dossier("KOHC")
        self.assertEqual(len(dossier["findings"]), 61)
        modules = dossier["module_execution"]
        self.assertEqual(modules["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(modules["cause_identification"]["state"], "completed_with_findings")
        self.assertEqual(modules["ccai"]["state"], "completed_with_findings")
        self.assertFalse(
            dossier["sections"]["consolidated_presentation"]["content"]["research_coverage"][
                "trust_only"
            ]
        )
        peers = [f for f in dossier["findings"] if f.get("finding_type") == "peer_anomaly"]
        self.assertEqual(len(peers), 16)
        self.assertTrue(
            all((f.get("extras") or {}).get("evidence_available") is False for f in peers)
        )
        # Must remain attenuated — never upgraded to fully supported.
        for peer in peers:
            self.assertNotEqual(peer.get("status"), "supported")

    def test_deterministic_dossier_hashes(self):
        for cid in ("SYS", "KOHC", "LUCK", "HCAR"):
            first = build_company_dossier(cid)
            second = build_company_dossier(cid)
            payload_a = {
                "finding_ids": [f["finding_id"] for f in first["findings"]],
                "statuses": [f.get("status") for f in first["findings"]],
                "modules": {
                    mid: first["module_execution"][mid]["state"]
                    for mid in ("mid2_trust", "cause_identification", "ccai")
                },
            }
            payload_b = {
                "finding_ids": [f["finding_id"] for f in second["findings"]],
                "statuses": [f.get("status") for f in second["findings"]],
                "modules": {
                    mid: second["module_execution"][mid]["state"]
                    for mid in ("mid2_trust", "cause_identification", "ccai")
                },
            }
            self.assertEqual(payload_a, payload_b, cid)
            hash_a = hashlib.sha256(
                json.dumps(payload_a, sort_keys=True).encode("utf-8")
            ).hexdigest()
            hash_b = hashlib.sha256(
                json.dumps(payload_b, sort_keys=True).encode("utf-8")
            ).hexdigest()
            self.assertEqual(hash_a, hash_b, cid)

    def test_registry_membership_count(self):
        ids = [c.company_id for c in list_companies()]
        self.assertEqual(len(ids), 17)
        for cid in PHASE1_TRUST_ONLY:
            self.assertIn(cid, ids)


if __name__ == "__main__":
    unittest.main()
