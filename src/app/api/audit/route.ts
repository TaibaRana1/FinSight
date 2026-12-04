import { NextRequest, NextResponse } from "next/server";
import { getAuditTrail, recordEvent, securitySnapshot, encryptionSelfTest, can, verifyChain } from "@/lib/finsight/engine/security";
import type { Role } from "@/lib/finsight/types";

export async function GET(req: NextRequest) {
  const role = (req.nextUrl.searchParams.get("role") ?? "admin") as Role;
  const snapshot = securitySnapshot(role);
  return NextResponse.json({
    ok: true,
    encryptionSelfTest: encryptionSelfTest(),
    auditTrail: getAuditTrail(),
    ...snapshot,
  });
}

export async function POST(req: NextRequest) {
  const body = await req.json().catch(() => ({}));
  const role: Role = ["admin", "analyst", "auditor"].includes(body.role) ? body.role : "admin";
  if (!can(role, "view_audit_trail") && body.action !== "SESSION_EVENT") {
    return NextResponse.json({ ok: false, error: "Role not permitted to write audit events." }, { status: 403 });
  }
  const ev = recordEvent({
    actor: body.actor ?? "web.session",
    role,
    action: String(body.action ?? "UNKNOWN").slice(0, 40),
    target: String(body.target ?? "n/a").slice(0, 80),
    meta: body.meta ? String(body.meta).slice(0, 200) : undefined,
  });
  return NextResponse.json({ ok: true, event: ev, chain: verifyChain() });
}
