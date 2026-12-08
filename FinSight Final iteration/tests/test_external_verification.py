"""External-source (PSX Data Portal) verification: mock sources only, never the network.

Run: python -m unittest tests.test_external_verification -v   (from "FinSight Final iteration")
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FFI = Path(__file__).resolve().parents[1]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import external_sources as X  # noqa: E402

RETRIEVED = "2026-12-08T09:00:00Z"


def psx_page(annual: dict[str, dict[str, str]], *, unit_line: str | None =
             "All numbers in thousands (000's) except EPS", rupees: bool = True) -> str:
    """A mock PSX company page with the same structure as dps.psx.com.pk/company/<T>."""
    years = list(annual)
    head = "".join(f'<th class="right">{y}</th>' for y in years)
    rows = ""
    for label in ("Sales", "Profit after Taxation", "EPS"):
        cells = "".join(f'<td class="right"><span class="">{annual[y].get(label, "")}</span></td>'
                        for y in years)
        rows += f"<tr><td>{label}</td>{cells}</tr>"
    unit = f'<p style="color:#666; float:left;">{unit_line}</p>' if unit_line else ""
    price = '<div class="quote__close">Rs.130.00</div>' if rupees else ""
    return (
        f"<html><body>{price}"
        '<div class="section section--padded company" id="financials"><div class="company__financials">'
        '<h1 class="section__title">Financials</h1><div id="financialTab"><div class="tabs">'
        f'{unit}<div class="tabs__panels"><div class="tabs__panel" data-name="Annual">'
        f'<table class="tbl"><thead class="tbl__head"><tr><th></th>{head}</tr>'
        f'<tbody class="tbl__body">{rows}</tbody></thead></table></div>'
        '<div class="tabs__panel" data-name="Quarterly"><table class="tbl"><thead><tr><th></th>'
        '<th class="right">Q1 2026</th></tr><tbody><tr><td>Sales</td><td class="right">'
        '<span class="">1,000</span></td></tr></tbody></thead></table></div></div></div></div>'
        '<div class="poweredBy"><div class="text">Data powered by Capital Stake. To provide '
        "comparable data, information might have been standardized. The data presented may "
        "therefore differ from issuer's annual report and 'as reported' data should be obtained "
        "directly from the source issuer. See the terms.</div></div></div>"
        '<div class="section section--padded company" id="ratios"></div></body></html>'
    )


NML_PAGE = psx_page({
    "2026": {"Sales": "181,644,861", "Profit after Taxation": "5,482,645", "EPS": "15.59"},
    "2025": {"Sales": "178,167,146", "Profit after Taxation": "6,013,519", "EPS": "17.10"},
    "2024": {"Sales": "160,256,555", "Profit after Taxation": "6,368,853", "EPS": "18.11"},
    "2023": {"Sales": "141,756,469", "Profit after Taxation": "12,166,022", "EPS": "34.60"},
})


def snapshot(page: str = NML_PAGE, ticker: str = "NML") -> dict:
    return X.build_snapshot(ticker, page, retrieved_at=RETRIEVED)


def record(metric: str, period: str, value: float | None, **kw) -> dict:
    return {"metric": metric, "period": period, "value": value, "unit": kw.pop("unit", "PKR"),
            "evidence_id": f"NML-{period}-{metric}", "observation_id": kw.pop("observation_id", None),
            "source": "AR2025", "pdf_path": "data/raw/psx/textile/NML/annual/FY2025.pdf",
            "pdf_page": 45, "statement": "Statement of Profit or Loss", "period_end": "2025-06-30",
            **kw}


def cand(period: str, basis: str, value: float, *, report: str = "FY2025",
         designation: str = "current", oid: str | None = None) -> dict:
    return {"observation_id": oid or f"NML_{report}_{basis.upper()}_PL_x_{period}", "period": period,
            "report": report, "designation": designation, "basis": basis, "value": value,
            "restated": "unknown", "pdf_path": f"data/raw/psx/textile/NML/annual/{report}.pdf",
            "pdf_page": 45}


def compare(rec: dict, *, basis: str = "separate", snap: dict | None = None, error=None,
            candidates=()) -> list[dict]:
    return X.compare_figure(rec, ticker="NML", report_basis=basis,
                            snapshot=snapshot() if snap is None and error is None else snap,
                            snapshot_error=error, candidates=list(candidates))


class ParsingTests(unittest.TestCase):
    def test_page_is_parsed_into_scaled_annual_figures(self):
        snap = snapshot()
        self.assertEqual(snap["scale"], 1000.0)
        self.assertEqual(snap["unscaled_metrics"], ["EPS"])
        self.assertEqual(snap["currency"], "PKR")
        self.assertIsNone(snap["basis_stated"])
        self.assertEqual(snap["annual"]["2025"]["Sales"], 178167146.0)
        self.assertIn("Capital Stake", snap["disclaimer"])
        self.assertEqual(X._source_value(snap, 2025, "Sales"), 178167146000.0)
        self.assertEqual(X._source_value(snap, 2025, "EPS"), 17.10)


class StatusTests(unittest.TestCase):
    # 1. matching values
    def test_matching_value_is_verified(self):
        [row] = compare(record("Revenue", "FY2025", 178_167_146_000.0))
        self.assertEqual(row["status"], X.VERIFIED)
        self.assertEqual(row["difference"], 0.0)
        self.assertEqual(row["pct_difference"], 0.0)

    def test_rounding_within_one_source_unit_is_verified_but_not_beyond(self):
        [ok] = compare(record("Revenue", "FY2025", 178_167_146_400.0))  # rupee-level AR figure
        self.assertEqual(ok["status"], X.VERIFIED)
        self.assertEqual(ok["tolerance"], 1000.0)

    # 2. values beyond tolerance
    def test_value_beyond_tolerance_is_mismatch(self):
        [row] = compare(record("Revenue", "FY2025", 178_167_148_500.0))
        self.assertEqual(row["status"], X.MISMATCH)
        self.assertEqual(row["reason_code"], "beyond_tolerance")
        self.assertEqual(row["difference"], 2500.0)
        self.assertIn("beyond", row["explanation"])

    # 3. missing source
    def test_missing_snapshot_is_unavailable_not_failed(self):
        [row] = X.compare_figure(record("Revenue", "FY2025", 1.0), ticker="NML", report_basis="separate",
                                 snapshot=None, snapshot_error=None, candidates=[])
        self.assertEqual((row["status"], row["reason_code"]), (X.UNAVAILABLE, "no_source_document"))
        self.assertIsNone(row["independent_value"])

    def test_metric_and_year_not_published_are_unavailable(self):
        [assets] = compare(record("TotalAssets", "FY2025", 5.0))
        self.assertEqual((assets["status"], assets["reason_code"]), (X.UNAVAILABLE, "metric_not_published"))
        [old] = compare(record("Revenue", "FY2021", 71_431_010_000.0))
        self.assertEqual((old["status"], old["reason_code"]), (X.UNAVAILABLE, "period_not_published"))
        self.assertIsNone(old["independent_evidence_id"])

    def test_missing_primary_value_is_unavailable(self):
        [row] = compare(record("Revenue", "FY2025", None))
        self.assertEqual((row["status"], row["reason_code"]), (X.UNAVAILABLE, "no_primary_value"))

    def test_company_year_without_snapshot_reports_every_figure_unavailable(self):
        cleaned = {"basis": "separate", "records": [record("Revenue", "FY2025", 1.0),
                                                     record("NetIncome", "FY2025", 2.0)]}
        with tempfile.TemporaryDirectory() as tmp:
            doc = X.verify_company_year("NML", "FY2025", cleaned, snapshot_root=Path(tmp))
        self.assertFalse(doc["source"]["available"])
        self.assertEqual(doc["summary"]["counts"][X.UNAVAILABLE], 2)
        self.assertEqual(doc["summary"]["counts"][X.VERIFIED], 0)

    # 4. different periods
    def test_value_matching_neighbouring_year_is_period_mismatch(self):
        # the AR figure labelled FY2025 is the source's 2024 value
        [row] = compare(record("Revenue", "FY2025", 160_256_555_000.0))
        self.assertEqual((row["status"], row["reason_code"]), (X.PERIOD_MISMATCH, "matches_other_year"))
        self.assertEqual(row["matched_source_year"], "2024")

    def test_non_annual_period_is_period_mismatch(self):
        [row] = compare(record("Revenue", "Q1FY2026", 1.0))
        self.assertEqual(row["status"], X.PERIOD_MISMATCH)

    # 5. consolidated vs standalone
    def test_consolidated_figure_when_source_reports_standalone(self):
        rows = compare(record("Revenue", "FY2025", 207_175_255_000.0,
                              observation_id="NML_FY2025_CONSOL_PL_revenue_CUR_2025"),
                       basis="consolidated",
                       candidates=[cand("FY2025", "consolidated", 207_175_255_000.0),
                                   cand("FY2025", "separate", 178_167_146_000.0)])
        report, supp = rows
        self.assertEqual((report["status"], report["reason_code"]), (X.INSUFFICIENT, "basis_mismatch"))
        self.assertEqual(report["scope"], "report")
        self.assertEqual(report["primary_value"], 207_175_255_000.0, "original value kept")
        self.assertEqual((supp["status"], supp["scope"]), (X.VERIFIED, "supplementary"))
        self.assertEqual(supp["primary_source"]["basis"], "separate")
        self.assertIn("does not count towards the report's trust", supp["explanation"])

    def test_consolidated_without_standalone_in_dataset_is_insufficient(self):
        [row] = compare(record("Revenue", "FY2025", 207_175_255_000.0), basis="consolidated",
                        candidates=[cand("FY2025", "consolidated", 207_175_255_000.0)])
        self.assertEqual((row["status"], row["reason_code"]), (X.INSUFFICIENT, "basis_unknown"))

    def test_standalone_report_differing_from_both_bases_is_mismatch(self):
        [row] = compare(record("Revenue", "FY2025", 170_000_000_000.0), basis="separate",
                        candidates=[cand("FY2025", "consolidated", 207_175_255_000.0)])
        self.assertEqual((row["status"], row["reason_code"]), (X.MISMATCH, "beyond_tolerance"))

    def _rows(self, basis, revenue, net_income, extra_rows):
        cleaned = {"basis": basis, "records": [
            record("Revenue", "FY2025", revenue, observation_id="R"),
            record("NetIncome", "FY2025", net_income, observation_id="N")]}
        with mock.patch.object(X, "stage_b_candidates",
                               side_effect=lambda rows, t, m: [c for c in extra_rows if c["metric"] == m]):
            return X.verify_company_year("NML", "FY2025", cleaned, snapshot=snapshot())["results"]

    def test_basis_inferred_from_other_metric_turns_mismatch_into_insufficient(self):
        # NetIncome matches the standalone statement -> the source is standalone for 2025, so the
        # consolidated revenue difference is not like-for-like; the standalone revenue is compared.
        extra = [dict(cand("FY2025", "separate", 6_013_519_000.0), metric="NetIncome"),
                 dict(cand("FY2025", "separate", 190_000_000_000.0), metric="Revenue")]
        rows = self._rows("consolidated", 207_175_255_000.0, 4_738_442_000.0, extra)
        report = {r["metric"]: r for r in rows if r["scope"] == "report"}
        self.assertEqual((report["Revenue"]["status"], report["Revenue"]["reason_code"]),
                         (X.INSUFFICIENT, "basis_mismatch_inferred"))
        supp = [r for r in rows if r["scope"] == "supplementary" and r["metric"] == "Revenue"]
        self.assertEqual([r["status"] for r in supp], [X.MISMATCH])
        self.assertEqual(supp[0]["primary_value"], 190_000_000_000.0)

    def test_same_basis_evidence_makes_an_unknown_basis_difference_a_mismatch(self):
        # NetIncome agrees on the consolidated figure -> the source is consolidated for 2025.
        rows = self._rows("consolidated", 170_000_000_000.0, 6_013_519_000.0, [])
        report = {r["metric"]: r for r in rows if r["scope"] == "report"}
        self.assertEqual(report["NetIncome"]["status"], X.VERIFIED)
        self.assertEqual((report["Revenue"]["status"], report["Revenue"]["reason_code"]),
                         (X.MISMATCH, "beyond_tolerance"))

    # 6. currency and unit differences
    def test_unit_scale_is_applied_and_eps_is_not_scaled(self):
        snap = snapshot()
        self.assertEqual(X._source_value(snap, 2026, "Profit after Taxation"), 5_482_645_000.0)
        self.assertEqual(X._source_value(snap, 2026, "EPS"), 15.59)

    def test_millions_page_is_scaled_by_a_million(self):
        page = psx_page({"2025": {"Sales": "178,167", "Profit after Taxation": "6,014", "EPS": "17.10"}},
                        unit_line="All numbers in millions except EPS")
        [row] = compare(record("Revenue", "FY2025", 178_167_000_000.0), snap=snapshot(page))
        self.assertEqual(row["status"], X.VERIFIED)
        self.assertEqual(row["tolerance"], 1_000_000.0)

    def test_unknown_unit_scale_is_insufficient(self):
        page = psx_page({"2025": {"Sales": "178,167,146"}}, unit_line=None)
        [row] = compare(record("Revenue", "FY2025", 178_167_146_000.0), snap=snapshot(page))
        self.assertEqual((row["status"], row["reason_code"]), (X.INSUFFICIENT, "unit_unknown"))

    def test_currency_not_confirmed_is_insufficient(self):
        page = psx_page({"2025": {"Sales": "178,167,146"}}, rupees=False)
        [row] = compare(record("Revenue", "FY2025", 178_167_146_000.0), snap=snapshot(page))
        self.assertEqual((row["status"], row["reason_code"]), (X.INSUFFICIENT, "currency_unconfirmed"))
        [usd] = compare(record("Revenue", "FY2025", 600_000_000.0, unit="USD"))
        self.assertEqual(usd["status"], X.INSUFFICIENT)

    # 7. restated figures
    def test_restated_figure_is_mismatch_with_restatement_explanation(self):
        rec = record("NetIncome", "FY2024", 6_368_900_000.0,
                     observation_id="NML_FY2025_SEPARATE_PL_profit_after_tax_CMP_2024")
        before = copy.deepcopy(rec)
        [row] = compare(rec, candidates=[
            cand("FY2024", "separate", 6_368_900_000.0, designation="comparative",
                 oid="NML_FY2025_SEPARATE_PL_profit_after_tax_CMP_2024"),
            cand("FY2024", "separate", 6_368_853_000.0, report="FY2024",
                 oid="NML_FY2024_SEPARATE_PL_profit_after_tax_CUR_2024"),
        ])
        self.assertEqual((row["status"], row["reason_code"]), (X.MISMATCH, "restated"))
        self.assertEqual(row["restated_match_observation_id"], "NML_FY2024_SEPARATE_PL_profit_after_tax_CUR_2024")
        self.assertIn("not replaced", row["explanation"])
        self.assertEqual(row["primary_value"], 6_368_900_000.0)
        self.assertEqual(rec, before, "the original record is never modified")


class InvalidDocumentTests(unittest.TestCase):
    # 8. invalid or unavailable documents
    def test_page_without_financials_is_rejected(self):
        with self.assertRaises(X.SnapshotError):
            X.build_snapshot("NML", "<html><body>Maintenance</body></html>")

    def test_tampered_snapshot_is_reported_unavailable(self):
        snap = snapshot()
        snap["annual"]["2025"]["Sales"] = 207175255.0  # edited figure, section unchanged
        cleaned = {"basis": "separate", "records": [record("Revenue", "FY2025", 207_175_255_000.0)]}
        doc = X.verify_company_year("NML", "FY2025", cleaned, snapshot=snap)
        [row] = doc["results"]
        self.assertEqual((row["status"], row["reason_code"]), (X.UNAVAILABLE, "source_document_invalid"))
        self.assertIn("invalid", doc["source"]["error"])
        snap2 = snapshot()
        snap2["section_html"] = snap2["section_html"].replace("178,167,146", "207,175,255")
        with self.assertRaises(X.SnapshotError):
            X.validate_snapshot(snap2, "NML")

    def test_snapshot_for_another_company_is_rejected(self):
        with self.assertRaises(X.SnapshotError):
            X.validate_snapshot(snapshot(ticker="KML"), "NML")

    def test_corrupt_snapshot_file_is_reported_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NML.json").write_text("{not json", encoding="utf-8")
            cleaned = {"basis": "separate", "records": [record("Revenue", "FY2025", 1.0)]}
            doc = X.verify_company_year("NML", "FY2025", cleaned, snapshot_root=Path(tmp))
        self.assertEqual(doc["results"][0]["reason_code"], "source_document_invalid")

    def test_saved_snapshot_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            X.save_snapshot(snapshot(), Path(tmp))
            loaded = X.load_snapshot("NML", Path(tmp))
        self.assertEqual(loaded["annual"], snapshot()["annual"])


class TraceabilityTests(unittest.TestCase):
    # 9. traceability
    REQUIRED = ("company", "fiscal_year", "metric", "primary_value", "independent_value", "unit",
                "currency", "reporting_period", "source_reference", "difference", "pct_difference",
                "status", "original_evidence_id", "independent_evidence_id", "explanation")

    def test_every_result_carries_both_evidence_trails(self):
        rows = compare(record("Revenue", "FY2025", 207_175_255_000.0), basis="consolidated",
                       candidates=[cand("FY2025", "separate", 178_167_146_000.0)])
        for row in rows:
            for key in self.REQUIRED:
                self.assertIn(key, row)
            ref = row["source_reference"]
            self.assertEqual(ref["url"], "https://dps.psx.com.pk/company/NML")
            self.assertIn("column 2025, row 'Sales'", ref["document_reference"])
            self.assertEqual(ref["retrieved_at"], RETRIEVED)
            self.assertEqual(ref["snapshot_sha256"], snapshot()["section_sha256"])
            self.assertTrue(row["independent_evidence_id"].startswith("PSXDPS:NML:annual:2025:Sales:"))
            self.assertTrue(row["original_evidence_id"])
            self.assertTrue(row["primary_source"]["document_reference"].endswith(".pdf"))
            self.assertTrue(row["explanation"])

    def test_original_evidence_is_never_the_independent_evidence(self):
        [row] = compare(record("Revenue", "FY2025", 178_167_146_000.0))
        self.assertNotEqual(row["original_evidence_id"], row["independent_evidence_id"])
        self.assertNotIn(".pdf", row["source_reference"]["url"])

    def test_no_network_access_during_verification(self):
        cleaned = {"basis": "separate", "records": [record("Revenue", "FY2025", 178_167_146_000.0)]}
        with tempfile.TemporaryDirectory() as tmp:
            X.save_snapshot(snapshot(), Path(tmp))
            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
                doc = X.verify_company_year("NML", "FY2025", cleaned, snapshot_root=Path(tmp))
        self.assertEqual(doc["results"][0]["status"], X.VERIFIED)
        self.assertFalse(doc["source"]["live"])


class TrustIntegrationTests(unittest.TestCase):
    # 10. trust integration
    @classmethod
    def setUpClass(cls):
        import mid2_web
        cls.M = mid2_web
        cls.coverage = {"coverage_pct": 100.0, "direct_coverage_pct": 100.0, "derived_coverage_pct": 0.0,
                        "missing": 0, "inconsistent": 0, "derived": 0}
        cls.results = [{"claim_id": f"C{i}", "status": "Supported", "independence": "independent_pdf",
                        "pdf_verification": {"outcome": "Supported"}} for i in range(4)]

    def trust(self, statuses, reason=None):
        external = None if statuses is None else {
            "source": {"available": True},
            "results": [{"scope": "report", "status": s, "reason_code": reason} for s in statuses]}
        return self.M._trust({}, self.coverage, prior="FY2024", independent_prior=True, legacy=False,
                             results=self.results, external=external)

    def test_without_external_layer_trust_is_unchanged(self):
        t = self.trust(None)
        self.assertEqual(t["trust_score"], 100.0)
        self.assertEqual(t["trust_score_before_external"], 100.0)
        self.assertEqual(t["external_source"]["factor"], 1.0)

    def test_verified_keeps_and_mismatch_lowers_trust(self):
        self.assertEqual(self.trust(["Verified", "Verified"])["trust_score"], 100.0)
        t = self.trust(["Verified", "Mismatch"])
        self.assertEqual(t["trust_score"], 75.0)  # 1 - 0.5 x 1/2
        self.assertIn("1/2 report figure(s) verified, 1 mismatched", t["independence_label"])
        self.assertIn("1 - 0.5 x", t["methodology"])

    def test_unavailable_insufficient_and_period_mismatch_do_not_count_as_failures(self):
        t = self.trust(["Unavailable", "Insufficient Evidence", "Period Mismatch"])
        self.assertEqual(t["trust_score"], 100.0)
        self.assertEqual(t["external_source"]["compared"], 0)
        self.assertIn("no report figure could be compared", t["independence_label"])

    def test_restatement_mismatch_is_shown_but_not_penalised(self):
        t = self.trust(["Mismatch"], reason="restated")
        self.assertEqual(t["trust_score"], 100.0)
        self.assertEqual(t["external_source"]["mismatched"], 1)

    def test_supplementary_rows_never_affect_trust(self):
        external = {"source": {"available": True}, "results": [
            {"scope": "supplementary", "status": "Mismatch"},
            {"scope": "supplementary", "status": "Verified"}]}
        t = self.M._trust({}, self.coverage, prior="FY2024", independent_prior=True, legacy=False,
                          results=self.results, external=external)
        self.assertEqual((t["trust_score"], t["external_source"]["figures"]), (100.0, 0))

    def test_pdf_reread_is_not_labelled_independent(self):
        t = self.trust(None)
        self.assertIn("not an independent one", t["independence_label"])
        self.assertNotIn("Independently verified", t["independence_label"])

    def test_bundle_exposes_external_layer_without_network(self):
        import multi_source as MS

        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
            self.M._load_bundle_cached.cache_clear()
            bundle = self.M.load_bundle("SYS", "FY2025")
        ext = bundle["external_verification"]
        self.assertIn("results", ext)
        self.assertEqual(ext.get("method"), "multi_source_v2")
        provider_ids = {p.get("provider_id") for p in ext.get("providers") or []}
        self.assertTrue({"sbp_fsa", "psx_dps"} & provider_ids or ext["source"]["source_name"] in
                        {X.SOURCE_NAME, MS.PROVIDERS["sbp_fsa"]["name"]})
        self.assertIn("external_source", bundle["trust"])
        for row in ext["results"]:
            self.assertIn(row["status"], MS.STATUSES)
            self.assertIn("primary_value_display", row)

    def test_bundle_survives_a_broken_external_layer(self):
        import multi_source as MS

        with mock.patch.object(MS, "verify_report", side_effect=RuntimeError("boom")):
            self.M._load_bundle_cached.cache_clear()
            bundle = self.M.load_bundle("SYS", "FY2025")
        self.M._load_bundle_cached.cache_clear()
        self.assertFalse(bundle["external_verification"]["source"]["available"])
        self.assertIn("boom", bundle["external_verification"]["source"]["error"])
        self.assertIsNotNone(bundle["trust"]["trust_score"])


if __name__ == "__main__":
    unittest.main()
