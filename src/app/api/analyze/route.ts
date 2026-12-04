import { NextRequest, NextResponse } from "next/server";
import { runAnalysis } from "@/lib/finsight/engine/orchestrator";
import { can } from "@/lib/finsight/engine/security";
import type { ReportType, Role } from "@/lib/finsight/types";

const VALID_REPORTS: ReportType[] = ["10-K", "10-Q", "INVOICE_BATCH"];

export async function POST(req: NextRequest) {
  try {
    const body = await req.json().catch(() => ({}));
    const reportType: ReportType = VALID_REPORTS.includes(body.reportType) ? body.reportType : "10-K";
    const role: Role = ["admin", "analyst", "auditor"].includes(body.role) ? body.role : "admin";

    if (!can(role, "run_analysis")) {
      return NextResponse.json(
        { ok: false, error: `Role '${role}' is not permitted to run analyses (read-only auditor).` },
        { status: 403 }
      );
    }

    const result = runAnalysis(reportType, role);
    return NextResponse.json({ ok: true, result });
  } catch (err) {
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "analysis failed" },
      { status: 500 }
    );
  }
}
