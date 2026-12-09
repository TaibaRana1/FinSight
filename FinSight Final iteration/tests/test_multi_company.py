"""Multi-company report generation: integrity, isolation, verification, trust and web API.

Plain ``unittest`` (pytest is not installed here). Run from the repository root:

    python -m unittest "FinSight Final iteration/tests/test_multi_company.py" -v

or from the FFI folder:

    python -m unittest tests.test_multi_company -v

Error-injection tests work on in-memory or temporary *copies* of generated outputs. They
also assert that the production files are byte-identical afterwards. The Stage B CSV,
the PDFs and the generated reports are never modified.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FFI = Path(__file__).resolve().parents[1]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", FFI / "data_processing", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import stage_b_loader as loader  # noqa: E402
from run_context import company_context, get_context, SYS_CONTEXT, using_context  # noqa: E402

COMPANIES = FFI / "data" / "companies"
REGISTRY = json.loads((COMPANIES / "eligibility_registry.json").read_text(encoding="utf-8"))
ELIGIBLE = [e for e in REGISTRY["entries"] if e.get("eligible") and not e.get("legacy_reference")]
REQUIRED = list(loader.REQUIRED_FIELDS)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_hashes(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): _sha(p) for p in sorted(root.rglob("*")) if p.is_file()}


def _generated(ticker: str, period: str) -> Path:
    return COMPANIES / ticker / period


# --------------------------------------------------------------------------------------------
# Phase 1: Stage B loader integrity
# --------------------------------------------------------------------------------------------
class LoaderIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = loader.load_rows()
        cls.by_obs = {r["observation_id"]: r for r in cls.rows}
        cls.docs = {(e["ticker"], e["period"]): loader.build_company_year(e["ticker"], e["period"])["raw"]
                    for e in ELIGIBLE}

    def _fields(self):
        for (ticker, period), raw in self.docs.items():
            for p, block in raw["periods"].items():
                for metric, field in (block.get("fields") or {}).items():
                    yield ticker, period, p, metric, field

    def test_reported_values_round_trip_to_stage_b_row(self):
        checked = 0
        for ticker, _period, _p, metric, field in self._fields():
            if field.get("provenance") != "reported":
                continue
            row = self.by_obs.get(field["observation_id"])
            self.assertIsNotNone(row, field["observation_id"])
            self.assertEqual(row["ticker"], ticker, "observation belongs to another company")
            self.assertIsNone(loader.row_excluded(row), "quarantined/failed row used")
            value, _src = loader.row_value(row)
            expected = abs(value) if field.get("sign_normalized") else value
            self.assertAlmostEqual(field["value"], expected, delta=0.5,
                                   msg=f"{ticker} {metric} differs from Stage B")
            self.assertEqual(field.get("pdf_page"), loader._page(row))
            self.assertEqual(field.get("pdf_path"),
                             (row.get("source_pdf_relative_path") or "").replace("\\", "/"))
            self.assertEqual(field.get("original_value_text"), row.get("original_value_text"))
            checked += 1
        self.assertGreater(checked, 1000)

    def test_derived_values_have_formula_and_reconcile(self):
        seen = 0
        for _t, _per, _p, metric, field in self._fields():
            if field.get("provenance") != "derived":
                continue
            seen += 1
            self.assertTrue(field.get("derived"))
            self.assertEqual(metric, "TotalLiabilities")
            self.assertEqual(field.get("formula"), "TotalAssets - TotalEquity")
            comp = field["components"]
            self.assertAlmostEqual(field["value"], comp["TotalAssets"] - comp["TotalEquity"], delta=0.5)
        self.assertGreater(seen, 0, "expected Tier 2 derived liabilities")

    def test_missing_and_inconsistent_are_never_zero(self):
        for _t, _per, _p, metric, field in self._fields():
            if field.get("provenance") in {"missing", "inconsistent"}:
                self.assertIsNone(field.get("value"), metric)
                self.assertTrue(field.get("missing_reason"), metric)

    def test_documents_never_mix_companies_or_fall_back_to_sys(self):
        for (ticker, _period), raw in self.docs.items():
            self.assertEqual(raw["entity"], ticker)
            for obs in loader.used_observations(raw):
                # IDs are not always ticker-prefixed (Phase 15 rebind rows), so check the row.
                self.assertEqual(self.by_obs[obs["observation_id"]]["ticker"], ticker,
                                 obs["observation_id"])

    def test_unknown_company_is_refused(self):
        with self.assertRaises(loader.CompanyDataError):
            loader.build_company_year("ZZZZ", "FY2025")


# --------------------------------------------------------------------------------------------
# Phase 2: eligibility registry
# --------------------------------------------------------------------------------------------
class RegistryTests(unittest.TestCase):
    def test_counts_are_consistent(self):
        entries = REGISTRY["entries"]
        by_tier = REGISTRY["counts"]["by_tier"]
        self.assertEqual(sum(by_tier.values()), len(entries))
        for tier in ("1", "2", "3", "4"):
            self.assertEqual(by_tier[tier], sum(1 for e in entries if str(e["tier"]) == tier))

    def test_tier4_is_never_eligible_and_tiers_1_to_3_are(self):
        for entry in REGISTRY["entries"]:
            self.assertEqual(entry["eligible"], entry["tier"] in (1, 2, 3), entry)
            if entry["tier"] == 4:
                self.assertTrue(entry.get("reasons"), entry)

    def test_eligible_evidence_pages_are_valid(self):
        for entry in ELIGIBLE:
            for obs in entry.get("evidence_observations") or []:
                self.assertTrue(obs.get("page_valid"), (entry["ticker"], entry["period"], obs))


# --------------------------------------------------------------------------------------------
# Phase 3: generated outputs are isolated per company-year
# --------------------------------------------------------------------------------------------
class OutputIsolationTests(unittest.TestCase):
    def test_every_eligible_company_year_was_generated(self):
        for entry in ELIGIBLE:
            base = _generated(entry["ticker"], entry["period"])
            stem = f"{entry['ticker']}_{entry['period']}"
            for suffix in ("_report.txt", "_claims.json", "_cleaned.json", "_metrics.json",
                           "_verification.json"):
                self.assertTrue((base / f"{stem}{suffix}").exists(), base / f"{stem}{suffix}")

    def test_outputs_belong_to_their_own_company_and_period(self):
        sha = loader.stage_b_sha256()
        row_ticker = {r["observation_id"]: r["ticker"] for r in loader.load_rows()}
        for entry in ELIGIBLE:
            ticker, period = entry["ticker"], entry["period"]
            base = _generated(ticker, period)
            stem = f"{ticker}_{period}"
            for name in ("cleaned", "metrics", "claims", "verification", "independent_reference"):
                path = base / f"{stem}_{name}.json"
                if path.exists():
                    doc = json.loads(path.read_text(encoding="utf-8"))
                    if "entity" in doc:
                        self.assertEqual(doc["entity"], ticker, path)
            metrics = json.loads((base / f"{stem}_metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(metrics["current_period"], period)
            claims = json.loads((base / f"{stem}_claims.json").read_text(encoding="utf-8"))
            for claim in claims["claims"]:
                if claim.get("evidence_id"):
                    self.assertTrue(claim["evidence_id"].startswith(f"{ticker}-"), claim["evidence_id"])
            manifest = json.loads((base / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual((manifest["ticker"], manifest["period"]), (ticker, period))
            self.assertEqual(manifest["stage_b_sha256"], sha, "report built from an older Stage B")
            for obs in manifest["observation_ids"]:
                self.assertEqual(row_ticker.get(obs), ticker, obs)

    def test_no_stale_sys_content_in_other_reports(self):
        for entry in ELIGIBLE:
            ticker, period = entry["ticker"], entry["period"]
            if ticker == "SYS":
                continue
            text = (_generated(ticker, period) / f"{ticker}_{period}_report.txt").read_text(encoding="utf-8")
            self.assertNotIn("Systems Limited", text, ticker)
            self.assertNotIn("SYS-", text, ticker)

    def test_single_year_reports_make_no_growth_claims(self):
        for entry in ELIGIBLE:
            ticker, period = entry["ticker"], entry["period"]
            metrics = json.loads((_generated(ticker, period) / f"{ticker}_{period}_metrics.json")
                                 .read_text(encoding="utf-8"))
            if metrics.get("prior_period"):
                continue
            claims = json.loads((_generated(ticker, period) / f"{ticker}_{period}_claims.json")
                                .read_text(encoding="utf-8"))
            self.assertFalse([c for c in claims["claims"] if c.get("metric_key") == "RevenueGrowth"],
                             f"{ticker} {period} claims growth without a comparative year")


# --------------------------------------------------------------------------------------------
# Phase 4: verification catches injected errors (isolated fixture copies)
# --------------------------------------------------------------------------------------------
class VerificationFixtureTests(unittest.TestCase):
    TICKER, PERIOD = "NML", "FY2025"

    @classmethod
    def setUpClass(cls):
        from verify import verify_claims_document
        cls.verify_claims_document = staticmethod(verify_claims_document)
        cls.base = _generated(cls.TICKER, cls.PERIOD)
        cls.before = _tree_hashes(cls.base)
        stem = f"{cls.TICKER}_{cls.PERIOD}"
        load = lambda n: json.loads((cls.base / f"{stem}_{n}.json").read_text(encoding="utf-8"))  # noqa: E731
        cls.claims_doc, cls.cleaned, cls.metrics = load("claims"), load("cleaned"), load("metrics")
        cls.ctx = company_context(cls.TICKER, cls.PERIOD, name=cls.metrics.get("name") or cls.TICKER,
                                  prior_period=cls.metrics.get("prior_period"),
                                  basis=cls.metrics.get("basis") or "consolidated")

    @classmethod
    def tearDownClass(cls):
        assert _tree_hashes(cls.base) == cls.before, "production outputs were modified by a test"

    def _verify(self, claims, cleaned=None, metrics=None):
        doc = {**self.claims_doc, "claims": claims}
        with using_context(self.ctx):
            out = self.verify_claims_document(doc, cleaned or self.cleaned, metrics or self.metrics)
        return {r["claim_id"]: r for r in out["results"]}

    def _claim(self, key):
        for claim in self.claims_doc["claims"]:
            if claim.get("metric_key") == key and claim.get("period") == self.PERIOD:
                return copy.deepcopy(claim)
        self.fail(f"no {key} claim")

    def test_baseline_claims_supported(self):
        numeric = [c for c in self.claims_doc["claims"] if c.get("claimed_value") is not None]
        results = self._verify(copy.deepcopy(numeric))
        self.assertTrue(all(r["status"] == "Supported" for r in results.values()))

    def test_wrong_number_is_contradicted(self):
        claim = self._claim("Revenue")
        claim["claimed_value"] = round(claim["claimed_value"] * 1.3, 1)
        self.assertEqual(self._verify([claim])[claim["claim_id"]]["status"], "Contradicted")

    def test_wrong_period_is_not_supported(self):
        claim = self._claim("NetProfitMargin")
        claim["period"] = "FY2023"
        self.assertNotEqual(self._verify([claim])[claim["claim_id"]]["status"], "Supported")

    def test_other_companys_evidence_is_not_supported(self):
        claim = self._claim("Revenue")
        claim["evidence_id"] = claim["evidence_id"].replace(f"{self.TICKER}-", "KTML-")
        self.assertNotEqual(self._verify([claim])[claim["claim_id"]]["status"], "Supported")

    def test_missing_figure_is_unverifiable_not_supported(self):
        cleaned = copy.deepcopy(self.cleaned)
        metrics = copy.deepcopy(self.metrics)
        cleaned["periods"][self.PERIOD]["fields"]["NetIncome"]["value"] = None
        metrics["metrics_by_period"][self.PERIOD].pop("NetProfitMargin", None)
        claim = self._claim("NetProfitMargin")
        status = self._verify([claim], cleaned, metrics)[claim["claim_id"]]["status"]
        self.assertEqual(status, "Unverifiable")

    def test_context_is_restored_after_use(self):
        with using_context(self.ctx):
            self.assertEqual(get_context().ticker, self.TICKER)
        self.assertIs(get_context(), SYS_CONTEXT)


# --------------------------------------------------------------------------------------------
# Phase 5: web API, trust, UI data contract, preserved modules
# --------------------------------------------------------------------------------------------
class WebApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as flask_app
        import mid2_web
        cls.mid2_web = mid2_web
        cls.client = flask_app.app.test_client()

    def test_eligible_companies_listing(self):
        data = self.client.get("/api/companies/eligible").get_json()
        tickers = {c["ticker"] for c in data["companies"]}
        self.assertEqual(len(tickers), REGISTRY["counts"]["eligible_companies"])
        self.assertIn("SYS", tickers)
        listed = {(c["ticker"], y["period"]) for c in data["companies"] for y in c["years"]}
        self.assertEqual(listed, {(e["ticker"], e["period"]) for e in REGISTRY["entries"] if e["eligible"]})

    def test_bundles_are_company_specific(self):
        seen_values = {}
        for ticker, period in (("SYS", "FY2025"), ("NML", "FY2025"), ("KTML", "FY2024"), ("GATM", "FY2025")):
            response = self.client.get(f"/api/mid2/bundle?company={ticker}&period={period}")
            if response.status_code == 422:
                continue  # not eligible in this registry
            self.assertEqual(response.status_code, 200, (ticker, period))
            data = response.get_json()
            self.assertEqual(data["request"], {"company": ticker, "period": period})
            self.assertEqual(data["company"]["ticker"], ticker)
            self.assertEqual(data["company"]["period"], period)
            for row in data["evidence"]:
                self.assertTrue(row["evidence_id"].startswith(f"{ticker}-"), row["evidence_id"])
            seen_values[ticker] = data["figures"][period]["Revenue"]["v"]
        self.assertEqual(len(set(seen_values.values())), len(seen_values), "companies share figures")

    def test_status_codes(self):
        self.assertEqual(self.client.get("/api/mid2/bundle?company=../etc&period=FY2025").status_code, 400)
        self.assertEqual(self.client.get("/api/mid2/bundle?company=NML").status_code, 400)
        self.assertEqual(self.client.get("/api/mid2/bundle?company=ZZZZ&period=FY2025").status_code, 422)
        tier4 = next(e for e in REGISTRY["entries"] if e["tier"] == 4)
        r = self.client.get(f"/api/mid2/bundle?company={tier4['ticker']}&period={tier4['period']}")
        self.assertEqual(r.status_code, 422)
        with mock.patch.object(self.mid2_web, "available", return_value=False):
            r = self.client.get("/api/mid2/bundle?company=NML&period=FY2025")
        self.assertEqual(r.status_code, 404)
        self.assertTrue(r.get_json()["not_generated"])

    def test_generate_refuses_ineligible(self):
        tier4 = next(e for e in REGISTRY["entries"] if e["tier"] == 4)
        r = self.client.post("/api/reports/generate", json={"company": tier4["ticker"], "period": tier4["period"]})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.client.post("/api/reports/generate", json={"company": "NML"}).status_code, 400)
        r = self.client.post("/api/reports/generate", json={"company": "SYS", "period": "FY2025"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.get_json()["job"]["generated"], "SYS reference must not be regenerated")

    def test_bundle_mismatch_is_rejected(self):
        src = _generated("NML", "FY2025")
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "NML" / "FY2025"
            shutil.copytree(src, fixture)
            metrics_path = fixture / "NML_FY2025_metrics.json"
            doc = json.loads(metrics_path.read_text(encoding="utf-8"))
            doc["entity"] = "KTML"
            metrics_path.write_text(json.dumps(doc), encoding="utf-8")
            real = self.mid2_web.bundle_paths
            patched = lambda t, p: {k: fixture / v.name for k, v in real(t, p).items()}  # noqa: E731
            with mock.patch.object(self.mid2_web, "bundle_paths", side_effect=patched):
                r = self.client.get("/api/mid2/bundle?company=NML&period=FY2025")
            self.assertEqual(r.status_code, 409)
        self.mid2_web._load_bundle_cached.cache_clear()

    def test_trust_never_rewards_skipped_checks(self):
        for entry in ELIGIBLE[:40]:
            data = self.mid2_web.load_bundle(entry["ticker"], entry["period"])
            trust = data["trust"]
            self.assertLessEqual(trust["trust_score"], trust["claim_support_pct"])
            if not data["company"]["prior_period"]:
                self.assertLessEqual(trust["trust_score"], 50.0)
                self.assertTrue(trust["checks_not_performed"])
        sys_trust = self.mid2_web.load_bundle("SYS", "FY2025")["trust"]
        self.assertEqual(sys_trust["trust_score"], 94.1)  # 2 of 17 claims supported only by Stage B

    def test_header_and_data_quality_contract(self):
        data = self.client.get("/api/mid2/bundle?company=FCCL&period=FY2025").get_json()
        if "header" not in data:
            self.skipTest("FCCL FY2025 not eligible in this registry")
        self.assertIn("FY2025 TotalLiabilities", data["header"]["derived_fields"])
        derived = [r for r in data["data_quality"] if r["provenance"] == "derived"]
        self.assertTrue(derived and all(r["reason"] for r in derived))
        self.assertTrue(all(r["pdf_url"].startswith("/api/evidence/pdf?path=data/raw/")
                            for r in data["data_quality"] if r["pdf_url"]))

    def test_evidence_pdf_allowlist(self):
        self.assertEqual(self.client.get("/api/evidence/pdf?path=../app.py").status_code, 400)
        self.assertEqual(self.client.get("/api/evidence/pdf?path=data/raw/not_cited.pdf").status_code, 403)
        url = next(r["pdf_url"] for r in self.mid2_web.load_bundle("NML", "FY2025")["data_quality"] if r["pdf_url"])
        r = self.client.get(url.split("#")[0])
        self.assertIn(r.status_code, (200, 404))  # 404 only if neither data/raw nor data.zip exists
        if r.status_code == 200:
            self.assertEqual(r.mimetype, "application/pdf")
            self.assertTrue(r.data.startswith(b"%PDF"))

    def test_demo_error_is_company_aware_and_leaves_files_untouched(self):
        base = _generated("GATM", "FY2025")
        before = _tree_hashes(base)
        r = self.client.post("/api/mid2/demo-error", json={"action": "numeric", "company": "GATM", "period": "FY2025"})
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertEqual(data["request"], {"company": "GATM", "period": "FY2025"})
        # At least the injected claim must be contradicted. A second PDF-only
        # contradiction is data-dependent and is not required for this demo.
        self.assertGreaterEqual(data["summary"]["contradicted"], 1)
        target_id = data.get("demo_target_claim")
        self.assertTrue(target_id)
        target_rows = [
            row
            for row in (data.get("claims") or data.get("verification_results") or [])
            if row.get("claim_id") == target_id
        ]
        if not target_rows and isinstance(data.get("verification"), dict):
            target_rows = [
                row
                for row in (data["verification"].get("results") or [])
                if row.get("claim_id") == target_id
            ]
        # If detailed rows are present, the injected claim must be contradicted.
        if target_rows:
            statuses = {str(row.get("status") or row.get("verification_status") or "") for row in target_rows}
            self.assertTrue(
                any("contradict" in s.lower() for s in statuses),
                f"injected claim {target_id} statuses={statuses}",
            )
        self.assertEqual(_tree_hashes(base), before)

    def test_live_generation_touches_only_its_own_folder(self):
        """One real pipeline run through the API (about 10-20 s)."""
        target = ("GATM", "FY2025")
        others = {(e["ticker"], e["period"]) for e in ELIGIBLE} - {target}
        watch = sorted(others)[:12] + [("NML", "FY2025")]
        before = {k: _tree_hashes(_generated(*k)) for k in watch}
        legacy_metrics = FFI / "data" / "metrics" / "SYS_metrics.json"
        legacy_before = _sha(legacy_metrics)
        manifest = _generated(*target) / "run_manifest.json"
        stamp_before = json.loads(manifest.read_text(encoding="utf-8"))["generated_at"]

        r = self.client.post("/api/reports/generate", json={"company": target[0], "period": target[1]})
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()
        self.assertTrue(data["job"]["generated"])
        self.assertEqual(data["bundle"]["request"], {"company": target[0], "period": target[1]})
        self.assertNotEqual(json.loads(manifest.read_text(encoding="utf-8"))["generated_at"], stamp_before)
        for key in watch:
            self.assertEqual(_tree_hashes(_generated(*key)), before[key], f"{key} was modified")
        self.assertEqual(_sha(legacy_metrics), legacy_before, "SYS reference outputs were modified")

    def test_preserved_pages_and_apis_respond(self):
        for url in ("/", "/mid2", "/mid1", "/dossier", "/ccai", "/causes", "/fraud",
                    "/api/causes/health", "/api/dossier/health", "/api/navigation/context"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        # CCAI keeps its own role guardrail (unchanged): a role is required.
        self.assertEqual(self.client.get("/api/ccai/health").status_code, 400)
        # Health may be 200 (ok) or 503 (degraded) when frozen corpus hashes/files
        # differ in CI; the envelope must still be a successful CCAI health payload.
        health = self.client.get("/api/ccai/health", headers={"X-FinSight-Role": "analyst"})
        self.assertIn(health.status_code, (200, 503), "/api/ccai/health")
        health_body = health.get_json() or {}
        self.assertTrue(health_body.get("success"), health_body)
        self.assertEqual((health_body.get("data") or {}).get("service"), "ccai")
        for url in ("/api/ccai/companies", "/api/ccai/findings"):
            r = self.client.get(url, headers={"X-FinSight-Role": "analyst"})
            self.assertIn(r.status_code, (200, 503), url)
            body = r.get_json() or {}
            self.assertIn("success", body, url)


class QualityAuditTests(unittest.TestCase):
    """Supervisor-review fixes: separate eligibility dimensions, source flags, verification levels."""

    @classmethod
    def setUpClass(cls):
        import mid2_web  # noqa: WPS433 (repo root is on sys.path)
        cls.web = mid2_web
        flags_path = COMPANIES / "source_quality_flags.json"
        cls.flags = json.loads(flags_path.read_text(encoding="utf-8")) if flags_path.exists() else None

    def test_dimensions_are_separate_and_match_tier(self):
        for e in REGISTRY["entries"]:
            if e.get("legacy_reference"):
                continue
            self.assertIn(e["completeness"], {"complete_reported", "complete_with_derived", "partial", "insufficient"})
            self.assertIn(e["history"], {"two_period", "single_period"})
            self.assertEqual(len(e["periods_in_report"]), 2 if e["history"] == "two_period" else 1)
            self.assertEqual(e["temporal_verification"]["available"], e["history"] == "two_period")
            if e["tier"] == 1:
                self.assertEqual((e["completeness"], e["history"]), ("complete_reported", "two_period"))
            if e["tier"] == 2:
                self.assertEqual((e["completeness"], e["history"]), ("complete_with_derived", "two_period"))
            if e["history"] == "single_period" and e["eligible"]:
                # A complete single-year company is never described as having two-year coverage.
                self.assertEqual(e["tier"], 3, (e["ticker"], e["period"]))

    def test_company_report_years_are_not_periods_in_report(self):
        for c in REGISTRY["companies"]:
            self.assertEqual(c["eligible_report_years"], len(c["years"]))

    def test_sys_reference_is_tier2_with_derived_total_liabilities(self):
        sys_entry = next(e for e in REGISTRY["entries"] if e.get("legacy_reference"))
        self.assertEqual((sys_entry["tier"], sys_entry["completeness"]), (2, "complete_with_derived"))
        bundle = self.web.load_bundle("SYS", "FY2025")
        tl = [r for r in bundle["data_quality"] if r["metric"] == "TotalLiabilities"]
        self.assertTrue(tl and all(r["provenance"] == "derived" for r in tl))
        self.assertNotEqual(bundle["trust"]["status_label"], "Fully supported by available evidence")

    @unittest.skipIf(not (COMPANIES / "source_quality_flags.json").exists(), "registry not built with text checks")
    def test_source_flagged_rows_are_withheld_not_corrected(self):
        flagged = {f["observation_id"] for f in self.flags["flags"]}
        self.assertTrue(flagged)
        for e in ELIGIBLE:
            used = {o["observation_id"] for o in e.get("evidence_observations") or []}
            self.assertFalse(used & flagged, (e["ticker"], e["period"]))
        # Stage B itself is untouched: the flagged rows are still present in it.
        stage_b_ids = {r["observation_id"] for r in loader.load_rows()}
        self.assertTrue(flagged <= stage_b_ids)

    @unittest.skipIf(not (COMPANIES / "source_quality_flags.json").exists(), "registry not built with text checks")
    def test_known_unit_and_truncation_errors_are_excluded(self):
        status = {(e["ticker"], e["period"]): e for e in REGISTRY["entries"]}
        for key in [("EFERT", "FY2024"), ("FFC", "FY2023"), ("NATF", "FY2025"), ("BWCL", "FY2021")]:
            self.assertFalse(status[key]["eligible"], key)
            self.assertTrue(status[key]["source_flags"], key)
        codes = {f["code"] for f in status[("BWCL", "FY2021")]["source_flags"]}
        self.assertIn("source_value_not_on_page", codes)

    def test_verification_levels_and_independence_wording(self):
        for ticker, period in [("NML", "FY2025"), ("FCCL", "FY2025"), ("SYS", "FY2025")]:
            bundle = self.web.load_bundle(ticker, period)
            levels = bundle["verification_levels"]
            self.assertEqual(set(levels), {"source", "calculation", "claims"})
            self.assertEqual(levels["calculation"]["counts"].get("mismatch", 0), 0, ticker)
            modes = levels["claims"]["modes"]
            status = bundle["header"]["verification_status"]
            self.assertNotIn("(independent reference)", status)
            if modes.get("limited_independence"):
                self.assertIn("limited independence", status)
            self.assertIn("circular", levels["claims"]["generation_closed_loop"]["description"])

    def test_single_period_report_is_not_fully_verified(self):
        single = [e for e in ELIGIBLE if e["history"] == "single_period"]
        if not single:
            self.skipTest("no single-period eligible company-year")
        for e in single:
            bundle = self.web.load_bundle(e["ticker"], e["period"])
            self.assertNotEqual(bundle["trust"]["status_label"], "Fully supported by available evidence", e["ticker"])
            self.assertTrue(bundle["trust"]["checks_not_performed"])

    def test_calculation_verification_catches_a_wrong_metric(self):
        cleaned = {"periods": {"FY2025": {"fields": {"CurrentAssets": {"value": 300.0},
                                                     "CurrentLiabilities": {"value": 150.0}}}}}
        metrics = {"metrics_by_period": {"FY2025": {"CurrentRatio": {"value": 999.0}}}}
        ok = {"metrics_by_period": {"FY2025": {"CurrentRatio": {"value": 2.0}}}}
        good = self.web._calculation_verification(cleaned, ok, "FY2025", None)
        self.assertEqual(next(r for r in good["rows"] if r["metric"] == "CurrentRatio")["status"], "match")
        result = self.web._calculation_verification(cleaned, metrics, "FY2025", None)
        row = next(r for r in result["rows"] if r["metric"] == "CurrentRatio")
        self.assertEqual(row["status"], "mismatch")


class FinalReviewTests(unittest.TestCase):
    """Final supervisor review: terminology, evidence grades, SYS disclosure, generation mode."""

    @classmethod
    def setUpClass(cls):
        import mid2_web
        cls.web = mid2_web

    def test_no_verified_wording_for_same_source_checks(self):
        for ticker in ("SYS", "NML", "FCCL"):
            trust = self.web.load_bundle(ticker, "FY2025")["trust"]
            self.assertNotIn("verified", trust["status_label"].lower(), ticker)
            ind = trust["independence_label"]
            if trust["limited_independence_claims"]:
                self.assertNotIn("Independently verified (every claim", ind)
                self.assertIn("limited independence", ind)
            self.assertIn("not that the data matches the annual report", trust["same_source_caveat"])

    def test_evidence_grades_and_unit_confirmation(self):
        for e in ELIGIBLE[:20]:
            bundle = self.web.load_bundle(e["ticker"], e["period"])
            for row in bundle["data_quality"]:
                if row["provenance"] == "reported":
                    self.assertIn(row["evidence_grade"], {"strong", "moderate", "weak", "none", "unchecked"})
                    self.assertIn(row["unit_confirmed"], {True, False, None})
                elif row["provenance"] == "derived":
                    self.assertEqual(row["evidence_grade"], "not_applicable")

    def test_sys_references_are_manually_curated_not_machine_audited(self):
        bundle = self.web.load_bundle("SYS", "FY2025")
        grades = {r["evidence_grade"] for r in bundle["data_quality"] if r["provenance"] == "reported"}
        self.assertEqual(grades, {"manually_curated"})
        source = bundle["verification_levels"]["source"]
        self.assertFalse(source["machine_audited"])
        self.assertNotIn("strong", source["grades"])
        self.assertIn("not machine-audited", source["note"])

    def test_generation_mode_is_disclosed(self):
        for ticker in ("SYS", "NML"):
            report = self.web.load_bundle(ticker, "FY2025")["report"]
            if not report["llm_used"]:
                self.assertTrue(
                    str(report["generation_mode_label"]).startswith("Template Writer"),
                    report["generation_mode_label"],
                )

class EvidenceArchiveTests(unittest.TestCase):
    """Evidence availability with data.zip present and with it missing (path patched only)."""

    def test_archive_present_and_missing(self):
        from data_ingestion import pdf_evidence
        entry = ELIGIBLE[0]
        obs = next(o for o in entry["evidence_observations"] if o.get("pdf_path"))
        present = pdf_evidence.locate(obs["pdf_path"])
        if present is None:
            self.skipTest("evidence PDFs/data.zip not available in this checkout")
        self.assertIn(present, {"disk", "archive"})
        self.assertTrue(pdf_evidence.read_pdf_bytes(obs["pdf_path"]).startswith(b"%PDF"))
        with tempfile.TemporaryDirectory() as tmp:
            # Simulate a checkout without data.zip and without extracted PDFs (paths patched only;
            # the real archive is never moved).
            with mock.patch.object(pdf_evidence, "REPO_ROOT", Path(tmp)),                     mock.patch.object(pdf_evidence, "ARCHIVE_PATH", Path(tmp) / "data.zip"):
                self.assertIsNone(pdf_evidence.locate(obs["pdf_path"]))
                self.assertIsNone(pdf_evidence.read_pdf_bytes(obs["pdf_path"]))
                self.assertIsNone(pdf_evidence.PdfTextCache().page_text(obs["pdf_path"], obs["pdf_page"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
