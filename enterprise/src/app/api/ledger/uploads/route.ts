import { NextRequest, NextResponse } from "next/server";
import {
  LedgerAccessError,
  LedgerValidationError,
  listLedgerUploads,
  persistLedgerUpload,
} from "@/lib/finsight/ledger/persistence/store";
import { requireCompany } from "@/lib/finsight/ledger/persistence/httpAuth";
import { sanitizeLedgerTransactions } from "@/lib/finsight/engine/orchestrator";
import { LEDGER_MAX_DATA_ROWS, LEDGER_MAX_FILE_BYTES } from "@/lib/finsight/ledger/limits";
import { recordEvent } from "@/lib/finsight/engine/security";
import type { Transaction } from "@/lib/finsight/types";

/**
 * GET — list upload metadata for the authenticated company (no transaction bodies).
 * POST — persist validated ledger transactions (encrypted at rest).
 */
export async function GET(req: NextRequest) {
  try {
    const company = await requireCompany(req);
    const uploads = await listLedgerUploads(company.id);
    return NextResponse.json({ ok: true, companyId: company.id, uploads });
  } catch (err) {
    if (err instanceof LedgerAccessError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "list failed" },
      { status: 500 }
    );
  }
}

export async function POST(req: NextRequest) {
  try {
    const company = await requireCompany(req);
    const body = await req.json().catch(() => ({}));

    const fileName = typeof body.fileName === "string" ? body.fileName : "ledger.json";
    const contentType =
      body.contentType === "csv" || body.contentType === "xlsx" || body.contentType === "json"
        ? body.contentType
        : "json";

    const rawTxs: Transaction[] = Array.isArray(body.transactions) ? body.transactions : [];
    if (rawTxs.length > LEDGER_MAX_DATA_ROWS) {
      return NextResponse.json(
        { ok: false, error: `Too many transactions (max ${LEDGER_MAX_DATA_ROWS}).` },
        { status: 413 }
      );
    }

    const transactions = sanitizeLedgerTransactions(rawTxs);
    if (transactions.length === 0) {
      return NextResponse.json({ ok: false, error: "No valid transactions in upload." }, { status: 400 });
    }
    if (transactions.length > LEDGER_MAX_DATA_ROWS) {
      return NextResponse.json(
        { ok: false, error: `Too many transactions (max ${LEDGER_MAX_DATA_ROWS}).` },
        { status: 413 }
      );
    }

    // Enforce size on the actual sanitized payload — ignore spoofed client byteSize.
    const payloadBytes = Buffer.byteLength(JSON.stringify({ transactions }), "utf8");
    if (payloadBytes > LEDGER_MAX_FILE_BYTES) {
      return NextResponse.json(
        { ok: false, error: `File exceeds maximum size of ${LEDGER_MAX_FILE_BYTES} bytes.` },
        { status: 413 }
      );
    }

    const rejectedCount =
      typeof body.rejectedCount === "number" && Number.isFinite(body.rejectedCount)
        ? Math.max(0, Math.floor(body.rejectedCount))
        : 0;

    const declaredByteSize =
      typeof body.byteSize === "number" && Number.isFinite(body.byteSize) ? body.byteSize : payloadBytes;

    const meta = await persistLedgerUpload(company.id, {
      fileName,
      contentType,
      byteSize: declaredByteSize,
      transactions,
      rejectedCount,
    });

    // Audit without logging financial fields
    recordEvent({
      actor: `company:${company.id}`,
      role: "admin",
      action: "LEDGER_UPLOAD",
      target: `upload:${meta.id}`,
      meta: `valid=${meta.validCount} rejected=${meta.rejectedCount} type=${meta.contentType}`,
    });

    return NextResponse.json({ ok: true, upload: meta });
  } catch (err) {
    if (err instanceof LedgerAccessError || err instanceof LedgerValidationError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "upload failed" },
      { status: 500 }
    );
  }
}
