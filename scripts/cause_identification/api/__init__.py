"""Cause Identification Phase 7 read-only Flask API (independent of CCAI)."""

from __future__ import annotations

from flask import Blueprint

from .routes import register_routes


def create_causes_blueprint() -> Blueprint:
    bp = Blueprint("causes", __name__, url_prefix="/api/causes")
    register_routes(bp)
    return bp
