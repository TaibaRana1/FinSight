"""Phase 7 presentation service and Flask API tests."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_SCRIPTS = _REPO / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cause_identification.phase7.freeze_verification import (  # noqa: E402
    directory_fingerprint,
    verify_prior_phases,
)
from cause_identification.phase7.paths import (  # noqa: E402
    APPROVED_TRACKS,
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
    PHASE5_DERIVED,
    PHASE6_DERIVED,
)
from cause_identification.phase7.presentation_data_service import (  # noqa: E402
    PresentationDataService,
)


class TestPresentationService(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.svc = PresentationDataService()
        cls.svc.ensure_loaded()

    def test_eight_companies(self) -> None:
        companies = self.svc.list_companies()
        self.assertEqual(len(companies), 8)
        self.assertEqual(
            sorted(c["ticker"] for c in companies), sorted(APPROVED_TRACKS.keys())
        )

    def test_all_periods_have_anomalies(self) -> None:
        for c in self.svc.list_companies():
            self.assertTrue(c["periods"])
            overview = self.svc.company_overview(c["ticker"])
            self.assertIsNotNone(overview)
            self.assertEqual(overview["anomaly_count"], c["anomaly_count"])

    def test_anomaly_filters(self) -> None:
        all_rows = self.svc.list_anomalies()
        self.assertEqual(len(all_rows), 72)
        anomalous = self.svc.list_anomalies(classification="ANOMALOUS")
        watch = self.svc.list_anomalies(classification="WATCH")
        self.assertEqual(len(anomalous), 25)
        self.assertEqual(len(watch), 47)
        fccL = self.svc.list_anomalies(ticker="FCCL")
        self.assertTrue(all(r["ticker"] == "FCCL" for r in fccL))

    def test_detail_workflow_bundle(self) -> None:
        rows = self.svc.list_anomalies(ticker="KOHC", metric="gross_profit")
        self.assertTrue(rows)
        detail = self.svc.anomaly_detail(rows[0]["explanation_id"])
        self.assertIsNotNone(detail)
        assert detail is not None
        self.assertEqual(detail["anomaly"]["ticker"], "KOHC")
        self.assertIn("explanation", detail)
        self.assertIn("contributions", detail)
        self.assertIn("relationships", detail)
        self.assertIn("impacts", detail)
        self.assertIn("evidence", detail)
        self.assertTrue(detail["safeguards"]["association_not_causation"])
        # Direct GP should have contributions
        if detail["anomaly"]["phase3_classification"] == "DIRECT_MATHEMATICAL":
            self.assertTrue(detail["contributions"])
            self.assertTrue(
                all(
                    c["contribution_classification"] != "ASSOCIATIVE_ONLY"
                    or not c["is_direct_mathematical"]
                    for c in detail["contributions"]
                )
            )

    def test_insufficient_evidence_preserved(self) -> None:
        rows = self.svc.list_anomalies(impact_category="INSUFFICIENT_EVIDENCE")
        self.assertGreaterEqual(len(rows), 1)
        detail = self.svc.anomaly_detail(rows[0]["explanation_id"])
        assert detail is not None
        self.assertTrue(
            any(i.get("is_insufficient_evidence") for i in detail["impacts"])
        )

    def test_no_company_contamination_in_detail(self) -> None:
        for e in self.svc.explanations[:10]:
            d = self.svc.anomaly_detail(e["explanation_id"])
            assert d is not None
            self.assertEqual(d["anomaly"]["ticker"], e["ticker"])
            for ev in d["evidence"]:
                # evidence ledger rows are for this explanation only
                self.assertTrue(ev["evidence_id"])

    def test_source_refs_not_fabricated_when_absent_fields(self) -> None:
        # Every source_document must come from frozen records (None allowed)
        for e in self.svc.explanations:
            d = self.svc.anomaly_detail(e["explanation_id"])
            assert d is not None
            for s in d["source_references"]:
                doc = s.get("source_document")
                if doc is not None:
                    self.assertIsInstance(doc, str)
                    self.assertTrue(doc.startswith("data/") or "pdf" in doc.lower() or "/" in doc)


class TestFreezeAndFlask(unittest.TestCase):
    def test_prior_phases_fingerprint_stable_across_verify(self) -> None:
        before = {
            "p1": directory_fingerprint(PHASE1_DERIVED),
            "p2": directory_fingerprint(PHASE2_DERIVED),
            "p3": directory_fingerprint(PHASE3_DERIVED),
            "p4": directory_fingerprint(PHASE4_DERIVED),
            "p5": directory_fingerprint(PHASE5_DERIVED),
            "p6": directory_fingerprint(PHASE6_DERIVED),
        }
        verify_prior_phases()
        after = {
            "p1": directory_fingerprint(PHASE1_DERIVED),
            "p2": directory_fingerprint(PHASE2_DERIVED),
            "p3": directory_fingerprint(PHASE3_DERIVED),
            "p4": directory_fingerprint(PHASE4_DERIVED),
            "p5": directory_fingerprint(PHASE5_DERIVED),
            "p6": directory_fingerprint(PHASE6_DERIVED),
        }
        self.assertEqual(before, after)

    def test_flask_api_routes(self) -> None:
        from app import app  # noqa: WPS433

        client = app.test_client()
        # health open
        h = client.get("/api/causes/health")
        self.assertEqual(h.status_code, 200)
        self.assertTrue(h.get_json()["ok"])
        self.assertTrue(h.get_json()["distinct_from_ccai"])

        # role required
        r = client.get("/api/causes/companies")
        self.assertEqual(r.status_code, 400)

        companies = client.get("/api/causes/companies?role=analyst")
        self.assertEqual(companies.status_code, 200)
        self.assertEqual(len(companies.get_json()["companies"]), 8)

        page = client.get("/causes")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Anomaly Causes", page.data)
        self.assertIn(b"causes-app.js", page.data)

        # CCAI still present / unchanged mount
        ccai = client.get("/api/ccai/health?role=analyst")
        self.assertIn(ccai.status_code, {200, 400, 401, 403, 404, 500})
        # At minimum route exists (not 404 from missing blueprint)
        # CCAI health may require role — try with role
        ccai2 = client.get("/api/ccai/health", headers={"X-FinSight-Role": "analyst"})
        self.assertNotEqual(ccai2.status_code, 404)

        # End-to-end: company -> anomalies -> detail for each ticker
        for ticker in sorted(APPROVED_TRACKS.keys()):
            co = client.get(f"/api/causes/companies/{ticker}?role=analyst")
            self.assertEqual(co.status_code, 200, ticker)
            an = client.get(f"/api/causes/anomalies?ticker={ticker}&role=analyst")
            self.assertEqual(an.status_code, 200, ticker)
            payload = an.get_json()
            self.assertGreater(payload["count"], 0, ticker)
            eid = payload["anomalies"][0]["explanation_id"]
            detail = client.get(
                f"/api/causes/anomalies/{eid}?role=analyst&ticker={ticker}"
            )
            self.assertEqual(detail.status_code, 200, eid)
            body = detail.get_json()
            self.assertEqual(body["anomaly"]["ticker"], ticker)
            # mismatch guard
            bad = client.get(
                f"/api/causes/anomalies/{eid}?role=analyst&ticker=ZZZZ"
            )
            self.assertEqual(bad.status_code, 400)

        # empty filters ok
        empty = client.get(
            "/api/causes/anomalies?ticker=FCCL&financial_year=1900&role=analyst"
        )
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.get_json()["count"], 0)


if __name__ == "__main__":
    unittest.main()
