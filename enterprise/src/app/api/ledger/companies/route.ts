import { NextRequest, NextResponse } from "next/server";
import {
  assertLedgerBootstrapAuthorized,
  LEDGER_BOOTSTRAP_HEADER,
} from "@/lib/finsight/ledger/persistence/bootstrapAuth";
import {
  createCompany,
  LedgerAccessError,
  LedgerValidationError,
} from "@/lib/finsight/ledger/persistence/store";
import { recordEvent } from "@/lib/finsight/engine/security";

/**
 * Provision a company tenant and return a one-time API token.
 * The plaintext token is never stored — only a SHA-256 hash is retained.
 *
 * Auth: X-Ledger-Bootstrap-Secret when LEDGER_BOOTSTRAP_SECRET is set;
 * required in production (see docs/LEDGER_PERSISTENCE.md).
 */
export async function POST(req: NextRequest) {
  try {
    assertLedgerBootstrapAuthorized(req);

    const body = await req.json().catch(() => ({}));
    const name = typeof body.name === "string" ? body.name : "";
    const result = await createCompany(name);

    recordEvent({
      actor: "api.ledger",
      role: "admin",
      action: "COMPANY_CREATE",
      target: `company:${result.companyId}`,
      meta: "token_issued",
    });

    return NextResponse.json({
      ok: true,
      companyId: result.companyId,
      name: result.name,
      apiToken: result.apiToken,
      warning: "Store apiToken securely. It cannot be retrieved again.",
    });
  } catch (err) {
    if (err instanceof LedgerAccessError || err instanceof LedgerValidationError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "company create failed" },
      { status: 500 }
    );
  }
}

/** Document expected header for operators (no secret values). */
export const LEDGER_COMPANY_BOOTSTRAP_HEADER = LEDGER_BOOTSTRAP_HEADER;
