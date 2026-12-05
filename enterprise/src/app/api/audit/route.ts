import { NextRequest, NextResponse } from "next/server";
import {
  getAuditTrailForRole,
  recordEvent,
  securitySnapshot,
  encryptionSelfTest,
  can,
  verifyChain,
  parseRole,
  requirePermission,
  getDemoEncryptionStatus,
} from "@/lib/finsight/engine/security";
import type { Role } from "@/lib/finsight/types";

/** Demo session actions that may be appended without view_audit_trail. */
const SESSION_ACTIONS = new Set(["SESSION_EVENT", "ROLE_SWITCH"]);

export async function GET(req: NextRequest) {
  const rawRole = req.nextUrl.searchParams.get("role");
  if (rawRole != null && rawRole !== "" && !parseRole(rawRole)) {
    return NextResponse.json(
      { ok: false, error: "Invalid role (expected admin|analyst|auditor)." },
      { status: 400 }
    );
  }
  // Omitted role defaults to admin for the security snapshot UI only — still a simulated claim.
  const role = parseRole(rawRole) ?? "admin";
  const snapshot = securitySnapshot(role);
  const encStatus = getDemoEncryptionStatus();
  const allowedTrail = can(role, "view_audit_trail");

  return NextResponse.json({
    ok: true,
    encryptionSelfTest: encryptionSelfTest(),
    encryptionStatus: encStatus,
    auditTrail: allowedTrail ? getAuditTrailForRole(role) : [],
    auditTrailDenied: !allowedTrail,
    roleModel: "simulated_client_selected",
    ...snapshot,
  });
}

export async function POST(req: NextRequest) {
  const body = await req.json().catch(() => ({}));
  const action = String(body.action ?? "UNKNOWN").slice(0, 40);
  const isSession = SESSION_ACTIONS.has(action);

  let role: Role;
  if (isSession) {
    role = parseRole(body.role) ?? "admin";
  } else {
    const gate = requirePermission(body.role, "view_audit_trail");
    if (!gate.ok) {
      return NextResponse.json({ ok: false, error: gate.error }, { status: gate.status });
    }
    role = gate.role;
  }

  const ev = recordEvent({
    actor: String(body.actor ?? "web.session").slice(0, 80),
    role,
    action,
    target: String(body.target ?? "n/a").slice(0, 80),
    meta: body.meta
      ? String(body.meta).slice(0, 200)
      : isSession
        ? "simulated-session"
        : undefined,
  });

  return NextResponse.json({
    ok: true,
    event: ev,
    chain: verifyChain(),
    roleModel: "simulated_client_selected",
  });
}
