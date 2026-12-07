from __future__ import annotations

from flask import Blueprint

from .routes import register_routes


def create_dossier_blueprint() -> Blueprint:
    bp = Blueprint("dossier_api", __name__, url_prefix="/api/dossier")
    register_routes(bp)
    return bp
