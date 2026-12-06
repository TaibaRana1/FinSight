"""Phase 4 CCAI frontend — Flask SPA shell, assets, API wiring regression."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_SCRIPTS = REPO_ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


def _auth(role: str = "analyst") -> dict[str, str]:
    return {"X-FinSight-Role": role}


class TestCcaiSpaRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.app = finsight_app.app
        cls.client = cls.app.test_client()

    def test_ccai_index_renders_shell(self) -> None:
        res = self.client.get("/ccai")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Cross-Company Intelligence", html)
        self.assertIn("ccai-api.js", html)
        self.assertIn("ccai-app.js", html)
        self.assertIn("ccai.css", html)
        self.assertIn("not proof of fraud", html.lower())
        self.assertIn("Simulated role", html)
        self.assertIn('id="ccai-view"', html)

    def test_ccai_spa_paths_serve_same_shell(self) -> None:
        for path in (
            "/ccai/",
            "/ccai/companies",
            "/ccai/findings",
            "/ccai/observations",
            "/ccai/compare",
            "/ccai/coverage",
            "/ccai/limitations",
            "/ccai/companies/KOHC",
            "/ccai/findings/some-id",
            "/ccai/evidence/ev-1",
        ):
            with self.subTest(path=path):
                res = self.client.get(path)
                self.assertEqual(res.status_code, 200)
                self.assertIn("ccai-app.js", res.get_data(as_text=True))

    def test_static_assets_present(self) -> None:
        for rel in (
            "static/ccai/ccai.css",
            "static/ccai/ccai-api.js",
            "static/ccai/ccai-app.js",
            "templates/ccai/app.html",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), msg=rel)

    def test_api_client_has_no_hardcoded_localhost(self) -> None:
        src = (REPO_ROOT / "static/ccai/ccai-api.js").read_text(encoding="utf-8")
        self.assertNotIn("localhost:5000", src)
        self.assertNotIn("127.0.0.1:5000", src)
        app_js = (REPO_ROOT / "static/ccai/ccai-app.js").read_text(encoding="utf-8")
        self.assertNotIn("localhost:5000", app_js)
        self.assertIn("phase17_experimental", app_js)
        self.assertIn("experimental", app_js.lower())
        self.assertIn("research signals", app_js.lower() + (REPO_ROOT / "templates/ccai/app.html").read_text(encoding="utf-8").lower())

    def test_enterprise_link_uses_env_not_hardcoded(self) -> None:
        html = self.client.get("/ccai").get_data(as_text=True)
        # Empty default — link stays hidden until FINSIGHT_ENTERPRISE_ORIGIN is set.
        self.assertIn("enterpriseOrigin", html)
        self.assertNotIn("http://localhost:3000", html)


class TestCcaiApisStillWork(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()

    def test_all_eight_endpoints(self) -> None:
        checks = [
            ("/api/ccai/health", 200),
            ("/api/ccai/coverage", 200),
            ("/api/ccai/companies", 200),
            ("/api/ccai/companies/KOHC", 200),
            ("/api/ccai/findings?corpus=phase13_unified&page_size=3", 200),
            ("/api/ccai/observations?page_size=3", 200),
        ]
        for path, expected in checks:
            with self.subTest(path=path):
                res = self.client.get(path, headers=_auth())
                self.assertEqual(res.status_code, expected)
                body = res.get_json()
                self.assertTrue(body["success"])

        findings = self.client.get(
            "/api/ccai/findings?corpus=phase13_unified&page_size=1",
            headers=_auth(),
        ).get_json()
        fid = findings["data"]["findings"][0]["finding_id"]
        detail = self.client.get(
            f"/api/ccai/findings/{fid}?corpus=phase13_unified",
            headers=_auth(),
        )
        self.assertEqual(detail.status_code, 200)
        evidence_list = detail.get_json()["data"].get("evidence") or []
        if evidence_list:
            eid = evidence_list[0]["evidence_id"]
            ev = self.client.get(f"/api/ccai/evidence/{eid}", headers=_auth())
            self.assertEqual(ev.status_code, 200)

    def test_admm_still_excluded(self) -> None:
        res = self.client.get("/api/ccai/companies/ADMM", headers=_auth())
        self.assertEqual(res.status_code, 404)

    def test_write_methods_still_rejected(self) -> None:
        res = self.client.post("/api/ccai/companies", headers=_auth())
        self.assertIn(res.status_code, (405, 404))


class TestExistingModulesUnaffected(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.app = finsight_app.app
        cls.client = cls.app.test_client()

    def test_mid_routes(self) -> None:
        self.assertEqual(self.client.get("/mid1").status_code, 200)
        self.assertEqual(self.client.get("/mid2").status_code, 200)
        mid1 = self.client.get("/mid1").get_data(as_text=True)
        mid2 = self.client.get("/mid2").get_data(as_text=True)
        self.assertIn("/ccai", mid1)
        self.assertIn("Cross-Company Intelligence", mid1)
        self.assertIn("/ccai", mid2)

    def test_analyze_route_untouched(self) -> None:
        self.assertTrue(
            (REPO_ROOT / "enterprise/src/app/api/analyze/route.ts").exists()
        )
        self.assertFalse((REPO_ROOT / "enterprise/src/app/api/ccai").exists())

    def test_no_prisma_schema_change_in_phase4_scope(self) -> None:
        # Guardrail: Phase 4 must not introduce a CCAI Prisma model directory.
        self.assertFalse((REPO_ROOT / "enterprise/prisma/ccai").exists())

    def test_phase_research_artefacts_untouched_marker(self) -> None:
        from ccai.paths import PHASE13_UNIFIED_FINDINGS  # type: ignore

        self.assertTrue(Path(PHASE13_UNIFIED_FINDINGS).exists())


class TestFrontendContentContracts(unittest.TestCase):
    def test_app_js_exposes_required_views(self) -> None:
        src = (REPO_ROOT / "static/ccai/ccai-app.js").read_text(encoding="utf-8")
        for token in (
            "renderDashboard",
            "renderCompanies",
            "renderCompany",
            "renderFindings",
            "renderFinding",
            "renderEvidence",
            "renderObservations",
            "renderCompare",
            "renderCoverage",
            "renderLimitations",
            "ccai-empty",
            "ccai-loading",
            "AMBIGUOUS_FINDING_ID",
            "Phase 17",
            "missing",
        ):
            self.assertIn(token, src, msg=token)

    def test_api_client_methods(self) -> None:
        src = (REPO_ROOT / "static/ccai/ccai-api.js").read_text(encoding="utf-8")
        for method in (
            "health",
            "coverage",
            "companies",
            "company",
            "findings",
            "finding",
            "evidence",
            "observations",
        ):
            self.assertIn(method, src)

    def test_phase4_docs_exist(self) -> None:
        docs = REPO_ROOT / "docs" / "ccai" / "phase4"
        required = [
            "frontend_architecture.md",
            "dashboard_implementation.md",
            "companies_explorer.md",
            "findings_explorer.md",
            "evidence_observation_ui.md",
            "company_comparison.md",
            "research_disclosures_ui.md",
            "phase4_validation_report.md",
        ]
        for name in required:
            self.assertTrue((docs / name).is_file(), msg=name)

    def test_enterprise_header_uses_env_origin(self) -> None:
        header = (
            REPO_ROOT / "enterprise/src/components/finsight/header.tsx"
        ).read_text(encoding="utf-8")
        self.assertIn("NEXT_PUBLIC_CCAI_ORIGIN", header)
        self.assertIn("Cross-Company Intelligence", header)
        self.assertNotIn("localhost:5000", header)


class TestAuthLimitationDocumented(unittest.TestCase):
    def test_simulated_rbac_notice_in_shell(self) -> None:
        html = (REPO_ROOT / "templates/ccai/app.html").read_text(encoding="utf-8")
        self.assertIn("not a verified login", html.lower())
        self.assertIn("X-FinSight-Role", (REPO_ROOT / "static/ccai/ccai-api.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
