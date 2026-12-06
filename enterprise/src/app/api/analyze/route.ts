import { NextRequest, NextResponse } from "next/server";
import {
  LedgerUploadRequiredError,
  runAnalysis,
  sanitizeLedgerTransactions,
} from "@/lib/finsight/engine/orchestrator";
import { LEDGER_UPLOAD_REQUIRED_MESSAGE } from "@/lib/finsight/ledger/csvImport";
import { requirePermission } from "@/lib/finsight/engine/security";
import { extractCompanyToken } from "@/lib/finsight/ledger/persistence/httpAuth";
import {
  authenticateCompany,
  getLedgerUpload,
  linkAnalysisToUpload,
  LedgerAccessError,
} from "@/lib/finsight/ledger/persistence/store";
import type {
  GraphSourceMode,
  ReportType,
  Transaction,
  UnstructuredDoc,
} from "@/lib/finsight/types";

const VALID_REPORTS: ReportType[] = ["10-K", "10-Q", "INVOICE_BATCH"];
const VALID_GRAPH_SOURCES: GraphSourceMode[] = ["planted", "ledger"];

export async function POST(req: NextRequest) {
  try {
    const body = await req.json().catch(() => ({}));
    const reportType: ReportType = VALID_REPORTS.includes(body.reportType) ? body.reportType : "10-K";
    // Claimed role is required; missing/invalid → 400. Unauthorized claim → 403.
    // This is simulated RBAC (not authentication) — the client still chooses the string.
    const gate = requirePermission(body.role, "run_analysis");
    if (!gate.ok) {
      return NextResponse.json({ ok: false, error: gate.error }, { status: gate.status });
    }
    const role = gate.role;
    // Omitted graphSource → demo/planted. Explicit invalid values are rejected (no silent Demo run).
    if (body.graphSource != null && body.graphSource !== "" && !VALID_GRAPH_SOURCES.includes(body.graphSource)) {
      return NextResponse.json(
        { ok: false, error: "Invalid graphSource. Expected planted or ledger." },
        { status: 400 }
      );
    }
    const graphSource: GraphSourceMode = body.graphSource === "ledger" ? "ledger" : "planted";
    const uploadId = typeof body.uploadId === "string" ? body.uploadId.trim() : "";

    // Demo / planted — never loads persisted ledger uploads.
    if (graphSource !== "ledger") {
      const result = await runAnalysis(reportType, role, { graphSource: "planted" });
      return NextResponse.json({
        ok: true,
        result,
        historyPersisted: result.historyPersisted ?? { ok: false, storage: "prisma_database" },
      });
    }

    // Ledger mode: either inline validated txs (ephemeral) OR persisted uploadId + company token.
    // Documents are optional and never default to planted DOCS.
    let transactions: Transaction[] = [];
    let docs: UnstructuredDoc[] | undefined;
    let ledgerUploadId: string | undefined;
    let ledgerCompanyId: string | undefined;
    let ledgerFileName: string | undefined =
      typeof body.fileName === "string" ? body.fileName.trim().slice(0, 180) : undefined;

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
      ledgerFileName = upload.fileName || ledgerFileName;
      // Optional inline docs alongside a stored ledger upload (no planted fallback).
      if (Array.isArray(body.docs)) docs = body.docs as UnstructuredDoc[];
    } else {
      transactions = sanitizeLedgerTransactions(
        Array.isArray(body.transactions) ? body.transactions : []
      );
      if (Array.isArray(body.docs)) docs = body.docs as UnstructuredDoc[];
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

    const result = await runAnalysis(reportType, role, {
      graphSource: "ledger",
      transactions,
      docs,
      ledgerUploadId,
      ledgerCompanyId,
      ledgerFileName,
    });

    if (ledgerUploadId && ledgerCompanyId) {
      await linkAnalysisToUpload(ledgerCompanyId, ledgerUploadId, result.runId);
    }

    return NextResponse.json({
      ok: true,
      result,
      historyPersisted: result.historyPersisted ?? { ok: false, storage: "prisma_database" },
    });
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
