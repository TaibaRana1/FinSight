/**
 * End-to-end Demo ↔ Ledger mode scenarios (upload validation + analysis isolation).
 * Mirrors UI flow: parse CSV → hold valid txs → runAnalysis with graphSource.
 * Run: npm run test:e2e-demo-ledger
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { parseLedgerCsv, LEDGER_UPLOAD_REQUIRED_MESSAGE } = await import(
  "../src/lib/finsight/ledger/csvImport.ts"
);
const {
  runAnalysis,
  LedgerUploadRequiredError,
} = await import("../src/lib/finsight/engine/orchestrator.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const { DOCS } = await import("../src/lib/finsight/data/docs.ts");
const { GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function reasonsOf(parse) {
  return parse.rejected.map((r) => r.reason);
}

function agentTxIds(result) {
  return result.agents
    .flatMap((a) => a.findings.flatMap((f) => f.evidenceRefs))
    .filter((id) => typeof id === "string" && id.startsWith("TX-"));
}

function agentDocIds(result) {
  return result.agents
    .flatMap((a) => a.findings.flatMap((f) => f.evidenceRefs))
    .filter((id) => typeof id === "string" && id.startsWith("DOC-"));
}

function assertNoPlantedDocLeak(result, label) {
  assert(result.documentSource === "ledger", `${label}: documentSource must be ledger`);
  const plantedDocIds = new Set(DOCS.map((d) => d.id));
  for (const id of agentDocIds(result)) {
    assert(!plantedDocIds.has(id), `${label}: agent evidence ${id} is planted DOCS`);
  }
  const findingIds = result.agents.flatMap((a) => a.findings.map((f) => f.id));
  for (const prefix of ["F-PAY-002", "F-REV-001", "F-DIS-003", "F-CMP-001"]) {
    assert(
      !findingIds.some((id) => id === prefix || id.startsWith(`${prefix}-`)),
      `${label}: planted-doc finding ${prefix} must not appear without uploaded docs`
    );
  }
}

function assertNoPlantedTxLeak(result, label) {
  const plantedIds = new Set(TRANSACTIONS.map((t) => t.id));
  for (const p of result.structured.points) {
    assert(!plantedIds.has(p.id), `${label}: structured point ${p.id} is from planted TRANSACTIONS`);
  }
  assert(
    result.transactions.every((t) => !plantedIds.has(t.id)),
    `${label}: planted transaction ids must not appear in result.transactions`
  );
  for (const id of agentTxIds(result)) {
    assert(!plantedIds.has(id), `${label}: agent evidence ${id} is planted`);
  }
  // Planted enrichment V2V cycle edges must not appear
  assert(
    !result.graph.edges.some((e) => e.kind === "payment" && e.source.startsWith("V-") && e.target.startsWith("V-")),
    `${label}: vendor→vendor planted edges must not leak into ledger graph`
  );
  assertNoPlantedDocLeak(result, label);
}

function assertDemoPlanted(result, label) {
  assert(result.graphSource === "planted", `${label}: graphSource planted`);
  assert(result.transactionSource === "planted", `${label}: transactionSource planted`);
  assert(result.documentSource === "planted", `${label}: documentSource planted`);
  assert(result.transactions.length === TRANSACTIONS.length, `${label}: demo uses full planted TRANSACTIONS`);
  assert(
    result.structured.points.some((p) => p.id === "TX-1001"),
    `${label}: demo DBSCAN includes planted TX-1001`
  );
  assert(
    result.graph.edges.some((e) => e.kind === "shared_account" || e.kind === "related_party" || (e.kind === "payment" && e.source.startsWith("V-"))),
    `${label}: demo graph keeps planted enrichment relationships`
  );
  const demoIds = result.agents.flatMap((a) => a.findings.map((f) => f.id));
  assert(demoIds.includes("F-PAY-002"), `${label}: demo retains BEC document finding`);
  assert(agentDocIds(result).some((id) => id.startsWith("DOC-")), `${label}: demo cites planted docs`);
}

/** Simulate UI session state for mode switches */
function createSession() {
  return {
    graphSource: "planted",
    ledgerUpload: null,
    ledgerTxs: [],
    analysis: null,
  };
}

function sessionUpload(session, csvText, fileName = "ledger.csv") {
  const parse = parseLedgerCsv(csvText);
  session.ledgerUpload = { fileName, parse };
  session.ledgerTxs = parse.valid; // same ref policy as page.tsx
  if (session.graphSource === "ledger") {
    session.analysis = null; // clear stale findings on new upload
  }
  return parse;
}

async function sessionSwitch(session, gs) {
  session.graphSource = gs;
  if (gs === "planted") {
    session.ledgerTxs = [];
    session.ledgerUpload = null;
    session.analysis = await runAnalysis("10-K", "admin", { graphSource: "planted" });
    return { ran: true, idle: false };
  }
  // ledger
  session.analysis = null;
  if (session.ledgerTxs.length > 0) {
    session.analysis = await runAnalysis("10-K", "admin", {
      graphSource: "ledger",
      transactions: session.ledgerTxs,
    });
    return { ran: true, idle: false };
  }
  return { ran: false, idle: true, message: LEDGER_UPLOAD_REQUIRED_MESSAGE };
}

async function sessionAnalyzeLedger(session) {
  if (session.ledgerTxs.length === 0) {
    session.analysis = null;
    return { ok: false, idle: true, error: LEDGER_UPLOAD_REQUIRED_MESSAGE };
  }
  session.analysis = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: session.ledgerTxs,
  });
  return { ok: true, result: session.analysis };
}

const report = { passed: [], failed: [] };

async function scenario(name, fn) {
  try {
    await fn();
    report.passed.push(name);
    console.log(`PASS  ${name}`);
  } catch (e) {
    report.failed.push({ name, error: e instanceof Error ? e.message : String(e) });
    console.error(`FAIL  ${name}: ${e instanceof Error ? e.message : e}`);
  }
}

const VALID_CSV = `id,vendorId,vendorName,amount,date,approver,hourOfDay,isWeekend
TX-E2E-1,V-100,Acme,1250.00,2025-01-15,j.doe,10,false
TX-E2E-2,V-100,Acme,1300.00,2025-01-16,j.doe,11,false
TX-E2E-3,V-200,Beta,4800.50,2025-01-16,a.smith,14,false
TX-E2E-4,V-200,Beta,9900.00,2025-01-17,a.smith,17,false
TX-E2E-5,V-300,Gamma,220.00,2025-01-18,a.smith,9,false
`;

/* ---------- 1. Valid CSV ---------- */
await scenario("1. Upload valid CSV → ledger analysis uses only those txs", async () => {
  const parse = parseLedgerCsv(VALID_CSV);
  assert(parse.ok && parse.valid.length === 5, `valid count 5 got ${parse.valid.length}`);
  assert(parse.rejected.length === 0, "no rejects");
  const result = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: parse.valid });
  assert(result.transactionSource === "ledger");
  assert(result.transactions.length === 5);
  assert(result.structured.points.length === 5);
  assert(result.structured.points.every((p) => p.id.startsWith("TX-E2E-")));
  assertNoPlantedTxLeak(result, "s1");
  for (const id of agentTxIds(result)) {
    assert(id.startsWith("TX-E2E-"), `finding evidence ${id}`);
  }
});

/* ---------- 2. Missing transaction IDs ---------- */
await scenario("2. CSV with missing transaction IDs", async () => {
  const csv = `id,vendorId,amount
,V-1,100
TX-OK,V-1,200
,V-2,300
`;
  const parse = parseLedgerCsv(csv);
  assert(parse.valid.length === 1 && parse.valid[0].id === "TX-OK");
  assert(parse.rejected.filter((r) => r.reason === "missing_id").length === 2);
  assert(reasonsOf(parse).includes("missing_id"));
  const result = await runAnalysis("INVOICE_BATCH", "admin", {
    graphSource: "ledger",
    transactions: parse.valid,
  });
  assert(result.transactions.length === 1);
  assert(result.structured.points[0].id === "TX-OK");
  assertNoPlantedTxLeak(result, "s2");
});

/* ---------- 3. Missing vendor IDs ---------- */
await scenario("3. CSV with missing vendor IDs", async () => {
  const csv = `id,vendorId,amount
TX-1,,100
TX-2,V-2,200
TX-3,,50
`;
  const parse = parseLedgerCsv(csv);
  assert(parse.valid.length === 1 && parse.valid[0].id === "TX-2");
  assert(parse.rejected.filter((r) => r.reason === "missing_vendor_id").length === 2);
  const result = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: parse.valid });
  assert(result.transactions.every((t) => t.vendorId === "V-2"));
  assertNoPlantedTxLeak(result, "s3");
});

/* ---------- 4. Invalid amounts ---------- */
await scenario("4. CSV with invalid amounts", async () => {
  const csv = `id,vendorId,amount
TX-1,V-1,abc
TX-2,V-1,"$1,200.50"
TX-3,V-1,
TX-4,V-1,not-a-number
TX-5,V-1,42.5
`;
  const parse = parseLedgerCsv(csv);
  // Quoted $1,200.50 → commas/currency stripped → 1200.50
  assert(parse.valid.some((t) => t.id === "TX-5" && t.amount === 42.5));
  assert(parse.valid.some((t) => t.id === "TX-2" && t.amount === 1200.5));
  assert(parse.rejected.some((r) => r.reason === "invalid_amount"));
  assert(parse.rejected.some((r) => r.reason === "missing_amount"));
  assert(parse.valid.every((t) => Number.isFinite(t.amount)));
  const result = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: parse.valid });
  assert(result.structured.points.every((p) => Number.isFinite(p.amount)));
  assertNoPlantedTxLeak(result, "s4");
});

/* ---------- 5. Duplicate IDs ---------- */
await scenario("5. CSV with duplicate transaction IDs (first wins)", async () => {
  const csv = `id,vendorId,amount
TX-DUP,V-1,10
TX-DUP,V-2,99
TX-OK,V-3,5
TX-DUP,V-9,1
`;
  const parse = parseLedgerCsv(csv);
  assert(parse.valid.length === 2);
  assert(parse.valid.find((t) => t.id === "TX-DUP")?.amount === 10, "first occurrence kept");
  assert(parse.rejected.filter((r) => r.reason === "duplicate_id").length === 2);
  assert(parse.duplicateIds.includes("TX-DUP"));
  const result = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: parse.valid });
  assert(result.transactions.find((t) => t.id === "TX-DUP")?.amount === 10);
  assertNoPlantedTxLeak(result, "s5");
});

/* ---------- 6. Empty CSV ---------- */
await scenario("6. Empty CSV cannot trigger analysis", async () => {
  const empty = parseLedgerCsv("   ");
  assert(empty.malformed || !empty.ok);
  assert(empty.valid.length === 0);

  const headerOnly = parseLedgerCsv("id,vendorId,amount\n");
  assert(!headerOnly.ok && headerOnly.valid.length === 0);

  let threw = false;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: [] });
  } catch (e) {
    threw = e instanceof LedgerUploadRequiredError;
  }
  assert(threw, "empty ledger must refuse runAnalysis");
});

/* ---------- 7. Ledger mode without upload ---------- */
await scenario("7. Ledger mode without upload stays idle", async () => {
  const session = createSession();
  const sw = await sessionSwitch(session, "ledger");
  assert(sw.idle === true);
  assert(sw.message === LEDGER_UPLOAD_REQUIRED_MESSAGE);
  assert(session.analysis === null, "no stale analysis");
  const attempt = await sessionAnalyzeLedger(session);
  assert(attempt.idle === true && attempt.ok === false);
});

/* ---------- 8. Demo → Ledger ---------- */
await scenario("8. Switch Demo → Ledger clears demo findings; no planted leak", async () => {
  const session = createSession();
  session.analysis = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assertDemoPlanted(session.analysis, "s8-before");
  const plantedRunId = session.analysis.runId;

  const sw = await sessionSwitch(session, "ledger");
  assert(sw.idle === true);
  assert(session.analysis === null, "demo findings cleared");
  assert(session.analysis?.runId !== plantedRunId);

  // With upload after switch
  sessionUpload(session, VALID_CSV);
  const { ok, result } = await sessionAnalyzeLedger(session);
  assert(ok);
  assertNoPlantedTxLeak(result, "s8-after");
  assert(result.graphSource === "ledger");
});

/* ---------- 9. Ledger → Demo ---------- */
await scenario("9. Switch Ledger → Demo restores planted dataset; clears ledger txs", async () => {
  const session = createSession();
  await sessionSwitch(session, "ledger");
  sessionUpload(session, VALID_CSV);
  const { result: ledgerResult } = await sessionAnalyzeLedger(session);
  assert(ledgerResult.transactions.some((t) => t.id === "TX-E2E-1"));

  const sw = await sessionSwitch(session, "planted");
  assert(sw.ran);
  assert(session.ledgerTxs.length === 0, "ledger txs cleared");
  assert(session.ledgerUpload === null);
  assertDemoPlanted(session.analysis, "s9");
  assert(!session.analysis.structured.points.some((p) => p.id.startsWith("TX-E2E")));
  // Planted enrichment still present
  assert(GRAPH_EDGES.some((e) => e.kind === "related_party"));
  assert(session.analysis.graph.anomalies.some((a) => a.kind === "related_party" || a.kind === "cycle"));
});

/* ---------- 10. New ledger after previous analysis ---------- */
await scenario("10. Upload new ledger after analyzing previous — no stale txs/findings", async () => {
  const session = createSession();
  await sessionSwitch(session, "ledger");
  sessionUpload(session, VALID_CSV, "first.csv");
  const first = await sessionAnalyzeLedger(session);
  assert(first.ok);
  const firstIds = first.result.transactions.map((t) => t.id).sort().join(",");
  assert(firstIds.includes("TX-E2E-1"));
  const firstRunId = first.result.runId;

  const secondCsv = `id,vendorId,vendorName,amount
TX-NEW-1,V-9,NewCo,111
TX-NEW-2,V-9,NewCo,222
TX-NEW-3,V-8,Other,333
TX-NEW-4,V-8,Other,444
`;
  const parse2 = sessionUpload(session, secondCsv, "second.csv");
  assert(parse2.valid.length === 4);
  assert(session.analysis === null, "stale analysis cleared on new upload");
  assert(session.ledgerTxs.every((t) => t.id.startsWith("TX-NEW-")));
  assert(!session.ledgerTxs.some((t) => t.id.startsWith("TX-E2E")));

  const second = await sessionAnalyzeLedger(session);
  assert(second.ok);
  assert(second.result.runId !== firstRunId);
  assert(second.result.transactions.length === 4);
  assert(second.result.transactions.every((t) => t.id.startsWith("TX-NEW-")));
  assert(second.result.structured.points.every((p) => p.id.startsWith("TX-NEW-")));
  assertNoPlantedTxLeak(second.result, "s10");
  for (const id of agentTxIds(second.result)) {
    assert(id.startsWith("TX-NEW-"), `stale evidence ${id}`);
  }
});

/* ---------- Extra: invalid-only upload cannot analyze ---------- */
await scenario("Extra. All-invalid CSV cannot analyze", async () => {
  const csv = `id,vendorId,amount
,V-1,x
TX-bad!,V-1,10
`;
  const parse = parseLedgerCsv(csv);
  assert(parse.valid.length === 0);
  let threw = false;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: parse.valid });
  } catch (e) {
    threw = e instanceof LedgerUploadRequiredError;
  }
  assert(threw);
});

console.log("\n" + JSON.stringify({ passed: report.passed.length, failed: report.failed.length, failedDetail: report.failed }, null, 2));

if (report.failed.length) {
  process.exitCode = 1;
  throw new Error(`${report.failed.length} E2E scenario(s) failed`);
}
console.log("\nAll E2E Demo/Ledger scenarios passed.");
