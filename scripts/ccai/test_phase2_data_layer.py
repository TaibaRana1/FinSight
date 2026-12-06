"""Phase 2 CCAI data-integration tests."""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from ccai.coverage_service import CoverageService  # noqa: E402
from ccai.evidence_service import EvidenceService  # noqa: E402
from ccai.findings_service import (  # noqa: E402
    CORPUS_PHASE13,
    CORPUS_PHASE14,
    CORPUS_PHASE17,
    FindingsService,
)
from ccai.generate_derived import generate  # noqa: E402
from ccai.observations_service import ObservationsService  # noqa: E402
from ccai.paths import (  # noqa: E402
    DERIVED_COMPANY_REGISTRY,
    DERIVED_PDF_ALLOWLIST,
    EXPECTED_SHA256,
    EXPLICIT_TENANT_TICKER_MAP,
    METADATA_COMPANIES,
    REPO_ROOT,
)
from ccai.pdf_allowlist import PdfAccessError, validate_allowlisted_path  # noqa: E402
from ccai.readonly_guard import ReadOnlyResearchArtefactError, assert_path_is_writable_target  # noqa: E402
from ccai.registry_service import RegistryService, load_explicit_tenant_mappings  # noqa: E402
from ccai.service_boundary import CcaiDataAccess  # noqa: E402
from ccai.source_loader import clear_caches, load_csv, sha256_file  # noqa: E402


def _sha(rel: str) -> str:
    return sha256_file(REPO_ROOT / rel)


class TestDataIntegrity(unittest.TestCase):
    def test_frozen_hashes_unchanged(self) -> None:
        for rel, expected in EXPECTED_SHA256.items():
            self.assertEqual(_sha(rel), expected.upper(), rel)

    def test_cannot_write_phase13(self) -> None:
        with self.assertRaises(ReadOnlyResearchArtefactError):
            assert_path_is_writable_target(
                REPO_ROOT / "data/processed/phase13/unified_findings.csv"
            )


class TestRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_caches()
        cls.svc = RegistryService()

    def test_research_universe_34(self) -> None:
        self.assertEqual(self.svc.research_universe_count(), 34)

    def test_metadata_20(self) -> None:
        self.assertEqual(self.svc.metadata_catalogue_count(), 20)
        self.assertEqual(len(load_csv(METADATA_COMPANIES)), 20)

    def test_no_invented_tenant_mappings(self) -> None:
        self.assertEqual(load_explicit_tenant_mappings(), [])
        self.assertEqual(self.svc.explicit_mapping_count(), 0)
        for company in self.svc.facade.research_universe():
            enriched = self.svc.enrich(company)
            self.assertEqual(
                enriched["enterprise_tenant_association"]["status"], "unmapped"
            )
            self.assertFalse(enriched["transaction_intelligence_available"])

    def test_admm_and_pso_flags(self) -> None:
        admm = self.svc.enrich(self.svc.facade.get("ADMM"))
        self.assertFalse(admm["ccai_available"])
        self.assertTrue(admm["ccai_flags"]["shell_only"])
        pso = self.svc.enrich(self.svc.facade.get("PSO"))
        self.assertFalse(pso["ccai_available"])
        self.assertTrue(pso["layers"]["catalogue_only_pdf"])
        self.assertFalse(pso["layers"]["research_universe_v1"])

    def test_reporting_bases_from_observations(self) -> None:
        luck = self.svc.enrich(self.svc.facade.get("LUCK"))
        self.assertTrue(len(luck["reporting_bases_available"]) >= 1)


class TestFindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_caches()
        cls.findings = FindingsService()

    def test_corpus_counts(self) -> None:
        counts = self.findings.counts_by_corpus()
        self.assertEqual(counts[CORPUS_PHASE13], 313)
        self.assertEqual(counts[CORPUS_PHASE14], 177)
        self.assertEqual(counts[CORPUS_PHASE17], 52)

    def test_corpus_separation(self) -> None:
        # Must not present a single undifferentiated total as the API contract.
        note_counts = self.findings.counts_by_corpus()
        self.assertEqual(len(note_counts), 3)
        p17 = self.findings.list_corpus(CORPUS_PHASE17)
        self.assertTrue(all(f.experimental for f in p17))
        p13 = self.findings.list_corpus(CORPUS_PHASE13)
        self.assertTrue(all(not f.experimental for f in p13))

    def test_canonical_ids_and_relationships(self) -> None:
        sample = self.findings.get(
            "ANOM_00003_KOHC_2022_separate_asset_turnover", corpus=CORPUS_PHASE13
        )
        self.assertIsNotNone(sample)
        assert sample is not None
        self.assertEqual(sample.company_id, "KOHC")
        self.assertEqual(sample.financial_year, 2022)
        self.assertEqual(sample.reporting_basis, "separate")
        self.assertTrue(sample.observation_ids)
        self.assertIsNotNone(sample.explanation)


class TestEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_caches()
        generate()
        with open(DERIVED_PDF_ALLOWLIST, encoding="utf-8") as fh:
            cls.allowlist = set(json.load(fh)["paths"])
        cls.evidence = EvidenceService(pdf_allowlist=cls.allowlist)

    def test_finding_evidence_join(self) -> None:
        rows = self.evidence.for_finding("ANOM_00003_KOHC_2022_separate_asset_turnover")
        self.assertTrue(rows)
        self.assertTrue(any(r.observation_id for r in rows))
        self.assertTrue(any(r.pdf_page is not None for r in rows))

    def test_missing_evidence_not_invented(self) -> None:
        missing = self.evidence.missing_evidence_findings(
            ["DOES_NOT_EXIST_FINDING_XYZ"]
        )
        self.assertEqual(missing, ["DOES_NOT_EXIST_FINDING_XYZ"])

    def test_pdf_allowlist_enforced(self) -> None:
        with self.assertRaises(PdfAccessError):
            validate_allowlisted_path("C:/Windows/System32/x.pdf", self.allowlist)
        with self.assertRaises(PdfAccessError):
            validate_allowlisted_path("../../etc/passwd", self.allowlist)
        # A real allowlisted path should validate if present
        if self.allowlist:
            sample = sorted(self.allowlist)[0]
            self.assertEqual(validate_allowlisted_path(sample, self.allowlist), sample)


class TestObservations(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_caches()
        cls.obs = ObservationsService()

    def test_source_and_count(self) -> None:
        self.assertEqual(self.obs.count(), 8154)

    def test_missing_not_zero(self) -> None:
        # Find a row with blank analysis_value if any; otherwise ensure parser keeps None.
        from ccai.source_loader import parse_optional_float

        self.assertIsNone(parse_optional_float(""))
        self.assertIsNone(parse_optional_float(None))
        self.assertEqual(parse_optional_float("0"), 0.0)

    def test_company_year_basis(self) -> None:
        rows = self.obs.list(company_id="KOHC", financial_year=2022, limit=5)
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r.company_id, "KOHC")
            self.assertEqual(r.financial_year, 2022)
            self.assertIsNotNone(r.reporting_basis)


class TestDerivedGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_caches()
        cls.manifest = generate()

    def test_derived_files_exist(self) -> None:
        self.assertTrue(DERIVED_COMPANY_REGISTRY.exists())
        self.assertTrue(DERIVED_PDF_ALLOWLIST.exists())
        self.assertTrue(EXPLICIT_TENANT_TICKER_MAP.exists())

    def test_registry_counts(self) -> None:
        with open(DERIVED_COMPANY_REGISTRY, encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(doc["counts"]["research_universe"], 34)
        self.assertEqual(doc["counts"]["metadata_catalogue"], 20)
        self.assertEqual(doc["counts"]["explicit_enterprise_mappings"], 0)

    def test_deterministic_regeneration(self) -> None:
        h1 = hashlib.sha256(DERIVED_COMPANY_REGISTRY.read_bytes()).hexdigest()
        generate()
        h2 = hashlib.sha256(DERIVED_COMPANY_REGISTRY.read_bytes()).hexdigest()
        self.assertEqual(h1, h2)

    def test_pso_not_on_allowlist(self) -> None:
        with open(DERIVED_PDF_ALLOWLIST, encoding="utf-8") as fh:
            doc = json.load(fh)
        for path in doc["paths"]:
            self.assertNotIn("/PSO/", path.replace("\\", "/"))


class TestServiceBoundaryAndAppIsolation(unittest.TestCase):
    def test_ccai_data_access(self) -> None:
        clear_caches()
        generate()
        api = CcaiDataAccess()
        self.assertEqual(api.coverage_summary()["research_universe_count"], 34)
        self.assertEqual(
            api.coverage_summary()["finding_counts_by_corpus"][CORPUS_PHASE13], 313
        )

    def test_flask_routes_unchanged(self) -> None:
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        import app as finsight_app  # type: ignore

        rules = {rule.rule for rule in finsight_app.app.url_map.iter_rules()}
        self.assertIn("/api/mid1/companies", rules)
        # Phase 3+ APIs; Phase 4 hosts the /ccai research SPA on Flask.
        self.assertIn("/ccai", rules)
        self.assertIn("/api/ccai/companies", rules)

    def test_analyze_route_file_present(self) -> None:
        self.assertTrue(
            (REPO_ROOT / "enterprise/src/app/api/analyze/route.ts").exists()
        )
        self.assertFalse((REPO_ROOT / "enterprise/src/app/api/ccai").exists())


class TestCoverage(unittest.TestCase):
    def test_coverage_summary_fields(self) -> None:
        clear_caches()
        summary = CoverageService().summary()
        self.assertIn("exclusions", summary)
        self.assertGreaterEqual(summary["quarantine_count"], 1)
        self.assertIn("phase17_experimental_only", summary["limitations_keys"])


if __name__ == "__main__":
    unittest.main()
