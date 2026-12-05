/**
 * Evidence-gating tests for runAgents.
 * Run: npx tsx scripts/test-agents.mjs
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const { DOCS } = await import("../src/lib/finsight/data/docs.ts");
const { GRAPH_NODES, GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");
const { analyzeGraph } = await import("../src/lib/finsight/engine/graph.ts");
const { runStructuredPipeline } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { runAgents, evidenceConfidence } = await import("../src/lib/finsight/engine/agents.ts");

const emptyGraph = { nodes: [], edges: [], anomalies: [], pagerank: [] };
const plantedGraph = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
const plantedStructured = runStructuredPipeline();

const cleanTx = TRANSACTIONS.filter((t) => !t.plantedTag);
const cleanDocs = DOCS.filter((d) => d.plantedTag === "clean_control_sample");

function summarize(agents) {
  const findings = agents.flatMap((a) =>
    a.findings.map((f) => ({
      id: f.id,
      agent: f.agentId,
      evidence: f.evidenceRefs,
      confidence: f.confidence,
    }))
  );
  return {
    count: findings.length,
    ids: findings.map((f) => f.id).sort(),
    findings,
  };
}

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function evidenceExists(finding, txs, docs, graph) {
  const txIds = new Set(txs.map((t) => t.id));
  const docIds = new Set(docs.map((d) => d.id));
  const graphIds = new Set(graph.anomalies.flatMap((a) => [a.id, ...a.nodeIds]));
  for (const ref of finding.evidence) {
    if (ref.startsWith("TX-") && !txIds.has(ref)) return false;
    if (ref.startsWith("DOC-") && !docIds.has(ref)) return false;
    if (ref.startsWith("GA-") && !graphIds.has(ref)) return false;
    // V- / ACC- refs are allowed as derived identifiers
  }
  return true;
}

const results = {};

/* ---- 1. Planted demo ---- */
{
  const agents = runAgents(plantedStructured, plantedGraph);
  const s = summarize(agents);
  results.planted = s;
  assert(s.count >= 15, `planted should still surface major patterns, got ${s.count}`);
  for (const id of [
    "F-INV-001",
    "F-INV-002",
    "F-PAY-002",
    "F-PAY-004",
    "F-REV-001",
    "F-DIS-003",
    "F-VEN-001",
    "F-CMP-001",
  ]) {
    assert(s.ids.includes(id), `planted missing ${id}`);
  }
  for (const f of s.findings) {
    assert(
      evidenceExists(f, TRANSACTIONS, DOCS, plantedGraph),
      `planted ${f.id} has missing evidence ${f.evidence.join(",")}`
    );
  }
}

/* ---- 2. Clean dataset ---- */
{
  const agents = runAgents(plantedStructured, emptyGraph, {
    transactions: cleanTx,
    docs: cleanDocs,
  });
  const s = summarize(agents);
  results.clean = s;
  assert(s.count === 0, `clean data must produce 0 findings, got ${s.count}: ${s.ids.join(", ")}`);
}

/* ---- 3. Single pattern: threshold splits only ---- */
{
  const splitTx = TRANSACTIONS.filter(
    (t) => !t.plantedTag || t.plantedTag === "threshold_split"
  );
  // keep only clean docs + structuring memo
  const splitDocs = [
    ...cleanDocs,
    ...DOCS.filter((d) => d.id === "DOC-008"),
  ];
  const agents = runAgents(plantedStructured, emptyGraph, {
    transactions: splitTx,
    docs: splitDocs,
  });
  const s = summarize(agents);
  results.splitsOnly = s;
  assert(s.ids.includes("F-INV-001"), "splits-only should detect invoice split");
  assert(s.ids.includes("F-PAY-004"), "splits-only should detect payment structuring");
  const unexpected = s.ids.filter(
    (id) =>
      ![
        "F-INV-001",
        "F-PAY-004",
        // vague terms may appear if DOC-008 has none; structuring memo alone shouldn't trigger BEC/purge/etc
      ].includes(id) && !id.startsWith("F-INV-001") && !id.startsWith("F-PAY-004")
  );
  // DOC-008 shouldn't create BEC/purge/revenue/duplicates
  for (const bad of ["F-PAY-002", "F-REV-001", "F-DIS-003", "F-CMP-001", "F-INV-002", "F-PAY-003"]) {
    assert(!s.ids.includes(bad), `splits-only should not trigger ${bad}`);
  }
}

/* ---- 4. Incomplete docs: remove BEC / purge / bill-hold docs ---- */
{
  const incompleteDocs = DOCS.filter((d) => !["DOC-003", "DOC-004", "DOC-005"].includes(d.id));
  const agents = runAgents(plantedStructured, plantedGraph, {
    transactions: TRANSACTIONS,
    docs: incompleteDocs,
  });
  const s = summarize(agents);
  results.incompleteDocs = s;
  assert(!s.ids.includes("F-PAY-002"), "missing DOC-003 must not create BEC finding");
  assert(!s.ids.includes("F-DIS-003"), "missing DOC-004 must not create disclosure purge");
  assert(!s.ids.includes("F-CMP-001"), "missing DOC-004 must not create compliance purge");
  assert(!s.ids.includes("F-REV-001"), "missing DOC-005 must not create bill-and-hold");
  assert(!s.ids.includes("F-REV-002"), "missing bill-hold should block F-REV-002");
  // ledger/graph patterns should still fire
  assert(s.ids.includes("F-INV-001"), "incomplete docs should still find splits");
  assert(s.ids.includes("F-VEN-001"), "incomplete docs should still find graph cycle");
}

/* ---- Confidence formula sanity ---- */
{
  const c1 = evidenceConfidence({ evidenceIds: ["TX-1"] });
  const c2 = evidenceConfidence({ evidenceIds: ["TX-1", "TX-2", "DOC-1"], patternCount: 5 });
  assert(c2 > c1, "more corroborating evidence should raise confidence");
  assert(c1 >= 0.55 && c1 <= 0.95, "confidence bounds");
  assert(c2 <= 0.95, "confidence cap");
}

/* ---- Related-party / shared-account agent consumption ---- */
{
  const baseNodes = [
    { id: "EMP1", label: "Employee One", type: "employee" },
    { id: "EMP2", label: "Employee Two", type: "employee" },
    { id: "V1", label: "Vendor One", type: "vendor" },
    { id: "V2", label: "Vendor Two", type: "vendor" },
    { id: "V3", label: "Vendor Three", type: "vendor" },
    { id: "ACC1", label: "Account One", type: "account" },
    { id: "ACC2", label: "Account Two", type: "account" },
  ];

  // 1. One related-party finding
  {
    const g = analyzeGraph(baseNodes, [
      {
        id: "R1",
        source: "EMP1",
        target: "V1",
        kind: "related_party",
        detail: "Employee's spouse is managing member of the vendor",
      },
    ]);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const dis = agents.find((a) => a.id === "disclosure_agent").findings.filter((f) => f.id.startsWith("F-DIS-001"));
    const cmp = agents.find((a) => a.id === "compliance_agent").findings.filter((f) => f.id.startsWith("F-CMP-003"));
    assert(dis.length === 1 && cmp.length === 1, "single related_party → one disclosure + one compliance finding");
    assert(dis[0].id === "F-DIS-001" && cmp[0].id === "F-CMP-003");
  }

  // 2. Multiple related-party findings — agents must not drop the second
  {
    const g = analyzeGraph(baseNodes, [
      {
        id: "R1",
        source: "EMP1",
        target: "V1",
        kind: "related_party",
        detail: "Employee's spouse is managing member of the vendor",
      },
      {
        id: "R2",
        source: "EMP2",
        target: "V2",
        kind: "related_party",
        detail: "Common ownership: same owner controls both entities",
      },
    ]);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const dis = agents.find((a) => a.id === "disclosure_agent").findings.filter((f) => f.id.startsWith("F-DIS-001"));
    const cmp = agents.find((a) => a.id === "compliance_agent").findings.filter((f) => f.id.startsWith("F-CMP-003"));
    assert(dis.length === 2, `expected 2 disclosure RP findings, got ${dis.length}`);
    assert(cmp.length === 2, `expected 2 compliance RP findings, got ${cmp.length}`);
    assert(new Set(dis.map((f) => f.id)).size === 2, "disclosure RP findings must be unique");
    assert(new Set(cmp.map((f) => f.id)).size === 2, "compliance RP findings must be unique");
  }

  // 3. No related-party findings
  {
    const g = analyzeGraph(baseNodes, []);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const dis = agents.find((a) => a.id === "disclosure_agent").findings.filter((f) => f.id.startsWith("F-DIS-001"));
    const cmp = agents.find((a) => a.id === "compliance_agent").findings.filter((f) => f.id.startsWith("F-CMP-003"));
    assert(dis.length === 0 && cmp.length === 0, "no related_party anomalies → no RP agent findings");
  }

  // 4. Mixed strong/weak evidence — only strong becomes graph anomaly → agent findings
  {
    const g = analyzeGraph(baseNodes, [
      {
        id: "R1",
        source: "EMP1",
        target: "V1",
        kind: "related_party",
        detail: "Shared registered address only",
      },
      {
        id: "R2",
        source: "EMP2",
        target: "V2",
        kind: "related_party",
        detail: "Beneficial ownership shared across entities",
      },
    ]);
    assert(g.anomalies.filter((a) => a.kind === "related_party").length === 1, "only strong RP edge becomes anomaly");
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const dis = agents.find((a) => a.id === "disclosure_agent").findings.filter((f) => f.id.startsWith("F-DIS-001"));
    assert(dis.length === 1, "agents should surface only the strong related-party anomaly");
  }

  // 5. Multiple shared-account groups consumed by vendor agent (no duplicates)
  {
    const g = analyzeGraph(baseNodes, [
      { id: "E1", source: "V1", target: "ACC1", kind: "payment", weight: 1 },
      { id: "E2", source: "V2", target: "ACC1", kind: "payment", weight: 1 },
      { id: "E3", source: "V2", target: "ACC2", kind: "payment", weight: 1 },
      { id: "E4", source: "V3", target: "ACC2", kind: "payment", weight: 1 },
    ]);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const ven = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-002"));
    assert(ven.length === 2, `vendor agent should emit one finding per shared account, got ${ven.length}`);
    assert(new Set(ven.map((f) => f.id)).size === 2, "shared-account agent findings must be unique");
  }

  // 6. Planted still has single shared + single RP agent findings; clean still zero RP/shared
  {
    assert(results.planted.ids.includes("F-VEN-002"), "planted should include F-VEN-002");
    assert(results.planted.ids.includes("F-DIS-001"), "planted should include F-DIS-001");
    assert(results.planted.ids.includes("F-CMP-003"), "planted should include F-CMP-003");
    const cleanAgents = runAgents(plantedStructured, emptyGraph, {
      transactions: cleanTx,
      docs: cleanDocs,
    });
    const cleanIds = summarize(cleanAgents).ids;
    assert(!cleanIds.some((id) => id.startsWith("F-DIS-001")), "clean: no disclosure RP");
    assert(!cleanIds.some((id) => id.startsWith("F-CMP-003")), "clean: no compliance RP");
    assert(!cleanIds.some((id) => id.startsWith("F-VEN-002")), "clean: no shared-account finding");
  }
}

/* ---- Cycle agent multiple-finding consumption ---- */
{
  const cycleVendors = (...ids) => ids.map((id) => ({ id, label: `Vendor ${id}`, type: "vendor" }));
  const pay = (id, source, target) => ({ id, source, target, kind: "payment", weight: 1 });

  // 1. One detected cycle → one payment + one vendor finding
  {
    const nodes = cycleVendors("VA", "VB", "VC");
    const g = analyzeGraph(nodes, [
      pay("E1", "VA", "VB"),
      pay("E2", "VB", "VC"),
      pay("E3", "VC", "VA"),
    ]);
    assert(g.anomalies.filter((a) => a.kind === "cycle").length === 1);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const payF = agents.find((a) => a.id === "payment_agent").findings.filter((f) => f.id.startsWith("F-PAY-005"));
    const venF = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-001"));
    assert(payF.length === 1 && venF.length === 1, "single cycle → one F-PAY-005 and one F-VEN-001");
    assert(payF[0].id === "F-PAY-005" && venF[0].id === "F-VEN-001");
    assert(payF[0].evidenceRefs.some((e) => e.startsWith("GA-CYCLE-")));
    assert(payF[0].evidenceRefs.includes("VA") && payF[0].evidenceRefs.includes("VB"));
  }

  // 2. Multiple independent cycles → all represented
  {
    const nodes = cycleVendors("VA", "VB", "VC", "VD", "VE", "VF");
    const g = analyzeGraph(nodes, [
      pay("E1", "VA", "VB"),
      pay("E2", "VB", "VC"),
      pay("E3", "VC", "VA"),
      pay("E4", "VD", "VE"),
      pay("E5", "VE", "VF"),
      pay("E6", "VF", "VD"),
    ]);
    assert(g.anomalies.filter((a) => a.kind === "cycle").length === 2);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const payF = agents.find((a) => a.id === "payment_agent").findings.filter((f) => f.id.startsWith("F-PAY-005"));
    const venF = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-001"));
    assert(payF.length === 2, `expected 2 payment cycle findings, got ${payF.length}`);
    assert(venF.length === 2, `expected 2 vendor cycle findings, got ${venF.length}`);
    assert(new Set(payF.map((f) => f.id)).size === 2, "payment cycle finding ids must be unique");
    assert(new Set(venF.map((f) => f.id)).size === 2, "vendor cycle finding ids must be unique");
  }

  // 3. No cycles → no cycle findings
  {
    const nodes = cycleVendors("VA", "VB", "VC");
    const g = analyzeGraph(nodes, [pay("E1", "VA", "VB"), pay("E2", "VB", "VC")]);
    assert(g.anomalies.filter((a) => a.kind === "cycle").length === 0);
    const agents = runAgents(plantedStructured, g, { transactions: cleanTx, docs: cleanDocs });
    const payF = agents.find((a) => a.id === "payment_agent").findings.filter((f) => f.id.startsWith("F-PAY-005"));
    const venF = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-001"));
    assert(payF.length === 0 && venF.length === 0, "open path must not create cycle agent findings");
  }

  // 4. Duplicate cycle anomalies in graph input → one agent finding per unique id
  {
    const dupGraph = {
      nodes: cycleVendors("VA", "VB", "VC"),
      edges: [],
      anomalies: [
        {
          id: "GA-CYCLE-001",
          kind: "cycle",
          nodeIds: ["VA", "VB", "VC"],
          title: "Directed circular payment flow (3 vendors): Vendor VA → Vendor VB → Vendor VC → Vendor VA",
          explanation: "loop",
          severity: "critical",
          regulationRef: "test",
        },
        {
          id: "GA-CYCLE-001",
          kind: "cycle",
          nodeIds: ["VA", "VB", "VC"],
          title: "Directed circular payment flow (3 vendors): Vendor VA → Vendor VB → Vendor VC → Vendor VA",
          explanation: "loop duplicate",
          severity: "critical",
          regulationRef: "test",
        },
      ],
      pagerank: [],
    };
    const agents = runAgents(plantedStructured, dupGraph, { transactions: cleanTx, docs: cleanDocs });
    const payF = agents.find((a) => a.id === "payment_agent").findings.filter((f) => f.id.startsWith("F-PAY-005"));
    const venF = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-001"));
    assert(payF.length === 1 && venF.length === 1, "duplicate cycle anomaly ids must not duplicate agent findings");
  }

  // 5. Incomplete cycle anomaly (missing id) → skipped / no unsupported finding from empty list
  {
    const badGraph = {
      nodes: [],
      edges: [],
      anomalies: [],
      pagerank: [],
    };
    const agents = runAgents(plantedStructured, badGraph, { transactions: cleanTx, docs: cleanDocs });
    const payF = agents.find((a) => a.id === "payment_agent").findings.filter((f) => f.id.startsWith("F-PAY-005"));
    const venF = agents.find((a) => a.id === "vendor_agent").findings.filter((f) => f.id.startsWith("F-VEN-001"));
    assert(payF.length === 0 && venF.length === 0, "no cycle evidence → no cycle findings");
  }

  // 6. Planted cycle scenario continues; clean has no cycle findings
  {
    assert(results.planted.ids.includes("F-PAY-005"), "planted should include F-PAY-005");
    assert(results.planted.ids.includes("F-VEN-001"), "planted should include F-VEN-001");
    const cleanAgents = runAgents(plantedStructured, emptyGraph, {
      transactions: cleanTx,
      docs: cleanDocs,
    });
    const cleanIds = summarize(cleanAgents).ids;
    assert(!cleanIds.some((id) => id.startsWith("F-PAY-005")), "clean: no payment cycle finding");
    assert(!cleanIds.some((id) => id.startsWith("F-VEN-001")), "clean: no vendor cycle finding");
  }
}

console.log(JSON.stringify({
  ok: true,
  after: {
    plantedCount: results.planted.count,
    plantedIds: results.planted.ids,
    dbscanFindingCount: results.planted.ids.filter((id) => id.startsWith("F-PAY-006-")).length,
    cleanCount: results.clean.count,
    splitsOnlyIds: results.splitsOnly.ids,
    incompleteDocsIds: results.incompleteDocs.ids,
  },
  sampleConfidences: results.planted.findings.slice(0, 5).map((f) => ({
    id: f.id,
    confidence: f.confidence,
    evidence: f.evidence,
  })),
}, null, 2));
