"""
FinSight Flask platform — unified financial intelligence product shell.
Dashboard, Research Reports, Report Generation, Report Verification,
Financial Intelligence Dossier, CCAI, Cause Identification and Fraud.

Run with: python app.py
Then open: http://127.0.0.1:5000/

  /         → Dashboard
  /research → Research Reports hub
  /dossier  → Financial Intelligence Dossier
  /mid1     → Experimental Report Generation
  /mid2     → Company Report Generation and Verification (SYS reference + Stage B companies)
  /fraud    → Fraud Investigation
  /ccai     → Cross-Company Anomaly Intelligence
  /causes   → Anomaly Cause Identification

Optional Report Generation LLM / SEC ingest use environment variables.
"""

import json
import os
import subprocess
import sys

try:
    from dotenv import load_dotenv

    # Load root .env if present — does not override already-exported vars.
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    # python-dotenv is optional; shell-exported env vars still work.
    pass

import requests
from flask import Flask, Response, jsonify, request, render_template

from finsight_mid1part.src import demo_tools, finqa, ingest, llm
from finsight_mid1part.src.pipeline import build_store
from finsight_mid1part.src.verify import decision_verdict, verify_report
from finsight_mid1part.src.writer import generate_report as generate_mid1_report
import mid2_actions
import mid2_web
import report_jobs

# CCAI Phase 3 read-only APIs (scripts/ccai) — separate intelligence lane.
_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts")
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from ccai.api import create_ccai_blueprint  # noqa: E402
from cause_identification.api import create_causes_blueprint  # noqa: E402
from platform_kernel.api import create_dossier_blueprint  # noqa: E402
from fraud.api import create_fraud_blueprint  # noqa: E402
from platform_kernel.dossier.service import dossier_catalog  # noqa: E402
from platform_kernel.reporting_nav import (  # noqa: E402
    MID1_SAMPLE_COMPANIES,
    MODULE_LABELS,
    REPORT_TYPES,
    build_context,
    mid1_coverage,
    mid1_unsupported_error,
    mid2_coverage,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32 MB PDF uploads
app.register_blueprint(create_ccai_blueprint())
app.register_blueprint(create_causes_blueprint())
app.register_blueprint(create_dossier_blueprint())
app.register_blueprint(create_fraud_blueprint())

_MID1_STORES = {}
_MID1_COMPANIES = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "GOOGL": "Alphabet Inc.",
}


@app.route("/")
def index():
    """FinSight Dashboard."""
    return render_template(
        "dashboard.html",
        enterprise_origin=_enterprise_origin(),
        report_types=REPORT_TYPES,
        module_labels=MODULE_LABELS,
    )


@app.route("/research")
def research_index():
    """Research Reports directory."""
    company = request.args.get("company")
    period = request.args.get("period")
    return render_template(
        "research.html",
        enterprise_origin=_enterprise_origin(),
        nav_context=build_context(company, period),
    )


@app.route("/fraud")
@app.route("/fraud/")
def fraud_index():
    """Fraud Investigation console."""
    return render_template(
        "fraud.html",
        enterprise_origin=_enterprise_origin(),
    )


@app.route("/fraud/<path:subpath>")
def fraud_spa(subpath):
    """Fraud Investigation deep links."""
    return render_template(
        "fraud.html",
        enterprise_origin=_enterprise_origin(),
    )


@app.route("/api/navigation/context")
def api_navigation_context():
    """Shared company and reporting-period context."""
    company = request.args.get("company")
    period = request.args.get("period")
    return jsonify({"ok": True, **build_context(company, period)})


@app.route("/mid1")
def mid1():
    requested_company = request.args.get("company") or request.args.get("ticker")
    return render_template(
        "mid1.html",
        enterprise_origin=_enterprise_origin(),
        mid1_context=mid1_coverage(requested_company),
        requested_company=(requested_company or "").strip().upper(),
    )


def _mid2_page_context(company: str | None, period: str | None) -> dict:
    """/mid2 coverage context, driven by the eligibility registry for Stage B companies.

    No company, or SYS FY2025, keeps the shared reporting_nav behaviour unchanged.
    """
    ticker = (company or "").strip().upper()
    period_in = (period or "").strip().upper()
    if not ticker or (ticker == "SYS" and period_in in {"", "FY2025"}):
        context = dict(mid2_coverage(company, period))
        context["requested_company"] = "SYS" if ticker == "SYS" else ""
        context["requested_period"] = context.get("period") or ""
        return context
    try:
        ticker, period_u = mid2_web.normalise_request(ticker, period_in or None)
    except mid2_web.BundleRequestError:
        period_u = ""
    if not period_u:
        listed = next(
            (c for c in mid2_web.eligible_companies()["companies"] if c["ticker"] == ticker), None
        )
        if listed:
            period_u = listed["years"][0]["period"]
    entry = mid2_web.registry_entry(ticker, period_u) if period_u else None
    supported = bool(entry and entry.get("eligible"))
    if entry is None:
        message = f"{ticker} {period_u}".strip() + " is not covered by the eligibility registry."
    elif not supported:
        message = (f"{ticker} {period_u} is unsupported (Tier {entry.get('tier')}): "
                   + "; ".join(entry.get("reasons") or []))
    else:
        message = None
    return {
        "module": "mid2",
        "supported": supported,
        "company_id": ticker,
        "period": period_u or None,
        "requested_company": ticker,
        "requested_period": period_u,
        "tier": (entry or {}).get("tier"),
        "message": message,
        "generation_status": "on_demand" if supported else "unsupported",
    }


@app.route("/mid2")
def mid2():
    """Company report generation and verification (SYS reference + eligible companies)."""
    requested_company = request.args.get("company") or request.args.get("ticker")
    requested_period = request.args.get("period")
    return render_template(
        "mid2.html",
        enterprise_origin=_enterprise_origin(),
        mid2_context=_mid2_page_context(requested_company, requested_period),
    )


def _ccai_page():
    """CCAI Phase 4 SPA shell — same origin as /api/ccai (no hardcoded API host)."""
    requested_company = request.args.get("company") or request.args.get("ticker")
    requested_period = request.args.get("period")
    return render_template(
        "ccai/app.html",
        enterprise_origin=_enterprise_origin(),
        api_base="",  # same-origin relative /api/ccai
        nav_context=build_context(requested_company, requested_period)
        if (requested_company or requested_period)
        else None,
    )


@app.route("/ccai")
@app.route("/ccai/")
def ccai_index():
    return _ccai_page()


@app.route("/ccai/<path:subpath>")
def ccai_spa(subpath):
    """Client-side routes under /ccai/* (companies, findings, coverage, …)."""
    return _ccai_page()


def _causes_page():
    """Cause Identification Phase 7 SPA — independent of CCAI."""
    requested_company = request.args.get("company") or request.args.get("ticker")
    requested_period = request.args.get("period")
    return render_template(
        "causes/app.html",
        enterprise_origin=_enterprise_origin(),
        api_base="",  # same-origin relative /api/causes
        nav_context=build_context(requested_company, requested_period)
        if (requested_company or requested_period)
        else None,
    )


@app.route("/causes")
@app.route("/causes/")
def causes_index():
    return _causes_page()


@app.route("/causes/<path:subpath>")
def causes_spa(subpath):
    """Client-side routes under /causes/* (companies, anomalies, detail)."""
    return _causes_page()

def _enterprise_origin() -> str:
    """Optional Enterprise UI origin — never hardcode localhost into templates."""
    return os.environ.get("FINSIGHT_ENTERPRISE_ORIGIN", "").strip()


@app.route("/dossier")
@app.route("/dossier/")
def dossier_index():
    """Primary Financial Intelligence Dossier (Milestone 4–7)."""
    requested_company = request.args.get("company") or request.args.get("ticker")
    requested_period = request.args.get("period")
    catalog = dossier_catalog()
    # Server-render eligible options from the canonical catalog so the picker
    # is not solely dependent on a later client fetch (and matches API eligibility).
    picker_companies = []
    for c in catalog.get("companies") or []:
        if c.get("dossier_supported") is False:
            continue
        lanes = []
        if c.get("mid2_trust_available") or (c.get("lanes") or {}).get("mid2_trust"):
            lanes.append("Trust")
        if c.get("cause_identification_available") or (c.get("lanes") or {}).get(
            "cause_identification"
        ):
            lanes.append("Causes")
        if c.get("ccai_available") or (c.get("lanes") or {}).get("ccai"):
            lanes.append("CCAI")
        trust_only = c.get("coverage_class") == "trust_only" or (
            not c.get("coverage_class")
            and "Trust" in lanes
            and "Causes" not in lanes
            and "CCAI" not in lanes
        )
        label = f"{c['company_id']} — {c.get('display_name') or c['company_id']}"
        if trust_only:
            label += " [Trust-only]"
        elif lanes:
            label += f" ({', '.join(lanes)})"
        picker_companies.append(
            {
                "company_id": c["company_id"],
                "label": label,
                "coverage_class": c.get("coverage_class"),
            }
        )
    return render_template(
        "dossier/app.html",
        enterprise_origin=_enterprise_origin(),
        nav_context=build_context(requested_company, requested_period),
        dossier_catalog=catalog,
        dossier_picker_companies=picker_companies,
    )


class _Mid1UnsupportedCompanyError(ValueError):
    """Raised when a non-Mid-1 ticker (e.g., KOHC) is sent to Mid-1 endpoints."""

    def __init__(self, ticker: str):
        self.ticker = ticker.upper()
        self.coverage = mid1_coverage(self.ticker)
        super().__init__(mid1_unsupported_error(self.ticker))


def _mid1_store(ticker, source):
    if not isinstance(ticker, str) or not isinstance(source, str):
        raise ValueError("Company and data source must be strings.")
    ticker = ticker.upper()
    source = source.lower()
    if ticker not in _MID1_COMPANIES:
        raise _Mid1UnsupportedCompanyError(ticker)
    if source not in ("sample", "sec", "finqa"):
        raise ValueError(f"Unsupported data source: {source}")
    if source == "finqa" and ticker not in set(finqa.list_finqa_companies()):
        raise ValueError(f"No FinQA tables available for {ticker}")

    key = (ticker, source)
    if key not in _MID1_STORES:
        _MID1_STORES[key] = build_store(ticker, source, save=False)
    return _MID1_STORES[key]


def _mid1_store_error(error):
    if isinstance(error, _Mid1UnsupportedCompanyError):
        return jsonify({
            "error": str(error),
            "code": "unsupported_company",
            "report_type": "experimental_report",
            "requested_company": error.ticker,
            "supported_companies": list(MID1_SAMPLE_COMPANIES),
            "dossier_href": error.coverage.get("dossier_href"),
        }), 422
    if isinstance(error, ValueError):
        status = 422
    else:
        status = 503
    return jsonify({"error": str(error)}), status


@app.route("/api/mid1/companies")
def api_mid1_companies():
    finqa_tickers = set(finqa.list_finqa_companies())
    return jsonify({
        "companies": [
            {
                "ticker": ticker,
                "name": name,
                "sample_available": (ingest.SAMPLE / f"{ticker}_companyfacts.json").is_file(),
                "finqa_available": ticker in finqa_tickers,
            }
            for ticker, name in _MID1_COMPANIES.items()
        ],
        "finqa_companies": sorted(finqa_tickers),
        "llm_available": llm.available(),
        "report_type": "experimental_report",
        "supported_companies": list(MID1_SAMPLE_COMPANIES),
        "coverage_note": MODULE_LABELS["mid1"]["notes"],
    })


@app.route("/api/mid1/companies/<ticker>/data")
def api_mid1_company_data(ticker):
    source = request.args.get("source", "sample")
    try:
        store, check = _mid1_store(ticker, source)
    except (ValueError, RuntimeError, OSError, requests.RequestException) as error:
        return _mid1_store_error(error)

    ticker_u = ticker.upper()
    periods = store.periods(ticker_u, "Revenue")
    fy_periods = [p for p in periods if p.startswith("FY")]
    # Mid-eval UI selects annual periods; quarters stay in the evidence store for temporal demos.
    display_periods = fy_periods or periods
    return jsonify({
        "ticker": ticker_u,
        "source": source,
        "periods": display_periods,
        "all_periods": periods,
        "checks": check,
        "facts": [fact.model_dump(mode="json") for fact in store.all()],
    })


@app.route("/api/mid1/companies/<ticker>/generate", methods=["POST"])
def api_mid1_generate(ticker):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    source = body.get("source", "sample")
    period = body.get("period")
    try:
        store, check = _mid1_store(ticker, source)
        if not isinstance(period, str) or period not in store.periods(ticker.upper(), "Revenue"):
            return jsonify({"error": f"Unsupported reporting period: {period}"}), 422
        report_text, mode = generate_mid1_report(
            store, ticker.upper(), period, use_llm=body.get("use_llm") is True
        )
        verification = verify_report(report_text, store, ticker.upper())
    except (ValueError, RuntimeError, OSError, requests.RequestException) as error:
        return _mid1_store_error(error)

    company_name = _MID1_COMPANIES.get(ticker.upper(), ticker.upper())
    return jsonify({
        "ticker": ticker.upper(),
        "period": period,
        "source": source,
        "generation_mode": mode,
        "report_text": report_text,
        "verification": verification.model_dump(mode="json"),
        "decision": decision_verdict(verification, company_name),
        "checks": check,
    })


@app.route("/api/mid1/companies/<ticker>/verify", methods=["POST"])
def api_mid1_verify(ticker):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON request body is required."}), 400
    report_text = body.get("report_text")
    if not isinstance(report_text, str) or not report_text.strip():
        return jsonify({"error": "Report text must be a non-empty string."}), 400

    try:
        store, _ = _mid1_store(ticker, body.get("source", "sample"))
        verification = verify_report(report_text, store, ticker.upper())
    except (ValueError, RuntimeError, OSError, requests.RequestException) as error:
        return _mid1_store_error(error)
    company_name = _MID1_COMPANIES.get(ticker.upper(), ticker.upper())
    return jsonify({
        "verification": verification.model_dump(mode="json"),
        "decision": decision_verdict(verification, company_name),
    })


@app.route("/api/mid1/companies/<ticker>/demo-error", methods=["POST"])
def api_mid1_demo_error(ticker):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON request body is required."}), 400
    report_text = body.get("report_text")
    action = body.get("action")
    if not isinstance(report_text, str) or not report_text.strip():
        return jsonify({"error": "Generate a report before injecting a demo error."}), 400

    try:
        store, _ = _mid1_store(ticker, body.get("source", "sample"))
    except (ValueError, RuntimeError, OSError, requests.RequestException) as error:
        return _mid1_store_error(error)

    if action == "numeric":
        edited = demo_tools.inject_numeric_error(report_text, "RevenueGrowth", "18.0%")
    elif action == "temporal":
        edited = demo_tools.inject_temporal_error(report_text, store, ticker.upper())
    else:
        return jsonify({"error": f"Unsupported demo error: {action}"}), 400
    if edited == report_text:
        return jsonify({"error": "This report has no compatible claim to alter."}), 422
    return jsonify({"report_text": edited})


def _mid2_request_args() -> tuple[str | None, str | None]:
    return (request.args.get("company") or request.args.get("ticker"),
            request.args.get("period"))


def _request_error_status(error: Exception) -> int:
    """400 for a malformed request, 422 for a well-formed but unsupported company-year."""
    text = str(error)
    return 400 if text.startswith("Invalid") or "is required" in text else 422


@app.route("/api/mid2/status")
def api_mid2_status():
    company, period = _mid2_request_args()
    try:
        ticker, period_u = mid2_web.normalise_request(company, period)
    except mid2_web.BundleRequestError as error:
        return jsonify({"error": str(error)}), 400
    entry = mid2_web.registry_entry(ticker, period_u)
    legacy = mid2_web.is_legacy(ticker, period_u)
    return jsonify({
        "company_id": ticker,
        "period": period_u,
        "available": mid2_web.available(ticker, period_u),
        "missing": mid2_web.missing_files(ticker, period_u),
        "report_type": "reference_report" if legacy else "company_report",
        "eligible": bool(entry and entry.get("eligible")),
        "tier": (entry or {}).get("tier"),
        # Periods covered by this one report (current + comparative column), kept distinct
        # from the company's eligible report-years.
        "supported_periods": sorted((entry or {}).get("periods_in_report") or []),
        "eligible_report_years": [
            y["period"] for c in mid2_web.eligible_companies()["companies"]
            if c["ticker"] == ticker for y in reversed(c["years"])
        ],
        "completeness": (entry or {}).get("completeness"),
        "history": (entry or {}).get("history"),
        "temporal_verification": (entry or {}).get("temporal_verification"),
        "generation_status": "pre_generated_on_disk" if legacy else "on_demand",
        "live_generation": not legacy,
    })


@app.route("/api/mid2/bundle")
def api_mid2_bundle():
    company, period = _mid2_request_args()
    try:
        return jsonify(mid2_web.load_bundle(company, period))
    except mid2_web.BundleRequestError as error:
        return jsonify({"error": str(error)}), _request_error_status(error)
    except mid2_web.BundleNotGenerated as error:
        ticker, period_u = mid2_web.normalise_request(company, period)
        return jsonify({
            "error": str(error),
            "not_generated": True,
            "company": ticker,
            "period": period_u,
            "missing": mid2_web.missing_files(ticker, period_u),
        }), 404
    except mid2_web.BundleMismatch as error:
        return jsonify({"error": f"Bundle integrity check failed: {error}"}), 409
    except (OSError, json.JSONDecodeError) as error:
        return jsonify({"error": str(error)}), 500


@app.route("/api/mid2/report-view")
def api_mid2_report_view():
    """Structured analyst report (sections A–I) for one company-year; read-only, no network."""
    import report_view  # noqa: WPS433 - local module, imported lazily

    company, period = _mid2_request_args()
    try:
        bundle = mid2_web.load_bundle(company, period)
    except mid2_web.BundleRequestError as error:
        return jsonify({"error": str(error)}), _request_error_status(error)
    except mid2_web.BundleNotGenerated as error:
        return jsonify({"error": str(error), "not_generated": True}), 404
    except mid2_web.BundleMismatch as error:
        return jsonify({"error": f"Bundle integrity check failed: {error}"}), 409
    except (OSError, json.JSONDecodeError) as error:
        return jsonify({"error": str(error)}), 500
    company_id = (bundle.get("company") or {}).get("ticker")
    period_id = (bundle.get("company") or {}).get("period")
    return jsonify(report_view.build(bundle, report_view.causes_for(company_id, period_id)))


@app.route("/api/mid2/independent-coverage")
def api_mid2_independent_coverage():
    """Cross-company independent-source coverage (SBP FSA + PSX), stored snapshots only."""
    refresh = (request.args.get("refresh") or "").lower() in {"1", "true", "yes"}
    try:
        return jsonify(mid2_web.independent_source_coverage(refresh=refresh))
    except Exception as error:  # noqa: BLE001 - surface the failure; never invent coverage
        return jsonify({"error": f"Independent-source coverage failed: {error}"}), 500


@app.route("/api/companies/eligible")
def api_companies_eligible():
    """Company / year dropdown data from the Stage B eligibility registry."""
    return jsonify(mid2_web.eligible_companies())


def _request_use_llm(body: dict) -> bool:
    """Interpret the Mid-2 writer-mode flag. Defaults to True when Groq is configured."""
    if "use_llm" in body:
        return body.get("use_llm") is True
    try:
        from report_generation.llm_client import llm_available as groq_ready
    except ImportError:
        try:
            import sys
            from pathlib import Path
            rg = Path(__file__).resolve().parent / "FinSight Final iteration" / "report_generation"
            if str(rg) not in sys.path:
                sys.path.insert(0, str(rg))
            from llm_client import llm_available as groq_ready
        except ImportError:
            return False
    return bool(groq_ready())


@app.route("/api/mid2/writer-status")
def api_mid2_writer_status():
    """Safe Groq / template writer availability for the Mid-2 UI (no secrets)."""
    try:
        import sys
        from pathlib import Path
        rg = Path(__file__).resolve().parent / "FinSight Final iteration" / "report_generation"
        if str(rg) not in sys.path:
            sys.path.insert(0, str(rg))
        from llm_client import describe_availability
        return jsonify(describe_availability())
    except Exception as error:  # noqa: BLE001 - UI should still get a safe fallback status
        return jsonify({
            "provider": "groq",
            "llm_available": False,
            "package_installed": False,
            "api_key_configured": False,
            "model": None,
            "default_writer": "template",
            "error": type(error).__name__,
        })


@app.route("/api/reports/generate", methods=["POST"])
def api_reports_generate():
    """Run the Mid-2 pipeline for one eligible company-year, then return its bundle."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON body with company and period is required."}), 400
    company, period = body.get("company"), body.get("period")
    if not isinstance(company, str) or not isinstance(period, str):
        return jsonify({"error": "company and period must be strings."}), 400
    use_llm = _request_use_llm(body)
    try:
        job = report_jobs.generate(company, period, use_llm=use_llm)
        bundle = mid2_web.load_bundle(company, period)
    except mid2_web.BundleRequestError as error:
        return jsonify({"error": str(error)}), _request_error_status(error)
    except report_jobs.GenerationBusy as error:
        return jsonify({"error": str(error), "job": error.job}), 409
    except report_jobs.GenerationTimeout as error:
        return jsonify({"error": str(error), "output_tail": error.output_tail}), 504
    except report_jobs.GenerationFailed as error:
        return jsonify({
            "error": str(error), "exit_code": error.exit_code, "output_tail": error.output_tail,
        }), 500
    except mid2_web.BundleMismatch as error:
        return jsonify({"error": f"Bundle integrity check failed: {error}"}), 409
    return jsonify({"job": job, "bundle": bundle})


@app.route("/api/reports/jobs", methods=["POST"])
def api_reports_jobs_create():
    """Queue Mid-2 report generation in the background; returns the job id at once (202)."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON body with company and period is required."}), 400
    company, period = body.get("company"), body.get("period")
    if not isinstance(company, str) or not isinstance(period, str):
        return jsonify({"error": "company and period must be strings."}), 400
    use_llm = _request_use_llm(body)
    try:
        job = report_jobs.submit(company, period, use_llm=use_llm)
    except mid2_web.BundleRequestError as error:
        return jsonify({"error": str(error)}), _request_error_status(error)
    except report_jobs.GenerationBusy as error:
        return jsonify({"error": str(error), "job": error.job}), 409
    return jsonify({"job": job, "status_url": f"/api/reports/jobs/{job['job_id']}"}), 202


@app.route("/api/reports/jobs/<job_id>")
def api_reports_jobs_status(job_id):
    """State, progress and result (or error) of one report-generation job."""
    job = report_jobs.get(job_id)
    if job is None:
        return jsonify({"error": f"Unknown report job: {job_id}"}), 404
    return jsonify({"job": job})


@app.route("/api/evidence/pdf")
def api_evidence_pdf():
    """Serve an evidence PDF cited by the registry (allow-listed, read-only, inline)."""
    relpath, data = mid2_web.read_evidence_pdf(request.args.get("path") or "")
    if relpath is None:
        return jsonify({"error": "Invalid evidence path."}), 400
    if relpath not in mid2_web.pdf_allowlist():
        return jsonify({"error": "This PDF is not cited as evidence."}), 403
    if data is None:
        return jsonify({
            "error": "Evidence PDF is not available on this machine "
                     "(neither data/raw nor data.zip holds it).",
        }), 404
    filename = relpath.rsplit("/", 1)[-1]
    return Response(data, mimetype="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{filename}"',
        "X-Content-Type-Options": "nosniff",
    })


@app.route("/api/mid2/samples")
def api_mid2_samples():
    return jsonify({"samples": mid2_actions.list_sample_pdfs()})


@app.route("/api/mid2/audit", methods=["POST"])
def api_mid2_audit():
    """Upload / sample / demo external PDF audit against Mid-2 evidence."""
    try:
        if request.content_type and "multipart/form-data" in (request.content_type or ""):
            uploaded = request.files.get("file")
            entity_hint = request.form.get("entity") or None
            period_hint = request.form.get("period") or None
            sample_name = request.form.get("sample") or None
            demo_raw = (request.form.get("demo") or "").strip().lower()
            demo_narrative = demo_raw in {"1", "true", "yes", "demo"}

            file_bytes = None
            filename = None
            if uploaded and uploaded.filename:
                file_bytes = uploaded.read()
                filename = uploaded.filename

            result = mid2_actions.run_external_audit(
                file_bytes=file_bytes,
                filename=filename,
                sample_name=sample_name,
                demo_narrative=demo_narrative,
                entity_hint=entity_hint,
                period_hint=period_hint,
                save=True,
            )
        else:
            body = request.get_json(silent=True)
            if not isinstance(body, dict):
                return jsonify({"error": "Send multipart form data or a JSON body."}), 400
            result = mid2_actions.run_external_audit(
                sample_name=body.get("sample"),
                demo_narrative=bool(body.get("demo")),
                entity_hint=body.get("entity"),
                period_hint=body.get("period"),
                save=True,
            )
    except Exception as error:  # noqa: BLE001 — surface pipeline failures to the UI
        return jsonify({"ok": False, "error": str(error), "stage": "pipeline"}), 500

    status = 200 if result.get("ok") else 422
    return jsonify(result), status


@app.route("/api/mid2/demo-error", methods=["POST"])
def api_mid2_demo_error():
    """Inject a numeric or temporal error and re-verify Mid-2 claims live."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON request body is required."}), 400
    action = body.get("action")
    company = body.get("company") if isinstance(body.get("company"), str) else None
    period = body.get("period") if isinstance(body.get("period"), str) else None
    try:
        return jsonify(mid2_actions.run_demo_error(
            action if isinstance(action, str) else "", company, period
        ))
    except ValueError as error:  # includes BundleRequestError
        return jsonify({"error": str(error)}), 422
    except FileNotFoundError as error:  # includes BundleNotGenerated
        return jsonify({"error": str(error)}), 404
    except Exception as error:  # noqa: BLE001
        return jsonify({"error": str(error)}), 500


if __name__ == "__main__":
    # Phase 4.1 M5 — refuse silent bind over a stale listener when possible.
    from ccai.flask_port import can_bind, port_holder_hint  # noqa: E402

    _host = os.environ.get("FINSIGHT_FLASK_HOST", "127.0.0.1").strip() or "127.0.0.1"
    _port = int(os.environ.get("FINSIGHT_FLASK_PORT", "5000"))
    _hint = port_holder_hint(_host, _port)
    if _hint and not can_bind(_host, _port):
        raise SystemExit(
            _hint
            + f"\nExample: set FINSIGHT_FLASK_PORT=5001 then open http://{_host}:5001/ccai"
        )
    print(f"FinSight Flask listening on http://{_host}:{_port}/  (CCAI at /ccai)")
    app.run(host=_host, debug=False, use_reloader=False, port=_port)
