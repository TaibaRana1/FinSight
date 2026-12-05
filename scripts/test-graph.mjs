/**
 * Degree-spike and graph anomaly tests for analyzeGraph.
 * Run: npm run test:graph
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { GRAPH_NODES, GRAPH_EDGES } = await import("../src/lib/finsight/data/graph.ts");
const { analyzeGraph, computePageRank } = await import("../src/lib/finsight/engine/graph.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function degreeSpikes(result) {
  return result.anomalies.filter((a) => a.kind === "degree_spike");
}

function vendorNodes(extra = []) {
  return [
    { id: "SYS", label: "Company", type: "company" },
    { id: "V-3112", label: "Northgate Consulting LLC", type: "vendor" },
    { id: "V-AAAA", label: "Alpha Supplies", type: "vendor" },
    { id: "V-BBBB", label: "Beta Services", type: "vendor" },
    { id: "V-CCCC", label: "Clean Vendor Co.", type: "vendor" },
    ...extra,
  ];
}

function pay(id, source, target, weight) {
  return { id, source, target, kind: "payment", weight };
}

const results = {};

/* ---- 1. Empty graph → zero anomalies ---- */
{
  const r = analyzeGraph([], []);
  assert(r.anomalies.length === 0, "empty graph should have zero anomalies");
  assert(degreeSpikes(r).length === 0, "empty graph should have zero degree spikes");
  results.empty = { anomalies: 0 };
}

/* ---- 2. Northgate triggers when it meets the peer-outlier rule ---- */
{
  // Peers ~5 each; Northgate 20 → clearly above mean+1σ and median
  const nodes = vendorNodes();
  const edges = [
    pay("E1", "SYS", "V-AAAA", 5),
    pay("E2", "SYS", "V-BBBB", 5),
    pay("E3", "SYS", "V-CCCC", 5),
    pay("E4", "SYS", "V-3112", 20),
  ];
  const r = analyzeGraph(nodes, edges);
  const spikes = degreeSpikes(r);
  assert(
    spikes.some((a) => a.nodeIds.includes("V-3112")),
    `Northgate should spike when outlier; got ${JSON.stringify(spikes)}`
  );
  const ng = spikes.find((a) => a.nodeIds.includes("V-3112"));
  assert(ng.title.includes("Northgate"), "explanation/title should use vendor name");
  assert(/\b20\b/.test(ng.title) || /\b20\b/.test(ng.explanation), "should mention calculated degree 20");
  assert(ng.id.startsWith("GA-DEGREE-"), "degree anomaly id should be dynamic GA-DEGREE-*");
  results.northgateOutlier = { ids: spikes.map((a) => a.id), nodeIds: spikes.map((a) => a.nodeIds[0]) };
}

/* ---- 3. Another vendor triggers under the same rule ---- */
{
  const nodes = vendorNodes([{ id: "V-9999", label: "Other Hot Vendor", type: "vendor" }]);
  const edges = [
    pay("E1", "SYS", "V-AAAA", 4),
    pay("E2", "SYS", "V-BBBB", 4),
    pay("E3", "SYS", "V-CCCC", 4),
    pay("E4", "SYS", "V-3112", 5),
    pay("E5", "SYS", "V-9999", 22),
  ];
  const r = analyzeGraph(nodes, edges);
  const spikes = degreeSpikes(r);
  assert(
    spikes.some((a) => a.nodeIds.includes("V-9999")),
    `V-9999 should spike; got ${JSON.stringify(spikes)}`
  );
  assert(
    !spikes.some((a) => a.nodeIds.includes("V-CCCC")),
    "normal low-degree vendor must not spike"
  );
  results.otherVendor = { nodeIds: spikes.map((a) => a.nodeIds[0]) };
}

/* ---- 4. Normal vendor does not trigger ---- */
{
  // All peers similar — std ≈ 0 or nobody clears mean+1σ above median meaningfully
  const nodes = vendorNodes();
  const edges = [
    pay("E1", "SYS", "V-AAAA", 10),
    pay("E2", "SYS", "V-BBBB", 10),
    pay("E3", "SYS", "V-CCCC", 10),
    pay("E4", "SYS", "V-3112", 10),
  ];
  const r = analyzeGraph(nodes, edges);
  const spikes = degreeSpikes(r);
  assert(spikes.length === 0, `equal degrees should yield no spikes; got ${spikes.length}`);
  results.uniform = { spikes: 0 };
}

/* ---- 5. Another vendor has higher degree than Northgate ---- */
{
  // Apex-like vendor outranks Northgate; only the statistical outlier(s) fire
  const nodes = [
    { id: "SYS", label: "Company", type: "company" },
    { id: "V-3112", label: "Northgate Consulting LLC", type: "vendor" },
    { id: "V-3045", label: "Apex Facilities Co.", type: "vendor" },
    { id: "V-AAAA", label: "Alpha Supplies", type: "vendor" },
    { id: "V-BBBB", label: "Beta Services", type: "vendor" },
  ];
  const edges = [
    pay("E1", "SYS", "V-AAAA", 6),
    pay("E2", "SYS", "V-BBBB", 6),
    pay("E3", "SYS", "V-3112", 10),
    pay("E4", "SYS", "V-3045", 28),
  ];
  const r = analyzeGraph(nodes, edges);
  const spikes = degreeSpikes(r);
  assert(
    spikes.some((a) => a.nodeIds.includes("V-3045")),
    "higher-degree vendor (Apex) should be eligible to spike"
  );
  assert(
    !spikes.some((a) => a.nodeIds.includes("V-3112")),
    "Northgate must not get a free pass when below the peer threshold"
  );
  results.higherThanNorthgate = { nodeIds: spikes.map((a) => a.nodeIds[0]) };
}

/* ---- 6. Planted demo graph: no V-3112 hardcode; Apex is the degree outlier ---- */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  const spikes = degreeSpikes(r);
  assert(
    !spikes.some((a) => a.id === "GA-DEGREE-001" && a.nodeIds[0] === "V-3112" && spikes.length === 1 && a.title.includes("8 months")),
    "old Northgate-only narrative must be gone"
  );
  // On planted weights, Apex (highest) should clear mean+1σ; Northgate should not
  assert(
    spikes.some((a) => a.nodeIds.includes("V-3045")),
    `planted graph should flag Apex as activity outlier; got ${JSON.stringify(spikes)}`
  );
  assert(
    !spikes.some((a) => a.nodeIds.includes("V-3112")),
    "planted Northgate degree is near median — must not be hardcoded to spike"
  );
  for (const a of spikes) {
    assert(a.nodeIds.length >= 1, "evidence nodeIds required");
    const label = GRAPH_NODES.find((n) => n.id === a.nodeIds[0])?.label;
    assert(label && a.title.includes(label), "title must use actual vendor label");
  }
  results.planted = {
    degreeSpikeVendors: spikes.map((a) => a.nodeIds[0]),
    anomalyKinds: [...new Set(r.anomalies.map((a) => a.kind))],
  };
}

/* ---- Compatibility: other anomaly kinds still present on planted graph ---- */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  const kinds = new Set(r.anomalies.map((a) => a.kind));
  for (const k of ["cycle", "shared_account", "related_party", "concentration"]) {
    assert(kinds.has(k), `planted graph should still detect ${k}`);
  }
}

/* ======================== Directed cycle detection ======================== */

function cyclesOf(result) {
  return result.anomalies.filter((a) => a.kind === "cycle");
}

function cycleVendors(...ids) {
  return ids.map((id) => ({ id, label: id, type: "vendor" }));
}

/* Test 1: A → B → C → A must detect a cycle */
{
  const nodes = cycleVendors("VA", "VB", "VC");
  const edges = [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VC", "VA", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  const cyc = cyclesOf(r);
  assert(cyc.length === 1, `A→B→C→A should detect 1 cycle, got ${cyc.length}`);
  assert(cyc[0].id === "GA-CYCLE-001", "first cycle id should be GA-CYCLE-001");
  assert(cyc[0].nodeIds.length === 3, "cycle should list 3 vendors");
  assert(
    cyc[0].title.includes("VA") || cyc[0].explanation.includes("VA"),
    "cycle text should name involved vendors"
  );
  results.cycleClosed = { count: cyc.length, id: cyc[0].id };
}

/* Test 2: A → B → C must NOT detect a cycle */
{
  const nodes = cycleVendors("VA", "VB", "VC");
  const edges = [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  assert(cyclesOf(r).length === 0, "open path A→B→C must not be a cycle");
}

/* Test 3: A→B, B→C, A→C (transitive DAG / no return) must NOT detect a cycle */
{
  const nodes = cycleVendors("VA", "VB", "VC");
  const edges = [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VA", "VC", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  assert(cyclesOf(r).length === 0, "A→B, B→C, A→C must not be treated as a cycle");
}

/* Test 4: A→B→C→D with no return — no cycle */
{
  const nodes = cycleVendors("VA", "VB", "VC", "VD");
  const edges = [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VC", "VD", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  assert(cyclesOf(r).length === 0, "A→B→C→D with no return must not cycle");
}

/* Test 5: reversed directions of a former cycle — evaluate new directions */
{
  // Forward triangle is a cycle; reverse all edges → still a directed cycle the other way
  const nodes = cycleVendors("VA", "VB", "VC");
  const forward = analyzeGraph(nodes, [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VC", "VA", 1),
  ]);
  const reversed = analyzeGraph(nodes, [
    pay("E1", "VB", "VA", 1),
    pay("E2", "VC", "VB", 1),
    pay("E3", "VA", "VC", 1),
  ]);
  assert(cyclesOf(forward).length === 1, "forward triangle should cycle");
  assert(cyclesOf(reversed).length === 1, "fully reversed triangle should still be a directed cycle");

  // Break the loop: only reverse the return edge → open graph, no cycle
  const broken = analyzeGraph(nodes, [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VA", "VC", 1), // was VC→VA; now VA→VC — no return to VA via directed path of length ≥3 closing
  ]);
  assert(cyclesOf(broken).length === 0, "removing/reversing the return edge must clear the cycle");
  results.cycleDirection = {
    forward: cyclesOf(forward).length,
    reversed: cyclesOf(reversed).length,
    broken: cyclesOf(broken).length,
  };
}

/* Test 6: multiple independent directed cycles */
{
  const nodes = cycleVendors("VA", "VB", "VC", "VD", "VE", "VF");
  const edges = [
    pay("E1", "VA", "VB", 1),
    pay("E2", "VB", "VC", 1),
    pay("E3", "VC", "VA", 1),
    pay("E4", "VD", "VE", 1),
    pay("E5", "VE", "VF", 1),
    pay("E6", "VF", "VD", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  const cyc = cyclesOf(r);
  assert(cyc.length === 2, `two independent cycles expected, got ${cyc.length}`);
  const ids = cyc.map((a) => a.id).sort();
  assert(ids[0] === "GA-CYCLE-001" && ids[1] === "GA-CYCLE-002", `sequential ids expected, got ${ids}`);
  results.multiCycle = { count: cyc.length, ids };
}

/* Test 7: empty graph + self-loops handled consistently */
{
  assert(cyclesOf(analyzeGraph([], [])).length === 0, "empty: no cycles");
  const nodes = cycleVendors("VA", "VB");
  const selfLoops = analyzeGraph(nodes, [
    pay("E1", "VA", "VA", 1),
    pay("E2", "VB", "VB", 1),
  ]);
  assert(
    cyclesOf(selfLoops).length === 0,
    "self-loops alone must not count as multi-vendor circular payment flows"
  );
  results.selfLoops = { count: cyclesOf(selfLoops).length };
}

/* Planted demo: directed Meridian→Apex→Northgate→Meridian still detected */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  const cyc = cyclesOf(r);
  assert(cyc.length >= 1, "planted directed vendor triangle should still yield a cycle");
  assert(cyc.every((a) => a.id.startsWith("GA-CYCLE-")), "planted cycle ids must be sequential GA-CYCLE-*");
}

/* ======================== Related-party evidence gating ======================== */

function relatedOf(result) {
  return result.anomalies.filter((a) => a.kind === "related_party");
}

function rpEdge(id, source, target, detail) {
  return { id, source, target, kind: "related_party", detail };
}

function rpVendors(...ids) {
  return ids.map((id) => ({ id, label: `Vendor ${id}`, type: "vendor" }));
}

/* Shared ownership (strong) → flag */
{
  const nodes = rpVendors("V1", "V2");
  const edges = [
    rpEdge("R1", "V1", "V2", "Both entities owned by the same beneficial owner per registry"),
  ];
  const r = analyzeGraph(nodes, edges);
  const rp = relatedOf(r);
  assert(rp.length === 1, `shared ownership should flag, got ${rp.length}`);
  assert(rp[0].id === "GA-RELATED-001", `expected GA-RELATED-001, got ${rp[0].id}`);
  assert(rp[0].title.includes("Vendor V1") && rp[0].title.includes("Vendor V2"), "title must use vendor labels");
  assert(/ownership|beneficial|control/i.test(rp[0].explanation), "explanation must state ownership evidence");
  results.rpOwnership = { id: rp[0].id };
}

/* Shared address only → do NOT flag */
{
  const nodes = rpVendors("V1", "V2");
  const edges = [rpEdge("R1", "V1", "V2", "Vendors share the same registered address at 1200 Corporate Ave")];
  const r = analyzeGraph(nodes, edges);
  assert(relatedOf(r).length === 0, "shared address alone must not create related-party anomaly");
}

/* Shared contact only → do NOT flag */
{
  const nodes = rpVendors("V1", "V2");
  const edges = [rpEdge("R1", "V1", "V2", "Shared contact email ap@example.com and phone 555-0100")];
  const r = analyzeGraph(nodes, edges);
  assert(relatedOf(r).length === 0, "shared contact alone must not create related-party anomaly");
}

/* Unrelated vendors (payments only) → no related-party */
{
  const nodes = rpVendors("V1", "V2");
  const edges = [pay("E1", "V1", "V2", 1)];
  const r = analyzeGraph(nodes, edges);
  assert(relatedOf(r).length === 0, "ordinary payment relationship must not be related-party");
}

/* Multiple related groups → sequential ids */
{
  const nodes = [
    ...rpVendors("V1", "V2", "V3", "V4"),
    { id: "EMP1", label: "Employee One", type: "employee" },
  ];
  const edges = [
    rpEdge("R1", "V1", "V2", "Common ownership: same owner controls both vendors"),
    rpEdge("R2", "EMP1", "V3", "Employee's spouse is managing member of the vendor"),
    rpEdge("R3", "V3", "V4", "Shared registered address only"), // weak — skip
  ];
  const r = analyzeGraph(nodes, edges);
  const rp = relatedOf(r);
  assert(rp.length === 2, `expected 2 strong related-party groups, got ${rp.length}`);
  const ids = rp.map((a) => a.id).sort();
  assert(
    ids[0] === "GA-RELATED-001" && ids[1] === "GA-RELATED-002",
    `sequential GA-RELATED-* ids expected, got ${ids.join(",")}`
  );
  results.rpMulti = { ids };
}

/* Empty graph → none */
{
  assert(relatedOf(analyzeGraph([], [])).length === 0, "empty graph: no related-party");
}

/* Missing / incomplete evidence → no unsupported findings */
{
  const nodes = rpVendors("V1", "V2");
  const incomplete = [
    rpEdge("R1", "V1", "V2", ""),
    rpEdge("R2", "V1", "V2", "   "),
    rpEdge("R3", "V1", "V2", "See follow-up notes"),
  ];
  const r = analyzeGraph(nodes, incomplete);
  assert(relatedOf(r).length === 0, "empty/vague detail must not invent related-party findings");
}

/* Shared bank account must NOT auto-promote to related_party */
{
  const nodes = [
    ...rpVendors("V1", "V2"),
    { id: "ACC1", label: "Bank Acc", type: "account" },
  ];
  const edges = [
    pay("E1", "V1", "ACC1", 1),
    pay("E2", "V2", "ACC1", 1),
  ];
  const r = analyzeGraph(nodes, edges);
  assert(relatedOf(r).length === 0, "shared account is not a related_party anomaly");
  assert(
    r.anomalies.some((a) => a.kind === "shared_account"),
    "shared account should still use shared_account detector"
  );
}

/* ======================== Shared-account detection ======================== */

function sharedOf(result) {
  return result.anomalies.filter((a) => a.kind === "shared_account");
}

function acctNodes(vendors, accounts) {
  return [
    ...vendors.map((id) => ({ id, label: `Vendor ${id}`, type: "vendor" })),
    ...accounts.map((id) => ({ id, label: `Account ${id}`, type: "account" })),
  ];
}

/* 1. Two vendors, one account */
{
  const nodes = acctNodes(["V1", "V2"], ["ACC1"]);
  const r = analyzeGraph(nodes, [pay("E1", "V1", "ACC1", 1), pay("E2", "V2", "ACC1", 1)]);
  const sh = sharedOf(r);
  assert(sh.length === 1, "two vendors sharing one account should yield 1 finding");
  assert(sh[0].id === "GA-ACCOUNT-001", `expected GA-ACCOUNT-001, got ${sh[0].id}`);
  assert(sh[0].nodeIds.includes("V1") && sh[0].nodeIds.includes("V2") && sh[0].nodeIds.includes("ACC1"));
  assert(sh[0].title.includes("Vendor V1") && sh[0].title.includes("Vendor V2"), "dynamic vendor names required");
  assert(!/Meridian|Northgate/i.test(sh[0].explanation), "must not hardcode Meridian/Northgate");
  assert(/risk indicator|not proof/i.test(sh[0].explanation), "must frame as risk indicator");
}

/* 2. Three vendors, one account */
{
  const nodes = acctNodes(["V1", "V2", "V3"], ["ACC1"]);
  const r = analyzeGraph(nodes, [
    pay("E1", "V1", "ACC1", 1),
    pay("E2", "V2", "ACC1", 1),
    pay("E3", "V3", "ACC1", 1),
  ]);
  const sh = sharedOf(r);
  assert(sh.length === 1, "three vendors one account → one group");
  assert(
    ["V1", "V2", "V3"].every((id) => sh[0].nodeIds.includes(id)),
    "all three vendors must appear in nodeIds"
  );
}

/* 3. Multiple independent shared-account groups */
{
  const nodes = acctNodes(["V1", "V2", "V3", "V4"], ["ACC1", "ACC2"]);
  const r = analyzeGraph(nodes, [
    pay("E1", "V1", "ACC1", 1),
    pay("E2", "V2", "ACC1", 1),
    pay("E3", "V3", "ACC2", 1),
    pay("E4", "V4", "ACC2", 1),
  ]);
  const sh = sharedOf(r);
  assert(sh.length === 2, `two independent groups expected, got ${sh.length}`);
  const ids = sh.map((a) => a.id).sort();
  assert(ids[0] === "GA-ACCOUNT-001" && ids[1] === "GA-ACCOUNT-002", `got ${ids}`);
}

/* 4. Different accounts → no finding */
{
  const nodes = acctNodes(["V1", "V2"], ["ACC1", "ACC2"]);
  const r = analyzeGraph(nodes, [pay("E1", "V1", "ACC1", 1), pay("E2", "V2", "ACC2", 1)]);
  assert(sharedOf(r).length === 0, "separate accounts must not flag");
}

/* 5. Empty graph */
{
  assert(sharedOf(analyzeGraph([], [])).length === 0, "empty: no shared-account");
}

/* 6. Missing account node / incomplete endpoints */
{
  const vendorsOnly = acctNodes(["V1", "V2"], []); // no account nodes
  const r = analyzeGraph(vendorsOnly, [
    pay("E1", "V1", "ACC-MISSING", 1),
    pay("E2", "V2", "ACC-MISSING", 1),
  ]);
  assert(sharedOf(r).length === 0, "missing account node must not invent shared-account findings");
}

/* 7. Duplicate edges → one anomaly */
{
  const nodes = acctNodes(["V1", "V2"], ["ACC1"]);
  const r = analyzeGraph(nodes, [
    pay("E1", "V1", "ACC1", 1),
    pay("E1b", "V1", "ACC1", 1),
    pay("E2", "V2", "ACC1", 1),
    pay("E2b", "V2", "ACC1", 1),
  ]);
  assert(sharedOf(r).length === 1, "duplicate vendor→account edges must not duplicate anomalies");
}

/* 8. Planted Meridian/Northgate scenario without hardcoded names */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  const sh = sharedOf(r);
  assert(sh.length >= 1, "planted shared ACC-7781 should still flag");
  assert(sh.every((a) => a.id.startsWith("GA-ACCOUNT-")), "planted ids must be GA-ACCOUNT-*");
  const hit = sh.find((a) => a.nodeIds.includes("ACC-7781"));
  assert(hit, "planted shared account ACC-7781 expected");
  assert(hit.nodeIds.includes("V-2078") && hit.nodeIds.includes("V-3112"));
  assert(hit.title.includes("Meridian") && hit.title.includes("Northgate"), "labels come from graph nodes dynamically");
  assert(!/^Meridian Office Supply and Northgate Consulting —/.test(hit.explanation), "old hardcoded prose removed");
}

/* Planted related-party scenario: spouse + managing member = strong evidence */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  const rp = relatedOf(r);
  assert(rp.length >= 1, "planted E-R1 strong evidence should still flag related_party");
  assert(rp.every((a) => a.id.startsWith("GA-RELATED-")), "planted related ids must be GA-RELATED-*");
  assert(
    rp.some((a) => a.nodeIds.includes("EMP-KLEIN") && a.nodeIds.includes("V-3112")),
    "planted related-party should reference the employee and vendor nodes"
  );
  assert(
    !/Meridian Office Supply and Northgate/.test(rp.map((a) => a.explanation).join(" ")),
    "related-party explanation must not use unrelated hardcoded Meridian/Northgate prose"
  );
  results.rpPlanted = { ids: rp.map((a) => a.id), nodeIds: rp[0].nodeIds };
}

/* ======================== PageRank (diagnostic only) ======================== */

function sumRanks(map) {
  return [...map.values()].reduce((s, x) => s + x, 0);
}

function rankOf(map, id) {
  return map.get(id) ?? 0;
}

/* Empty graph */
{
  const pr = computePageRank([], []);
  assert(pr.size === 0, "empty graph PageRank is empty");
  assert(analyzeGraph([], []).pagerank.length === 0, "analyzeGraph empty pagerank []");
}

/* Basic directed chain A→B→C: C should outrank A (authority downstream) */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
    { id: "C", label: "C", type: "vendor" },
  ];
  const edges = [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "E2", source: "B", target: "C", kind: "payment", weight: 1 },
  ];
  const pr = computePageRank(nodes, edges);
  assert(Math.abs(sumRanks(pr) - 1) < 1e-6, "ranks should sum ~1");
  assert(rankOf(pr, "C") > rankOf(pr, "A"), "downstream C should rank above source A");
}

/* Payment direction matters: reverse edges flips relative order */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
  ];
  const fwd = computePageRank(nodes, [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
  ]);
  const rev = computePageRank(nodes, [
    { id: "E1", source: "B", target: "A", kind: "payment", weight: 1 },
  ]);
  assert(rankOf(fwd, "B") > rankOf(fwd, "A"), "A→B elevates B");
  assert(rankOf(rev, "A") > rankOf(rev, "B"), "B→A elevates A");
}

/* Dangling node: isolated node still receives teleport / dangling mass (score > 0) */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
    { id: "Z", label: "Isolated", type: "vendor" },
  ];
  const edges = [{ id: "E1", source: "A", target: "B", kind: "payment", weight: 1 }];
  const pr = computePageRank(nodes, edges);
  assert(rankOf(pr, "Z") > 0, "dangling/isolated node must retain positive rank");
  assert(Math.abs(sumRanks(pr) - 1) < 1e-6, "dangling fix must preserve total mass ~1");
}

/* Isolated vendors only */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
  ];
  const pr = computePageRank(nodes, []);
  assert(Math.abs(rankOf(pr, "A") - 0.5) < 1e-6 && Math.abs(rankOf(pr, "B") - 0.5) < 1e-6);
}

/* Duplicate payment edges must not inflate scores vs a single edge */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
  ];
  const once = computePageRank(nodes, [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
  ]);
  const duped = computePageRank(nodes, [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "E2", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "E3", source: "A", target: "B", kind: "payment", weight: 1 },
  ]);
  assert(Math.abs(rankOf(once, "B") - rankOf(duped, "B")) < 1e-9, "duplicate edges must not inflate PageRank");
}

/* Non-payment edges must not affect PageRank */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
    { id: "E", label: "Emp", type: "employee" },
  ];
  const payOnly = computePageRank(nodes, [
    { id: "P1", source: "A", target: "B", kind: "payment", weight: 1 },
  ]);
  const withNoise = computePageRank(nodes, [
    { id: "P1", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "A1", source: "E", target: "B", kind: "approval", weight: 99 },
    { id: "R1", source: "E", target: "B", kind: "related_party", detail: "spouse managing member" },
  ]);
  assert(Math.abs(rankOf(payOnly, "B") - rankOf(withNoise, "B")) < 1e-9, "approval/RP edges must not affect PageRank");
}

/* Convergence: more iterations should not explode; mass stays ~1 */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
    { id: "C", label: "C", type: "vendor" },
  ];
  const edges = [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "E2", source: "B", target: "C", kind: "payment", weight: 1 },
    { id: "E3", source: "C", target: "A", kind: "payment", weight: 1 },
  ];
  const pr = computePageRank(nodes, edges, { maxIterations: 100, epsilon: 1e-10 });
  assert(Math.abs(sumRanks(pr) - 1) < 1e-5, "converged ranks sum ~1");
}

/* Multiple components */
{
  const nodes = [
    { id: "A", label: "A", type: "vendor" },
    { id: "B", label: "B", type: "vendor" },
    { id: "C", label: "C", type: "vendor" },
    { id: "D", label: "D", type: "vendor" },
  ];
  const edges = [
    { id: "E1", source: "A", target: "B", kind: "payment", weight: 1 },
    { id: "E2", source: "C", target: "D", kind: "payment", weight: 1 },
  ];
  const pr = computePageRank(nodes, edges);
  assert(rankOf(pr, "B") > rankOf(pr, "A"));
  assert(rankOf(pr, "D") > rankOf(pr, "C"));
  assert(Math.abs(sumRanks(pr) - 1) < 1e-6);
}

/* analyzeGraph exposes pagerank but does NOT emit PageRank-based anomalies */
{
  const r = analyzeGraph(GRAPH_NODES, GRAPH_EDGES);
  assert(Array.isArray(r.pagerank) && r.pagerank.length === GRAPH_NODES.length, "pagerank array present");
  assert(
    !r.anomalies.some((a) => /pagerank|page.?rank/i.test(a.kind + a.title + a.explanation)),
    "no PageRank-based anomaly findings"
  );
  // scores sorted descending
  for (let i = 1; i < r.pagerank.length; i++) {
    assert(r.pagerank[i - 1].score >= r.pagerank[i].score, "pagerank results sorted by score desc");
  }
}

results.pagerank = { ok: true };

console.log(JSON.stringify({ ok: true, results }, null, 2));
