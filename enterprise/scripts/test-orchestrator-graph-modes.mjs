/**
 * Orchestrator dual graph-source integration tests.
 * Run: npm run test:orchestrator-graph
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { GRAPH_NODES, GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const { buildGraphFromLedger } = await import("../src/lib/finsight/engine/ledgerGraph.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function findingIds(result) {
  return result.agents.flatMap((a) => a.findings.map((f) => f.id));
}

function anomalyKinds(result) {
  return result.graph.anomalies.map((a) => a.kind);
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

/* ======================== Demo / planted mode (default) ======================== */
{
  const demo = await runAnalysis("10-K", "admin");
  assert(demo.graphSource === "planted", "default graphSource must be planted");
  assert(demo.graphSourceLabel === "Demo / Planted Graph", "default label");
  assert(demo.transactionSource === "planted", "demo uses planted transactions");
  assert(demo.documentSource === "planted", "demo uses planted documents");
  assert(demo.transactions.length === TRANSACTIONS.length, "demo structured corpus is planted TRANSACTIONS");
  assert(demo.structured.points.length === TRANSACTIONS.length, "DBSCAN sees planted txs");
  assert(demo.ledgerGraphMeta === undefined, "planted mode has no ledgerGraphMeta");

  const kinds = new Set(anomalyKinds(demo));
  assert(kinds.has("cycle"), "planted demo must retain cycle anomalies");
  assert(kinds.has("shared_account"), "planted demo must retain shared_account anomalies");
  assert(kinds.has("related_party"), "planted demo must retain related_party anomalies");

  const ids = findingIds(demo);
  assert(ids.some((id) => id === "F-PAY-005" || id.startsWith("F-PAY-005-")), "planted cycle agent finding");
  assert(ids.some((id) => id === "F-VEN-001" || id.startsWith("F-VEN-001-")), "planted vendor cycle finding");
  assert(ids.some((id) => id === "F-VEN-002" || id.startsWith("F-VEN-002-")), "planted shared-account agent finding");
  assert(ids.some((id) => id === "F-DIS-001" || id.startsWith("F-DIS-001-")), "planted related-party agent finding");

  // Demo graph topology still matches planted enrichment edges (not ledger-only star).
  assert(
    demo.graph.edges.some((e) => e.kind === "payment" && e.source.startsWith("V-") && e.target.startsWith("V-")),
    "planted mode keeps vendor→vendor enrichment payments"
  );
  assert(demo.graph.edges.some((e) => e.kind === "shared_account"), "planted shared_account edge present");
  assert(demo.graph.edges.some((e) => e.kind === "related_party"), "planted related_party edge present");

  results.demo = {
    anomalies: demo.graph.anomalies.length,
    kinds: [...kinds].sort(),
    agentFindings: ids.length,
  };
}

/* Explicit planted option equals default */
{
  const a = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  const b = await runAnalysis("10-K", "admin");
  assert(a.graphSource === "planted" && b.graphSource === "planted");
  assert(a.graph.anomalies.length === b.graph.anomalies.length);
  assert(
    a.graph.anomalies.map((x) => x.id).join() === b.graph.anomalies.map((x) => x.id).join(),
    "explicit planted must match default"
  );
}

/* Ledger mode without supplied txs — refuse analysis (no planted fallback, no pipeline) */
{
  const { LedgerUploadRequiredError, LEDGER_UPLOAD_REQUIRED_MESSAGE } = await import(
    "../src/lib/finsight/engine/orchestrator.ts"
  );
  let threw = false;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger" });
  } catch (e) {
    threw = true;
    assert(e instanceof LedgerUploadRequiredError, "must throw LedgerUploadRequiredError");
    assert(String(e.message) === LEDGER_UPLOAD_REQUIRED_MESSAGE);
  }
  assert(threw, "ledger without txs must not run analysis");
}

/* ======================== Ledger mode (explicit corpus) ======================== */
{
  const ledger = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: TRANSACTIONS });
  assert(ledger.graphSource === "ledger", "ledger mode selected");
  assert(ledger.graphSourceLabel === "Ledger-Generated Graph");
  assert(ledger.transactionSource === "ledger");
  assert(ledger.documentSource === "ledger", "ledger documentSource");
  assert(
    !findingIds(ledger).some((id) => id === "F-PAY-002" || id.startsWith("F-PAY-002-")),
    "ledger without docs must not emit planted BEC findings"
  );
  assert(
    !findingIds(ledger).some((id) => id === "F-REV-001" || id.startsWith("F-REV-001-")),
    "ledger without docs must not emit planted bill-and-hold findings"
  );
  assert(ledger.transactions.length === TRANSACTIONS.length, "explicit ledger corpus reaches pipeline");
  assert(ledger.structured.points.length === TRANSACTIONS.length, "DBSCAN uses supplied ledger rows");
  assert(ledger.ledgerGraphMeta, "ledgerGraphMeta required");
  assert(ledger.ledgerGraphMeta.usedCount > 0, "supplied TRANSACTIONS should produce ledger edges");
  assert(ledger.ledgerGraphMeta.paymentEdgeCount > 0, "payment edges from ledger");
  assert(ledger.ledgerGraphMeta.paymentEvidence, "paymentEvidence preserved in metadata");
  // Structured points must only reference supplied ledger ids
  const plantedOnlyId = "TX-1031";
  assert(ledger.structured.points.some((p) => p.id === plantedOnlyId));
  assert(ledger.structured.points.every((p) => TRANSACTIONS.some((t) => t.id === p.id)));

  const kinds = anomalyKinds(ledger);
  assert(!kinds.includes("cycle"), "ledger must not report unsupported cycles");
  assert(!kinds.includes("shared_account"), "ledger must not report unsupported shared accounts");
  assert(!kinds.includes("related_party"), "ledger must not report unsupported related parties");

  assert(
    !ledger.graph.edges.some((e) => e.kind === "payment" && e.source.startsWith("V-") && e.target.startsWith("V-")),
    "ledger must not fabricate vendor→vendor payments"
  );
  assert(!ledger.graph.edges.some((e) => e.kind === "shared_account"), "no shared_account edges in ledger graph");
  assert(!ledger.graph.edges.some((e) => e.kind === "related_party"), "no related_party edges in ledger graph");

  // Payment vs approval distinguishable; payments are company→vendor.
  const payments = ledger.graph.edges.filter((e) => e.kind === "payment");
  const approvals = ledger.graph.edges.filter((e) => e.kind === "approval");
  assert(payments.length === ledger.ledgerGraphMeta.paymentEdgeCount);
  assert(approvals.length === ledger.ledgerGraphMeta.approvalEdgeCount);
  assert(payments.every((e) => e.source === "SYS"), "ledger payments must be company→vendor");
  assert(approvals.every((e) => e.source.startsWith("EMP-")), "approvals remain employee→vendor");

  // Evidence: each payment edge maps to transaction ids.
  for (const e of payments) {
    const ids = ledger.ledgerGraphMeta.paymentEvidence[e.id];
    assert(Array.isArray(ids) && ids.length > 0, `payment evidence missing for ${e.id}`);
    assert(ids.every((id) => id.startsWith("TX-")), `payment evidence must be TX ids for ${e.id}`);
  }

  // Agents must not emit graph-cycle / shared-account / related-party findings from fabricated graph anomalies.
  const ids = findingIds(ledger);
  assert(!ids.some((id) => id === "F-PAY-005" || id.startsWith("F-PAY-005-")), "no cycle payment finding in ledger mode");
  assert(!ids.some((id) => id === "F-VEN-001" || id.startsWith("F-VEN-001-")), "no cycle vendor finding in ledger mode");
  assert(!ids.some((id) => id === "F-VEN-002" || id.startsWith("F-VEN-002-")), "no shared-account finding in ledger mode");
  assert(!ids.some((id) => id === "F-DIS-001" || id.startsWith("F-DIS-001-")), "no related-party graph finding in ledger mode");

  // Concentration / degree from approvals alone must not appear — analyzeGraph saw payment edges only.
  // Approvals are still present on the returned GraphResult for UI, but anomalies come from payment topology.
  results.ledger = {
    anomalies: ledger.graph.anomalies.length,
    kinds: [...new Set(kinds)].sort(),
    paymentEdges: payments.length,
    approvalEdges: approvals.length,
    evidenceKeys: Object.keys(ledger.ledgerGraphMeta.paymentEvidence).length,
  };
}

/* Custom ledger transactions — direction + no fabrications */
{
  const custom = [
    tx({ id: "TX-LG-1", vendorId: "V-AAA", vendorName: "Alpha Co", amount: 40, approver: "j.doe" }),
    tx({ id: "TX-LG-2", vendorId: "V-AAA", vendorName: "Alpha Co", amount: 60, approver: "j.doe" }),
    tx({ id: "TX-LG-3", vendorId: "V-BBB", vendorName: "Beta LLC", amount: 25, approver: "a.smith" }),
  ];
  const r = await runAnalysis("INVOICE_BATCH", "analyst", { graphSource: "ledger", transactions: custom });
  assert(r.graphSource === "ledger");
  assert(r.ledgerGraphMeta.usedCount === 3);
  assert(r.ledgerGraphMeta.vendorCount === 2);
  assert(r.ledgerGraphMeta.paymentEdgeCount === 2);
  assert(r.ledgerGraphMeta.approvalEdgeCount === 2);

  const payA = r.graph.edges.find((e) => e.kind === "payment" && e.target === "V-AAA");
  assert(payA && payA.source === "SYS" && payA.weight === 2);
  assert(r.ledgerGraphMeta.paymentEvidence[payA.id].includes("TX-LG-1"));
  assert(r.ledgerGraphMeta.paymentEvidence[payA.id].includes("TX-LG-2"));

  assert(!anomalyKinds(r).includes("cycle"));
  assert(!anomalyKinds(r).includes("shared_account"));
  assert(!anomalyKinds(r).includes("related_party"));
  results.customLedger = { paymentEdgeCount: r.ledgerGraphMeta.paymentEdgeCount };
}

/* Empty ledger — pipeline refused (no DBSCAN/graph/agents run) */
{
  const { LedgerUploadRequiredError } = await import("../src/lib/finsight/engine/orchestrator.ts");
  let threw = false;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: [] });
  } catch (e) {
    threw = e instanceof LedgerUploadRequiredError;
  }
  assert(threw, "empty ledger must refuse analysis entirely");
  results.emptyLedger = { refused: true };
}

/* ======================== Mode isolation ======================== */
{
  const planted = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: [tx({ id: "TX-ISO-1", vendorId: "V-ISO", vendorName: "Isolation Vendor", amount: 10 })],
  });

  assert(planted.graphSource !== ledger.graphSource);
  assert(
    planted.graph.edges.some((e) => e.id === "E-C1" || (e.source === "V-2078" && e.target === "V-3045")),
    "planted enrichment cycle edge remains"
  );
  assert(
    !ledger.graph.nodes.some((n) => n.id === "V-2078") ||
      !ledger.graph.edges.some((e) => e.kind === "payment" && e.source === "V-2078"),
    "custom ledger must not inherit planted V2V cycle topology"
  );
  assert(ledger.graph.nodes.some((n) => n.id === "V-ISO"), "ledger custom vendor present");
  assert(!planted.graph.nodes.some((n) => n.id === "V-ISO"), "planted graph unchanged by ledger run");

  // Planted dataset module remains intact (reference equality / length).
  assert(GRAPH_NODES.length > 0 && GRAPH_EDGES.length > 0);
  const rebuilt = buildGraphFromLedger(TRANSACTIONS);
  assert(rebuilt.source === "ledger");
  assert(!rebuilt.edges.some((e) => e.kind === "shared_account"));

  results.isolation = {
    plantedNodes: planted.graph.nodes.length,
    ledgerNodes: ledger.graph.nodes.length,
    plantedHasCycle: anomalyKinds(planted).includes("cycle"),
    ledgerHasCycle: anomalyKinds(ledger).includes("cycle"),
  };
}

/* Approval edges must not drive false payment concentration findings */
{
  // Many approvals to one vendor, single payment — analyzeGraph uses payment-only edges.
  const txs = [
    tx({ id: "TX-CONC-1", vendorId: "V-HOT", vendorName: "Hot Vendor", amount: 100, approver: "a1" }),
  ];
  // buildGraphFromLedger creates one approval per unique approver; add many txs same vendor different approvers
  for (let i = 2; i <= 20; i++) {
    txs.push(
      tx({
        id: `TX-CONC-${i}`,
        vendorId: "V-HOT",
        vendorName: "Hot Vendor",
        amount: 50 + i,
        approver: `approver${i}`,
      })
    );
  }
  const r = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: txs });
  const approvalEdges = r.graph.edges.filter((e) => e.kind === "approval");
  assert(approvalEdges.length >= 15, "many approval edges present for UI");
  // Payment topology is a star SYS→V-HOT only — no concentration among vendors from approvals.
  const conc = r.graph.anomalies.filter((a) => a.kind === "concentration");
  // If concentration fires, it must not be solely because of EMP→vendor approval mass.
  for (const a of conc) {
    assert(
      !a.nodeIds.every((id) => id.startsWith("EMP-")),
      "concentration must not be approval-employee driven"
    );
  }
  results.approvalIsolation = {
    approvals: approvalEdges.length,
    concentrations: conc.length,
    anomalyKinds: [...new Set(anomalyKinds(r))].sort(),
  };
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nAll orchestrator graph-mode tests passed.");
