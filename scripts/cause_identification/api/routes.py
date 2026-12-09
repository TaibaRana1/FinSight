"""Cause Identification Phase 7 API routes (presentation + live investigation)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from cause_identification.api.auth import require_view
from cause_identification.phase7.cause_investigation_service import investigate
from cause_identification.phase7.presentation_data_service import get_service


def register_routes(bp: Blueprint) -> None:
    @bp.get("/health")
    def health():
        # Health is open so the SPA can probe before role selection settles.
        try:
            payload = get_service().health()
            return jsonify(payload), 200
        except Exception as exc:  # noqa: BLE001 — surface load errors to UI
            return (
                jsonify({"ok": False, "error_code": "LOAD_ERROR", "error_message": str(exc)}),
                500,
            )

    @bp.get("/coverage")
    def coverage():
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        return jsonify(get_service().coverage()), 200

    @bp.get("/companies")
    def companies():
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        return jsonify({"companies": get_service().list_companies()}), 200

    @bp.get("/companies/<ticker>")
    def company_detail(ticker: str):
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        row = get_service().company_overview(ticker)
        if row is None:
            return (
                jsonify(
                    {
                        "error_code": "NOT_FOUND",
                        "error_message": f"Unknown Tier A ticker: {ticker}",
                    }
                ),
                404,
            )
        return jsonify(row), 200

    @bp.get("/anomalies")
    def anomalies():
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        year = request.args.get("financial_year") or request.args.get("year")
        rows = get_service().list_anomalies(
            ticker=request.args.get("ticker") or None,
            financial_year=int(year) if year else None,
            metric=request.args.get("metric") or None,
            classification=request.args.get("classification") or None,
            impact_category=request.args.get("impact_category") or None,
        )
        return jsonify({"count": len(rows), "anomalies": rows}), 200

    @bp.get("/anomalies/<path:explanation_id>")
    def anomaly_detail(explanation_id: str):
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        detail = get_service().anomaly_detail(explanation_id)
        if detail is None:
            return (
                jsonify(
                    {
                        "error_code": "NOT_FOUND",
                        "error_message": "Anomaly / explanation not found",
                    }
                ),
                404,
            )
        # Contamination guard: optional ticker query must match
        want = request.args.get("ticker")
        if want and detail["anomaly"]["ticker"].upper() != want.upper():
            return (
                jsonify(
                    {
                        "error_code": "COMPANY_MISMATCH",
                        "error_message": "Requested ticker does not match anomaly company",
                    }
                ),
                400,
            )
        return jsonify(detail), 200

    @bp.get("/investigate/<path:explanation_id>")
    def anomaly_investigate(explanation_id: str):
        """Evidence-grounded cause investigation for a selected Temporal anomaly.

        Separate path prefix avoids Flask ``<path:>`` swallowing ``…/investigate``.
        """
        auth = require_view(request)
        if not auth.ok:
            return _auth_error(auth)
        use_llm = str(request.args.get("use_llm") or "1").lower() not in {
            "0",
            "false",
            "no",
        }
        payload = investigate(
            explanation_id,
            use_llm=use_llm,
            ticker=request.args.get("ticker") or None,
        )
        if payload is None:
            return (
                jsonify(
                    {
                        "error_code": "NOT_FOUND",
                        "error_message": "Anomaly / explanation not found",
                    }
                ),
                404,
            )
        return jsonify(payload), 200


def _auth_error(auth) -> tuple:
    return (
        jsonify(
            {
                "error_code": auth.error_code,
                "error_message": auth.error_message,
            }
        ),
        auth.status,
    )
