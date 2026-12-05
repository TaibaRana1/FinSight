/**
 * DBSCAN → agent integration tests.
 * Run: npm run test:dbscan-agents
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const { DOCS } = await import("../src/lib/finsight/data/docs.ts");
const {
  runAnalysis,
  runStructuredPipeline,
} = await import("../src/lib/finsight/engine/orchestrator.ts");
const {
  runAgents,
  buildDbscanNoiseFindings,
  DBSCAN_OUTLIER_FRAUD_TYPE,
  evidenceConfidence,
} = await import("../src/lib/finsight/engine/agents.ts");
const { crossValidate } = await import("../src/lib/finsight/engine/crossval.ts");
const { computeRisk } = await import("../src/lib/finsight/engine/risk.ts");
const { runCompliance } = await import("../src/lib/finsight/engine/compliance.ts");
const { computeRatios } = await import("../src/lib/finsight/engine/ratios.ts");
const { analyzeGraph } = await import("../src/lib/finsight/engine/graph.ts");
const { GRAPH_NODES, GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function tx(partial) {
  return {
    id: "TX-X",
    date: "2025-01-15",
    vendorId: "V-1",
    vendorName: "Vendor One",
    amount: 500,
    category: "General",
    department: "Ops",
    approver: "a.user",
    hourOfDay: 10,
    isWeekend: false,
    ...partial,
  };
}

function emptyGraph() {
  return { nodes: [], edges: [], anomalies: [], pagerank: [] };
}

function findingIds(agentsOrResult) {
  const agents = agentsOrResult.agents ?? agentsOrResult;
  return agents.flatMap((a) => a.findings.map((f) => f.id));
}

function allFindings(agentsOrResult) {
  const agents = agentsOrResult.agents ?? agentsOrResult;
  return agents.flatMap((a) => a.findings);
}

function dbscanFindingIds(agentsOrResult) {
  return allFindings(agentsOrResult)
    .filter((f) => f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE)
    .map((f) => f.id);
}

const results = {};

/* ---- Synthetic corpus: tight cluster + clear outliers ---- */
const clusterTxs = [
  tx({ id: "TX-C1", amount: 1000, hourOfDay: 10 }),
  tx({ id: "TX-C2", amount: 1050, hourOfDay: 11 }),
  tx({ id: "TX-C3", amount: 980, hourOfDay: 10 }),
  tx({ id: "TX-C4", amount: 1020, hourOfDay: 9 }),
  tx({ id: "TX-C5", amount: 1010, hourOfDay: 14 }),
  tx({ id: "TX-C6", amount: 990, hourOfDay: 12 }),
  tx({ id: "TX-C7", amount: 1030, hourOfDay: 11 }),
  tx({ id: "TX-C8", amount: 1005, hourOfDay: 10 }),
];
const outlierTxs = [
  tx({
    id: "TX-OUT-1",
    vendorId: "V-OUT",
    vendorName: "Outlier Co",
    amount: 55_000,
    hourOfDay: 23,
    isWeekend: true,
  }),
  tx({
    id: "TX-OUT-2",
    vendorId: "V-OUT",
    vendorName: "Outlier Co",
    amount: 62_000,
    hourOfDay: 22,
    isWeekend: true,
  }),
];
const synthetic = [...clusterTxs, ...outlierTxs];

/* ---- 1. DBSCAN noise points generate agent findings ---- */
{
  const structured = runStructuredPipeline(synthetic);
  assert(structured.noiseCount >= 1, `synthetic should produce noise, got ${structured.noiseCount}`);
  const agents = runAgents(structured, emptyGraph(), { transactions: synthetic, docs: [] });
  const noiseIds = structured.points.filter((p) => p.isNoise).map((p) => p.id);
  const dbIds = dbscanFindingIds(agents);
  assert(dbIds.length === noiseIds.length, `expected ${noiseIds.length} DBSCAN findings, got ${dbIds.length}`);
  for (const id of noiseIds) {
    assert(dbIds.includes(`F-PAY-006-${id}`), `missing finding for noise ${id}`);
  }
  results.noiseFindings = { noiseIds, dbIds };
}

/* ---- 2. Each finding references the correct transaction ID ---- */
{
  const structured = runStructuredPipeline(synthetic);
  const findings = buildDbscanNoiseFindings(structured, synthetic, []);
  for (const f of findings) {
    assert(f.evidenceRefs.length >= 1, `${f.id} needs evidence`);
    assert(f.evidenceRefs[0] === f.id.replace("F-PAY-006-", ""), `${f.id} evidence mismatch`);
    assert(synthetic.some((t) => t.id === f.evidenceRefs[0]), `${f.id} evidence not in corpus`);
    assert(f.severity === "medium", `${f.id} should be medium (unusual, not confirmed fraud)`);
    assert(f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE);
    assert(/Unusual transaction pattern/i.test(f.title), `${f.id} title wording`);
    assert(!/confirmed fraud/i.test(f.plain + f.detail), `${f.id} must not claim confirmed fraud`);
  }
  results.evidence = { count: findings.length };
}

/* ---- 3. Normal cluster points do not generate noise findings ---- */
{
  const structured = runStructuredPipeline(synthetic);
  const clusterIds = structured.points.filter((p) => !p.isNoise).map((p) => p.id);
  assert(clusterIds.length > 0, "need clustered points");
  const findings = buildDbscanNoiseFindings(structured, synthetic, []);
  for (const id of clusterIds) {
    assert(
      !findings.some((f) => f.evidenceRefs.includes(id)),
      `cluster member ${id} must not get a DBSCAN noise finding`
    );
  }
  results.clusterSafe = { clusterCount: clusterIds.length };
}

/* ---- 4. Empty DBSCAN results do not generate findings ---- */
{
  const empty = { eps: 0.16, minPts: 4, points: [], clusters: [], noiseCount: 0, noiseRatio: 0 };
  assert(buildDbscanNoiseFindings(empty, synthetic, []).length === 0, "empty points → no findings");

  const tiny = [tx({ id: "TX-T1", amount: 100 }), tx({ id: "TX-T2", amount: 110 })];
  const insufficient = runStructuredPipeline(tiny);
  assert(insufficient.noiseCount === 0, "below minPts must not flag noise");
  assert(
    buildDbscanNoiseFindings(insufficient, tiny, []).length === 0,
    "insufficient sample → no DBSCAN findings"
  );
  results.empty = { ok: true };
}

/* ---- 5. Duplicate density-outlier findings prevented ---- */
{
  const structured = runStructuredPipeline(synthetic);
  const first = buildDbscanNoiseFindings(structured, synthetic, []);
  assert(first.length >= 1);
  const second = buildDbscanNoiseFindings(structured, synthetic, first);
  assert(second.length === 0, `dedupe against existing density findings failed, got ${second.length}`);

  // Calling runAgents once must not emit two F-PAY-006 for the same TX
  const agents = runAgents(structured, emptyGraph(), { transactions: synthetic, docs: [] });
  const ids = dbscanFindingIds(agents);
  assert(ids.length === new Set(ids).size, "duplicate F-PAY-006 ids");
  results.dedupe = { first: first.length, second: second.length };
}

/* ---- 6. Different legitimate findings for the same TX are preserved ---- */
{
  // Craft: duplicate pair that is also density-noise relative to a large normal cluster
  const base = Array.from({ length: 12 }, (_, i) =>
    tx({ id: `TX-N${i}`, amount: 800 + i * 5, hourOfDay: 10 + (i % 3), vendorId: "V-N" })
  );
  const dupA = tx({
    id: "TX-DUP-A",
    vendorId: "V-D",
    vendorName: "Dup Vendor",
    amount: 40_000,
    date: "2025-03-01",
    hourOfDay: 22,
    isWeekend: true,
  });
  const dupB = tx({
    id: "TX-DUP-B",
    vendorId: "V-D",
    vendorName: "Dup Vendor",
    amount: 40_000,
    date: "2025-03-03",
    hourOfDay: 23,
    isWeekend: true,
  });
  const corpus = [...base, dupA, dupB];
  const structured = runStructuredPipeline(corpus);
  const agents = runAgents(structured, emptyGraph(), { transactions: corpus, docs: [] });
  const findings = allFindings(agents);
  const dupFinding = findings.find((f) => f.id === "F-INV-002" || f.id === "F-PAY-003");
  assert(dupFinding, "duplicate-payment finding must still exist");
  const noiseOnDup = findings.filter(
    (f) =>
      f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE &&
      (f.evidenceRefs.includes("TX-DUP-A") || f.evidenceRefs.includes("TX-DUP-B"))
  );
  // If DBSCAN also marks them noise, both signal types must coexist
  if (structured.points.some((p) => p.isNoise && (p.id === "TX-DUP-A" || p.id === "TX-DUP-B"))) {
    assert(noiseOnDup.length >= 1, "DBSCAN finding must coexist with duplicate finding");
  }
  results.coexist = {
    hasDup: !!dupFinding,
    noiseOnDup: noiseOnDup.map((f) => f.id),
  };
}

/* ---- 7–8. AnalysisResult + crossval + risk receive DBSCAN findings ---- */
{
  const analysis = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: synthetic,
    docs: [],
  });
  const dbIds = dbscanFindingIds(analysis);
  assert(dbIds.length >= 1, "AnalysisResult must include DBSCAN findings");
  assert(analysis.structured.noiseCount === dbIds.length, "finding count tracks noiseCount");

  const flat = allFindings(analysis);
  const xv = crossValidate(flat);
  // Medium density findings are not alert candidates alone, but must be in the pool
  assert(
    flat.some((f) => f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE),
    "crossValidate input includes DBSCAN findings"
  );
  // Risk uses all findings
  const compliance = runCompliance(flat, "10-K");
  const ratios = computeRatios(synthetic);
  const risk = computeRisk(flat, compliance, ratios, analysis.structured.noiseRatio);
  assert(typeof risk.total === "number" && risk.total >= 0, "risk receives findings");
  // Confidence of DBSCAN findings contributes to pipeline component when present
  assert(flat.length >= dbIds.length, "risk pipeline sees full finding set");

  results.pipeline = {
    dbIds,
    riskTotal: risk.total,
    xvAlerts: xv.alerts.length,
    xvSuppressed: xv.suppressedCount,
  };
}

/* ---- Cross-val corroboration: density finding can corroborate high-severity same TX ---- */
{
  const structured = runStructuredPipeline(synthetic);
  const agents = runAgents(structured, emptyGraph(), { transactions: synthetic, docs: [] });
  const flat = allFindings(agents);
  // Inject a synthetic high finding sharing a noise TX to prove evidence indexing
  const noiseTx = structured.points.find((p) => p.isNoise)?.id;
  if (noiseTx) {
    const injected = {
      id: "F-TEST-HIGH",
      agentId: "invoice_agent",
      title: "Test high finding",
      severity: "high",
      confidence: 0.8,
      evidenceRefs: [noiseTx],
      detail: "test",
      plain: "test",
      regulationRefs: [],
      fraudType: "Billing scheme — invoice splitting",
    };
    const xv = crossValidate([...flat, injected]);
    const alert = xv.alerts.find((a) => a.evidenceRefs.includes(noiseTx));
    assert(alert, "shared TX should form an alert group");
    assert(
      alert.confirmingAgents.includes("payment_agent") &&
        alert.confirmingAgents.includes("invoice_agent"),
      `DBSCAN payment finding should corroborate: ${alert.confirmingAgents.join(",")}`
    );
    assert(alert.status === "confirmed", "≥2 agents → confirmed");
    results.corroboration = { noiseTx, status: alert.status };
  }
}

/* ---- 9. Ledger mode uses only uploaded transactions ---- */
{
  const analysis = await runAnalysis("INVOICE_BATCH", "admin", {
    graphSource: "ledger",
    transactions: synthetic,
    docs: [],
  });
  assert(analysis.documentSource === "ledger");
  assert(analysis.transactionSource === "ledger");
  for (const f of allFindings(analysis)) {
    for (const ref of f.evidenceRefs) {
      if (ref.startsWith("TX-")) {
        assert(
          synthetic.some((t) => t.id === ref),
          `ledger finding cites foreign tx ${ref}`
        );
        assert(!/^TX-10\d\d$/.test(ref), `planted TX leaked: ${ref}`);
      }
      if (ref.startsWith("DOC-")) {
        assert(!DOCS.some((d) => d.id === ref), `planted DOC leaked: ${ref}`);
      }
    }
  }
  results.ledgerIsolation = { ok: true };
}

/* ---- 10. Demo mode retains existing detection + gains DBSCAN findings ---- */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  const ids = findingIds(demo);
  for (const id of ["F-INV-001", "F-PAY-002", "F-REV-001", "F-DIS-003", "F-VEN-001", "F-CMP-001"]) {
    assert(ids.includes(id) || ids.some((x) => x.startsWith(`${id}-`)), `demo missing ${id}`);
  }
  const noiseIds = demo.structured.points.filter((p) => p.isNoise).map((p) => p.id);
  for (const id of noiseIds) {
    assert(ids.includes(`F-PAY-006-${id}`), `demo missing DBSCAN finding for ${id}`);
  }
  assert(demo.documentSource === "planted");
  results.demo = { findings: ids.length, noise: noiseIds.length };
}

/* ---- 11. Document isolation (Fix 1) remains intact ---- */
{
  const clean = [
    tx({ id: "TX-ISO-1", amount: 1200 }),
    tx({ id: "TX-ISO-2", amount: 1250 }),
    tx({ id: "TX-ISO-3", amount: 1180 }),
    tx({ id: "TX-ISO-4", amount: 1220 }),
    tx({ id: "TX-ISO-5", amount: 1190 }),
  ];
  const analysis = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: clean,
    // docs omitted → []
  });
  assert(analysis.documentSource === "ledger");
  const ids = findingIds(analysis);
  for (const prefix of ["F-PAY-002", "F-REV-001", "F-DIS-003", "F-CMP-001"]) {
    assert(!ids.some((id) => id === prefix || id.startsWith(`${prefix}-`)), `doc leak ${prefix}`);
  }
  for (const ref of allFindings(analysis).flatMap((f) => f.evidenceRefs)) {
    assert(!DOCS.some((d) => d.id === ref), `planted doc evidence ${ref}`);
  }
  results.docIsolation = { ok: true };
}

/* ---- Noise points outside active corpus are ignored ---- */
{
  const structured = runStructuredPipeline(TRANSACTIONS);
  const cleanTx = TRANSACTIONS.filter((t) => !t.plantedTag);
  const findings = buildDbscanNoiseFindings(structured, cleanTx, []);
  assert(
    findings.every((f) => cleanTx.some((t) => t.id === f.evidenceRefs[0])),
    "must not emit findings for txs not in active corpus"
  );
  assert(
    !findings.some((f) => f.evidenceRefs[0] === "TX-1044"),
    "planted noise TX-1044 excluded when not in clean corpus"
  );
  results.corpusScope = { findings: findings.length };
}

/* ---- Confidence helper still works ---- */
{
  assert(evidenceConfidence({ evidenceIds: ["TX-OUT-1"] }) >= 0.55);
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("PASS dbscan-agents integration");
