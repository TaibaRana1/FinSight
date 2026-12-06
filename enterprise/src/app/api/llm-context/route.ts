import { NextRequest, NextResponse } from "next/server";
import { runLlmAnalysis } from "@/lib/finsight/engine/llm-context";
import type { GraphSourceMode, UnstructuredDoc } from "@/lib/finsight/types";

export const maxDuration = 60;

/**
 * Optional document contextual scan.
 * Body: { graphSource?: "planted"|"ledger", docs?: UnstructuredDoc[], forceHeuristic?: boolean }
 * Ledger mode never falls back to planted Systems Limited documents.
 * Results do not affect the main risk score.
 */
export async function POST(req: NextRequest) {
  try {
    let body: {
      graphSource?: GraphSourceMode;
      docs?: UnstructuredDoc[];
      forceHeuristic?: boolean;
    } = {};
    try {
      body = (await req.json()) as typeof body;
    } catch {
      body = {};
    }

    // Validate raw JSON before narrowing — GraphSourceMode cannot express "".
    const rawGraphSource = body.graphSource as string | undefined;
    if (
      rawGraphSource != null &&
      rawGraphSource !== "" &&
      rawGraphSource !== "planted" &&
      rawGraphSource !== "ledger"
    ) {
      return NextResponse.json(
        { ok: false, error: "Invalid graphSource. Expected planted or ledger.", analyses: [], affectsRiskScore: false },
        { status: 400 }
      );
    }
    const mode: GraphSourceMode = rawGraphSource === "ledger" ? "ledger" : "planted";
    const result = await runLlmAnalysis({
      mode,
      docs: mode === "ledger" ? (Array.isArray(body.docs) ? body.docs : []) : undefined,
      forceHeuristic: body.forceHeuristic === true,
    });

    return NextResponse.json({
      ok: result.ok,
      analyses: result.analyses,
      modelLabel: result.modelLabel,
      source: result.source,
      affectsRiskScore: result.affectsRiskScore,
      documentSource: result.documentSource,
      documentCount: result.documentCount,
      message: result.message,
    });
  } catch (err) {
    return NextResponse.json(
      {
        ok: false,
        error: err instanceof Error ? err.message : "Document scan failed",
        source: "failed",
        affectsRiskScore: false,
        analyses: [],
      },
      { status: 500 }
    );
  }
}
