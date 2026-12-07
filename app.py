"""
FinSight Flask platform — one app, one design system:
Report Generation, Report Verification, Fraud Detection, CCAI, and
Cause Identification UIs.

Run with:  python app.py
Then open: http://127.0.0.1:5000/  (lands on the FinSight cover page)

  /        → Cover page (FinSight wordmark + project description)
  /mid1    → Report Generation UI (Phase 1)
  /mid2    → Report Verification UI (Phase 2)
  /fraud   → Fraud Detection (Phase 3 — dual-pipeline, multi-agent; same
             engines as the Enterprise design, ported to Python)
  /ccai    → Cross-Company Anomaly Intelligence research SPA
  /api/ccai/* → CCAI read-only APIs (Phase 3)
  /causes  → Automatic Identification of Anomaly Causes (Phase 7)
  /api/causes/* → Cause Identification read-only APIs (Phase 7)
  /dossier → Unified Financial Intelligence Dossier (Trust / Causes / CCAI when available)
  /api/dossier/* → Intelligence Kernel dossier + report projection APIs
  /api/ccai/* → CCAI read-only APIs
  /causes  → Automatic Identification of Anomaly Causes SPA
  /api/causes/* → Cause Identification read-only APIs
  /api/fraud/* → Fraud Detection APIs (analyze, scan-docs, audit, history)

Optional Report Generation LLM / SEC ingest use process env vars (see
DEPLOYMENT.md / README); those keys are never required for template
viewing.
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
    """Default landing: Report Verification (Mid-2), served directly at /.

    The workspaces live at /mid1, /mid2, /fraud, /ccai and /causes. Rendering
    Mid-2 directly at / keeps the preview gateway (which requires HTTP 200 at
    /) happy without a redirect. UI routing only — no backend logic here.
    """
    return render_template("mid2.html")


@app.route("/mid1")
def mid1():
    return render_template("mid1.html")


@app.route("/mid2")
def mid2():
    """Report Verification (Phase 2) — separate page from Report Generation."""
    return render_template("mid2.html")


@app.route("/fraud")
@app.route("/fraud/")
def fraud_index():
    """Fraud Detection console (port of the Enterprise UI, no Node.js)."""
    return render_template("fraud.html")


@app.route("/fraud/<path:subpath>")
def fraud_spa(subpath):
    """Client-side sub-tab deep links under /fraud/* (e.g. /fraud/agents)."""
    return render_template("fraud.html")


def _ccai_page():
    """CCAI Phase 4 SPA shell — same origin as /api/ccai (no hardcoded API host)."""
    return render_template(
        "ccai/app.html",
        api_base="",  # same-origin relative /api/ccai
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
    return render_template(
        "causes/app.html",
        api_base="",  # same-origin relative /api/causes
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
    """Unified Financial Intelligence Dossier (Milestone 4–6)."""
    return render_template(
        "dossier/app.html",
        enterprise_origin=_enterprise_origin(),
    )


def _mid1_store(ticker, source):
    if not isinstance(ticker, str) or not isinstance(source, str):
        raise ValueError("Company and data source must be strings.")
    ticker = ticker.upper()
    source = source.lower()
    if ticker not in _MID1_COMPANIES:
        raise ValueError(f"Unsupported company: {ticker}")
    if source not in ("sample", "sec", "finqa"):
        raise ValueError(f"Unsupported data source: {source}")
    if source == "finqa" and ticker not in set(finqa.list_finqa_companies()):
        raise ValueError(f"No FinQA tables available for {ticker}")

    key = (ticker, source)
    if key not in _MID1_STORES:
        _MID1_STORES[key] = build_store(ticker, source, save=False)
    return _MID1_STORES[key]


def _mid1_store_error(error):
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
