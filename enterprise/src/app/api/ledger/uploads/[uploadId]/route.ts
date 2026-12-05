import { NextRequest, NextResponse } from "next/server";
import {
  deleteLedgerUpload,
  getLedgerUpload,
  LedgerAccessError,
} from "@/lib/finsight/ledger/persistence/store";
import { requireCompany } from "@/lib/finsight/ledger/persistence/httpAuth";
import { recordEvent } from "@/lib/finsight/engine/security";

type Ctx = { params: Promise<{ uploadId: string }> };

/**
 * GET — metadata, or transactions when ?include=transactions (company-scoped).
 * DELETE — soft-delete by default; ?hard=1 permanently removes ciphertext.
 */
export async function GET(req: NextRequest, ctx: Ctx) {
  try {
    const company = await requireCompany(req);
    const { uploadId } = await ctx.params;
    const include = req.nextUrl.searchParams.get("include") === "transactions";
    const upload = await getLedgerUpload(company.id, uploadId, {
      includeTransactions: include,
    });
    return NextResponse.json({ ok: true, upload });
  } catch (err) {
    if (err instanceof LedgerAccessError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "get failed" },
      { status: 500 }
    );
  }
}

export async function DELETE(req: NextRequest, ctx: Ctx) {
  try {
    const company = await requireCompany(req);
    const { uploadId } = await ctx.params;
    const hard = req.nextUrl.searchParams.get("hard") === "1";
    const result = await deleteLedgerUpload(company.id, uploadId, { hard });

    recordEvent({
      actor: `company:${company.id}`,
      role: "admin",
      action: hard ? "LEDGER_HARD_DELETE" : "LEDGER_SOFT_DELETE",
      target: `upload:${uploadId}`,
      meta: hard ? "row_removed" : "soft_deleted_ciphertext_scrubbed",
    });

    return NextResponse.json({ ok: true, ...result, uploadId });
  } catch (err) {
    if (err instanceof LedgerAccessError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "delete failed" },
      { status: 500 }
    );
  }
}
