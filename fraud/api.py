"""Flask blueprint for the Fraud Detection module (replaces the Next.js APIs).

Routes (all same-origin, under /api/fraud):
  POST /api/fraud/analyze     -> full dual-pipeline AnalysisResult
  POST /api/fraud/scan-docs   -> optional heuristic document scan (never affects risk)
  GET  /api/fraud/audit       -> security snapshot (RBAC, encryption, audit chain)
  POST /api/fraud/audit       -> record an audit-trail event
  GET  /api/fraud/history     -> in-memory analysis history for Smart Audit
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from . import data as D
from . import engine as E
from . import security as S


def create_fraud_blueprint():
    bp = Blueprint("fraud", __name__)

    def _role_of(payload):
        """Return a valid demo role, or None — never silently escalate to admin."""
        role = (payload or {}).get("role")
        return role if role in D.ROLES else None

    # ------------------------------------------------------------------ analyze
    @bp.route("/api/fraud/analyze", methods=["POST"])
    def analyze():
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "A JSON request body is required."}), 400

        if body.get("graphSource") == "ledger" or "transactions" in body:
            return jsonify({
                "ok": False,
                "error": "Uploaded-ledger analysis has been removed. Use the built-in demo corpus.",
            }), 410
        if body.get("graphSource", "planted") != "planted":
            return jsonify({"ok": False, "error": "Unsupported fraud-analysis source."}), 400

        role = _role_of(body)
        if not role:
            return jsonify({
                "ok": False,
                "error": "A valid role is required (admin|analyst|auditor).",
            }), 400
        ok, value, error = S.require_permission(role, "run_analysis")
        if not ok:
            return jsonify({"ok": False, "error": error}), value

        report_type = body.get("reportType") or "10-K"
        if report_type not in D.REPORT_CONFIG:
            return jsonify({"ok": False, "error": f"Unsupported report type: {report_type}"}), 400

        graph_source = "ledger" if body.get("graphSource") == "ledger" else "planted"
        if graph_source == "ledger":
            limit_err = E.ledger_payload_limit_error(body.get("transactions"), body.get("docs"))
            if limit_err:
                return jsonify({"ok": False, "error": limit_err}), 413
        try:
            result = E.run_analysis(
                report_type, role, "planted",
                docs=body.get("docs"),
            )
        except E.LedgerUploadRequiredError as error:
            return jsonify({"ok": False, "idle": True, "error": str(error)}), 400
        except Exception as error:  # noqa: BLE001 — surface engine failures honestly
            return jsonify({"ok": False, "error": f"Analysis failed: {error}"}), 500

        # Surface the engine's honest persistence status (in-memory, not durable DB).
        return jsonify({
            "ok": True,
            "result": result,
            "historyPersisted": result.get("historyPersisted") or {
                "ok": True,
                "storage": "in_memory_process",
                "durable": False,
            },
        })

    # ---------------------------------------------------------------- scan-docs
    @bp.route("/api/fraud/scan-docs", methods=["POST"])
    def scan_docs():
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "A JSON request body is required."}), 400
        if body.get("graphSource") == "ledger":
            return jsonify({
                "ok": False,
                "error": "Uploaded-ledger document scanning has been removed.",
            }), 410
        if body.get("graphSource", "planted") != "planted":
            return jsonify({"ok": False, "error": "Unsupported document source."}), 400
        role = _role_of(body)
        if not role:
            return jsonify({"ok": False, "error": "A valid role is required (admin|analyst|auditor)."}), 400

        graph_source = "ledger" if body.get("graphSource") == "ledger" else "planted"
        if graph_source == "ledger":
            limit_err = E.ledger_payload_limit_error(None, body.get("docs"))
            if limit_err:
                return jsonify({"ok": False, "error": limit_err}), 413
        _, docs = E.resolve_document_corpus(graph_source, body.get("docs"))
        if not docs:
            return jsonify({
                "ok": True, "analyses": [], "modelLabel": "Deterministic regex cue detector (not AI-generated)",
                "source": "no_documents", "affectsRiskScore": False,
                "documentSource": "planted", "documentCount": 0,
                "message": "No documents available for this corpus — nothing was scanned.",
            })
        analyses = S.run_heuristic_scan(docs)
        cue_count = sum(len(a["cues"]) for a in analyses)
        return jsonify({
            "ok": True, "analyses": analyses,
            "modelLabel": "Deterministic regex cue detector (not AI-generated)",
            "source": "heuristic", "affectsRiskScore": False,
            "documentSource": "planted", "documentCount": len(docs),
            "message": f"Rule-based scan complete: {cue_count} cue(s) across {len(docs)} document(s). This scan never affects the risk score.",
        })

    # -------------------------------------------------------------------- audit
    @bp.route("/api/fraud/audit", methods=["GET"])
    def audit_snapshot():
        role = S.parse_role(request.args.get("role"))
        if not role:
            return jsonify({
                "ok": False,
                "error": "A valid role is required (admin|analyst|auditor).",
            }), 400
        snapshot = S.security_snapshot(role)
        can_view = D.can(role, "view_audit_trail")
        return jsonify({
            "ok": True,
            "auditTrail": S.get_audit_trail(role) if can_view else [],
            "auditTrailDenied": not can_view,
            "roleModel": "simulated",
            **snapshot,
        })

    @bp.route("/api/fraud/audit", methods=["POST"])
    def audit_event():
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "A JSON request body is required."}), 400
        role = _role_of(body)
        if not role:
            return jsonify({"ok": False, "error": "A valid role is required (admin|analyst|auditor)."}), 400
        action = body.get("action") or "SESSION_EVENT"
        allowed_actions = {"ROLE_SWITCH", "REVIEW_PACKAGE", "SESSION_EVENT"}
        if action not in allowed_actions:
            return jsonify({"ok": False, "error": f"Unsupported audit action: {action}"}), 400
        event = S.record_event({
            "actor": body.get("actor") or "web.session",
            "role": role,
            "action": action,
            "target": body.get("target") or "",
            "meta": body.get("meta"),
        })
        chain = S.verify_chain()
        return jsonify({"ok": True, "event": event, "chain": chain})

    # ------------------------------------------------------------------ history
    @bp.route("/api/fraud/history")
    def history():
        role = S.parse_role(request.args.get("role"))
        if not role:
            return jsonify({
                "ok": False,
                "error": "A valid role is required (admin|analyst|auditor).",
            }), 400
        if not D.can(role, "view_analysis_history"):
            return jsonify({"ok": False, "error": "Role cannot view analysis history."}), 403
        graph_source = request.args.get("graphSource") or None
        records = E.analysis_history_view(graph_source if graph_source in ("planted", "ledger") else None)
        trend = [{"period": r["period"], "value": r["riskTotal"], "runId": r["runId"]} for r in records]
        comparison = None
        if len(trend) >= 2:
            prev, latest = trend[-2], trend[-1]
            delta = round((latest["value"] - prev["value"]) / prev["value"] * 100, 1) if prev["value"] else 0
            comparison = {"text": f"previous {prev['value']} ({prev['runId']}) → latest {latest['value']} ({latest['runId']}) · Δ% {delta:+}"}
        return jsonify({
            "ok": True, "mode": graph_source or "all",
            "storage": "in_memory_process",
            "note": "History is stored in server process memory for this demo — it resets when the Flask server restarts.",
            "records": records, "riskTrend": trend, "comparison": comparison,
        })

    return bp
