/**
 * Graph analysis — relationship mapping for the unstructured pipeline.
 * Detects circular payment flows, shared bank accounts, related-party edges,
 * degree spikes (rapid new-vendor escalation) and payment concentration.
 */

import type {
  GraphAnomaly,
  GraphEdge,
  GraphNode,
  GraphResult,
  Severity,
} from "../types";

/* ------------------------------- PageRank --------------------------------- */

/**
 * Directed PageRank over money-flow (payment) edges only.
 *
 * Purpose: investigative ranking enrichment returned on GraphResult — NOT an
 * anomaly detector and NOT proof of fraud. Approval / related_party /
 * shared_account edges are excluded (they are not payment transfers).
 *
 * Fixes vs prior implementation:
 * - dangling-node mass redistributed (was dropped when outDegree === 0)
 * - unique directed payment edges only (duplicates no longer inflate scores)
 * - early stop on L1 convergence
 */
export type PageRankOptions = {
  damping?: number;
  maxIterations?: number;
  epsilon?: number;
};

export function computePageRank(
  nodes: GraphNode[],
  edges: GraphEdge[],
  options: PageRankOptions = {}
): Map<string, number> {
  const damping = options.damping ?? 0.85;
  const maxIterations = options.maxIterations ?? 64;
  const epsilon = options.epsilon ?? 1e-8;

  const n = nodes.length;
  if (n === 0) return new Map();

  const ids = nodes.map((nd) => nd.id);
  const idxOf = new Map(ids.map((id, i) => [id, i]));

  // Unique directed payment edges with both endpoints present
  const unique = new Set<string>();
  const outDegree = new Array<number>(n).fill(0);
  const incoming: number[][] = Array.from({ length: n }, () => []);
  for (const e of edges) {
    if (e.kind !== "payment") continue;
    const s = idxOf.get(e.source);
    const t = idxOf.get(e.target);
    if (s === undefined || t === undefined) continue;
    const key = `${e.source}>${e.target}`;
    if (unique.has(key)) continue;
    unique.add(key);
    outDegree[s] += 1;
    incoming[t].push(s);
  }

  let ranks = new Array<number>(n).fill(1 / n);
  for (let it = 0; it < maxIterations; it++) {
    let danglingMass = 0;
    for (let s = 0; s < n; s++) {
      if (outDegree[s] === 0) danglingMass += ranks[s];
    }

    // teleport + redistribute dangling mass uniformly
    const base = (1 - damping) / n + (damping * danglingMass) / n;
    const next = new Array<number>(n).fill(base);
    for (let t = 0; t < n; t++) {
      for (const s of incoming[t]) {
        next[t] += damping * (ranks[s] / outDegree[s]);
      }
    }

    let delta = 0;
    for (let i = 0; i < n; i++) delta += Math.abs(next[i] - ranks[i]);
    ranks = next;
    if (delta < epsilon) break;
  }

  return new Map(ids.map((id, i) => [id, ranks[i]]));
}

/* ----------------------------- Cycle detection ----------------------------- */

/**
 * Canonical key for a directed cycle: rotate so the lexicographically smallest
 * node id is first, preserving payment direction (do NOT sort — that would
 * collapse distinct directed loops into undirected cliques).
 */
function canonicalDirectedCycle(path: string[]): { key: string; ordered: string[] } {
  let bestIdx = 0;
  for (let i = 1; i < path.length; i++) {
    if (path[i] < path[bestIdx]) bestIdx = i;
  }
  const ordered = [...path.slice(bestIdx), ...path.slice(0, bestIdx)];
  return { key: ordered.join(">"), ordered };
}

/**
 * Find simple DIRECTED cycles on vendor→vendor payment edges only.
 * Approval / shared_account / related_party edges are ignored — they are not
 * money transfers. Company and bank-account nodes are excluded.
 * Edges are followed source→target only (not undirected).
 */
function findCycles(nodes: GraphNode[], edges: GraphEdge[], maxLen = 4): string[][] {
  const vendorIds = new Set(nodes.filter((nd) => nd.type === "vendor").map((nd) => nd.id));
  const adjacency = new Map<string, { to: string; edgeId: string }[]>();
  for (const nd of nodes) {
    if (nd.type === "vendor") adjacency.set(nd.id, []);
  }
  for (const e of edges) {
    if (e.kind !== "payment") continue;
    if (!vendorIds.has(e.source) || !vendorIds.has(e.target)) continue;
    if (e.source === e.target) continue; // ignore self-loops for shell-ring detection
    adjacency.get(e.source)?.push({ to: e.target, edgeId: e.id });
  }

  const cycles: string[][] = [];
  const seen = new Set<string>();

  function dfs(start: string, current: string, path: string[], depth: number) {
    if (depth > maxLen) return;
    for (const { to } of adjacency.get(current) ?? []) {
      if (to === start && path.length >= 3) {
        const { key, ordered } = canonicalDirectedCycle(path);
        if (!seen.has(key)) {
          seen.add(key);
          cycles.push(ordered);
        }
        continue;
      }
      if (path.includes(to)) continue;
      dfs(start, to, [...path, to], depth + 1);
    }
  }

  for (const nd of nodes) {
    if (nd.type !== "vendor") continue;
    dfs(nd.id, nd.id, [nd.id], 1);
  }
  return cycles;
}

/* ------------------------ Related-party evidence --------------------------- */

type RelatedPartyStrength = "strong" | "weak" | "none";

/**
 * Classify free-text relationship evidence on a related_party edge.
 * Strong = ownership / beneficial ownership / family control / common directors
 *          with governing authority.
 * Weak   = shared address or contact details only (insufficient alone).
 * none   = empty or unrecognized detail.
 */
function classifyRelatedPartyEvidence(detail: string | undefined): {
  strength: RelatedPartyStrength;
  trigger: string;
} {
  const text = (detail ?? "").trim();
  if (!text) return { strength: "none", trigger: "" };

  const strongMatchers: { re: RegExp; trigger: string }[] = [
    { re: /beneficial\s+own/i, trigger: "shared beneficial ownership" },
    { re: /common\s+ownership|same\s+owner|shared\s+ownership|commonly[- ]controlled/i, trigger: "shared ownership / common control" },
    { re: /managing\s+member|controlling\s+member|majority\s+(?:share)?holder/i, trigger: "controlling / managing-member interest" },
    { re: /\bspouse\b|\bfamily\b|household\s+link|related\s+person/i, trigger: "family / household control link" },
    { re: /common\s+director|shared\s+director|same\s+director|officer\s+interest|directors?\s+or\s+officers?\s+.*interest/i, trigger: "common director / officer interest" },
    { re: /owned\s+by\s+the\s+same|both\s+entities\s+owned/i, trigger: "common ownership of entities" },
  ];

  for (const m of strongMatchers) {
    if (m.re.test(text)) return { strength: "strong", trigger: m.trigger };
  }

  const weakMatchers: RegExp[] = [
    /shared\s+address|same\s+address|registered\s+address/i,
    /shared\s+contact|same\s+(?:email|phone|telephone|contact)/i,
    /\bemail\b|\bphone\b|\btelephone\b/i,
  ];
  if (weakMatchers.some((re) => re.test(text))) {
    return { strength: "weak", trigger: "shared address or contact detail only" };
  }

  // related_party edge with unrecognized/non-specific detail — do not invent strength
  return { strength: "none", trigger: "" };
}

/* ------------------------------ Main analysis ------------------------------ */

export function analyzeGraph(nodes: GraphNode[], edges: GraphEdge[]): GraphResult {
  const anomalies: GraphAnomaly[] = [];
  const byId = new Map(nodes.map((nd) => [nd.id, nd]));

  /* ---- 1. Circular payment flow (directed shell-vendor ring) ---- */
  let cycleSeq = 0;
  for (const cycle of findCycles(nodes, edges)) {
    if (cycle.length < 3) continue;
    cycleSeq += 1;
    const labels = cycle.map((id) => byId.get(id)?.label ?? id);
    const pathLabel = [...labels, labels[0]].join(" → ");
    anomalies.push({
      id: `GA-CYCLE-${String(cycleSeq).padStart(3, "0")}`,
      kind: "cycle",
      nodeIds: cycle,
      title: `Directed circular payment flow (${cycle.length} vendors): ${labels.join(" → ")} → ${labels[0]}`,
      explanation: `Payment edges form a directed loop ${pathLabel}. Money can circulate among these vendors and return to the start — an anomaly indicator for possible shell-vendor activity, not proof of fraud by itself.`,
      severity: "critical",
      regulationRef: "SOX §404 / ASC 850-10",
    });
  }

  /* ---- 2. Shared bank accounts across vendors ----
   * Built only from vendor→account payment edges where both endpoints exist and
   * are typed correctly. Duplicate edges collapse via Set. A shared account is a
   * risk indicator for investigation — not proof of fraud.
   */
  const accountToVendors = new Map<string, Set<string>>();
  for (const e of edges) {
    if (e.kind !== "payment") continue;
    const sourceNode = byId.get(e.source);
    const targetNode = byId.get(e.target);
    if (!sourceNode || !targetNode) continue; // incomplete / missing endpoints
    if (sourceNode.type !== "vendor" || targetNode.type !== "account") continue;
    const set = accountToVendors.get(e.target) ?? new Set<string>();
    set.add(e.source);
    accountToVendors.set(e.target, set);
  }
  let sharedSeq = 0;
  for (const [accountId, vendorSet] of accountToVendors) {
    const vendors = [...vendorSet];
    if (vendors.length < 2) continue;
    const accountNode = byId.get(accountId);
    if (!accountNode || accountNode.type !== "account") continue;

    sharedSeq += 1;
    const vendorLabels = vendors.map((id) => byId.get(id)?.label ?? id);
    const accountLabel = accountNode.label || accountId;
    anomalies.push({
      id: `GA-ACCOUNT-${String(sharedSeq).padStart(3, "0")}`,
      kind: "shared_account",
      nodeIds: [accountId, ...vendors],
      title: `${vendors.length} vendors share bank account ${accountLabel} (${accountId}): ${vendorLabels.join(", ")}`,
      explanation: `${vendorLabels.join(", ")} all record ${accountLabel} (${accountId}) as a payment destination. Distinct vendors sharing one account is a risk indicator that warrants ownership/control review — not proof of fraud by itself.`,
      severity: "high",
      regulationRef: "SOX §404 / FinCEN 31 CFR 1020.320",
    });
  }

  /* ---- 3. Related-party edges (evidence-gated) ----
   * The graph schema has no first-class ownership/address/contact types — only
   * edges with kind "related_party" and a free-text detail. We do NOT treat the
   * edge label alone as proof. Strong control/ownership language in detail is
   * required. Weak signals (shared address/phone/email/contact) are insufficient
   * on their own. Shared bank accounts are handled by the shared_account detector,
   * not promoted here. Missing/empty detail → no anomaly.
   */
  let relatedSeq = 0;
  for (const e of edges) {
    if (e.kind !== "related_party") continue;
    const evidence = classifyRelatedPartyEvidence(e.detail);
    if (evidence.strength !== "strong") continue;

    const src = byId.get(e.source);
    const tgt = byId.get(e.target);
    const srcLabel = src?.label ?? e.source;
    const tgtLabel = tgt?.label ?? e.target;
    relatedSeq += 1;
    anomalies.push({
      id: `GA-RELATED-${String(relatedSeq).padStart(3, "0")}`,
      kind: "related_party",
      nodeIds: [e.source, e.target],
      title: `Related-party control link: ${srcLabel} ↔ ${tgtLabel} (${evidence.trigger})`,
      explanation: `Strong relationship evidence between ${srcLabel} and ${tgtLabel}: ${evidence.trigger}. Source detail: "${(e.detail ?? "").trim()}". This is an anomaly indicator for disclosure/ICFR follow-up — not automatic proof of fraud. Weak signals alone (shared address or contact details) are not enough to raise this flag.`,
      severity: "high",
      regulationRef: "ASC 850-10-50 / SOX §302",
    });
  }

  /* ---- 4. Degree spikes — unusually high vendor activity vs peers ----
   * Weighted in-degree = sum of payment/approval edge weights targeting the vendor.
   * Absolute cutoffs (e.g. ≥12) are unsuitable here: on the demo corpus every
   * vendor sits near or above that floor. Instead we flag statistical outliers:
   *   degree ≥ mean(vendorDegrees) + 1·σ   AND   degree > median(vendorDegrees)
   * Requires ≥3 vendors with observed degree and σ > 0 (otherwise "unusual"
   * has no meaning). This is an anomaly indicator, not proof of fraud.
   */
  const degree = new Map<string, number>();
  for (const e of edges) {
    if (e.kind !== "payment" && e.kind !== "approval") continue;
    degree.set(e.target, (degree.get(e.target) ?? 0) + (e.weight ?? 1));
  }
  const vendorDegrees = nodes
    .filter((nd) => nd.type === "vendor")
    .map((nd) => ({ id: nd.id, label: nd.label, d: degree.get(nd.id) ?? 0 }));
  const activeDegrees = vendorDegrees.filter((v) => v.d > 0).map((v) => v.d);
  if (activeDegrees.length >= 3) {
    const mean = activeDegrees.reduce((s, x) => s + x, 0) / activeDegrees.length;
    const variance =
      activeDegrees.reduce((s, x) => s + (x - mean) ** 2, 0) / activeDegrees.length;
    const std = Math.sqrt(variance);
    const sorted = [...activeDegrees].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)];
    const threshold = mean + std;

    if (std > 0) {
      let degreeSeq = 0;
      for (const v of vendorDegrees) {
        if (v.d >= threshold && v.d > median) {
          degreeSeq += 1;
          anomalies.push({
            id: `GA-DEGREE-${String(degreeSeq).padStart(3, "0")}`,
            kind: "degree_spike",
            nodeIds: [v.id],
            title: `Activity outlier: ${v.label} has weighted degree ${v.d} (peer mean ${mean.toFixed(1)}, threshold ${threshold.toFixed(1)})`,
            explanation: `${v.label} shows unusually high payment/approval activity relative to other vendors in this graph (degree ${v.d} vs peer mean ${mean.toFixed(1)} + 1σ). High relative activity is an anomaly indicator for follow-up — not proof of fraud by itself.`,
            severity: "high",
            regulationRef: "SOX §404 / ACFE fraud tree — Billing Schemes",
          });
        }
      }
    }
  }

  /* ---- 5. Payment concentration ---- */
  const concentration = [...degree.entries()]
    .filter(([id]) => byId.get(id)?.type === "vendor")
    .sort((a, b) => b[1] - a[1]);
  if (concentration.length > 0 && concentration[0][1] >= 12) {
    const [topId, topCount] = concentration[0];
    anomalies.push({
      id: "GA-CONC-001",
      kind: "concentration",
      nodeIds: [topId],
      title: `Payment concentration: ${byId.get(topId)?.label ?? topId} carries ${topCount} payment events`,
      explanation:
        "One vendor absorbs an outsized slice of the payment network. Concentration by itself is not fraud, but combined with the other flags here it shows where the exposure sits.",
      severity: "medium",
      regulationRef: "SOX §404 — vendor concentration monitoring",
    });
  }

  // Diagnostic enrichment only — not used to emit anomalies or agent findings.
  const pr = computePageRank(nodes, edges);

  return {
    nodes,
    edges,
    anomalies,
    pagerank: [...pr.entries()]
      .map(([nodeId, score]) => ({ nodeId, score }))
      .sort((a, b) => b.score - a.score),
  };
}

export function severityFromGraph(anomaly: GraphAnomaly): Severity {
  return anomaly.severity;
}
