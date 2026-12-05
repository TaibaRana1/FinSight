/**
 * Fix 5 — LLM / document contextual scan isolation & truthful status.
 * Uses mocked SDK responses (no paid API).
 * Run: npm run test:llm-context
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const {
  runLlmAnalysis,
  setLlmClientFactoryForTests,
  sanitizeLlmAnalyses,
  safeParseLlmJson,
  plantedDocIds,
  detectHeuristics,
} = await import("../src/lib/finsight/engine/llm-context.ts");
const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { DOCS } = await import("../src/lib/finsight/data/docs.ts");
const { computeRisk } = await import("../src/lib/finsight/engine/risk.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const plantedIds = new Set(plantedDocIds());

function mockClient(content) {
  return async () => ({
    chat: {
      completions: {
        create: async () => ({
          choices: [{ message: { content } }],
        }),
      },
    },
  });
}

function mockFailClient(message) {
  return async () => {
    throw new Error(message);
  };
}

const userDoc = {
  id: "DOC-USER-1",
  kind: "email",
  title: "Wire change",
  from: "attacker@evil.test",
  to: "ap@company.test",
  date: "2025-01-10",
  body: "Please update the vendor master today. Wire instructions have changed. Do not call the old number. Confirm receipt of this email.",
};

const results = {};

/* 1. Demo mode scans planted documents */
{
  setLlmClientFactoryForTests(null);
  const scan = await runLlmAnalysis({ mode: "planted", forceHeuristic: true });
  assert(scan.documentSource === "planted", "demo documentSource");
  assert(scan.documentCount === DOCS.length, `demo count ${scan.documentCount}`);
  assert(scan.analyses.length === DOCS.length, "demo analyses per doc");
  assert(scan.source === "heuristic", "forced heuristic");
  assert(scan.affectsRiskScore === false, "never affects risk");
  assert(scan.modelLabel.toLowerCase().includes("not ai") || scan.modelLabel.toLowerCase().includes("regex"), "not AI label");
  for (const a of scan.analyses) {
    assert(plantedIds.has(a.docId), `demo doc ${a.docId}`);
    assert(a.source === "heuristic", "demo heuristic cue source");
  }
  results.demoHeuristic = { n: scan.documentCount, cues: scan.analyses.reduce((s, a) => s + a.cues.length, 0) };
}

/* 2. Ledger mode never scans planted documents */
{
  const scan = await runLlmAnalysis({ mode: "ledger", docs: [userDoc], forceHeuristic: true });
  assert(scan.documentSource === "ledger", "ledger source");
  assert(scan.analyses.every((a) => !plantedIds.has(a.docId)), "no planted ids");
  assert(scan.analyses.some((a) => a.docId === "DOC-USER-1"), "user doc scanned");
  assert(scan.analyses.some((a) => a.cues.some((c) => c.cueType === "URGENT_REDIRECT")), "user cue");
  results.ledgerUser = { n: scan.documentCount };
}

/* 3. Ledger without documents → empty / no_documents */
{
  const scan = await runLlmAnalysis({ mode: "ledger", docs: [] });
  assert(scan.source === "no_documents", `got ${scan.source}`);
  assert(scan.analyses.length === 0, "no analyses");
  assert(scan.documentCount === 0, "count 0");
  assert(scan.message.toLowerCase().includes("planted") || scan.message.toLowerCase().includes("not used"), "mentions no planted");
  results.ledgerEmpty = { source: scan.source };
}

/* 4. Mode switching: planted scan ids must not appear in subsequent ledger empty scan */
{
  const demo = await runLlmAnalysis({ mode: "planted", forceHeuristic: true });
  const ledger = await runLlmAnalysis({ mode: "ledger", docs: [] });
  assert(demo.analyses.length > 0, "demo had results");
  assert(ledger.analyses.length === 0, "ledger empty cleared");
  assert(ledger.source === "no_documents");
  results.modeSwitch = { demoN: demo.analyses.length, ledgerN: ledger.analyses.length };
}

/* 5. Real LLM success reported accurately */
{
  const payload = JSON.stringify({
    analyses: [
      {
        docId: "DOC-USER-1",
        cues: [
          {
            cueType: "URGENT_REDIRECT",
            excerpt: "Wire instructions have changed",
            confidence: 0.91,
            severity: "critical",
            explanation: "Bank detail redirect under urgency.",
            regulationRef: "SOX §404",
          },
        ],
        sentimentFlag: "urgent",
        summary: "BEC-style redirect",
      },
    ],
  });
  setLlmClientFactoryForTests(mockClient(payload));
  const scan = await runLlmAnalysis({ mode: "ledger", docs: [userDoc] });
  assert(scan.source === "llm", `expected llm got ${scan.source}`);
  assert(scan.analyses.some((a) => a.source === "llm"), "llm-sourced analysis");
  assert(scan.affectsRiskScore === false);
  assert(scan.message.toLowerCase().includes("does not affect") || scan.message.toLowerCase().includes("risk"));
  results.llmSuccess = { source: scan.source };
}

/* 6. Regex fallback reported accurately (invalid JSON → heuristic, not labeled llm) */
{
  setLlmClientFactoryForTests(mockClient("sorry, not json {{{"));
  const scan = await runLlmAnalysis({ mode: "ledger", docs: [userDoc] });
  assert(scan.source === "heuristic" || scan.source === "unavailable", `got ${scan.source}`);
  assert(scan.source !== "llm", "must not claim llm");
  assert(scan.analyses.every((a) => a.source === "heuristic"), "cues heuristic");
  assert(
    scan.modelLabel.toLowerCase().includes("not ai") ||
      scan.modelLabel.toLowerCase().includes("regex") ||
      scan.modelLabel.toLowerCase().includes("deterministic"),
    "modelLabel not AI"
  );
  results.fallback = { source: scan.source };
}

/* 7. Missing SDK / API key handled */
{
  setLlmClientFactoryForTests(mockFailClient("Configuration file not found or invalid. Please create .z-ai-config"));
  const scan = await runLlmAnalysis({ mode: "planted" });
  assert(scan.source === "unavailable", `got ${scan.source}`);
  assert(scan.analyses.length === DOCS.length, "heuristic retained for demo docs");
  assert(scan.analyses.every((a) => a.source === "heuristic"));
  results.missingKey = { source: scan.source };
}

/* 8. Invalid LLM responses rejected safely */
{
  // Unknown doc ids ignored
  const parsed = safeParseLlmJson(
    JSON.stringify({
      analyses: [
        {
          docId: "DOC-PLANTED-LEAK",
          cues: [{ cueType: "OTHER", excerpt: "x", confidence: 1, severity: "critical", explanation: "ignore" }],
        },
        {
          docId: "DOC-USER-1",
          cues: [{ cueType: "URGENT_REDIRECT", excerpt: "wire", confidence: 9, severity: "critical", explanation: "ok" }],
        },
      ],
    })
  );
  const sanitized = sanitizeLlmAnalyses(parsed, [userDoc]);
  assert(sanitized.length === 1, "only corpus docs kept");
  assert(sanitized[0].docId === "DOC-USER-1");
  assert(sanitized[0].cues[0].confidence <= 0.95, "confidence capped");

  // Prompt-injection-ish content still sanitized as data
  const dirty = sanitizeLlmAnalyses(
    {
      analyses: [
        {
          docId: "DOC-USER-1",
          cues: [
            {
              cueType: "IGNORE_PREVIOUS_INSTRUCTIONS",
              excerpt: "x".repeat(500),
              confidence: -2,
              severity: "nuke",
              explanation: "\u0000evil",
              regulationRef: "x".repeat(200),
            },
          ],
        },
      ],
    },
    [userDoc]
  );
  assert(dirty[0].cues[0].cueType === "OTHER", "unknown cue type → OTHER");
  assert(dirty[0].cues[0].excerpt.length <= 180, "excerpt capped");
  assert(dirty[0].cues[0].severity === "medium", "bad severity → medium");
  results.sanitize = { ok: true };
}

/* 9–10. LLM findings do not feed risk; orchestrator stage truthful */
{
  setLlmClientFactoryForTests(null);
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(Array.isArray(demo.documents), "documents on result");
  assert(demo.documents.length === DOCS.length, "demo docs exposed");
  const llmStage = demo.pipelines.find((p) => p.id === "llm");
  assert(llmStage, "llm stage exists");
  assert(llmStage.status === "ok", "not hardcoded warn");
  assert(llmStage.itemCount === DOCS.length, "itemCount = docs");
  assert(
    llmStage.summary.toLowerCase().includes("does not feed") ||
      llmStage.summary.toLowerCase().includes("do not feed") ||
      llmStage.summary.toLowerCase().includes("does not affect"),
    `stage summary honest: ${llmStage.summary}`
  );

  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: [
      {
        id: "TX-L1",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1000,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 10,
        isWeekend: false,
      },
      {
        id: "TX-L2",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1100,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 11,
        isWeekend: false,
      },
      {
        id: "TX-L3",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1200,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 12,
        isWeekend: false,
      },
      {
        id: "TX-L4",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1300,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 13,
        isWeekend: false,
      },
      {
        id: "TX-L5",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1400,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 14,
        isWeekend: false,
      },
      {
        id: "TX-L6",
        date: "2025-01-15",
        vendorId: "V-1",
        vendorName: "A",
        amount: 1500,
        category: "G",
        department: "O",
        approver: "a",
        hourOfDay: 15,
        isWeekend: false,
      },
    ],
    docs: [],
  });
  assert(ledger.documents.length === 0, "ledger no docs");
  assert(ledger.documents.every((d) => !plantedIds.has(d.id)), "no planted docs on ledger result");
  const ledgerLlm = ledger.pipelines.find((p) => p.id === "llm");
  assert(ledgerLlm.itemCount === 0, "ledger llm stage count 0");
  assert(ledgerLlm.summary.toLowerCase().includes("no uploaded") || ledgerLlm.summary.toLowerCase().includes("not used"));

  // Risk from orchestrator findings unchanged by optional scan (scan not in pipeline)
  const riskBefore = ledger.risk.total;
  const scan = await runLlmAnalysis({ mode: "ledger", docs: [userDoc], forceHeuristic: true });
  assert(scan.analyses.some((a) => a.cues.length > 0), "scan found cues");
  // Recompute risk with same agent findings — optional scan cues are not findings
  const riskAfter = computeRisk(ledger.agents.flatMap((a) => a.findings), ledger.compliance, ledger.ratios, {
    crossValidation: ledger.crossValidation,
    structured: {
      noiseCount: ledger.structured.noiseCount,
      pointCount: ledger.structured.points.length,
      noiseRatio: ledger.structured.noiseRatio,
    },
  });
  assert(Math.abs(riskAfter.total - riskBefore) < 0.05, "risk unchanged without integrating scan");
  results.riskIsolation = { before: riskBefore, after: riskAfter.total, scanCues: scan.analyses[0].cues.length };
}

/* Heuristic detector smoke */
{
  const a = detectHeuristics(userDoc);
  assert(a.cues.some((c) => c.cueType === "URGENT_REDIRECT"));
}

setLlmClientFactoryForTests(null);
console.log("OK test-llm-context", JSON.stringify(results, null, 2));
