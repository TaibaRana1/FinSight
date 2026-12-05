import { NextRequest, NextResponse } from "next/server";
import {
  LedgerUploadRequiredError,
  runAnalysis,
  sanitizeLedgerTransactions,
} from "@/lib/finsight/engine/orchestrator";
import { LEDGER_UPLOAD_REQUIRED_MESSAGE } from "@/lib/finsight/ledger/csvImport";
import { can } from "@/lib/finsight/engine/security";
import { extractCompanyToken } from "@/lib/finsight/ledger/persistence/httpAuth";
import {
  authenticateCompany,
  getLedgerUpload,
  linkAnalysisToUpload,
  LedgerAccessError,
} from "@/lib/finsight/ledger/persistence/store";
import type { GraphSourceMode, ReportType, Role, Transaction } from "@/lib/finsight/types";

const VALID_REPORTS: ReportType[] = ["10-K", "10-Q", "INVOICE_BATCH"];
const VALID_GRAPH_SOURCES: GraphSourceMode[] = ["planted", "ledger"];

export async function POST(req: NextRequest) {
  try {
    const body = await req.json().catch(() => ({}));
    const reportType: ReportType = VALID_REPORTS.includes(body.reportType) ? body.reportType : "10-K";
    const role: Role = ["admin", "analyst", "auditor"].includes(body.role) ? body.role : "admin";
    const graphSource: GraphSourceMode = VALID_GRAPH_SOURCES.includes(body.graphSource)
      ? body.graphSource
      : "planted";
    const uploadId = typeof body.uploadId === "string" ? body.uploadId.trim() : "";

    if (!can(role, "run_analysis")) {
      return NextResponse.json(
        { ok: false, error: `Role '${role}' is not permitted to run analyses (read-only auditor).` },
        { status: 403 }
      );
    }

    // Demo / planted — never loads persisted ledger uploads.
    if (graphSource !== "ledger") {
      const result = runAnalysis(reportType, role, { graphSource: "planted" });
      return NextResponse.json({ ok: true, result });
    }

    // Ledger mode: either inline validated txs (ephemeral) OR persisted uploadId + company token.
    let transactions: Transaction[] = [];
    let ledgerUploadId: string | undefined;
    let ledgerCompanyId: string | undefined;

    if (uploadId) {
      // Company tokens must arrive via Authorization / X-Company-Token only —
      // never accept api tokens in the JSON body (proxy/APM log leakage).
      const token = extractCompanyToken(req);
      const company = await authenticateCompany(token);
      const upload = await getLedgerUpload(company.id, uploadId, { includeTransactions: true });
      if (!("transactions" in upload)) {
        return NextResponse.json({ ok: false, error: "Upload payload unavailable." }, { status: 500 });
      }
      transactions = upload.transactions;
      ledgerUploadId = upload.id;
      ledgerCompanyId = company.id;
    } else {
      transactions = sanitizeLedgerTransactions(
        Array.isArray(body.transactions) ? body.transactions : []
      );
    }

    if (transactions.length === 0) {
      return NextResponse.json(
        {
          ok: false,
          idle: true,
          error: LEDGER_UPLOAD_REQUIRED_MESSAGE,
        },
        { status: 400 }
      );
    }

    const result = runAnalysis(reportType, role, {
      graphSource: "ledger",
      transactions,
      ledgerUploadId,
      ledgerCompanyId,
    });

    if (ledgerUploadId && ledgerCompanyId) {
      await linkAnalysisToUpload(ledgerCompanyId, ledgerUploadId, result.runId);
    }

    return NextResponse.json({ ok: true, result });
  } catch (err) {
    if (err instanceof LedgerUploadRequiredError) {
      return NextResponse.json({ ok: false, idle: true, error: err.message }, { status: 400 });
    }
    if (err instanceof LedgerAccessError) {
      return NextResponse.json({ ok: false, error: err.message }, { status: err.status });
    }
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "analysis failed" },
      { status: 500 }
    );
  }
}
