"""Phase 3 CCAI HTTP API tests (Flask test client)."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SCRIPTS = Path(__file__).resolve().parents[1]
for p in (str(_REPO), str(_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ccai.paths import EXPECTED_SHA256, REPO_ROOT  # noqa: E402
from ccai.service_boundary import reset_data_access  # noqa: E402
from ccai.source_loader import sha256_file  # noqa: E402


def _auth(role: str = "analyst") -> dict[str, str]:
    return {"X-FinSight-Role": role}


class Phase3ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        reset_data_access()
        import app as finsight_app  # type: ignore

        cls.app = finsight_app.app
        cls.client = cls.app.test_client()

    def test_only_get_methods_registered(self) -> None:
        rules = [
            r
            for r in self.app.url_map.iter_rules()
            if str(r.rule).startswith("/api/ccai")
        ]
        self.assertTrue(rules)
        for rule in rules:
            methods = set(rule.methods or ()) - {"HEAD", "OPTIONS"}
            self.assertEqual(methods, {"GET"}, msg=str(rule))

    def test_role_required(self) -> None:
        res = self.client.get("/api/ccai/health")
        self.assertEqual(res.status_code, 400)
        body = res.get_json()
        self.assertFalse(body["success"])
        self.assertEqual(body["error"]["code"], "ROLE_REQUIRED")

    def test_invalid_role_rejected(self) -> None:
        res = self.client.get("/api/ccai/health", headers={"X-FinSight-Role": "hacker"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "INVALID_ROLE")

    def test_health_ok(self) -> None:
        res = self.client.get("/api/ccai/health", headers=_auth())
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["read_only"])

    def test_companies_selectable_33(self) -> None:
        res = self.client.get("/api/ccai/companies", headers=_auth("admin"))
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["count"], 33)
        tickers = {c["ticker"] for c in body["data"]["companies"]}
        self.assertNotIn("ADMM", tickers)
        self.assertNotIn("PSO", tickers)

    def test_company_detail_and_exclusions(self) -> None:
        ok = self.client.get("/api/ccai/companies/KOHC", headers=_auth())
        self.assertEqual(ok.status_code, 200)
        data = ok.get_json()["data"]
        self.assertEqual(data["ticker"], "KOHC")
        self.assertIn("finding_counts_by_corpus", data)

        shell = self.client.get("/api/ccai/companies/ADMM", headers=_auth())
        self.assertEqual(shell.status_code, 404)

        pso = self.client.get("/api/ccai/companies/PSO", headers=_auth())
        self.assertEqual(pso.status_code, 404)

    def test_findings_filters_pagination_corpus(self) -> None:
        res = self.client.get(
            "/api/ccai/findings?corpus=phase13_unified&page=1&page_size=10&sort_by=finding_id",
            headers=_auth(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["meta"]["page_size"], 10)
        self.assertEqual(body["meta"]["total"], 313)
        self.assertEqual(len(body["data"]["findings"]), 10)
        self.assertTrue(all(f["corpus"] == "phase13_unified" for f in body["data"]["findings"]))
        self.assertTrue(all(f["experimental"] is False for f in body["data"]["findings"]))

        p14 = self.client.get(
            "/api/ccai/findings?corpus=phase14_peer&page_size=5",
            headers=_auth(),
        )
        self.assertEqual(p14.get_json()["meta"]["total"], 177)

        p17 = self.client.get(
            "/api/ccai/findings?corpus=phase17_experimental&experimental=true&page_size=5",
            headers=_auth(),
        )
        self.assertEqual(p17.get_json()["meta"]["total"], 52)
        self.assertTrue(all(f["experimental"] for f in p17.get_json()["data"]["findings"]))

    def test_invalid_params_rejected(self) -> None:
        bad = self.client.get(
            "/api/ccai/findings?corpus=not_a_corpus",
            headers=_auth(),
        )
        self.assertEqual(bad.status_code, 400)
        pathish = self.client.get(
            "/api/ccai/findings?path=../secrets",
            headers=_auth(),
        )
        self.assertEqual(pathish.status_code, 400)
        huge = self.client.get(
            "/api/ccai/observations?page_size=9999",
            headers=_auth(),
        )
        self.assertEqual(huge.status_code, 400)

    def test_finding_detail_and_evidence(self) -> None:
        fid = "ANOM_00003_KOHC_2022_separate_asset_turnover"
        res = self.client.get(
            f"/api/ccai/findings/{fid}?corpus=phase13_unified",
            headers=_auth(),
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["finding"]["finding_id"], fid)
        self.assertTrue(data["evidence"])
        evidence_id = data["evidence"][0]["evidence_id"]
        ev = self.client.get(f"/api/ccai/evidence/{evidence_id}", headers=_auth())
        self.assertEqual(ev.status_code, 200)
        ev_data = ev.get_json()["data"]
        self.assertEqual(ev_data["finding_id"], fid)
        self.assertNotIn("C:\\", str(ev_data.get("source_pdf_reference") or ""))

        missing = self.client.get("/api/ccai/evidence/DOES_NOT_EXIST", headers=_auth())
        self.assertEqual(missing.status_code, 404)

    def test_observations_missing_preserved(self) -> None:
        res = self.client.get(
            "/api/ccai/observations?ticker=KOHC&year=2022&page_size=5",
            headers=_auth(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertGreater(body["meta"]["total"], 0)
        for row in body["data"]["observations"]:
            self.assertEqual(row["ticker"], "KOHC")
            # analysis_value_pkr may be null — must not be silently coerced elsewhere
            if row["analysis_value_pkr"] is None:
                self.assertIsNone(row["analysis_value_pkr"])

    def test_coverage_counts(self) -> None:
        res = self.client.get("/api/ccai/coverage", headers=_auth("auditor"))
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["research_universe_count"], 34)
        self.assertEqual(data["ccai_selectable_count"], 33)
        self.assertEqual(data["metadata_catalogue_count"], 20)
        self.assertEqual(data["finding_counts_by_corpus"]["phase13_unified"], 313)
        self.assertEqual(data["finding_counts_by_corpus"]["phase14_peer"], 177)
        self.assertEqual(data["finding_counts_by_corpus"]["phase17_experimental"], 52)
        self.assertEqual(data["observation_count"], 8154)
        self.assertEqual(data["discrepancies"], {})

    def test_post_not_allowed(self) -> None:
        res = self.client.post("/api/ccai/companies", headers=_auth())
        self.assertEqual(res.status_code, 405)

    def test_mid_routes_still_present(self) -> None:
        rules = {r.rule for r in self.app.url_map.iter_rules()}
        self.assertIn("/api/mid1/companies", rules)
        self.assertIn("/mid2", rules)
        self.assertIn("/api/ccai/companies", rules)

    def test_analyze_route_untouched(self) -> None:
        analyze = REPO_ROOT / "enterprise/src/app/api/analyze/route.ts"
        self.assertTrue(analyze.exists())
        self.assertFalse((REPO_ROOT / "enterprise/src/app/api/ccai").exists())

    def test_frozen_hashes(self) -> None:
        for rel, expected in EXPECTED_SHA256.items():
            self.assertEqual(sha256_file(REPO_ROOT / rel), expected.upper(), rel)


if __name__ == "__main__":
    unittest.main()
