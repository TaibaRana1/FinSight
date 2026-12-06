"""Simulated RBAC for CCAI APIs — mirrors Enterprise claimed-role convention."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import Request

VALID_ROLES = frozenset({"admin", "analyst", "auditor"})

# CCAI is research exploration — all three demo roles may read.
CCAI_VIEW_ROLES = frozenset({"admin", "analyst", "auditor"})


@dataclass(frozen=True)
class AuthResult:
    ok: bool
    role: str | None = None
    status: int = 200
    error_code: str | None = None
    error_message: str | None = None


def extract_role(req: Request) -> str | None:
    """Claimed role from query (?role=) or X-FinSight-Role header."""
    raw = req.args.get("role")
    if raw is None or str(raw).strip() == "":
        raw = req.headers.get("X-FinSight-Role")
    if raw is None:
        return None
    return str(raw).strip().lower()


def require_ccai_view(req: Request) -> AuthResult:
    role = extract_role(req)
    if role is None:
        return AuthResult(
            ok=False,
            status=400,
            error_code="ROLE_REQUIRED",
            error_message="Claimed role is required (admin|analyst|auditor).",
        )
    if role not in VALID_ROLES:
        return AuthResult(
            ok=False,
            status=400,
            error_code="INVALID_ROLE",
            error_message="Invalid role (expected admin|analyst|auditor).",
        )
    if role not in CCAI_VIEW_ROLES:
        return AuthResult(
            ok=False,
            status=403,
            error_code="FORBIDDEN",
            error_message="Role is not permitted to view CCAI research.",
            role=role,
        )
    return AuthResult(ok=True, role=role)


def auth_meta(role: str | None) -> dict[str, Any]:
    return {
        "auth_model": "simulated_client_selected_role",
        "role": role,
        "note": (
            "Role is a claimed demo string (Enterprise convention), "
            "not a verified login identity."
        ),
    }
