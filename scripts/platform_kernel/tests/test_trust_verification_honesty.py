"""Phase 3 — Trust verification honesty (PDF vs reference agreement)."""

from __future__ import annotations

import unittest

from platform_kernel.adapters.mid2_sys_trust import (
    adapt_mid2_sys_trust,
    adapt_mid2_trust,
    claim_verification_honesty,
    mid2_artefacts_available,
    mid2_artefacts_available_for,
)
from platform_kernel.dossier.service import build_company_dossier
from platform_kernel.validation import validate_finding


def _row(
    *,
    status: str,
    pdf_outcome: str | None,
    mode: str = "independent_pdf",
    evidence_basis: str | None = "pdf_only",
    reason: str = "",
    ref_status: str | None = None,
    claim_id: str = "C999",
) -> dict:
    pdf = None
    if pdf_outcome is not None:
        pdf = {
            "outcome": pdf_outcome,
            "method": "pdf_ratio_recompute",
            "independence": "unverifiable" if pdf_outcome == "Unverifiable" else "independent",
            "evidence_basis": evidence_basis,
            "explanation": reason or "",
        }
    return {
        "claim_id": claim_id,
        "status": status,
        "reference_store_status": ref_status or status,
        "verification_mode": mode,
        "reason": reason,
        "pdf_verification": pdf,
    }


class ClaimVerificationHonestyUnitTests(unittest.TestCase):
    def test_fully_supported_claim(self):
        h = claim_verification_honesty(
            _row(status="Supported", pdf_outcome="Supported", evidence_basis="pdf_only")
        )
        self.assertEqual(h["envelope_status"], "supported")
        self.assertEqual(h["agreement_status"], "supported")
        self.assertEqual(h["pdf_outcome"], "Supported")
        self.assertTrue(h["fully_verified"])
        self.assertEqual(h["display_label"], "Supported by available evidence")

    def test_contradicted_claim(self):
        h = claim_verification_honesty(
            _row(status="Contradicted", pdf_outcome="Contradicted", evidence_basis="pdf_only")
        )
        self.assertEqual(h["envelope_status"], "contradicted")
        self.assertFalse(h["fully_verified"])

    def test_inconclusive_pdf_despite_reference_supported(self):
        h = claim_verification_honesty(
            _row(
                status="Supported",
                pdf_outcome="Unverifiable",
                mode="limited_independence",
                evidence_basis="none",
                reason=(
                    "Original PDF check inconclusive: ratio inputs not all read from PDF"
                ),
                claim_id="C010",
            )
        )
        self.assertEqual(h["envelope_status"], "inconclusive")
        self.assertEqual(h["agreement_status"], "supported")
        self.assertEqual(h["pdf_outcome_status"], "inconclusive")
        self.assertEqual(h["evidence_coverage"], "missing_pdf_evidence")
        self.assertFalse(h["fully_verified"])
        self.assertIn("Partially verified", h["display_label"])
        self.assertTrue(any("inconclusive" in lim.lower() for lim in h["limitations"]))

    def test_missing_pdf_block_not_upgraded_to_supported(self):
        h = claim_verification_honesty(
            {
                "claim_id": "CX",
                "status": "Supported",
                "reference_store_status": "Supported",
                "verification_mode": "limited_independence",
                "reason": "reference only",
                "pdf_verification": None,
            }
        )
        self.assertEqual(h["envelope_status"], "not_checked")
        self.assertFalse(h["fully_verified"])

    def test_partial_evidence_coverage_mixed(self):
        h = claim_verification_honesty(
            _row(
                status="Supported",
                pdf_outcome="Supported",
                evidence_basis="mixed",
            )
        )
        self.assertEqual(h["envelope_status"], "supported")
        self.assertEqual(h["evidence_coverage"], "partial_pdf_evidence")

    def test_unverifiable_mid2_status(self):
        h = claim_verification_honesty(
            _row(
                status="Unverifiable",
                pdf_outcome="Unverifiable",
                evidence_basis="none",
                reason="no evidence",
            )
        )
        self.assertIn(h["envelope_status"], {"inconclusive", "unverifiable"})


@unittest.skipUnless(
    mid2_artefacts_available_for("KOHC", "FY2025"),
    "KOHC FY2025 Mid-2 artefacts missing",
)
class KohcC010C011HonestyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapted = adapt_mid2_trust(
            company_id="KOHC",
            period="FY2025",
            created_at="2026-12-08T00:00:00+00:00",
        )
        cls.claims = {
            (f.get("extras") or {}).get("claim_id"): f
            for f in cls.adapted["findings"]
            if f.get("finding_type") == "claim_verification"
        }

    def test_c010_c011_not_fully_supported(self):
        for cid in ("C010", "C011"):
            self.assertIn(cid, self.claims)
            row = self.claims[cid]
            validate_finding(row)
            self.assertEqual(row["status"], "inconclusive", msg=cid)
            extras = row.get("extras") or {}
            self.assertEqual(extras.get("mid2_status"), "Supported", msg=cid)
            self.assertEqual(extras.get("agreement_status"), "supported", msg=cid)
            self.assertEqual(extras.get("pdf_outcome"), "Unverifiable", msg=cid)
            self.assertFalse(extras.get("fully_verified"), msg=cid)
            self.assertIn("inconclusive", (extras.get("display_label") or "").lower())

    def test_fully_supported_claims_remain_supported(self):
        supported = [
            f
            for f in self.claims.values()
            if f.get("status") == "supported"
        ]
        self.assertGreaterEqual(len(supported), 1)
        for f in supported:
            extras = f.get("extras") or {}
            self.assertEqual(extras.get("pdf_outcome"), "Supported")
            self.assertTrue(extras.get("fully_verified"))

    def test_honesty_counts_in_summaries(self):
        counts = self.adapted["summaries"].get("verification_honesty_counts") or {}
        self.assertGreaterEqual(counts.get("inconclusive", 0), 2)
        self.assertGreaterEqual(counts.get("supported", 0), 1)

    def test_dossier_surfaces_inconclusive_attention(self):
        dossier = build_company_dossier("KOHC")
        claims = [
            f
            for f in dossier["findings"]
            if f.get("finding_type") == "claim_verification"
            and (f.get("extras") or {}).get("claim_id") in {"C010", "C011"}
        ]
        self.assertEqual(len(claims), 2)
        self.assertTrue(all(c["status"] == "inconclusive" for c in claims))
        attention = (
            (dossier.get("sections") or {})
            .get("key_findings_requiring_attention", {})
            .get("content", {})
            .get("items")
            or []
        )
        attention_ids = {it.get("finding_id") for it in attention}
        for c in claims:
            self.assertIn(c["finding_id"], attention_ids)


@unittest.skipUnless(mid2_artefacts_available(), "Mid-2 SYS gold artefacts missing")
class SysHonestyCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapted = adapt_mid2_sys_trust(
            company_id="SYS", created_at="2026-12-07T00:00:00+00:00"
        )

    def test_sys_finding_count_unchanged(self):
        self.assertEqual(len(self.adapted["findings"]), 33)

    def test_sys_mid2_support_rates_unchanged(self):
        ind = self.adapted["summaries"]["independent"]
        self.assertEqual(ind["total_claims"], 17)
        self.assertEqual(ind["supported"], 17)
        self.assertEqual(ind["claim_support_rate"], 100.0)

    def test_sys_envelope_separates_pdf_inconclusive(self):
        claims = [
            f
            for f in self.adapted["findings"]
            if f["finding_type"] == "claim_verification"
        ]
        by_status = {}
        for f in claims:
            by_status[f["status"]] = by_status.get(f["status"], 0) + 1
            validate_finding(f)
        # SYS gold also has limited_independence PDF-unverifiable rows.
        self.assertGreaterEqual(by_status.get("supported", 0), 1)
        self.assertGreaterEqual(by_status.get("inconclusive", 0), 1)
        self.assertNotIn("contradicted", by_status)

    def test_sys_dossier_builds(self):
        dossier = build_company_dossier("SYS")
        self.assertEqual(
            dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings"
        )
        self.assertEqual(
            dossier["module_execution"]["cause_identification"]["state"], "not_integrated"
        )
        self.assertEqual(dossier["module_execution"]["ccai"]["state"], "not_integrated")


if __name__ == "__main__":
    unittest.main()
