import { NextRequest, NextResponse } from "next/server";
import {
  getAnalysisHistoryView,
  parseGraphSourceParam,
  verifyAnalysisHistoryChain,
} from "@/lib/finsight/engine/analysis-history";
import { requirePermission } from "@/lib/finsight/engine/security";

/**
 * GET /api/analysis-history?graphSource=planted|ledger&role=admin|analyst|auditor
 * Returns genuine Prisma AnalysisRun snapshots for the requested mode only.
 * Invalid modes are rejected (no silent default to planted when the param is present but wrong).
 */
export async function GET(req: NextRequest) {
  try {
    const gate = requirePermission(req.nextUrl.searchParams.get("role"), "view_analysis_history");
    if (!gate.ok) {
      return NextResponse.json({ ok: false, error: gate.error }, { status: gate.status });
    }

    const raw = req.nextUrl.searchParams.get("graphSource");
    if (raw == null || raw === "") {
      return NextResponse.json(
        { ok: false, error: "Missing required query parameter graphSource (planted|ledger)." },
        { status: 400 }
      );
    }
    const mode = parseGraphSourceParam(raw);
    if (!mode) {
      return NextResponse.json(
        { ok: false, error: "Invalid graphSource. Expected planted or ledger." },
        { status: 400 }
      );
    }

    const view = await getAnalysisHistoryView(mode);
    if (!view.databaseAvailable) {
      return NextResponse.json(
        {
          ok: false,
          error: "Analysis history database is unavailable.",
          mode: view.mode,
          storage: view.storage,
        },
        { status: 503 }
      );
    }

    const verify = req.nextUrl.searchParams.get("verify") === "1";
    const chain = verify ? await verifyAnalysisHistoryChain(mode) : undefined;

    // Do not expose snapshotJson / internal DB errors to clients.
    const records = view.records.map((r) => ({
      runId: r.runId,
      graphSource: r.graphSource,
      reportType: r.reportType,
      riskTotal: r.riskTotal,
      riskLevel: r.riskLevel,
      findingCount: r.findingCount,
      criticalCount: r.criticalCount,
      highCount: r.highCount,
      mediumCount: r.mediumCount,
      lowCount: r.lowCount,
      infoCount: r.infoCount,
      criticalHighCount: r.criticalHighCount,
      transactionCount: r.transactionCount,
      createdAt: r.createdAt,
      ledgerUploadId: r.ledgerUploadId,
    }));

    return NextResponse.json({
      ok: true,
      mode: view.mode,
      storage: view.storage,
      note: view.note,
      records,
      riskTrend: view.riskTrend,
      comparison: view.comparison,
      chainValid: view.chainValid,
      ...(chain
        ? {
            chain: {
              valid: chain.valid,
              checked: chain.checked,
              failures: chain.failures,
              note: chain.note,
            },
          }
        : {}),
    });
  } catch {
    return NextResponse.json(
      { ok: false, error: "Unable to load analysis history." },
      { status: 500 }
    );
  }
}
