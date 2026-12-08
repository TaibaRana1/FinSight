"""Cause Identification adapter tests (Milestone 2)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
for path in (str(SCRIPTS), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from platform_kernel.adapters import cause_identification as causes_adapter  # noqa: E402
from platform_kernel.adapters.cause_identification import (  # noqa: E402
    adapt_cause_identification,
    causes_artefacts_available,
    causes_module_status_for_company,
)
from platform_kernel.constants import FINDING_TYPES  # noqa: E402
from platform_kernel.dossier.assembler import assemble_dossier  # noqa: E402
from platform_kernel.dossier.service import build_company_dossier, build_sys_trust_dossier  # noqa: E402
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available  # noqa: E402
from platform_kernel.validation import KernelValidationError, validate_finding  # noqa: E402


@unittest.skipUnless(causes_artefacts_available(), "Cause Identification artefacts missing")
class CausesAdapterTests(unittest.TestCase):
    def test_adapter_emits_paired_finding_types(self):
        adapted = adapt_cause_identification(company_id="KOHC")
        findings = adapted["findings"]
        self.assertGreater(len(findings), 0)
        types = {f["finding_type"] for f in findings}
        self.assertIn("temporal_anomaly", types)
        self.assertIn("cause_identification", types)
        self.assertTrue(types <= FINDING_TYPES)
        for f in findings:
            validate_finding(f)
            self.assertEqual(f["source_module"], "cause_identification")
            self.assertEqual(f["company_id"], "KOHC")
            self.assertTrue(f.get("evidence_references"))
            desc = (f.get("description") or "").lower()
            self.assertTrue(
                "not a confirmed cause" in desc or "not confirmed" in desc or f["finding_type"] == "temporal_anomaly",
                msg="Cause findings must not imply confirmed causation",
            )
            if f["finding_type"] == "cause_identification":
                self.assertIn("not a confirmed cause", desc)
            # Do not invent confidence.
            self.assertNotIn("confidence", f)
            extras = f.get("extras") or {}
            if f["finding_type"] == "temporal_anomaly":
                self.assertIn(extras.get("anomaly_classification"), {"ANOMALOUS", "WATCH"})
                self.assertEqual(extras.get("concept"), "detected_historical_anomaly")
            if f["finding_type"] == "cause_identification":
                self.assertEqual(
                    extras.get("concept"), "suggested_explanation_not_confirmed_cause"
                )
                safeguards = extras.get("safeguards") or {}
                self.assertTrue(safeguards.get("association_not_causation", True))

    def test_company_and_period_mapping(self):
        adapted = adapt_cause_identification(company_id="FCCL", financial_year=2024)
        self.assertTrue(adapted["findings"])
        for f in adapted["findings"]:
            self.assertEqual(f["company_id"], "FCCL")
            self.assertTrue(str(f.get("reporting_period", "")).startswith("FY"))

    def test_evidence_preservation(self):
        adapted = adapt_cause_identification(company_id="KOHC")
        sample = next(f for f in adapted["findings"] if f["finding_type"] == "temporal_anomaly")
        ids = {r["evidence_id"] for r in sample["evidence_references"]}
        self.assertTrue(any(i.startswith("AID::") or i.startswith("EXP::") for i in ids))

    def test_no_unsupported_finding_types(self):
        adapted = adapt_cause_identification()
        for f in adapted["findings"]:
            self.assertIn(f["finding_type"], {"temporal_anomaly", "cause_identification"})

    def test_zero_and_missing_optional_values_not_coerced(self):
        # observed_value may be 0 legitimately; None must remain absent/None after validate.
        adapted = adapt_cause_identification(company_id="NCL")
        for f in adapted["findings"]:
            if "observed_value" in f:
                self.assertIsInstance(f["observed_value"], (int, float))
            validate_finding(f)

    def test_module_status_sys_outside_tier_a(self):
        status = causes_module_status_for_company("SYS")
        self.assertEqual(status["state"], "not_integrated")
        self.assertEqual(status["finding_count"], 0)
        self.assertIn("outside the current Tier A research coverage", status["detail"])

    def test_detection_method_preserved_from_phase2(self):
        adapted = adapt_cause_identification(company_id="KOHC")
        temporal = [
            f for f in adapted["findings"] if f["finding_type"] == "temporal_anomaly"
        ]
        self.assertTrue(temporal)
        for f in temporal:
            method = (f.get("extras") or {}).get("detection_method")
            self.assertIsInstance(method, str)
            self.assertTrue(method.strip())
            self.assertTrue(method.startswith("modified_z_"))

    def test_tier_a_module_status_with_findings(self):
        status = causes_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "completed_with_findings")
        self.assertGreater(status["finding_count"], 0)

    def test_tier_a_zero_findings_state(self):
        empty = {
            "analysis_run_id": "t",
            "findings": [],
            "summaries": {},
            "provenance": {},
        }
        with mock.patch.object(
            causes_adapter, "adapt_cause_identification", return_value=empty
        ):
            status = causes_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "completed_no_findings")
        self.assertEqual(status["finding_count"], 0)

    def test_tier_a_artefacts_missing_is_integrated_not_run(self):
        with mock.patch.object(causes_adapter, "causes_artefacts_available", return_value=False):
            status = causes_module_status_for_company("KOHC")
        self.assertEqual(status["state"], "integrated_not_run")

    def test_missing_artefacts_raises(self):
        with mock.patch.object(causes_adapter, "causes_artefacts_available", return_value=False):
            with self.assertRaises(FileNotFoundError):
                adapt_cause_identification(company_id="FCCL")


class CausesAdapterNegativeTests(unittest.TestCase):
    def test_unknown_company_rejected(self):
        if not causes_artefacts_available():
            self.skipTest("artefacts missing")
        with self.assertRaises(KeyError):
            adapt_cause_identification(company_id="NOTREAL")


@unittest.skipUnless(causes_artefacts_available(), "Cause Identification artefacts missing")
class CausesDossierIntegrationTests(unittest.TestCase):
    def test_tier_a_dossier_has_temporal_and_trust(self):
        dossier = build_company_dossier("KOHC")
        self.assertEqual(
            dossier["module_execution"]["cause_identification"]["state"],
            "completed_with_findings",
        )
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        # Milestone 3: Tier A also integrates CCAI peer anomalies.
        self.assertIn(
            dossier["module_execution"]["ccai"]["state"],
            {"completed_with_findings", "completed_no_findings"},
        )
        self.assertTrue(dossier["sections"]["temporal_anomaly_findings"]["available"])
        self.assertTrue(dossier["sections"]["cause_identification_findings"]["available"])
        self.assertTrue(dossier["sections"]["financial_trust_assessment"]["available"])
        # Distinct from Trust temporal consistency.
        self.assertNotEqual(
            dossier["sections"]["temporal_consistency"]["content"]["concept"],
            dossier["sections"]["temporal_anomaly_findings"]["content"]["concept"],
        )
        raw = __import__("json").dumps(dossier)
        self.assertIn("temporal_anomaly", raw)
        self.assertIn("cause_identification", raw)
        self.assertIn("mid2_trust", raw)

    @unittest.skipUnless(mid2_artefacts_available(), "Mid-2 artefacts missing")
    def test_sys_trust_unchanged_and_causes_empty(self):
        dossier = build_sys_trust_dossier()
        self.assertEqual(dossier["module_execution"]["mid2_trust"]["state"], "completed_with_findings")
        self.assertEqual(
            dossier["module_execution"]["cause_identification"]["state"],
            "not_integrated",
        )
        self.assertIn(
            "outside the current Tier A research coverage",
            dossier["module_execution"]["cause_identification"]["detail"],
        )
        self.assertFalse(dossier["sections"]["temporal_anomaly_findings"]["available"])
        self.assertFalse(dossier["sections"]["cause_identification_findings"]["available"])
        self.assertTrue(dossier["sections"]["financial_trust_assessment"]["available"])
        # No Causes findings fabricated onto SYS.
        self.assertFalse(
            any(f.get("source_module") == "cause_identification" for f in dossier["findings"])
        )

    def test_assemble_rejects_causes_findings_when_not_integrated(self):
        dossier = assemble_dossier(company_id="SYS", findings=[])
        dossier["module_execution"]["cause_identification"]["state"] = "not_integrated"
        dossier["sections"]["temporal_anomaly_findings"]["content"]["findings"] = [
            {"finding_id": "fake"}
        ]
        from platform_kernel.dossier.assembler import validate_dossier

        with self.assertRaises(KernelValidationError):
            validate_dossier(dossier)


if __name__ == "__main__":
    unittest.main()
