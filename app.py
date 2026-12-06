"""
FinScribe POC — backend.

Run with:  python app.py
Then open: http://127.0.0.1:5000

This process wires the pipeline end to end:

  company data --> finance_engine (ground truth)
                --> report_generator (report text)
                --> claim_extractor (structured claims from that text)
                --> verification_engine (claims checked vs ground truth)
                --> temporal_checker (period/news consistency)
                --> trust_score (single reliability number + breakdown)

Nothing here is a mockup of the pipeline — every step actually runs.
The one deliberately simulated piece (documented in report_generator.py)
is controlled ~8% revenue inflation in template report mode,
so the verification step has something concrete to catch on every run.

POC report generation is template-based (not a live LLM writer).
Optional Mid-1 LLM / SEC ingest use process env vars (see README);
those keys are never required for the POC path.
"""

import json
import os

try:
    from dotenv import load_dotenv

    # Load root .env if present — does not override already-exported vars.
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    # python-dotenv is optional; shell-exported env vars still work.
    pass

import requests
from flask import Flask, jsonify, request, render_template

from data.sample_data import list_companies, get_company
from finance_engine import compute_all_metrics
from report_generator import generate_report
from claim_extractor import extract_claims
from verification_engine import verify_all
from temporal_checker import check_temporal_consistency
from trust_score import compute_trust_score
from finsight_mid1part.src import demo_tools, finqa, ingest, llm
from finsight_mid1part.src.pipeline import build_store
from finsight_mid1part.src.verify import decision_verdict, verify_report
from finsight_mid1part.src.writer import generate_report as generate_mid1_report
import mid2_actions
import mid2_web

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32 MB PDF uploads

_CACHE = {}  # company_id -> last generated result, for GET /api/report/<id>
_MID1_STORES = {}
_MID1_COMPANIES = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "GOOGL": "Alphabet Inc.",
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/mid1")
def mid1():
    return render_template("mid1.html")


@app.route("/mid2")
def mid2():
    """FinSight Final iteration (Systems Limited) — separate page from Mid-1."""
    return render_template("mid2.html")


@app.route("/api/companies")
def api_companies():
    return jsonify(list_companies())


@app.route("/api/companies/<company_id>/data")
def api_company_data(company_id):
    company = get_company(company_id)
    if not company:
        return jsonify({"error": "unknown company"}), 404
    metrics = compute_all_metrics(company)
    return jsonify({
        "company": {k: v for k, v in company.items() if k != "statements"},
        "metrics": metrics,
    })


@app.route("/api/companies/<company_id>/generate", methods=["POST"])
def api_generate(company_id):
    company = get_company(company_id)
    if not company:
        return jsonify({"error": "unknown company"}), 404

    latest_period = company["latest_period"]
    metrics = compute_all_metrics(company)

    report_text, mode, injected_errors = generate_report(company, metrics, latest_period)

    extracted = extract_claims(report_text)
    numeric_results, evaluative_results = verify_all(extracted, company, metrics, latest_period)
    temporal_flags = check_temporal_consistency(extracted["numeric_claims"], company, latest_period)
    score = compute_trust_score(numeric_results, evaluative_results, temporal_flags)

    result = {
        "company": {k: v for k, v in company.items() if k not in ("statements",)},
        "report_text": report_text,
        "generation_mode": mode,
        "latest_period": latest_period,
        "numeric_claims": numeric_results,
        "evaluative_claims": evaluative_results,
        "temporal_flags": temporal_flags,
        "trust_score": score,
        "_debug_injected_errors": injected_errors,  # shown separately in UI, for the demo/audit trail only
    }
    _CACHE[company_id] = result
    return jsonify(result)


@app.route("/api/companies/<company_id>/report", methods=["GET"])
def api_last_report(company_id):
    if company_id not in _CACHE:
        return jsonify({"error": "no report generated yet"}), 404
    return jsonify(_CACHE[company_id])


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
    app.run(host="127.0.0.1", debug=False, use_reloader=False, port=5000)
