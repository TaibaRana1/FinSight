"""Regression tests for PROMPT 8 integrity-audit fixes.

These assert honesty and safety properties — they do not loosen verification rules.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class FraudHistoryHonestyTests(unittest.TestCase):
    def test_analysis_history_is_not_claimed_as_durable_db(self):
        from fraud import engine as E

        result = E.run_analysis("10-K", "admin", "planted")
        smart = result["smartAudit"]
        persist = result["historyPersisted"]

        self.assertIs(smart["historyPersisted"], False)
        self.assertIs(smart["historyDatabaseAvailable"], False)
        self.assertEqual(persist.get("storage"), "in_memory_process")
        self.assertIs(persist.get("durable"), False)
        self.assertTrue(persist.get("ok"))

        # History is recorded in process memory and retrievable in this process.
        hist = E.analysis_history_view("planted")
        self.assertTrue(any(row["runId"] == result["runId"] for row in hist))


class PdfUploadSafetyTests(unittest.TestCase):
    def test_oversized_upload_refused_without_writing(self):
        sys.path.insert(0, str(ROOT / "FinSight Final iteration"))
        from external_audit.pipeline import MAX_UPLOAD_BYTES, audit_report_bytes, default_upload_dir

        oversized = b"%PDF-1.4\n" + (b"0" * (MAX_UPLOAD_BYTES + 1))
        before = set(default_upload_dir().glob("*.pdf")) if default_upload_dir().exists() else set()
        result = audit_report_bytes(oversized, filename="../../evil_oversize.pdf", save=False)
        after = set(default_upload_dir().glob("*.pdf")) if default_upload_dir().exists() else set()

        self.assertFalse(result.get("ok"))
        self.assertEqual(result.get("stage"), "input")
        self.assertIn("upload limit", (result.get("error") or "").lower())
        self.assertEqual(before, after)

    def test_path_components_in_filename_are_stripped(self):
        sys.path.insert(0, str(ROOT / "FinSight Final iteration"))
        from external_audit.pipeline import audit_report_bytes, default_upload_dir

        # Intentionally malformed PDF: ingest should fail honestly, but any write
        # must stay under the upload directory using the basename only.
        data = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
        result = audit_report_bytes(data, filename="../escape_attempt.pdf", save=False)
        self.assertFalse(result.get("ok"))
        saved = (result.get("ingest") or {}).get("saved_upload")
        self.assertIsNotNone(saved)
        upload_dir = default_upload_dir().resolve()
        saved_path = Path(saved).resolve()
        self.assertTrue(str(saved_path).startswith(str(upload_dir)))
        self.assertEqual(saved_path.name, "escape_attempt.pdf")
        self.assertEqual(result.get("stage"), "pdf_ingest")


class EvidencePdfAllowlistTests(unittest.TestCase):
    def test_path_traversal_rejected(self):
        import mid2_web

        rel, data = mid2_web.read_evidence_pdf("../../etc/passwd")
        self.assertIsNone(data)
        # Either normalised to None or not served.
        if rel is not None:
            self.assertNotIn("..", rel)


class FraudApiIntegrityTests(unittest.TestCase):
    def test_invalid_role_does_not_escalate_to_admin(self):
        from app import app

        client = app.test_client()
        res = client.post(
            "/api/fraud/analyze",
            json={"reportType": "10-K", "graphSource": "planted"},
        )
        self.assertEqual(res.status_code, 400)
        body = res.get_json() or {}
        self.assertFalse(body.get("ok"))
        self.assertIn("valid role", (body.get("error") or "").lower())

    def test_planted_tags_are_not_returned(self):
        from fraud import engine as E

        result = E.run_analysis("10-K", "admin", "planted")
        for row in result["transactions"]:
            self.assertNotIn("plantedTag", row)
        for row in result["documents"]:
            self.assertNotIn("plantedTag", row)
        for point in (result.get("structured") or {}).get("points") or []:
            self.assertNotIn("plantedTag", point)

    def test_ledger_row_limit_enforced(self):
        from fraud import engine as E

        err = E.ledger_payload_limit_error(
            [{"id": f"t{i}", "vendorId": "v1", "amount": 1} for i in range(E.MAX_LEDGER_ROWS + 1)],
            None,
        )
        self.assertIsNotNone(err)
        self.assertIn("row", err.lower())


if __name__ == "__main__":
    unittest.main()
