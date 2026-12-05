/**
 * Guards unauthenticated company provisioning.
 *
 * - Production (NODE_ENV=production): LEDGER_BOOTSTRAP_SECRET must be set (min 16)
 *   and request must send matching X-Ledger-Bootstrap-Secret.
 * - Non-production: if secret is unset, open create is allowed (local demo only).
 *   If secret is set, it is enforced the same way as production.
 */

import type { NextRequest } from "next/server";
import { secretsEqual } from "./crypto";
import { LedgerAccessError } from "./store";

export const LEDGER_BOOTSTRAP_HEADER = "x-ledger-bootstrap-secret";
export const LEDGER_BOOTSTRAP_SECRET_MIN_LEN = 16;

export function getLedgerBootstrapSecret(): string | null {
  const s = process.env.LEDGER_BOOTSTRAP_SECRET?.trim() ?? "";
  return s.length > 0 ? s : null;
}

/**
 * Throws LedgerAccessError when provisioning must be denied.
 */
export function assertLedgerBootstrapAuthorized(req: NextRequest): void {
  const required = getLedgerBootstrapSecret();
  const isProd = process.env.NODE_ENV === "production";

  if (isProd && (!required || required.length < LEDGER_BOOTSTRAP_SECRET_MIN_LEN)) {
    throw new LedgerAccessError(
      "Company provisioning is disabled until LEDGER_BOOTSTRAP_SECRET is configured (min 16 chars).",
      503
    );
  }

  if (!required) {
    // Dev/test without secret — open bootstrap (documented risk).
    return;
  }

  const provided = req.headers.get(LEDGER_BOOTSTRAP_HEADER)?.trim() ?? "";
  if (!provided || !secretsEqual(provided, required)) {
    throw new LedgerAccessError("Invalid or missing ledger bootstrap secret.", 401);
  }
}
