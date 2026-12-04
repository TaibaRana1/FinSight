/**
 * LLM-Powered Contextual Analysis (server-side only).
 * Sends the unstructured corpus to the LLM with a strict JSON contract and merges
 * results with a deterministic heuristic detector that always runs first, so the
 * pipeline is 100% functional even when the model is unavailable.
 */

import ZAI from "z-ai-web-dev-sdk";
import { DOCS } from "../data/docs";
import type { ContextualCue, LlmAnalysis, Severity, UnstructuredDoc } from "../types";

/* --------------------------- heuristic detector ----------------------------- */

interface Rule {
  cueType: string;
  severity: Severity;
  confidence: number;
  pattern: RegExp;
  explanation: string;
  regulationRef: string;
}

const RULES: Rule[] = [
  {
    cueType: "VAGUE_TERM",
    severity: "medium",
    confidence: 0.72,
    pattern: /(deliverables TBD|pricing to be finalized|as reasonably requested|as discussed)/i,
    explanation: "The document leans on fuzzy phrases instead of fixed scope or price. Vague paper makes inflated or fake charges hard to challenge later.",
    regulationRef: "GAAP ASC 450 / SOX §404",
  },
  {
    cueType: "MISSING_PO",
    severity: "medium",
    confidence: 0.7,
    pattern: /(no purchase order|without a (purchase )?order|po (number )?(is )?not (referenced|provided|on file))/i,
    explanation: "An invoice with no purchase-order reference cannot be 3-way matched, so nothing proves the goods or services were actually ordered.",
    regulationRef: "SOX §404 — procurement controls",
  },
  {
    cueType: "ROUND_BILLING",
    severity: "medium",
    confidence: 0.65,
    pattern: /(\$(?:9,\d{3}|10,000|24,000|15,000|50,000)\.00 (?:flat fee|due)|flat fee of \$[\d,]+\.00)/i,
    explanation: "A perfectly round fee for undefined work is a common costume for a fictitious charge.",
    regulationRef: "ACFE fraud tree — billing schemes",
  },
  {
    cueType: "URGENT_REDIRECT",
    severity: "critical",
    confidence: 0.9,
    pattern: /(wire instructions have changed|update the vendor master|do not call the old number|process today|confirm receipt of this email)/i,
    explanation: "An outside sender is rushing a bank-detail change and blocking callbacks. That is the signature of business email compromise (payment scam).",
    regulationRef: "FinCEN 31 CFR 1020.320 / SOX §404",
  },
  {
    cueType: "PURGE_REQUEST",
    severity: "critical",
    confidence: 0.92,
    pattern: /(delete the earlier email chain|move .* to your personal archive|clean folder for the 10-?K binder)/i,
    explanation: "Someone is asking for audit-relevant records to be deleted or hidden before the audit. Destroying such records is a federal crime.",
    regulationRef: "SOX §802 / 18 U.S.C. §1519",
  },
  {
    cueType: "BILL_AND_HOLD",
    severity: "critical",
    confidence: 0.88,
    pattern: /(bill-and-hold|booked .* as December revenue|approval form to follow|sign-off .* has not come back)/i,
    explanation: "Revenue was counted before the customer signed off, while the goods stay in the seller's warehouse — classic premature revenue recognition.",
    regulationRef: "SEC SAB 101 / GAAP ASC 606-10-55",
  },
  {
    cueType: "MISSING_DISCLOSURE_EVIDENCE",
    severity: "high",
    confidence: 0.78,
    pattern: /(management representation was verbal|questionnaire is not on file|no directors or officers .* hold interests)/i,
    explanation: "The company asserts 'no hidden vendor relationships' but the supporting questionnaire is missing and the representation was only verbal — the disclosure has no legs.",
    regulationRef: "GAAP ASC 850 / SEC Reg S-K Item 404",
  },
  {
    cueType: "DUPLICATE_BILLING",
    severity: "high",
    confidence: 0.85,
    pattern: /(re-issue[d]? invoice|process both invoices|original invoice .* re-?issued)/i,
    explanation: "A 're-issued' invoice asks to be paid alongside the original — the same bill twice.",
    regulationRef: "ACFE fraud tree — billing schemes / SOX §404",
  },
  {
    cueType: "THRESHOLD_STRUCTURING",
    severity: "high",
    confidence: 0.87,
    pattern: /(each a bit under the \$10,000|below the procurement committee|avoid .{0,30}committee review|split .* separate (supply )?orders)/i,
    explanation: "Instructions to slice one purchase into smaller ones just under an approval limit — deliberately dodging oversight.",
    regulationRef: "SOX §404 / ACFE fraud tree",
  },
];

function detectHeuristics(doc: UnstructuredDoc): LlmAnalysis {
  const cues: ContextualCue[] = [];
  for (const rule of RULES) {
    const m = doc.body.match(rule.pattern);
    if (m) {
      cues.push({
        id: `${doc.id}-${rule.cueType}`,
        docId: doc.id,
        cueType: rule.cueType,
        excerpt: doc.body.slice(Math.max(0, (m.index ?? 0) - 40), (m.index ?? 0) + m[0].length + 40).trim(),
        confidence: rule.confidence,
        severity: rule.severity,
        explanation: rule.explanation,
        regulationRef: rule.regulationRef,
        source: "heuristic",
      });
    }
  }
  const urgent = cues.some((c) => c.cueType === "URGENT_REDIRECT");
  const evasive = cues.some((c) => ["VAGUE_TERM", "PURGE_REQUEST", "MISSING_DISCLOSURE_EVIDENCE"].includes(c.cueType));
  const sentimentFlag = urgent && evasive ? "evasive+urgent" : urgent ? "urgent" : evasive ? "evasive" : cues.length ? "evasive" : "normal";
  return {
    docId: doc.id,
    cues,
    sentimentFlag,
    summary:
      cues.length > 0
        ? `${cues.length} contextual fraud cue(s) found in this ${doc.kind}; strongest: ${cues[0].cueType}.`
        : `No fraud cues detected — document reads clean and consistent (${doc.kind}).`,
    source: "heuristic",
    modelLabel: "Deterministic cue detector (fallback)",
  };
}

/* ------------------------------ LLM analysis -------------------------------- */

function buildPrompt(docs: UnstructuredDoc[]): string {
  const corpus = docs
    .map(
      (d, i) =>
        `--- DOCUMENT ${i + 1} (id=${d.id}, kind=${d.kind}, title="${d.title}") ---\n${d.body}`
    )
    .join("\n\n");
  return `You are a forensic financial analyst. Analyse the following 10 business documents for fraud cues (vague contractual terms, missing disclosures, bank-account redirection, document-destruction requests, premature revenue recognition, duplicate billing, threshold structuring, round-amount billing without PO).

For EACH document, return one object with:
- docId: the id given above
- cues: array of cues found; each cue has cueType (SCREAMING_SNAKE, pick from: VAGUE_TERM, MISSING_PO, ROUND_BILLING, URGENT_REDIRECT, PURGE_REQUEST, BILL_AND_HOLD, MISSING_DISCLOSURE_EVIDENCE, DUPLICATE_BILLING, THRESHOLD_STRUCTURING, OTHER), excerpt (<=160 chars from the doc), confidence (0-1), severity (critical|high|medium|low), explanation (one sentence, plain English a non-finance person understands), regulationRef (e.g. "SOX §404", "SEC SAB 101 / ASC 606", "ASC 850", "18 U.S.C. §1519")
- sentimentFlag: one of "normal" | "evasive" | "urgent" | "evasive+urgent"
- summary: one sentence overview

Return ONLY valid JSON, no markdown, of the shape:
{"analyses":[{"docId":"DOC-001","cues":[...],"sentimentFlag":"...","summary":"..."},...]}

CORPUS:
${corpus}`;
}

function safeParse(raw: string): unknown {
  const cleaned = raw
    .replace(/^```(?:json)?/i, "")
    .replace(/```$/i, "")
    .trim();
  try {
    return JSON.parse(cleaned);
  } catch {
    const start = cleaned.indexOf("{");
    const end = cleaned.lastIndexOf("}");
    if (start >= 0 && end > start) {
      try {
        return JSON.parse(cleaned.slice(start, end + 1));
      } catch {
        return null;
      }
    }
    return null;
  }
}

export async function runLlmAnalysis(): Promise<{ analyses: LlmAnalysis[]; modelLabel: string; source: "llm" | "heuristic" }> {
  /* deterministic layer always runs first */
  const fallback = DOCS.map(detectHeuristics);

  try {
    const zai = await ZAI.create();
    const completion = await zai.chat.completions.create({
      messages: [
        {
          role: "assistant",
          content:
            "You are a forensic financial fraud analyst. You always answer with strictly valid JSON and never add commentary.",
        },
        { role: "user", content: buildPrompt(DOCS) },
      ],
      thinking: { type: "disabled" },
    });
    const raw = completion.choices[0]?.message?.content ?? "";
    const parsed = safeParse(raw) as { analyses?: unknown[] } | null;
    if (!parsed || !Array.isArray(parsed.analyses)) throw new Error("malformed LLM JSON");

    const analyses: LlmAnalysis[] = [];
    for (const item of parsed.analyses) {
      const a = item as Partial<LlmAnalysis> & { cues?: Partial<ContextualCue>[] };
      const doc = DOCS.find((d) => d.id === a.docId);
      if (!doc) continue;
      const cues: ContextualCue[] = (a.cues ?? [])
        .filter((c) => c && c.excerpt)
        .slice(0, 6)
        .map((c, i) => ({
          id: `${doc.id}-LLM-${i}`,
          docId: doc.id,
          cueType: (c.cueType ?? "OTHER").toString().toUpperCase().slice(0, 40),
          excerpt: String(c.excerpt).slice(0, 180),
          confidence: Math.min(Math.max(Number(c.confidence ?? 0.7), 0), 1),
          severity: (["critical", "high", "medium", "low", "info"].includes(String(c.severity)) ? c.severity : "medium") as Severity,
          explanation: String(c.explanation ?? "Contextual cue identified by LLM."),
          regulationRef: String(c.regulationRef ?? "SOX / SEC / GAAP"),
          source: "llm" as const,
        }));
      if (cues.length === 0) continue;
      const urgent = cues.some((c) => c.cueType === "URGENT_REDIRECT");
      const evasive = cues.some((c) => ["VAGUE_TERM", "PURGE_REQUEST", "MISSING_DISCLOSURE_EVIDENCE"].includes(c.cueType));
      analyses.push({
        docId: doc.id,
        cues,
        sentimentFlag: urgent && evasive ? "evasive+urgent" : urgent ? "urgent" : evasive ? "evasive" : "normal",
        summary: String(a.summary ?? `${cues.length} LLM cues detected.`).slice(0, 400),
        source: "llm",
        modelLabel: "GLM (z-ai-web-dev-sdk)",
      });
    }
    if (analyses.length === 0) throw new Error("no usable LLM analyses");

    /* merge: LLM cues replace heuristic cues per doc where LLM produced output,
       heuristic results retained for docs the model skipped */
    const byDoc = new Map(analyses.map((a) => [a.docId, a]));
    const merged = fallback.map((fb) => byDoc.get(fb.docId) ?? fb);
    return { analyses: merged, modelLabel: "GLM (z-ai-web-dev-sdk) + deterministic merge", source: "llm" };
  } catch {
    return { analyses: fallback, modelLabel: "Deterministic cue detector (LLM unavailable — fallback active)", source: "heuristic" };
  }
}
