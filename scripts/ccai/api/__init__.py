"""CCAI Phase 3 read-only Flask API blueprint."""

from __future__ import annotations

from flask import Blueprint

from .routes import register_routes


def create_ccai_blueprint() -> Blueprint:
    bp = Blueprint("ccai", __name__, url_prefix="/api/ccai")
    register_routes(bp)
    return bp
