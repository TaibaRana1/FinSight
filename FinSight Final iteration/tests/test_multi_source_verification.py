"""Multi-source independent verification (SBP FSA + PSX): mocked snapshots only.

Run from repo root:
  python -m unittest "FinSight Final iteration.tests.test_multi_source_verification" -v
Or from ``FinSight Final iteration``:
  python -m unittest tests.test_multi_source_verification -v
"""
from __future__ import annotations

import hashlib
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

import external_sources as psx  # noqa: E402
import multi_source as M  # noqa: E402
import sbp_fsa as sbp  # noqa: E402

RETRIEVED = "2026-12-08T10:00:00Z"
ORG = "380015 - Fauji Cement Co. Ltd."


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sha(obj) -> str:
    return hashlib.sha256(_canon(obj).encode("utf-8")).hexdigest()


def _item(label: str, row: int, values: dict[str, float]) -> dict:
    return {
        "row": row,
        "item": label,
        "values": {fy: {"cell": f"L{row}", "value": v} for fy, v in values.items()},
    }


def sbp_snapshot(ticker: str = "FCCL", edition: str = "FY20_FY25", *,
                 sales: float = 100_000.0, pat: float = 5_000.0,
                 cost: float = 70_000.0, gp: float = 30_000.0,
                 assets: float = 200_000.0, equity: float = 80_000.0,
                 current_assets: float = 50_000.0, current_liab: float = 40_000.0,
                 ncl: float = 80_000.0, cash: float = 10_000.0,
                 ocf: float = 12_000.0, icf: float = -3_000.0, fcf: float = -2_000.0,
                 long_bor: float = 20_000.0, short_bor: float = 5_000.0,
                 pbt: float = 7_000.0, ebit: float = 8_000.0,
                 year_end_month: str = "Jun",
                 fiscal_years: list[str] | None = None,
                 basis: str = "unconsolidated") -> dict:
    fys = fiscal_years or ["FY24", "FY25"]
    fy_vals = {fy: sales if fy == "FY25" else sales * 0.9 for fy in fys}
    items = [
        _item("1. Sales", 1, fy_vals),
        _item("2. Cost of sales", 2, {fy: cost for fy in fys}),
        _item("3. Gross profit / (loss) (1-2)", 3, {fy: gp for fy in fys}),
        _item("6. EBIT (3-4+5)", 6, {fy: ebit for fy in fys}),
        _item("10. Profit / (loss) before taxation", 10, {fy: pbt for fy in fys}),
        _item("12. Profit / (loss) after tax", 12, {fy: pat if fy == "FY25" else pat * 0.9 for fy in fys}),
        _item("Total Assets (A+B)", 20, {fy: assets for fy in fys}),
        _item("C. Shareholders' Equity (C1+C2+C3)", 21, {fy: equity for fy in fys}),
        _item("B. Current Assets", 22, {fy: current_assets for fy in fys}),
        _item("E. Current Liabilities", 23, {fy: current_liab for fy in fys}),
        _item("D. Non-Current Liabilities", 24, {fy: ncl for fy in fys}),
        _item("1. Cash & bank balance", 25, {fy: cash for fy in fys}),
        _item("1. Long term borrowings", 26, {fy: long_bor for fy in fys}),
        _item("2. Short term borrowings", 27, {fy: short_bor for fy in fys}),
        _item("1. Net cash flows from operating activities", 30, {fy: ocf for fy in fys}),
        _item("2. Net cash flows from investing activities", 31, {fy: icf for fy in fys}),
        _item("3. Net cash flows from financing activities", 32, {fy: fcf for fy in fys}),
    ]
    content = {
        "organisation": ORG,
        "year_end_month": year_end_month,
        "year_end_month_source": "this edition",
        "sector": "Cement",
        "sub_sector": "Cement",
        "items": items,
    }
    return {
        "schema_version": 1,
        "provider_id": "sbp_fsa",
        "ticker": ticker,
        "edition": edition,
        "url": sbp.EDITIONS[edition],
        "landing_url": sbp.LANDING_URL,
        "retrieved_at": RETRIEVED,
        "last_modified": "Thu, 26 Feb 2026 07:20:00 GMT",
        "workbook_sha256": "a" * 64,
        "workbook_size": 100,
        "sheet": "FSA_NFCs_FY25",
        "title": "Financial Statements Analysis of Non-Financial Listed Companies - FY25",
        "unit_statement": "Amount in Rs. '000",
        "basis_statement": "Un-consolidated accounts of companies are used for analysis.",
        "currency": "PKR",
        "scale": 1000.0,
        "basis": basis,
        "fiscal_years": fys,
        "content": content,
        "content_sha256": _sha(content),
    }


def company_map(ticker: str = "FCCL") -> dict:
    return {"schema_version": 1, "mapped": {
        ticker: {"organisation": ORG, "name": "Fauji Cement", "match": "exact normalised name",
                 "year_end_month_checked": True, "exact_value_matches_with_annual_report": 3}
    }, "unmapped": {}}


def write_store(root: Path, ticker: str = "FCCL", *,
                sbp_snaps: list[dict] | None = None,
                psx_page: str | None = None,
                cmap: dict | None = None) -> tuple[Path, Path]:
    sbp_root = root / "sbp_fsa"
    psx_root = root / "psx_dps"
    sbp_root.mkdir(parents=True)
    psx_root.mkdir(parents=True)
    (sbp_root / "company_map.json").write_text(
        json.dumps(cmap or company_map(ticker), indent=1), encoding="utf-8")
    for snap in (sbp_snaps or [sbp_snapshot(ticker)]):
        path = sbp.snapshot_path(ticker, snap["edition"], sbp_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(snap, indent=1), encoding="utf-8")
    if psx_page is not None:
        snap = psx.build_snapshot(ticker, psx_page, retrieved_at=RETRIEVED)
        (psx_root / f"{ticker}.json").write_text(json.dumps(snap, indent=1), encoding="utf-8")
    return sbp_root, psx_root


def psx_page(annual: dict[str, dict[str, str]]) -> str:
    years = list(annual)
    head = "".join(f'<th class="right">{y}</th>' for y in years)
    rows = ""
    for label in ("Sales", "Profit after Taxation", "EPS"):
        cells = "".join(f'<td class="right"><span class="">{annual[y].get(label, "")}</span></td>'
                        for y in years)
        rows += f"<tr><td>{label}</td>{cells}</tr>"
    return (
        '<html><body><div class="quote__close">Rs.130.00</div>'
        '<div class="section section--padded company" id="financials"><div class="company__financials">'
        '<h1 class="section__title">Financials</h1><div id="financialTab"><div class="tabs">'
        '<p style="color:#666; float:left;">All numbers in thousands (000\'s) except EPS</p>'
        f'<div class="tabs__panels"><div class="tabs__panel" data-name="Annual">'
        f'<table class="tbl"><thead class="tbl__head"><tr><th></th>{head}</tr>'
        f'<tbody class="tbl__body">{rows}</tbody></thead></table></div></div></div></div>'
        '<div class="poweredBy"><div class="text">Data powered by Capital Stake.</div></div>'
        "</div></div></body></html>"
    )


def cleaned(basis: str = "separate", *, revenue: float = 100_000_000.0,
            net_income: float = 5_000_000.0, period: str = "FY2025",
            period_end: str = "2025-06-30", extra: list[dict] | None = None) -> dict:
    records = [
        {"metric": "Revenue", "period": period, "value": revenue, "unit": "PKR",
         "evidence_id": f"FCCL-{period}-Revenue", "observation_id": "R1",
         "source": "AR2025", "pdf_path": "data/raw/psx/cement/FCCL/annual/FY2025.pdf",
         "pdf_page": 10, "period_end": period_end},
        {"metric": "NetIncome", "period": period, "value": net_income, "unit": "PKR",
         "evidence_id": f"FCCL-{period}-NetIncome", "observation_id": "N1",
         "source": "AR2025", "pdf_path": "data/raw/psx/cement/FCCL/annual/FY2025.pdf",
         "pdf_page": 10, "period_end": period_end},
    ]
    if extra:
        records.extend(extra)
    return {"entity": "FCCL", "basis": basis, "records": records}


def stage_b_row(metric: str, basis: str, value: float, *, period: str = "FY2025",
                designation: str = "current", year_end: str = "2025-06-30",
                oid: str | None = None, comparative_label: str | None = None) -> dict:
    return {
        "ticker": "FCCL",
        "standardized_metric_name": metric,
        "reporting_basis": basis,
        "reporting_period": period,
        "period_designation": designation,
        "fiscal_year_end_date": year_end,
        "comparative_period_label": comparative_label or "",
        "observation_id": oid or f"FCCL_{period}_{basis}_{metric}_{designation}",
        "source_pdf_relative_path": f"data/raw/psx/cement/FCCL/annual/{period}.pdf",
        "source_pdf_page_number": "10",
        "original_reported_label": metric,
        "report_frequency": "annual",
        "is_restated_comparative": "unknown",
        "analysis_value_pkr": str(value),
        "unit": "PKR",
        "quarantine_flag": "",
        "validation_status": "",
    }


class MultiSourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _verify(self, doc_cleaned, *, sbp_snaps=None, page=None, rows=(),
                ticker="FCCL", period="FY2025", cmap=None):
        if page is None:
            page = psx_page({
                "2025": {"Sales": "100,000", "Profit after Taxation": "5,000", "EPS": "1.00"},
                "2024": {"Sales": "90,000", "Profit after Taxation": "4,500", "EPS": "0.90"},
            })
        sbp_root, psx_root = write_store(
            self.root, ticker, sbp_snaps=sbp_snaps or [sbp_snapshot(ticker)],
            psx_page=page, cmap=cmap or company_map(ticker))
        return M.verify_report(
            ticker, period, doc_cleaned, stage_b_rows=rows,
            psx_root=psx_root, sbp_root=sbp_root,
            sbp_map=cmap or company_map(ticker))

    # 1. multiple independent providers
    def test_both_providers_verify_standalone_revenue(self):
        doc = self._verify(cleaned())
        row = next(r for r in doc["results"] if r["metric"] == "Revenue" and r["scope"] == "report")
        self.assertEqual(row["status"], M.VERIFIED)
        by_p = {c["provider_id"]: c["status"] for c in row["comparisons"]}
        self.assertEqual(by_p["sbp_fsa"], M.VERIFIED)
        self.assertEqual(by_p["psx_dps"], M.VERIFIED)
        self.assertEqual(len(doc["providers"]), 2)
        self.assertTrue(all(p["available"] for p in doc["providers"]))

    # 2 / 3. duplicate / republished underlying sources
    def test_republication_flagged_when_providers_share_errors(self):
        # Both providers publish the same wrong sales figure vs the annual report.
        page = psx_page({"2025": {"Sales": "80,000", "Profit after Taxation": "5,000", "EPS": "1"}})
        snap = sbp_snapshot(sales=80_000.0)  # also wrong vs AR 100m
        doc = self._verify(cleaned(revenue=100_000_000.0), sbp_snaps=[snap], page=page)
        flags = doc["republication"]
        self.assertTrue(flags)
        self.assertTrue(
            any(f.get("possible_common_source")
                or f.get("agree_while_both_differ_from_annual_report", 0) > 0
                for f in flags),
            flags)

    # 4. supported financial metrics (income / balance / cash flow)
    def test_income_balance_and_cash_metrics_are_compared(self):
        extra = [
            {"metric": "CostOfRevenue", "period": "FY2025", "value": 70_000_000.0, "unit": "PKR",
             "evidence_id": "C", "observation_id": "C1", "source": "AR2025",
             "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30"},
            {"metric": "GrossProfit", "period": "FY2025", "value": 30_000_000.0, "unit": "PKR",
             "evidence_id": "G", "observation_id": "G1", "source": "AR2025",
             "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30"},
            {"metric": "TotalAssets", "period": "FY2025", "value": 200_000_000.0, "unit": "PKR",
             "evidence_id": "A", "observation_id": "A1", "source": "AR2025",
             "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30"},
            {"metric": "OperatingCashFlow", "period": "FY2025", "value": 12_000_000.0, "unit": "PKR",
             "evidence_id": "O", "observation_id": "O1", "source": "AR2025",
             "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30"},
        ]
        doc = self._verify(cleaned(extra=extra))
        by_m = {r["metric"]: r for r in doc["results"] if r["scope"] == "report"}
        for metric in ("CostOfRevenue", "GrossProfit", "TotalAssets", "OperatingCashFlow"):
            self.assertEqual(by_m[metric]["status"], M.VERIFIED, metric)
        classes = {m["metric"]: m["classification"] for m in doc["metric_classification"]}
        self.assertIn("Directly available", classes["Revenue"])
        self.assertIn("independent", classes["GrossProfitMargin"].lower())

    # 5. consolidated vs standalone
    def test_consolidated_vs_standalone_is_not_verified(self):
        rows = [
            stage_b_row("revenue", "consolidated", 150_000_000.0, oid="CONS_R"),
            stage_b_row("revenue", "separate", 100_000_000.0, oid="SEP_R"),
            stage_b_row("profit_after_tax", "consolidated", 8_000_000.0, oid="CONS_N"),
            stage_b_row("profit_after_tax", "separate", 5_000_000.0, oid="SEP_N"),
        ]
        doc = self._verify(cleaned(basis="consolidated", revenue=150_000_000.0, net_income=8_000_000.0),
                           rows=rows)
        report = {r["metric"]: r for r in doc["results"] if r["scope"] == "report"}
        self.assertEqual(report["Revenue"]["status"], M.BASIS_MISMATCH)
        self.assertEqual(report["Revenue"]["reason_code"], "basis_differ")
        self.assertEqual(report["Revenue"]["claim_class"], "basis_incompatible")
        self.assertNotEqual(report["Revenue"]["status"], M.VERIFIED)
        sbp_comp = next(c for c in report["Revenue"]["comparisons"] if c["provider_id"] == "sbp_fsa")
        self.assertEqual(sbp_comp["status"], M.BASIS_MISMATCH)
        supp = [r for r in doc["results"] if r["scope"] == "supplementary" and r["metric"] == "Revenue"]
        self.assertTrue(any(r["status"] == M.VERIFIED for r in supp))

    def test_source_basis_contradicted_is_basis_mismatch(self):
        # SBP says unconsolidated but its figure equals the consolidated AR value only.
        rows = [
            stage_b_row("revenue", "consolidated", 100_000_000.0, oid="CONS_R"),
            stage_b_row("revenue", "separate", 80_000_000.0, oid="SEP_R"),
        ]
        doc = self._verify(
            cleaned(basis="consolidated", revenue=100_000_000.0),
            rows=rows,
            page=psx_page({"2025": {"Sales": "999,999", "Profit after Taxation": "1", "EPS": "1"}}),
        )
        rev = next(r for r in doc["results"] if r["metric"] == "Revenue" and r["scope"] == "report")
        sbp_comp = next(c for c in rev["comparisons"] if c["provider_id"] == "sbp_fsa")
        self.assertEqual(sbp_comp["status"], M.BASIS_MISMATCH)

    # 6 / 7. currency and unit normalisation
    def test_unit_scale_converts_thousands_to_rupees(self):
        recs = M.sbp_records(sbp_snapshot(sales=100_000.0))
        sales = next(r for r in recs if r.metric == "Revenue" and r.fiscal_label == "FY25")
        self.assertEqual(sales.scale, 1000.0)
        self.assertEqual(sales.value, 100_000_000.0)
        self.assertEqual(sales.currency, "PKR")
        self.assertEqual(sales.currency_status, "stated")

    def test_psx_without_sbp_agreement_is_insufficient_not_verified(self):
        # PSX alone: currency inferred, basis not stated -> Insufficient Evidence.
        sbp_root, psx_root = write_store(
            self.root, "FCCL", sbp_snaps=[],  # no SBP
            psx_page=psx_page({"2025": {"Sales": "100,000", "Profit after Taxation": "5,000", "EPS": "1"}}),
            cmap={"schema_version": 1, "mapped": {}, "unmapped": {"FCCL": {"reason": "missing"}}})
        doc = M.verify_report("FCCL", "FY2025", cleaned(), psx_root=psx_root, sbp_root=sbp_root,
                              sbp_map={"schema_version": 1, "mapped": {}, "unmapped": {}})
        rev = next(r for r in doc["results"] if r["metric"] == "Revenue")
        psx_comp = next(c for c in rev["comparisons"] if c["provider_id"] == "psx_dps")
        self.assertEqual(psx_comp["status"], M.INSUFFICIENT)
        self.assertNotEqual(rev["status"], M.VERIFIED)

    # 8. historical financial periods
    def test_historical_sbp_years_are_available(self):
        snap = sbp_snapshot(fiscal_years=["FY20", "FY21", "FY22", "FY23", "FY24", "FY25"])
        sbp_root, _ = write_store(self.root, sbp_snaps=[snap], psx_page=None)
        providers = M.load_provider_records("FCCL", sbp_root=sbp_root, psx_root=self.root / "empty_psx",
                                            sbp_map=company_map())
        years = {r.fiscal_label for r in providers["sbp_fsa"]["records"] if r.metric == "Revenue"}
        self.assertTrue({"FY20", "FY25"}.issubset(years))

    # 9. restated financial statements
    def test_restatement_when_source_matches_other_filing_version(self):
        rows = [
            stage_b_row("revenue", "separate", 100_000_000.0, period="FY2025",
                        designation="current", oid="CUR"),
            # prior filing's current figure for FY2025 window as alternative via same period key
            stage_b_row("revenue", "separate", 95_000_000.0, period="FY2024",
                        designation="comparative", comparative_label="2025",
                        year_end="2024-06-30", oid="OLD"),
        ]
        # Force alternatives onto the report figure by also putting OLD under FY2025 current filing
        rows.append(stage_b_row("revenue", "separate", 95_000_000.0, period="FY2025",
                                designation="comparative", comparative_label="2025", oid="OLD2"))
        snap = sbp_snapshot(sales=95_000.0)  # agrees with older version
        page = psx_page({"2025": {"Sales": "95,000", "Profit after Taxation": "5,000", "EPS": "1"}})
        doc = self._verify(cleaned(revenue=100_000_000.0), sbp_snaps=[snap], page=page, rows=rows)
        rev = next(r for r in doc["results"] if r["metric"] == "Revenue" and r["scope"] == "report")
        self.assertIn(rev["status"], {M.RESTATED, M.MISMATCH})

    def test_provider_edition_revision_is_restated(self):
        newer = sbp_snapshot(edition="FY20_FY25", sales=110_000.0)
        older = sbp_snapshot(edition="FY19_FY24", sales=100_000.0, fiscal_years=["FY24", "FY25"])
        # Older edition URL key exists in EDITIONS
        older["url"] = sbp.EDITIONS["FY19_FY24"]
        page = psx_page({"2025": {"Sales": "999,999", "Profit after Taxation": "1", "EPS": "1"}})
        doc = self._verify(cleaned(revenue=100_000_000.0), sbp_snaps=[newer, older], page=page)
        rev = next(r for r in doc["results"] if r["metric"] == "Revenue" and r["scope"] == "report")
        sbp_comp = next(c for c in rev["comparisons"] if c["provider_id"] == "sbp_fsa")
        self.assertEqual(sbp_comp["status"], M.RESTATED)
        self.assertEqual(sbp_comp["reason_code"], "provider_revised")

    # 10. missing historical data
    def test_missing_year_is_unavailable_not_zero(self):
        snap = sbp_snapshot(fiscal_years=["FY25"])  # no FY21
        doc = self._verify(cleaned(period="FY2021", period_end="2021-06-30",
                                   revenue=50_000_000.0, net_income=1_000_000.0),
                           sbp_snaps=[snap], period="FY2021",
                           page=psx_page({"2025": {"Sales": "100,000", "Profit after Taxation": "5,000", "EPS": "1"}}))
        rev = next(r for r in doc["results"] if r["metric"] == "Revenue")
        self.assertEqual(rev["status"], M.UNAVAILABLE)
        self.assertIsNone(rev["independent_value"])
        self.assertNotEqual(rev["independent_value"], 0)

    # 11. source provenance
    def test_records_carry_provenance_fields(self):
        snap = sbp_snapshot()
        [rec] = [r for r in M.sbp_records(snap) if r.metric == "Revenue" and r.fiscal_label == "FY25"]
        self.assertEqual(rec.provider_id, "sbp_fsa")
        self.assertTrue(rec.url.startswith("https://"))
        self.assertEqual(rec.retrieved_at, RETRIEVED)
        self.assertEqual(rec.basis_status, "stated")
        self.assertEqual(rec.currency_status, "stated")
        self.assertTrue(rec.content_sha256)
        self.assertTrue(rec.locations)
        self.assertTrue(rec.evidence_id.startswith("SBPFSA:"))

    # 12. trust score integration (unexplained mismatch lowers factor; missing data does not)
    def test_trust_effect_penalises_unexplained_mismatch_only(self):
        import mid2_web

        mismatch_doc = {
            "results": [
                {"scope": "report", "status": "Mismatch", "reason_code": "beyond_tolerance",
                 "metric": "Revenue", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Verified", "reason_code": "agrees_within_rounding",
                 "metric": "NetIncome", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Unavailable", "reason_code": "period_not_published",
                 "metric": "TotalAssets", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Restated", "reason_code": "source_matches_other_version",
                 "metric": "GrossProfit", "fiscal_year": "FY2025"},
            ],
            "providers": [{"name": "SBP", "available": True}],
            "source": {"available": True},
        }
        effect = mid2_web._external_effect(mismatch_doc)
        self.assertEqual(effect["mismatched_unexplained"], 1)
        self.assertEqual(effect["unavailable"], 1)
        self.assertLess(effect["factor"], 1.0)
        missing_only = {
            "results": [
                {"scope": "report", "status": "Unavailable", "reason_code": "x", "metric": "Revenue"},
                {"scope": "report", "status": "Insufficient Evidence", "reason_code": "y", "metric": "NetIncome"},
            ],
            "providers": [], "source": {"available": False},
        }
        effect2 = mid2_web._external_effect(missing_only)
        self.assertEqual(effect2["factor"], 1.0)

    # 13. incorrect company matching
    def test_wrong_ticker_does_not_use_another_company_snapshot(self):
        sbp_root, psx_root = write_store(self.root, ticker="FCCL")
        providers = M.load_provider_records(
            "NML", psx_root=psx_root, sbp_root=sbp_root,
            sbp_map={"schema_version": 1, "mapped": {}, "unmapped": {"NML": {"reason": "no exact name match"}}})
        self.assertFalse(providers["sbp_fsa"]["available"])
        self.assertFalse(providers["psx_dps"]["available"])

    # 14. invalid or unavailable external sources
    def test_tampered_sbp_snapshot_is_unavailable(self):
        snap = sbp_snapshot()
        snap["content"]["items"][0]["values"]["FY25"]["value"] = 1.0  # break hash
        sbp_root, psx_root = write_store(self.root, sbp_snaps=[snap], psx_page=None)
        providers = M.load_provider_records("FCCL", sbp_root=sbp_root, psx_root=psx_root,
                                            sbp_map=company_map())
        self.assertFalse(providers["sbp_fsa"]["available"])
        reason = (providers["sbp_fsa"].get("reason") or "").lower()
        self.assertTrue("altered" in reason or "sha-256" in reason, reason)

    def test_bundle_survives_broken_multi_source_layer(self):
        import mid2_web

        with mock.patch.object(mid2_web, "_multi_source_module") as ms:
            fake_ms = mock.Mock()
            fake_ms.verify_report.side_effect = RuntimeError("engine failed")
            fake_ms.STATUSES = M.STATUSES
            fake_ms.sbp = sbp
            ms.return_value = fake_ms
            doc = mid2_web._external_verification("FCCL", "FY2025", cleaned())
        self.assertFalse(doc["source"]["available"])
        self.assertIn("failed", doc["source"]["error"].lower())
        self.assertEqual(doc["results"], [])

    # 15. regression of existing PSX verification helper
    def test_psx_parser_regression_still_scales_thousands(self):
        page = psx_page({"2025": {"Sales": "178,167,146", "Profit after Taxation": "6,013,519", "EPS": "17.10"}})
        snap = psx.build_snapshot("NML", page, retrieved_at=RETRIEVED)
        self.assertEqual(snap["scale"], 1000.0)
        self.assertEqual(psx._source_value(snap, 2025, "Sales"), 178_167_146_000.0)

    def test_no_network_during_verification(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            doc = self._verify(cleaned())
        self.assertTrue(doc["source"]["available"])
        self.assertFalse(doc["source"]["live"])

    def test_aggregate_does_not_double_count_two_verified_providers(self):
        comps = [
            {"status": M.VERIFIED, "reason_code": "agrees_within_rounding",
             "explanation": "ok", "provider": "SBP", "provider_id": "sbp_fsa"},
            {"status": M.VERIFIED, "reason_code": "agrees_within_rounding",
             "explanation": "ok", "provider": "PSX", "provider_id": "psx_dps"},
        ]
        status, code, why = M.aggregate(comps)
        self.assertEqual(status, M.VERIFIED)
        self.assertIn("2 independent provider", why)

    def test_ratio_not_independently_verified_unless_inputs_are(self):
        doc = self._verify(cleaned())
        # Without GrossProfit verified as a report figure, GPM from primary-only inputs
        ratios = [r for r in doc["ratios"] if r["ratio"] == "GrossProfitMargin"]
        self.assertTrue(ratios)
        for r in ratios:
            if r.get("primary_value") is None:
                continue
            self.assertFalse((r.get("classification") or "").startswith(
                "Calculated from independently verified"))


class MetricDefinitionTests(unittest.TestCase):
    def test_operating_profit_disagreement_is_insufficient_not_mismatch(self):
        snap = sbp_snapshot(ebit=8_000.0)
        page = psx_page({"2025": {"Sales": "100,000", "Profit after Taxation": "5,000", "EPS": "1"}})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sbp_root, psx_root = write_store(root, sbp_snaps=[snap], psx_page=page)
            cleaned_doc = cleaned(extra=[{
                "metric": "OperatingProfit", "period": "FY2025", "value": 9_500_000.0, "unit": "PKR",
                "evidence_id": "OP", "observation_id": "OP1", "source": "AR2025",
                "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30",
            }])
            doc = M.verify_report("FCCL", "FY2025", cleaned_doc, psx_root=psx_root, sbp_root=sbp_root,
                                  sbp_map=company_map())
        op = next(r for r in doc["results"] if r["metric"] == "OperatingProfit" and r["scope"] == "report")
        self.assertEqual(op["status"], M.INSUFFICIENT)
        self.assertEqual(op["reason_code"], "definitions_not_aligned")
        self.assertEqual(op["comparability"], M.COMPARABILITY_NOT_DIRECT)
        self.assertEqual(op["claim_class"], "insufficient_evidence")

    def test_operating_profit_close_values_still_insufficient(self):
        snap = sbp_snapshot(ebit=8_000.0)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sbp_root, psx_root = write_store(
                root, sbp_snaps=[snap],
                psx_page=psx_page({"2025": {"Sales": "100,000", "Profit after Taxation": "5,000", "EPS": "1"}}))
            cleaned_doc = cleaned(extra=[{
                "metric": "OperatingProfit", "period": "FY2025", "value": 8_000_000.0, "unit": "PKR",
                "evidence_id": "OP", "observation_id": "OP1", "source": "AR2025",
                "pdf_path": "x.pdf", "pdf_page": 1, "period_end": "2025-06-30",
            }])
            doc = M.verify_report("FCCL", "FY2025", cleaned_doc, psx_root=psx_root, sbp_root=sbp_root,
                                  sbp_map=company_map())
        op = next(r for r in doc["results"] if r["metric"] == "OperatingProfit" and r["scope"] == "report")
        self.assertEqual(op["status"], M.INSUFFICIENT)
        self.assertEqual(op["reason_code"], "definitions_not_aligned_even_if_close")
        self.assertNotEqual(op["status"], M.VERIFIED)

    def test_metric_classification_exposes_definitions(self):
        classes = {m["metric"]: m for m in M.metric_classification({"sbp_fsa": {"records": []},
                                                                     "psx_dps": {"records": []}})}
        self.assertEqual(classes["OperatingProfit"]["comparability"], M.COMPARABILITY_NOT_DIRECT)
        self.assertIn("EBIT", classes["OperatingProfit"]["definitions"]["sbp_fsa"])
        self.assertIn("Not directly comparable", classes["OperatingProfit"]["classification"])


class FfcMappingTests(unittest.TestCase):
    def test_ffc_year_end_override_maps_with_conflict_documented(self):
        companies = {
            "360019 - Fauji Fertilizer Co. Ltd.": {
                "year_end_month": "Dec", "sector": "Fertilizer", "sub_sector": "Fertilizer",
                "items": [],
            }
        }
        tickers = {"FFC": {"name": "Fauji Fertilizer Company Limited", "year_end_month": "Jun"}}
        cmap = sbp.build_company_map(companies, tickers, corroborate=lambda *_: 0)
        self.assertIn("FFC", cmap["mapped"])
        self.assertNotIn("FFC", cmap["unmapped"])
        entry = cmap["mapped"]["FFC"]
        self.assertEqual(entry["sbp_year_end_month"], "Dec")
        self.assertEqual(entry["year_end_conflict"]["stage_b_dataset"], "Jun")
        self.assertFalse(entry["year_end_month_checked"])

    def test_ffc_snapshot_uses_december_period_end(self):
        snap = sbp.load_snapshot("FFC", "FY20_FY25")
        self.assertEqual(snap["content"]["year_end_month"], "Dec")
        recs = M.sbp_records(snap)
        sales = next(r for r in recs if r.metric == "Revenue" and r.fiscal_label == "FY25")
        self.assertEqual(sales.period_end, "2024-12-31")

    def test_ffc_june_stage_b_period_does_not_verify_against_sbp_december(self):
        """Stage B June ends vs SBP December ends -> period unavailable / mismatch, not Verified."""
        providers = M.load_provider_records("FFC")
        self.assertTrue(providers["sbp_fsa"]["available"])
        fig = M.PrimaryFigure(
            ticker="FFC", metric="Revenue", period="FY2025", period_end="2025-06-30",
            basis="standalone", value=1.0, scope="report", evidence_id="x",
            observation_id="x", document="AR2025", pdf_path=None, pdf_page=None,
            label="Sales", designation="report")
        newest = [r for r in providers["sbp_fsa"]["records"] if r.data_version == next(iter(sbp.EDITIONS))]
        comp = M.compare(fig, "sbp_fsa", newest, peers=[fig], established=None, other_editions=[])
        self.assertIn(comp["status"], {M.UNAVAILABLE, M.PERIOD_MISMATCH})
        self.assertNotEqual(comp["status"], M.VERIFIED)


class ClaimClassAndTrustTests(unittest.TestCase):
    def test_claim_classes_cover_all_statuses(self):
        for status in M.STATUSES:
            claim = M.claim_class_for(status)
            self.assertIn(claim, M.CLAIM_CLASSES)

    def test_unresolved_mismatch_still_penalises_trust_factor(self):
        import mid2_web
        effect = mid2_web._external_effect({
            "results": [
                {"scope": "report", "status": "Mismatch", "reason_code": "beyond_tolerance",
                 "metric": "Revenue", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Verified", "reason_code": "agrees_within_rounding",
                 "metric": "NetIncome", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Basis Mismatch", "reason_code": "basis_differ",
                 "metric": "TotalAssets", "fiscal_year": "FY2025"},
                {"scope": "report", "status": "Insufficient Evidence",
                 "reason_code": "definitions_not_aligned", "metric": "OperatingProfit",
                 "fiscal_year": "FY2025"},
            ],
            "providers": [{"name": "SBP", "available": True}],
            "source": {"available": True},
        })
        self.assertEqual(effect["mismatched_unexplained"], 1)
        self.assertEqual(effect["basis_mismatch"], 1)
        self.assertEqual(effect["insufficient"], 1)
        self.assertLess(effect["factor"], 1.0)

    def test_multiple_providers_verified_count_once_in_aggregate(self):
        status, _, why = M.aggregate([
            {"status": M.VERIFIED, "reason_code": "agrees_within_rounding",
             "explanation": "ok", "provider": "SBP", "provider_id": "sbp_fsa"},
            {"status": M.VERIFIED, "reason_code": "agrees_within_rounding",
             "explanation": "ok", "provider": "PSX", "provider_id": "psx_dps"},
        ])
        self.assertEqual(status, M.VERIFIED)
        self.assertIn("2 independent provider", why)


class SbpHelpersTests(unittest.TestCase):
    def test_period_end_june_and_december(self):
        self.assertEqual(sbp.period_end("FY25", "Jun"), "2025-06-30")
        self.assertEqual(sbp.period_end("FY25", "Dec"), "2024-12-31")

    def test_name_normalisation_keeps_bracket_words_and_drops_ltd(self):
        self.assertEqual(sbp.normalise_name("380015 - Fauji Cement Co. Ltd."), "fauji cement")
        self.assertEqual(sbp.normalise_name("Interloop (Pvt) Ltd."), "interloop pvt")


class SourceIntegrityTests(unittest.TestCase):
    """Currency, duplicate sources and company matching (brief areas 2, 6 and 13)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _verify(self, snaps, *, page=None, rows=()):
        sbp_root, psx_root = write_store(self.root, sbp_snaps=snaps, psx_page=page)
        return M.verify_report("FCCL", "FY2025", cleaned(), stage_b_rows=rows,
                               psx_root=psx_root, sbp_root=sbp_root, sbp_map=company_map())

    @staticmethod
    def _sbp(doc, metric="Revenue"):
        row = next(r for r in doc["results"] if r["metric"] == metric and r["scope"] == "report")
        return row, [c for c in row["comparisons"] if c["provider_id"] == "sbp_fsa"]

    # 6. currency: never converted from an unconfirmed or foreign currency
    def test_foreign_currency_is_not_converted_or_verified(self):
        snap = sbp_snapshot()
        snap["currency"] = "USD"
        row, comps = self._sbp(self._verify([snap]))
        self.assertEqual(comps[0]["status"], M.INSUFFICIENT)
        self.assertEqual(comps[0]["reason_code"], "currency_or_unit_unconfirmed")
        self.assertNotEqual(row["status"], M.VERIFIED)

    def test_missing_currency_statement_is_insufficient(self):
        snap = sbp_snapshot()
        snap["currency"] = None
        _, comps = self._sbp(self._verify([snap]))
        self.assertEqual(comps[0]["status"], M.INSUFFICIENT)
        self.assertIsNone(sbp._currency("Amount in '000"))
        self.assertEqual(sbp._currency("Amount in Rs. '000"), "PKR")

    def test_unstated_basis_is_never_inferred(self):
        snap = sbp_snapshot()
        snap["basis"] = None
        _, comps = self._sbp(self._verify([snap]))
        self.assertEqual(comps[0]["status"], M.INSUFFICIENT)
        self.assertEqual(comps[0]["reason_code"], "basis_not_established")
        self.assertIsNone(sbp._basis("This publication is based on Fiscal Year."))

    # 2. duplicate sources: two editions of one provider are one provider, not two
    def test_two_editions_of_one_provider_count_once(self):
        doc = self._verify([sbp_snapshot(), sbp_snapshot(edition="FY19_FY24", fiscal_years=["FY24"])])
        _, comps = self._sbp(doc)
        self.assertEqual(len(comps), 1)
        self.assertEqual([p["provider_id"] for p in doc["providers"]].count("sbp_fsa"), 1)
        verified = sum(1 for r in doc["results"] if r["scope"] == "report" and r["status"] == M.VERIFIED)
        self.assertLessEqual(doc["coverage"]["report"]["by_provider"]["sbp_fsa"].get(M.VERIFIED, 0), verified)

    def test_other_annual_report_copies_are_never_independent_evidence(self):
        rows = [stage_b_row("revenue", "separate", 100_000_000.0, oid="AR-copy-1"),
                stage_b_row("revenue", "separate", 100_000_000.0, oid="AR-copy-2")]
        doc = self._verify([sbp_snapshot()], rows=rows)
        for row in doc["results"]:
            for comp in row["comparisons"]:
                self.assertIn(comp["independence_class"],
                              ("independently_published", "third_party_republished"))
            self.assertNotIn("AR-copy", str(row.get("independent_evidence_id") or ""))

    # 5. a consolidated figure never shows a standalone value or difference as a comparison
    def test_other_basis_value_is_not_shown_as_a_difference(self):
        sbp_root, psx_root = write_store(self.root, sbp_snaps=[sbp_snapshot()], psx_page=None)
        doc = M.verify_report("FCCL", "FY2025", cleaned("consolidated", revenue=140_000_000.0),
                              psx_root=psx_root, sbp_root=sbp_root, sbp_map=company_map())
        row = next(r for r in doc["results"] if r["metric"] == "Revenue" and r["scope"] == "report")
        self.assertNotEqual(row["status"], M.VERIFIED)
        self.assertIsNone(row["independent_value"])
        self.assertIsNone(row["difference"])
        self.assertIsNone(row["pct_difference"])
        sbp_comp = next(c for c in row["comparisons"] if c["provider_id"] == "sbp_fsa")
        self.assertFalse(sbp_comp["compared"])
        self.assertIsNone(sbp_comp["difference"])

    # 13. company matching by name: ambiguous, wrong year-end, uncorroborated alias
    def test_ambiguous_name_is_not_mapped(self):
        companies = {"100 - Alpha Mills Ltd.": {"year_end_month": "Jun"},
                     "200 - Alpha Mills Limited": {"year_end_month": "Jun"}}
        out = sbp.build_company_map(companies, {"ALPH": {"name": "Alpha Mills", "year_end_month": "Jun"}})
        self.assertNotIn("ALPH", out["mapped"])
        self.assertEqual(out["unmapped"]["ALPH"]["reason"], "several organisations share the name")

    def test_year_end_month_conflict_is_not_mapped(self):
        companies = {"100 - Alpha Mills Ltd.": {"year_end_month": "Dec"}}
        out = sbp.build_company_map(companies, {"ALPH": {"name": "Alpha Mills", "year_end_month": "Jun"}})
        self.assertIn("year-end month differs", out["unmapped"]["ALPH"]["reason"])

    def test_alias_needs_value_corroboration(self):
        companies = {"1 - INTERLOOP (Pvt) Ltd.": {"year_end_month": "Jun"}}
        tickers = {"ILP": {"name": "Interloop Limited", "year_end_month": "Jun"}}
        self.assertIn("ILP", sbp.build_company_map(companies, tickers, lambda t, o: 0)["unmapped"])
        self.assertIn("ILP", sbp.build_company_map(companies, tickers, lambda t, o: 3)["mapped"])

    def test_snapshot_for_another_organisation_is_rejected(self):
        snap = sbp_snapshot()
        snap["content"]["organisation"] = "999 - Some Other Co. Ltd."
        snap["content_sha256"] = _sha(snap["content"])
        sbp_root, psx_root = write_store(self.root, sbp_snaps=[snap], psx_page=None)
        providers = M.load_provider_records("FCCL", sbp_root=sbp_root, psx_root=psx_root,
                                            sbp_map=company_map())
        self.assertFalse(providers["sbp_fsa"]["available"])
        self.assertIn("not the mapped", providers["sbp_fsa"]["reason"])


if __name__ == "__main__":
    unittest.main()
