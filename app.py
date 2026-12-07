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
  /mid2     → SYS Reference Report and Verification
  /fraud    → Fraud Investigation
  /ccai     → Cross-Company Anomaly Intelligence
  /causes   → Anomaly Cause Identification

Optional Report Generation LLM / SEC ingest use environment variables.
"""

import json
import os
import sys

try:
    from dotenv import load_dotenv

    # Load root .env if present — does not override already-exported vars.
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    # python-dotenv is optional; shell-exported env vars still work.
    pass

import requests
from flask import Flask, jsonify, request, render_template

from finsight_mid1part.src import demo_tools, finqa, ingest, llm
from finsight_mid1part.src.pipeline import build_store
from finsight_mid1part.src.verify import decision_verdict, verify_report
from finsight_mid1part.src.writer import generate_report as generate_mid1_report
import mid2_actions
import mid2_web

# CCAI Phase 3 read-only APIs (scripts/ccai) — separate intelligence lane.
_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts")
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from ccai.api import create_ccai_blueprint  # noqa: E402
from cause_identification.api import create_causes_blueprint  # noqa: E402
from platform_kernel.api import create_dossier_blueprint  # noqa: E402
from fraud.api import create_fraud_blueprint  # noqa: E402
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


@app.route("/mid2")
def mid2():
    """SYS evidence-grounded reference report."""
    requested_company = request.args.get("company") or request.args.get("ticker")
    requested_period = request.args.get("period")
    return render_template(
        "mid2.html",
        enterprise_origin=_enterprise_origin(),
        mid2_context=mid2_coverage(requested_company, requested_period),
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
    return render_template(
        "dossier/app.html",
        enterprise_origin=_enterprise_origin(),
        nav_context=build_context(requested_company, requested_period),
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


@app.route("/api/mid2/status")
def api_mid2_status():
    return jsonify({
        "available": mid2_web.available(),
        "missing": mid2_web.missing_files(),
        "report_type": "reference_report",
        "company_id": "SYS",
        "supported_periods": ["FY2024", "FY2025"],
        "generation_status": "pre_generated_on_disk",
        "live_generation": False,
    })


@app.route("/api/mid2/bundle")
def api_mid2_bundle():
    if not mid2_web.available():
        return jsonify({
            "error": "Mid-2 outputs missing: " + ", ".join(mid2_web.missing_files()),
            "missing": mid2_web.missing_files(),
        }), 404
    try:
        return jsonify(mid2_web.load_bundle())
    except (OSError, json.JSONDecodeError, FileNotFoundError) as error:
        return jsonify({"error": str(error)}), 500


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
    try:
        return jsonify(mid2_actions.run_demo_error(action if isinstance(action, str) else ""))
    except ValueError as error:
        return jsonify({"error": str(error)}), 422
    except FileNotFoundError as error:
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
