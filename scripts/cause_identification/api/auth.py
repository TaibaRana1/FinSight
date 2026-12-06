"""Simulated RBAC for Cause Identification APIs — same claim pattern as CCAI, separate module."""

from __future__ import annotations

from dataclasses import dataclass

from flask import Request

VALID_ROLES = frozenset({"admin", "analyst", "auditor"})
VIEW_ROLES = frozenset({"admin", "analyst", "auditor"})


@dataclass(frozen=True)
class AuthResult:
    ok: bool
    role: str | None = None
    status: int = 200
    error_code: str | None = None
    error_message: str | None = None


def extract_role(req: Request) -> str | None:
    raw = req.args.get("role")
    if raw is None or str(raw).strip() == "":
        raw = req.headers.get("X-FinSight-Role")
    if raw is None:
        return None
    return str(raw).strip().lower()


def require_view(req: Request) -> AuthResult:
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
    if role not in VIEW_ROLES:
        return AuthResult(
            ok=False,
            status=403,
            error_code="FORBIDDEN",
            error_message="Role is not permitted to view Cause Identification.",
            role=role,
        )
    return AuthResult(ok=True, role=role)
