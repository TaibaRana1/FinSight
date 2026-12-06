"""Phase 1 CCAI guardrail tests — read-only boundaries + registry facade."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

# Allow `python -m pytest scripts/ccai/test_phase1_guardrails.py` and direct runs.
_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from ccai.paths import (  # noqa: E402
    DERIVED_ROOT,
    EXPECTED_SHA256,
    EXPANDED_COMPANIES,
    METADATA_COMPANIES,
    REPO_ROOT,
)
from ccai.readonly_guard import (  # noqa: E402
    ReadOnlyResearchArtefactError,
    assert_path_is_writable_target,
    is_frozen_path,
    open_research_text,
)
from ccai.registry_facade import RegistryFacade  # noqa: E402


def _sha256(rel: str) -> str:
    path = REPO_ROOT / rel
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


class TestFrozenArtefactImmutability(unittest.TestCase):
    def test_baseline_hashes_unchanged(self) -> None:
        for rel, expected in EXPECTED_SHA256.items():
            actual = _sha256(rel)
            self.assertEqual(
                actual,
                expected.upper(),
                f"Frozen artefact hash drift: {rel}",
            )


class TestReadOnlyGuard(unittest.TestCase):
    def test_phase13_is_frozen(self) -> None:
        self.assertTrue(is_frozen_path(REPO_ROOT / "data/processed/phase13/unified_findings.csv"))

    def test_write_to_unified_findings_rejected(self) -> None:
        target = REPO_ROOT / "data/processed/phase13/unified_findings.csv"
        with self.assertRaises(ReadOnlyResearchArtefactError):
            assert_path_is_writable_target(target)

    def test_open_write_mode_on_frozen_rejected(self) -> None:
        target = REPO_ROOT / "data/processed/phase14/peer_anomaly_results.csv"
        with self.assertRaises(ReadOnlyResearchArtefactError):
            open_research_text(target, "w")

    def test_read_mode_on_frozen_allowed(self) -> None:
        target = REPO_ROOT / "data/processed/expanded/companies.csv"
        with open_research_text(target, "r") as fh:
            header = fh.readline()
        self.assertIn("company_id", header)

    def test_write_outside_derived_rejected(self) -> None:
        with self.assertRaises(ReadOnlyResearchArtefactError):
            assert_path_is_writable_target(REPO_ROOT / "data/processed/phase16_readiness/out.csv")

    def test_write_under_derived_allowed(self) -> None:
        DERIVED_ROOT.mkdir(parents=True, exist_ok=True)
        target = DERIVED_ROOT / "phase1_guardrail_smoke.txt"
        assert_path_is_writable_target(target)
        with open_research_text(target, "w") as fh:
            fh.write("ok\n")
        self.assertTrue(target.exists())
        target.unlink()


class TestRegistryFacade(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.facade = RegistryFacade()

    def test_research_universe_count_34(self) -> None:
        self.assertEqual(len(self.facade.research_universe()), 34)

    def test_metadata_overlap_20(self) -> None:
        pilot = [
            c
            for c in self.facade.research_universe()
            if c.data_source_provenance.get("collection_pilot_v1")
        ]
        self.assertEqual(len(pilot), 20)

    def test_admm_shell_not_ccai_available(self) -> None:
        admm = self.facade.get("ADMM")
        self.assertIsNotNone(admm)
        assert admm is not None
        self.assertTrue(admm.ccai_flags.get("shell_only"))
        self.assertFalse(admm.ccai_available)

    def test_pso_catalogue_only_not_promoted(self) -> None:
        pso = self.facade.get("PSO")
        self.assertIsNotNone(pso)
        assert pso is not None
        self.assertFalse(pso.data_source_provenance.get("research_universe_v1"))
        self.assertTrue(pso.ccai_flags.get("catalogue_only_pdf"))
        self.assertFalse(pso.ccai_available)

    def test_transaction_flag_never_inferred_from_psx(self) -> None:
        for company in self.facade.research_universe():
            self.assertFalse(company.transaction_intelligence_available)

    def test_no_auto_promote_into_eligibility_files(self) -> None:
        # Facade must not rewrite readiness / expanded company files.
        before = _sha256("data/processed/expanded/companies.csv")
        _ = self.facade.as_dicts()
        after = _sha256("data/processed/expanded/companies.csv")
        self.assertEqual(before, after)
        self.assertEqual(before, EXPECTED_SHA256["data/processed/expanded/companies.csv"])


class TestExistingApplicationImports(unittest.TestCase):
    def test_import_app_module(self) -> None:
        # Importing app should still succeed and expose Flask routes.
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        import app as finsight_app  # type: ignore

        rules = sorted({rule.rule for rule in finsight_app.app.url_map.iter_rules()})
        self.assertIn("/api/mid1/companies", rules)
        self.assertIn("/mid2", rules)
        # Phase 3 registers read-only /api/ccai/*; frontend /ccai page remains absent.
        self.assertNotIn("/ccai", rules)
        self.assertIn("/api/ccai/companies", rules)
        self.assertIn("/api/ccai/health", rules)


if __name__ == "__main__":
    unittest.main()
