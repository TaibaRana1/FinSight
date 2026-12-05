/**
 * Structured transaction pipeline — mode isolation & ledger DBSCAN tests.
 * Run: npm run test:structured
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const {
  runAnalysis,
  runStructuredPipeline,
  resolveTransactionCorpus,
  sanitizeLedgerTransactions,
} = await import("../src/lib/finsight/engine/orchestrator.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function tx(partial) {
  return {
    id: "TX-X",
    date: "2025-01-01",
    vendorId: "V-1",
    vendorName: "Vendor One",
    amount: 100,
    category: "General",
    department: "Ops",
    approver: "a.user",
    hourOfDay: 10,
    isWeekend: false,
    ...partial,
  };
}

function findingIds(result) {
  return result.agents.flatMap((a) => a.findings.map((f) => f.id));
}

function ledgerTxEvidenceIds(result) {
  const fromAgents = result.agents
    .flatMap((a) => a.findings.flatMap((f) => f.evidenceRefs))
    .filter((id) => id.startsWith("TX-"));
  return fromAgents;
}

const results = {};

/* ======================== Field / sanitize audit helpers ======================== */
{
  const cleaned = sanitizeLedgerTransactions([
    null,
    { id: "", vendorId: "V-1", amount: 10 },
    { id: "TX-BAD", vendorId: "V-1", amount: NaN },
    { id: "TX-BAD2", vendorId: "", amount: 10 },
    tx({ id: "TX-OK", amount: 250, vendorId: "V-OK", vendorName: "Ok Co", hourOfDay: undefined, isWeekend: undefined }),
  ]);
  assert(cleaned.length === 1, "invalid rows skipped");
  assert(cleaned[0].id === "TX-OK");
  assert(cleaned[0].hourOfDay === 12, "missing hourOfDay → neutral midday, not fabricated off-hours");
  assert(cleaned[0].isWeekend === false, "missing isWeekend → false (neutral)");
  results.sanitize = { kept: cleaned.length };
}

/* ======================== Demo / planted mode ======================== */
{
  const demo = await runAnalysis("10-K", "admin");
  assert(demo.transactionSource === "planted");
  assert(demo.transactions === TRANSACTIONS || demo.transactions.length === TRANSACTIONS.length);
  assert(demo.structured.points.length === TRANSACTIONS.length);
  assert(demo.structured.noiseCount > 0, "planted demo still produces DBSCAN noise");
  const ids = new Set(demo.structured.points.map((p) => p.id));
  assert(ids.has("TX-1001") && ids.has("TX-1044"), "planted TX ids reach DBSCAN");

  const direct = runStructuredPipeline();
  assert(direct.points.length === TRANSACTIONS.length, "runStructuredPipeline() default remains planted");
  assert(direct.noiseCount === demo.structured.noiseCount, "demo DBSCAN compatible with default structured");

  // Agent ledger findings still present in demo
  const agents = findingIds(demo);
  assert(agents.includes("F-INV-001"), "demo agent behaviour preserved");
  assert(agents.includes("F-PAY-004") || agents.includes("F-INV-001"));

  results.demo = {
    points: demo.structured.points.length,
    noise: demo.structured.noiseCount,
    agentCount: agents.length,
  };
}

/* ======================== Ledger mode — supplied corpus ======================== */
{
  const custom = [
    tx({ id: "TX-L-1", vendorId: "V-A", vendorName: "Alpha", amount: 500, hourOfDay: 10 }),
    tx({ id: "TX-L-2", vendorId: "V-A", vendorName: "Alpha", amount: 520, hourOfDay: 11 }),
    tx({ id: "TX-L-3", vendorId: "V-B", vendorName: "Beta", amount: 480, hourOfDay: 10 }),
    tx({ id: "TX-L-4", vendorId: "V-B", vendorName: "Beta", amount: 510, hourOfDay: 9 }),
    tx({ id: "TX-L-5", vendorId: "V-C", vendorName: "Gamma", amount: 490, hourOfDay: 14 }),
    tx({ id: "TX-L-OUT", vendorId: "V-C", vendorName: "Gamma", amount: 48_000, hourOfDay: 23, isWeekend: true }),
  ];
  const r = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: custom });
  assert(r.transactionSource === "ledger");
  assert(r.transactions.length === 6);
  assert(r.structured.points.length === 6, "DBSCAN sees supplied ledger rows only");
  assert(r.structured.points.every((p) => p.id.startsWith("TX-L-")), "only ledger ids");
  assert(!r.structured.points.some((p) => p.id.startsWith("TX-10")), "no planted TX-10xx leakage");
  assert(r.structured.points.some((p) => p.id === "TX-L-OUT" && p.amount === 48_000), "amounts preserved");
  assert(r.structured.points.find((p) => p.id === "TX-L-1")?.vendorId === "V-A", "vendor ids preserved");

  // Agent TX evidence must not cite planted ids
  const evidence = ledgerTxEvidenceIds(r);
  for (const id of evidence) {
    assert(id.startsWith("TX-L-"), `ledger agent evidence must be ledger ids, got ${id}`);
  }
  assert(!evidence.some((id) => /^TX-10\d\d$/.test(id)), "no planted TX evidence in ledger mode");

  results.ledgerCustom = {
    points: r.structured.points.length,
    noise: r.structured.noiseCount,
    evidenceSample: evidence.slice(0, 5),
  };
}

/* Empty ledger — analysis refused (no structured / agent run) */
{
  const { LedgerUploadRequiredError, LEDGER_UPLOAD_REQUIRED_MESSAGE } = await import(
    "../src/lib/finsight/engine/orchestrator.ts"
  );
  let err = null;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: [] });
  } catch (e) {
    err = e;
  }
  assert(err instanceof LedgerUploadRequiredError, "empty ledger must refuse runAnalysis");
  assert(err.message === LEDGER_UPLOAD_REQUIRED_MESSAGE);
  results.empty = { refused: true };
}

/* Insufficient sample — no unsupported noise anomalies */
{
  const tiny = [
    tx({ id: "TX-T-1", amount: 100 }),
    tx({ id: "TX-T-2", amount: 50_000, hourOfDay: 23, isWeekend: true }),
  ];
  const r = await runAnalysis("INVOICE_BATCH", "admin", { graphSource: "ledger", transactions: tiny });
  assert(r.structured.points.length === 2);
  assert(r.structured.noiseCount === 0, "below minPts must not flag noise anomalies");
  assert(r.structured.clusters.length === 0);
  results.insufficient = { points: 2, noise: r.structured.noiseCount };
}

/* Invalid rows skipped */
{
  const mixed = [
    tx({ id: "TX-GOOD-1", amount: 200 }),
    tx({ id: "TX-GOOD-2", amount: 210 }),
    tx({ id: "TX-GOOD-3", amount: 190 }),
    tx({ id: "TX-GOOD-4", amount: 205 }),
    { id: "TX-BAD", vendorId: "V-1", amount: "nope" },
    tx({ id: "TX-GOOD-5", amount: 40_000, hourOfDay: 22 }),
  ];
  const r = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: mixed });
  assert(r.transactions.length === 5, "invalid amount skipped");
  assert(!r.structured.points.some((p) => p.id === "TX-BAD"));
  assert(r.structured.points.length === 5);
  results.invalidSkip = { kept: r.transactions.length };
}

/* Missing optional timing — safe neutral features */
{
  const rows = [
    tx({ id: "TX-M-1", amount: 1000, hourOfDay: undefined, isWeekend: undefined }),
    tx({ id: "TX-M-2", amount: 1100 }),
    tx({ id: "TX-M-3", amount: 1050 }),
    tx({ id: "TX-M-4", amount: 1080 }),
    tx({ id: "TX-M-5", amount: 1020 }),
  ];
  // Pass raw-ish objects through sanitize via runAnalysis
  const r = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: rows.map(({ hourOfDay, isWeekend, ...rest }) => rest),
  });
  assert(r.transactions.every((t) => t.hourOfDay === 12 && t.isWeekend === false));
  assert(r.structured.points.every((p) => p.y === 0 || p.y >= 0), "timing risk computed");
  assert(r.structured.points.every((p) => p.y < 0.5), "neutral timing should not look off-hours");
  results.missingTiming = { points: r.structured.points.length };
}

/* ======================== Mode isolation ======================== */
{
  const planted = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: [tx({ id: "TX-ISO-A", vendorId: "V-ISO", amount: 333 }), tx({ id: "TX-ISO-B", amount: 334 }), tx({ id: "TX-ISO-C", amount: 335 }), tx({ id: "TX-ISO-D", amount: 336 })],
  });
  const ledger2 = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: [tx({ id: "TX-ISO-Z", amount: 999 }), tx({ id: "TX-ISO-Y", amount: 998 }), tx({ id: "TX-ISO-X", amount: 997 }), tx({ id: "TX-ISO-W", amount: 996 })],
  });

  assert(planted.transactionSource === "planted");
  assert(ledger.transactionSource === "ledger");
  assert(!ledger.structured.points.some((p) => p.id.startsWith("TX-10")), "no planted leakage into ledger");
  assert(!planted.structured.points.some((p) => p.id.startsWith("TX-ISO")), "no ledger leakage into planted");
  assert(ledger.structured.points.every((p) => p.id.startsWith("TX-ISO-A") || p.id.startsWith("TX-ISO-B") || p.id.startsWith("TX-ISO-C") || p.id.startsWith("TX-ISO-D")));
  assert(ledger2.structured.points.every((p) => ["TX-ISO-Z", "TX-ISO-Y", "TX-ISO-X", "TX-ISO-W"].includes(p.id)));
  assert(!ledger2.structured.points.some((p) => p.id === "TX-ISO-A"), "no stale txs from prior ledger run");

  const corpus = resolveTransactionCorpus("ledger", {});
  assert(corpus.transactions.length === 0, "resolveTransactionCorpus ledger without options → empty");
  const plantedCorpus = resolveTransactionCorpus("planted", { transactions: [tx({ id: "TX-IGNORE" })] });
  assert(plantedCorpus.transactions.length === TRANSACTIONS.length, "planted ignores custom txs");

  results.isolation = {
    plantedPoints: planted.structured.points.length,
    ledgerPoints: ledger.structured.points.length,
    ledger2Points: ledger2.structured.points.length,
  };
}

/* Explicit ledger using demo file still keeps graph+structured aligned */
{
  const r = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: TRANSACTIONS });
  assert(r.structured.points.length === TRANSACTIONS.length);
  assert(r.ledgerGraphMeta.usedCount === TRANSACTIONS.length || r.ledgerGraphMeta.usedCount > 0);
  assert(r.structured.points.map((p) => p.id).sort().join() === r.transactions.map((t) => t.id).sort().join());
  results.aligned = true;
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nAll structured pipeline tests passed.");
