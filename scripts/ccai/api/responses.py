"""Consistent CCAI API response helpers."""

from __future__ import annotations

from typing import Any

from flask import jsonify


def success(
    data: Any,
    *,
    meta: dict[str, Any] | None = None,
    status: int = 200,
):
    body: dict[str, Any] = {"success": True, "data": data}
    if meta is not None:
        body["meta"] = meta
    return jsonify(body), status


def error(
    code: str,
    message: str,
    *,
    status: int = 400,
    details: dict[str, Any] | None = None,
):
    err: dict[str, Any] = {"code": code, "message": message}
    if details:
        err["details"] = details
    return jsonify({"success": False, "error": err}), status


RESEARCH_LIMITATIONS = [
    {
        "id": "no_labelled_fraud_ground_truth",
        "message": "No labelled fraud/non-fraud PSX dataset; precision/recall are not reported.",
    },
    {
        "id": "investigative_signal_not_fraud",
        "message": "Findings are investigative anomaly signals, not confirmed fraud.",
    },
    {
        "id": "small_peer_groups",
        "message": "Small peer groups elevate false-positive risk.",
    },
    {
        "id": "reporting_basis_comparability",
        "message": "Reporting-basis harmonization can mix separate vs unconsolidated labels.",
    },
    {
        "id": "r5_capex_proxy",
        "message": "Cross-statement R5 uses a CapEx–total-assets proxy, not a PPE roll-forward.",
    },
    {
        "id": "severity_not_fraud_probability",
        "message": "Severity heuristics are not calibrated fraud probabilities.",
    },
    {
        "id": "evidence_not_visual_pdf_audit",
        "message": "Evidence page checks are not equivalent to visual PDF auditing.",
    },
    {
        "id": "phase17_experimental_only",
        "message": "Phase 17 findings are experimental overlays, not canonical gate rewrites.",
    },
]
