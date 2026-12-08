"""Cross-company investigation workspace API tests (Flask test client).

The investigation endpoints assemble frozen CCAI pipeline outputs for a
user-chosen primary company, comparison companies and period. These tests
check validation, that every number traces back to frozen rows, and that the
PDF source route only serves allowlisted files.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SCRIPTS = Path(__file__).resolve().parents[1]
for p in (str(_REPO), str(_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ccai.service_boundary import reset_data_access  # noqa: E402

AUTH = {"X-FinSight-Role": "analyst"}
PEERS = "FCCL,MLCF,DGKC,BWCL,PIOC,POWER"


class InvestigationApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        reset_data_access()
        import app as finsight_app  # type: ignore

        cls.client = finsight_app.app.test_client()
        res = cls.client.get(
            f"/api/ccai/investigation?primary=KOHC&peers={PEERS}&from=FY2022&to=FY2025",
            headers=AUTH,
        )
        assert res.status_code == 200, res.get_data(as_text=True)
        cls.data = res.get_json()["data"]

    def _error(self, url: str) -> tuple[int, str]:
        res = self.client.get(url, headers=AUTH)
        body = res.get_json()
        self.assertFalse(body["success"])
        return res.status_code, body["error"]["code"]

    # ---------------------------------------------------------------- peers
    def test_peer_suggestions_same_sector_excluding_primary(self) -> None:
        res = self.client.get("/api/ccai/investigation/peers?primary=KOHC", headers=AUTH)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        tickers = [p["ticker"] for p in data["suggested_peers"]]
        self.assertTrue(tickers)
        self.assertNotIn("KOHC", tickers)
        for p in data["suggested_peers"]:
            self.assertEqual(p["peer_sector"], data["primary"]["peer_sector"])
            self.assertTrue(p["overlap_years"])

    def test_role_required(self) -> None:
        res = self.client.get("/api/ccai/investigation?primary=KOHC&peers=FCCL")
        self.assertEqual(res.status_code, 400)

    # ----------------------------------------------------------- validation
    def test_validation_errors(self) -> None:
        cases = {
            "/api/ccai/investigation?peers=FCCL": "PRIMARY_REQUIRED",
            "/api/ccai/investigation?primary=NOPE&peers=FCCL": "UNKNOWN_PRIMARY",
            "/api/ccai/investigation?primary=KOHC": "PEERS_REQUIRED",
            "/api/ccai/investigation?primary=KOHC&peers=KOHC": "PRIMARY_AS_PEER",
            "/api/ccai/investigation?primary=KOHC&peers=NOPE": "UNKNOWN_PEER",
            "/api/ccai/investigation?primary=KOHC&peers=FCCL&from=2025&to=2022": "INVALID_PERIOD_RANGE",
            "/api/ccai/investigation?primary=ACPL&peers=FCCL&years=2021": "NO_DATA_IN_PERIOD",
            "/api/ccai/investigation?primary=SYS&peers=FCCL": "NOT_ELIGIBLE",
            "/api/ccai/investigation?primary=KOHC&peers=LUCK": "PEER_NOT_ELIGIBLE",
            "/api/ccai/investigation/peers?primary=SYS": "NOT_ELIGIBLE",
        }
        for url, code in cases.items():
            with self.subTest(url=url):
                status, got = self._error(url)
                self.assertEqual(got, code)
                self.assertGreaterEqual(status, 400)

    def test_too_many_peers(self) -> None:
        res = self.client.get("/api/ccai/investigation/catalog", headers=AUTH)
        tickers = [c["ticker"] for c in res.get_json()["data"]["companies"]
                   if c["eligible"] and c["ticker"] != "KOHC"]
        _, code = self._error(f"/api/ccai/investigation?primary=KOHC&peers={','.join(tickers[:13])}")
        self.assertEqual(code, "TOO_MANY_PEERS")

    # -------------------------------------------------------------- catalog
    def test_catalog_eligibility_follows_frozen_phase14_rows(self) -> None:
        import csv

        from ccai.paths import PHASE14_PEER_RESULTS

        with open(PHASE14_PEER_RESULTS, encoding="utf-8") as fh:
            canonical = {r["company_id"].upper() for r in csv.DictReader(fh)
                         if r["peer_track"] == "primary_n4"}
        res = self.client.get("/api/ccai/investigation/catalog", headers=AUTH)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertFalse(data["execution"]["live_execution_available"])
        eligible = {c["ticker"] for c in data["companies"] if c["eligible"]}
        self.assertEqual(eligible, canonical & {c["ticker"] for c in data["companies"]})
        for c in data["companies"]:
            if c["eligible"]:
                self.assertTrue(c["available_years"], c["ticker"])
                self.assertIsNone(c["ineligible_reason"])
            else:
                self.assertTrue(c["ineligible_reason"], c["ticker"])
        sys_row = next(c for c in data["companies"] if c["ticker"] == "SYS")
        self.assertFalse(sys_row["eligible"])

    # ---------------------------------------------------------------- result
    def test_config_echoes_request(self) -> None:
        cfg = self.data["config"]
        self.assertEqual(cfg["primary"]["ticker"], "KOHC")
        self.assertEqual([p["ticker"] for p in cfg["peers"]], PEERS.split(","))
        self.assertEqual(cfg["years"], [2022, 2023, 2024, 2025])

    def test_counts_match_lists(self) -> None:
        d, c = self.data, self.data["counts"]
        self.assertEqual(c["peer_relative_anomalies"], len(d["peer_relative"]["anomalies"]))
        self.assertEqual(c["cross_statement_inconsistencies"], len(d["cross_statement"]["findings"]))
        self.assertEqual(c["historical_anomalies"], len(d["historical"]["anomalies"]))
        self.assertEqual(c["evidence_items"], len(d["evidence"]))
        self.assertEqual(
            c["total_findings"],
            c["peer_relative_anomalies"] + c["cross_statement_inconsistencies"] + c["historical_anomalies"],
        )

    def test_findings_stay_in_selected_period(self) -> None:
        d = self.data
        for f in d["peer_relative"]["anomalies"] + d["cross_statement"]["findings"] + d["historical"]["anomalies"]:
            self.assertIn(f["year"], [2022, 2023, 2024, 2025], msg=f["key"])

    def test_evidence_links_resolve(self) -> None:
        d = self.data
        ev = {e["evidence_id"]: e for e in d["evidence"]}
        findings = d["peer_relative"]["anomalies"] + d["cross_statement"]["findings"] + d["historical"]["anomalies"]
        keys = {f["key"] for f in findings}
        for f in findings:
            for eid in f["evidence_ids"]:
                self.assertIn(eid, ev, msg=f["key"])
        for e in d["evidence"]:
            self.assertTrue(set(e["finding_keys"]) <= keys, msg=e["evidence_id"])
            if e["pdf_page"] is not None:
                self.assertGreater(int(e["pdf_page"]), 0)
            if e["pdf_url"]:
                self.assertTrue(e["pdf_url"].startswith("/api/ccai/source-pdf?path="))
                self.assertIn("#page=", e["pdf_url"])

    def test_execution_is_precomputed_and_modules_reported(self) -> None:
        self.assertEqual(self.data["execution"]["mode"], "precomputed")
        states = {m["module"]: m["state"] for m in self.data["modules"]}
        self.assertEqual(states["Live re-computation"], "not_integrated")
        self.assertIn(states["Cross-statement rules"], {"findings", "no_findings", "not_evaluable"})

    def test_evidence_status_is_consistent(self) -> None:
        d = self.data
        findings = d["peer_relative"]["anomalies"] + d["cross_statement"]["findings"] + d["historical"]["anomalies"]
        allowed = {"available", "partial", "unavailable", "inconclusive"}
        for f in findings:
            self.assertIn(f["evidence_status"], allowed)
            self.assertTrue(f["evidence_status_reason"])
            self.assertEqual(f["evidence_status"] == "unavailable", not f["evidence_ids"], msg=f["key"])
        counts = d["counts"]["evidence_status"]
        self.assertEqual(sum(counts.values()), len(findings))

    def test_cross_statement_checks_split_detected_and_not_evaluable(self) -> None:
        c = self.data["counts"]
        checks = [y["status"] for r in self.data["cross_statement"]["rules"] for y in r["by_year"]]
        self.assertEqual(c["cross_statement_checks"], len(checks))
        self.assertEqual(c["cross_statement_not_evaluable"], checks.count("insufficient_evidence"))
        self.assertEqual(c["cross_statement_not_flagged"], checks.count("not_flagged"))

    def test_acpl_has_no_evaluable_cross_statement_checks(self) -> None:
        res = self.client.get("/api/ccai/investigation?primary=ACPL&peers=FCCL,MLCF", headers=AUTH)
        self.assertEqual(res.status_code, 200)
        d = res.get_json()["data"]
        c = d["counts"]
        self.assertEqual(c["cross_statement_inconsistencies"], 0)
        self.assertGreater(c["cross_statement_not_evaluable"], 0)
        self.assertEqual(c["cross_statement_checks"], c["cross_statement_not_evaluable"])
        cross = next(m for m in d["modules"] if m["module"] == "Cross-statement rules")
        self.assertEqual(cross["state"], "not_evaluable")

    def test_period_exclusions_have_reasons(self) -> None:
        res = self.client.get("/api/ccai/investigation?primary=KOHC&peers=PIOC,POWER&years=2021,2022",
                              headers=AUTH)
        d = res.get_json()["data"]
        excl = {(x["ticker"], x["year"]): x["reason"] for x in d["coverage"]["exclusions"]}
        self.assertIn(("PIOC", 2021), excl)
        self.assertIn(("POWER", 2021), excl)
        for reason in excl.values():
            self.assertTrue(reason)

    def test_severity_is_not_a_risk_score(self) -> None:
        for f in self.data["peer_relative"]["anomalies"]:
            self.assertIn(f["severity"], {"high", "medium", "low"})
        text = " ".join(self.data["limitations"]).lower()
        self.assertIn("not", text)

    def test_single_year(self) -> None:
        res = self.client.get("/api/ccai/investigation?primary=KOHC&peers=FCCL&years=2023", headers=AUTH)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["data"]["config"]["years"], [2023])

    # ------------------------------------------------------------ source pdf
    def test_source_pdf_rejects_paths_outside_allowlist(self) -> None:
        for path in ("../app.py", "data/raw/psx/cement/KOHC/annual/../../../../../app.py", "app.py"):
            with self.subTest(path=path):
                res = self.client.get(f"/api/ccai/source-pdf?path={path}", headers=AUTH)
                self.assertEqual(res.status_code, 403)
                self.assertEqual(res.get_json()["error"]["code"], "PDF_NOT_ALLOWED")

    def test_source_pdf_allowlisted_path_served_or_unavailable(self) -> None:
        url = next((e["pdf_url"] for e in self.data["evidence"] if e["pdf_url"]), None)
        if url is None:
            rel = next(e["pdf_path"] for e in self.data["evidence"] if e["pdf_allowlisted"])
            url = f"/api/ccai/source-pdf?path={rel}"
        res = self.client.get(url.split("#")[0], headers=AUTH)
        # PDFs ship separately from the repo: 200 when present, 404 otherwise.
        self.assertIn(res.status_code, (200, 404))
        if res.status_code == 200:
            self.assertEqual(res.mimetype, "application/pdf")
        else:
            self.assertEqual(res.get_json()["error"]["code"], "PDF_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
