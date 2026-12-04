import { NextResponse } from "next/server";
import { runLlmAnalysis } from "@/lib/finsight/engine/llm-context";

export const maxDuration = 60;

export async function POST() {
  try {
    const { analyses, modelLabel, source } = await runLlmAnalysis();
    return NextResponse.json({ ok: true, analyses, modelLabel, source });
  } catch (err) {
    return NextResponse.json(
      { ok: false, error: err instanceof Error ? err.message : "LLM analysis failed" },
      { status: 500 }
    );
  }
}
