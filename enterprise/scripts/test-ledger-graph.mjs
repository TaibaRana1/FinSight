/**
 * Ledger → graph generation tests.
 * Run: npm run test:ledger-graph
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { buildGraphFromLedger } = await import("../src/lib/finsight/engine/ledgerGraph.ts");
const { analyzeGraph } = await import("../src/lib/finsight/engine/graph.ts");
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

const results = {};

/* Empty ledger */
{
  const g = buildGraphFromLedger([]);
  assert(g.source === "ledger");
  assert(g.stats.usedCount === 0 && g.stats.paymentEdgeCount === 0);
  assert(g.edges.length === 0);
  assert(g.nodes.some((n) => n.type === "company"), "company node still present");
  const analyzed = analyzeGraph(g.nodes, g.edges);
  assert(analyzed.anomalies.filter((a) => a.kind === "cycle").length === 0);
  assert(analyzed.anomalies.filter((a) => a.kind === "shared_account").length === 0);
  assert(analyzed.anomalies.filter((a) => a.kind === "related_party").length === 0);
}

/* Valid ledger → company→vendor payment + approval edges; correct direction */
{
  const g = buildGraphFromLedger([
    tx({ id: "TX-1", vendorId: "V-A", vendorName: "Alpha", amount: 50, approver: "j.doe" }),
    tx({ id: "TX-2", vendorId: "V-A", vendorName: "Alpha", amount: 75, approver: "j.doe" }),
    tx({ id: "TX-3", vendorId: "V-B", vendorName: "Beta", amount: 20, approver: "a.smith" }),
  ]);
  assert(g.stats.usedCount === 3);
  assert(g.stats.vendorCount === 2);
  assert(g.stats.paymentEdgeCount === 2);
  assert(g.stats.approvalEdgeCount === 2);

  const payA = g.edges.find((e) => e.kind === "payment" && e.target === "V-A");
  assert(payA && payA.source === "SYS", "payment must be company → vendor");
  assert(payA.weight === 2, "multiple txs to same vendor aggregate into one directed edge");
  assert(g.paymentEvidence[payA.id].includes("TX-1") && g.paymentEvidence[payA.id].includes("TX-2"));

  const vendorVendor = g.edges.filter(
    (e) => e.kind === "payment" && e.source.startsWith("V-") && e.target.startsWith("V-")
  );
  assert(vendorVendor.length === 0, "must NOT create vendor→vendor edges from company ledger");

  assert(!g.edges.some((e) => e.kind === "shared_account"), "no fabricated shared accounts");
  assert(!g.edges.some((e) => e.kind === "related_party"), "no fabricated related parties");
  assert(!g.nodes.some((n) => n.type === "account"), "no account nodes without ledger account fields");

  results.basic = { paymentEdgeCount: g.stats.paymentEdgeCount, approvalEdgeCount: g.stats.approvalEdgeCount };
}

/* Missing vendor id / missing tx id / invalid amount → skipped, no false edges */
{
  const g = buildGraphFromLedger([
    tx({ id: "TX-OK", vendorId: "V-OK", vendorName: "Ok Vendor", amount: 10 }),
    tx({ id: "TX-BAD1", vendorId: "", vendorName: "No Id", amount: 10 }),
    tx({ id: "", vendorId: "V-X", vendorName: "No TxId", amount: 10 }),
    tx({ id: "TX-BAD2", vendorId: "V-Y", vendorName: "Bad Amt", amount: NaN }),
    null,
    undefined,
  ]);
  assert(g.stats.usedCount === 1, `expected 1 used, got ${g.stats.usedCount}`);
  assert(g.stats.skippedCount >= 3, "invalid rows should be skipped");
  assert(g.stats.vendorCount === 1);
  assert(g.edges.filter((e) => e.kind === "payment").every((e) => e.target === "V-OK"));
}

/* Unrelated vendors: separate company→vendor edges only */
{
  const g = buildGraphFromLedger([
    tx({ id: "TX-1", vendorId: "V-1", vendorName: "One", amount: 10 }),
    tx({ id: "TX-2", vendorId: "V-2", vendorName: "Two", amount: 10 }),
  ]);
  assert(g.stats.paymentEdgeCount === 2);
  assert(g.edges.every((e) => e.kind !== "payment" || e.source === "SYS"));
}

/* Shared accounts only when account evidence exists — ledger has none */
{
  const g = buildGraphFromLedger([
    tx({ id: "TX-1", vendorId: "V-1", amount: 10 }),
    tx({ id: "TX-2", vendorId: "V-2", amount: 10 }),
  ]);
  const analyzed = analyzeGraph(g.nodes, g.edges);
  assert(analyzed.anomalies.filter((a) => a.kind === "shared_account").length === 0);
}

/* Demo ledger is compatible with analyzeGraph (no crash; no fabricated cycles/RP/shared) */
{
  const g = buildGraphFromLedger(TRANSACTIONS);
  assert(g.stats.usedCount === TRANSACTIONS.length);
  assert(g.stats.vendorCount >= 1);
  assert(g.source === "ledger");
  const analyzed = analyzeGraph(g.nodes, g.edges);
  assert(Array.isArray(analyzed.pagerank));
  assert(analyzed.anomalies.filter((a) => a.kind === "cycle").length === 0, "demo ledger has no V2V cycles");
  assert(analyzed.anomalies.filter((a) => a.kind === "shared_account").length === 0);
  assert(analyzed.anomalies.filter((a) => a.kind === "related_party").length === 0);
  // Degree/concentration/PageRank may or may not fire — must not invent RP/shared/cycle
  results.demoLedger = {
    vendors: g.stats.vendorCount,
    payments: g.stats.paymentEdgeCount,
    anomalyKinds: [...new Set(analyzed.anomalies.map((a) => a.kind))],
  };
}

/* Payment direction preserved under analyzeGraph PageRank (company sources, vendors targets) */
{
  const g = buildGraphFromLedger([
    tx({ id: "TX-1", vendorId: "V-HOT", vendorName: "Hot", amount: 10, approver: "a" }),
    tx({ id: "TX-2", vendorId: "V-HOT", vendorName: "Hot", amount: 10, approver: "a" }),
    tx({ id: "TX-3", vendorId: "V-HOT", vendorName: "Hot", amount: 10, approver: "a" }),
    tx({ id: "TX-4", vendorId: "V-COLD", vendorName: "Cold", amount: 10, approver: "b" }),
  ]);
  const analyzed = analyzeGraph(g.nodes, g.edges);
  const hot = analyzed.pagerank.find((p) => p.nodeId === "V-HOT");
  const cold = analyzed.pagerank.find((p) => p.nodeId === "V-COLD");
  assert(hot && cold && hot.score >= cold.score, "more inbound payment mass should not rank below quieter vendor");
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
