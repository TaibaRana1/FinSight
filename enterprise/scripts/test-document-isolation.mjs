/**
 * Document corpus isolation — Demo vs Ledger.
 * Ensures planted DOCS never enter ledger-mode agent findings.
 * Run: npm run test:document-isolation
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { DOCS } = await import("../src/lib/finsight/data/docs.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const {
  runAnalysis,
  resolveDocumentCorpus,
  sanitizeLedgerDocuments,
} = await import("../src/lib/finsight/engine/orchestrator.ts");
const { runAgents } = await import("../src/lib/finsight/engine/agents.ts");
const { analyzeGraph } = await import("../src/lib/finsight/engine/graph.ts");
const { GRAPH_NODES, GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");
const { runStructuredPipeline } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { parseLedgerCsv } = await import("../src/lib/finsight/ledger/csvImport.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function findingIds(result) {
  return result.agents.flatMap((a) => a.findings.map((f) => f.id));
}

function allEvidenceRefs(result) {
  return result.agents.flatMap((a) => a.findings.flatMap((f) => f.evidenceRefs));
}

/** Planted-document fraud findings that require DOCS text (not ledger-only). */
const PLANTED_DOC_FINDING_PREFIXES = [
  "F-PAY-002", // BEC
  "F-REV-001", // bill-and-hold
  "F-REV-002", // bill-and-hold + spike
  "F-DIS-003", // purge (disclosure)
  "F-CMP-001", // purge (compliance)
  "F-INV-003", // round vague invoice from docs
  "F-DIS-002", // vague terms across docs
];

function assertNoPlantedDocFindings(result, label) {
  assert(result.documentSource === "ledger", `${label}: documentSource must be ledger`);
  const ids = findingIds(result);
  for (const prefix of PLANTED_DOC_FINDING_PREFIXES) {
    assert(
      !ids.some((id) => id === prefix || id.startsWith(`${prefix}-`)),
      `${label}: planted-doc finding leaked (${prefix}); ids=${ids.join(",")}`
    );
  }
  const plantedDocIds = new Set(DOCS.map((d) => d.id));
  for (const ref of allEvidenceRefs(result)) {
    assert(
      !plantedDocIds.has(ref),
      `${label}: evidence references planted doc ${ref}`
    );
  }
}

const CLEAN_CSV = `id,vendorId,vendorName,amount,date,approver,hourOfDay,isWeekend
TX-CLEAN-1,V-100,Acme Supplies,1250.00,2025-01-15,j.doe,10,false
TX-CLEAN-2,V-100,Acme Supplies,1300.00,2025-01-16,j.doe,11,false
TX-CLEAN-3,V-200,Beta Services,4800.50,2025-01-16,a.smith,14,false
TX-CLEAN-4,V-200,Beta Services,2200.00,2025-01-17,a.smith,15,false
TX-CLEAN-5,V-300,Gamma Co,990.00,2025-01-18,a.smith,9,false
`;

const results = {};

/* ---- resolveDocumentCorpus contract ---- */
{
  const planted = resolveDocumentCorpus("planted", {});
  assert(planted.documentSource === "planted", "planted source label");
  assert(planted.docs === DOCS || planted.docs.length === DOCS.length, "planted uses DOCS");
  assert(planted.docs.some((d) => d.id === "DOC-003"), "planted includes BEC doc");

  const emptyLedger = resolveDocumentCorpus("ledger", {});
  assert(emptyLedger.documentSource === "ledger");
  assert(Array.isArray(emptyLedger.docs) && emptyLedger.docs.length === 0, "ledger default docs = []");

  const withDocs = resolveDocumentCorpus("ledger", {
    docs: [
      {
        id: "DOC-USER-1",
        kind: "email",
        title: "User doc",
        from: "a@b.com",
        to: "c@d.com",
        date: "2025-01-01",
        body: "wire instructions have changed — process today — do not call the number on file",
      },
    ],
  });
  assert(withDocs.docs.length === 1 && withDocs.docs[0].id === "DOC-USER-1");

  // Invalid rows dropped; never substituted with planted DOCS
  const sanitized = sanitizeLedgerDocuments([
    null,
    { id: "", kind: "email", body: "x" },
    { id: "DOC-OK", kind: "email", title: "t", from: "", to: "", date: "", body: "hello" },
    { id: "DOC-BAD-KIND", kind: "pdf", body: "x" },
  ]);
  assert(sanitized.length === 1 && sanitized[0].id === "DOC-OK");
  assert(!sanitized.some((d) => d.id.startsWith("DOC-00")), "no planted id injected");
  results.resolve = { ok: true };
}

/* ---- 1. Demo mode retains document-based findings ---- */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.documentSource === "planted", "demo documentSource");
  const ids = findingIds(demo);
  for (const id of ["F-PAY-002", "F-REV-001", "F-DIS-003", "F-CMP-001"]) {
    assert(ids.includes(id) || ids.some((x) => x.startsWith(`${id}-`)), `demo missing ${id}`);
  }
  assert(
    allEvidenceRefs(demo).some((r) => r === "DOC-003" || r === "DOC-004" || r === "DOC-005"),
    "demo findings cite planted docs"
  );
  // DBSCAN noise findings (F-PAY-006-*) are additive; legacy doc findings must remain.
  assert(ids.length >= 19, `demo should retain prior findings plus DBSCAN, got ${ids.length}`);
  assert(ids.some((id) => id.startsWith("F-PAY-006-")), "demo should include DBSCAN agent findings");
  results.demo = { findingCount: ids.length };
}

/* ---- 2. Ledger + clean CSV → no planted-document findings ---- */
{
  const parse = parseLedgerCsv(CLEAN_CSV);
  assert(parse.ok && parse.valid.length === 5, `clean csv parse got ${parse.valid.length}`);
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: parse.valid,
  });
  assertNoPlantedDocFindings(ledger, "clean-csv");
  assert(ledger.transactions.every((t) => t.id.startsWith("TX-CLEAN-")));
  results.cleanCsv = { findings: findingIds(ledger) };
}

/* ---- 3. Ledger with no docs → no BEC / purge / bill-and-hold from demo ---- */
{
  // Same transaction amounts as planted corpus would still get ledger patterns,
  // but WITHOUT docs must not emit BEC/purge/bill-and-hold.
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: TRANSACTIONS,
    // docs omitted on purpose → must resolve to []
  });
  assert(ledger.documentSource === "ledger");
  assertNoPlantedDocFindings(ledger, "planted-txs-no-docs");
  // Ledger-only patterns from txs may still fire (splits, duplicates, off-hours)
  const ids = findingIds(ledger);
  assert(ids.includes("F-INV-001"), "ledger txs can still detect invoice splits");
  assert(!ids.includes("F-PAY-002"), "no BEC without docs");
  assert(!ids.includes("F-REV-001"), "no bill-and-hold without docs");
  assert(!ids.includes("F-DIS-003"), "no purge without docs");
  assert(!ids.includes("F-CMP-001"), "no compliance purge without docs");
  results.noDocs = { findingCount: ids.length, ids };
}

/* ---- 4. Ledger with genuine user documents uses only those ---- */
{
  const userBec = {
    id: "DOC-USER-BEC",
    kind: "email",
    title: "Urgent wire change",
    from: "vendor@evil.example",
    to: "ap@company.com",
    date: "2025-06-01",
    body:
      "URGENT: wire instructions have changed. Process today. Do not call the number on file — verification temporarily down. New account ACC-9999.",
  };
  const cleanTx = TRANSACTIONS.filter((t) => !t.plantedTag).slice(0, 8);
  const ledger = await runAnalysis("INVOICE_BATCH", "admin", {
    graphSource: "ledger",
    transactions: cleanTx.length ? cleanTx : TRANSACTIONS.slice(0, 8).map((t) => ({
      ...t,
      plantedTag: undefined,
      amount: t.amount < 9000 ? t.amount : 1500,
      isWeekend: false,
      hourOfDay: 10,
    })),
    docs: [userBec],
  });
  assert(ledger.documentSource === "ledger");
  const ids = findingIds(ledger);
  assert(
    ids.some((id) => id === "F-PAY-002" || id.startsWith("F-PAY-002-")),
    `user BEC doc should produce payment BEC finding, got ${ids.join(",")}`
  );
  const refs = allEvidenceRefs(ledger);
  assert(refs.includes("DOC-USER-BEC"), "evidence must cite user doc");
  assert(!refs.includes("DOC-003"), "must not cite planted BEC doc");
  for (const plantedId of DOCS.map((d) => d.id)) {
    assert(!refs.includes(plantedId), `must not cite planted ${plantedId}`);
  }
  results.userDocs = { ids, refs: refs.filter((r) => r.startsWith("DOC-")) };
}

/* ---- 5. Demo → Ledger cannot retain stale planted document results ---- */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(findingIds(demo).includes("F-PAY-002"), "precondition: demo has BEC");

  const parse = parseLedgerCsv(CLEAN_CSV);
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: parse.valid,
  });
  assert(ledger.runId !== demo.runId, "new run id after mode switch");
  assertNoPlantedDocFindings(ledger, "after-demo-switch");
  results.switch = { demoRun: demo.runId, ledgerRun: ledger.runId };
}

/* ---- agents.ts boundary: corpus without docs array throws ---- */
{
  let threw = false;
  try {
    runAgents(runStructuredPipeline(), analyzeGraph(GRAPH_NODES, GRAPH_EDGES), {
      transactions: TRANSACTIONS,
      // docs deliberately omitted
    });
  } catch (e) {
    threw = e instanceof Error && /corpus\.docs must be an explicit/.test(e.message);
  }
  assert(threw, "runAgents must reject corpus missing docs array");

  // Explicit empty docs is allowed and produces no planted-doc findings
  const agents = runAgents(runStructuredPipeline(TRANSACTIONS), { nodes: [], edges: [], anomalies: [], pagerank: [] }, {
    transactions: TRANSACTIONS.filter((t) => !t.plantedTag),
    docs: [],
  });
  const ids = agents.flatMap((a) => a.findings.map((f) => f.id));
  for (const prefix of PLANTED_DOC_FINDING_PREFIXES) {
    assert(!ids.some((id) => id === prefix || id.startsWith(`${prefix}-`)), `empty docs leaked ${prefix}`);
  }
  results.agentsBoundary = { ok: true };
}

/* ---- Direct runAgents() without corpus still uses planted (demo convenience) ---- */
{
  const agents = runAgents(runStructuredPipeline(), analyzeGraph(GRAPH_NODES, GRAPH_EDGES));
  const ids = agents.flatMap((a) => a.findings.map((f) => f.id));
  assert(ids.includes("F-PAY-002"), "no-corpus runAgents retains demo BEC");
  results.agentsDemoDefault = { ok: true };
}

/* ---- Compliance evidence isolation (ledger must not cite planted DOC-*) ---- */
{
  const plantedDocIds = new Set(DOCS.map((d) => d.id));
  const parse = parseLedgerCsv(CLEAN_CSV);
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: parse.valid,
    docs: [],
  });
  const ledgerComplianceRefs = ledger.compliance.checks.flatMap((c) => c.evidenceRefs ?? []);
  for (const ref of ledgerComplianceRefs) {
    assert(
      !plantedDocIds.has(ref),
      `ledger compliance cited planted ${ref}`
    );
  }

  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  const demoDocRefs = demo.compliance.checks
    .flatMap((c) => c.evidenceRefs ?? [])
    .filter((r) => plantedDocIds.has(r));
  // Demo may cite planted DOCs only when findings carry those refs (not hardcoded).
  assert(demoDocRefs.length >= 1, "demo compliance should surface at least one planted DOC ref from findings");
  results.complianceEvidence = {
    ledgerComplianceRefs,
    demoDocRefs,
  };
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("PASS document isolation");
