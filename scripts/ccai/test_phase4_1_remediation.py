"""Phase 4.1 controlled remediation — regression tests (no frozen CSV rewrites)."""

from __future__ import annotations

import json
import os
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
_SCRIPTS = REPO_ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


def _auth(role: str = "analyst") -> dict[str, str]:
    return {"X-FinSight-Role": role}


class TestH3Phase14Linkage(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()

    def test_phase14_linkage_meta_on_findings(self) -> None:
        res = self.client.get(
            "/api/ccai/findings?corpus=phase14_peer&page_size=5",
            headers=_auth(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        meta = body["meta"]["phase14_observation_linkage"]
        self.assertEqual(meta["total"], 177)
        self.assertEqual(meta["observation_ids_linked"], 56)
        self.assertEqual(meta["observation_ids_absent"], 121)
        self.assertIn("EXPECTED", meta["conclusion"])

        # Standalone sample lacks OIDs; consolidated sample has them
        rows = body["data"]["findings"]
        self.assertTrue(any(r.get("observation_linkage") for r in rows))
        absent = [
            r
            for r in rows
            if r.get("observation_linkage", {}).get("status")
            == "observation_ids_absent_historical"
        ]
        # Page may be all linked or mixed depending on sort; fetch a known absent id
        detail = self.client.get(
            "/api/ccai/findings/ANOM_00001_DGKC_2021_standalone_asset_turnover"
            "?corpus=phase14_peer",
            headers=_auth(),
        )
        self.assertEqual(detail.status_code, 200)
        link = detail.get_json()["data"]["finding"]["observation_linkage"]
        self.assertFalse(link["linked"])
        self.assertEqual(link["status"], "observation_ids_absent_historical")

        linked = self.client.get(
            "/api/ccai/findings/ANOM_00224_EFERT_2024_consolidated_asset_turnover"
            "?corpus=phase14_peer",
            headers=_auth(),
        )
        self.assertEqual(linked.status_code, 200)
        self.assertTrue(linked.get_json()["data"]["finding"]["observation_linkage"]["linked"])

    def test_coverage_includes_phase14_linkage(self) -> None:
        res = self.client.get("/api/ccai/coverage", headers=_auth())
        data = res.get_json()["data"]
        self.assertIn("phase14_observation_linkage", data)
        self.assertEqual(data["phase14_observation_linkage"]["observation_ids_linked"], 56)

    def test_derived_report_exists_and_matches(self) -> None:
        path = REPO_ROOT / "data/ccai/derived/phase14_observation_linkage_v1.json"
        self.assertTrue(path.is_file())
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(report["totals"]["observation_ids_linked"], 56)
        self.assertEqual(report["totals"]["observation_ids_absent"], 121)
        self.assertIn("EXPECTED historical limitation", report["conclusion"])
        # Frozen CSV path must not be rewritten by remediation
        frozen = REPO_ROOT / "data/processed/phase14/peer_anomaly_results.csv"
        self.assertTrue(frozen.is_file())


class TestM2ObservationSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()

    def test_value_semantics_on_observations(self) -> None:
        res = self.client.get(
            "/api/ccai/observations?ticker=ACPL&page_size=20",
            headers=_auth(),
        )
        self.assertEqual(res.status_code, 200)
        rows = res.get_json()["data"]["observations"]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("value_semantics", row)
            self.assertIn("status", row["value_semantics"])
        # Prefer a CMP row when present
        cmp_rows = [r for r in rows if "_CMP_" in str(r.get("observation_id") or "")]
        if cmp_rows:
            sem = cmp_rows[0]["value_semantics"]
            if cmp_rows[0].get("analysis_value_pkr") is None and not cmp_rows[0].get(
                "is_missing"
            ):
                self.assertEqual(sem["status"], "comparative_no_analysis_pkr")


class TestM1MidEnterpriseOrigin(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.app = finsight_app.app
        cls.client = cls.app.test_client()

    def test_mid_pages_omit_localhost_when_env_empty(self) -> None:
        with mock.patch.dict(os.environ, {"FINSIGHT_ENTERPRISE_ORIGIN": ""}, clear=False):
            mid1 = self.client.get("/mid1").get_data(as_text=True)
            mid2 = self.client.get("/mid2").get_data(as_text=True)
        self.assertNotIn("localhost:3000", mid1)
        self.assertNotIn("localhost:3000", mid2)
        self.assertIn("/ccai", mid1)
        self.assertIn("/ccai", mid2)

    def test_mid_pages_inject_enterprise_origin(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"FINSIGHT_ENTERPRISE_ORIGIN": "http://127.0.0.1:3000"},
            clear=False,
        ):
            # Re-import not needed — _enterprise_origin reads env at request time
            mid1 = self.client.get("/mid1").get_data(as_text=True)
        self.assertIn("http://127.0.0.1:3000/", mid1)
        self.assertIn("Open Enterprise", mid1)


class TestM5FlaskPortHelper(unittest.TestCase):
    def test_can_bind_and_hint(self) -> None:
        from ccai.flask_port import can_bind, port_holder_hint

        # Ephemeral free port should bind
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        free_port = sock.getsockname()[1]
        sock.close()
        self.assertTrue(can_bind("127.0.0.1", free_port))

        # Occupied port: bind then probe
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        busy = holder.getsockname()[1]
        try:
            hint = port_holder_hint("127.0.0.1", busy)
            self.assertIsNotNone(hint)
            self.assertIn("already in use", hint or "")
        finally:
            holder.close()


class TestH1CompareGuardsInFrontend(unittest.TestCase):
    def test_compare_compatibility_helpers_present(self) -> None:
        src = (REPO_ROOT / "static/ccai/ccai-app.js").read_text(encoding="utf-8")
        for token in (
            "compareCompatibility",
            "Industry / peer-sector mismatch",
            "Comparison blocked",
            "COMPARE_METRICS",
            "MIN_PEER_POOL_WARN",
            "OIDs absent (historical)",
            "comparative (no analysis PKR)",
            "fmtObservationValue",
            "phase14_observation_linkage",
        ):
            self.assertIn(token, src, msg=token)

    def test_no_hardcoded_localhost_in_mid_templates(self) -> None:
        for name in ("templates/mid1.html", "templates/mid2.html"):
            text = (REPO_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("localhost:3000", text)
            self.assertIn("enterprise_origin", text)


class TestH2AuthStillSimulated(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()

    def test_role_still_required_and_documented(self) -> None:
        res = self.client.get("/api/ccai/health")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "ROLE_REQUIRED")
        html = self.client.get("/ccai").get_data(as_text=True)
        self.assertIn("not a verified login", html.lower())
        plan = (
            REPO_ROOT
            / "docs/ccai/phase4_1_remediation/rbac_limitation_and_production_plan.md"
        )
        self.assertTrue(plan.is_file())


class TestModulesStillReachable(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()

    def test_three_lanes(self) -> None:
        self.assertEqual(self.client.get("/mid1").status_code, 200)
        self.assertEqual(self.client.get("/mid2").status_code, 200)
        self.assertEqual(self.client.get("/ccai").status_code, 200)
        self.assertEqual(
            self.client.get("/api/ccai/health", headers=_auth()).status_code, 200
        )
        self.assertTrue(
            (REPO_ROOT / "enterprise/src/app/api/analyze/route.ts").exists()
        )


if __name__ == "__main__":
    unittest.main()
