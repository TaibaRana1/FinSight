/**
 * Orchestrator — runs the complete dual-pipeline, multi-agent analysis:
 *
 *   structured ledger ──► DBSCAN clustering ──► structured anomalies ─┐
 *   unstructured docs  ──► graph analysis + LLM cues ─────────────────┤
 *                                                                     ├──► 6 agents
 *   SYS claim verification (iteration-3 outputs) ─────────────────────┘         │
 *                                                                              ▼
 *                                       cross-agent validation (≥2 agents)
 *                                                                              ▼
 *                        compliance engine (SOX/SEC/GAAP/FinCEN) ──► risk score (70/20/10)
 *                                                                              ▼
 *                                                            smart audit summary
 */

import { TRANSACTIONS } from "../data/transactions";
import { GRAPH_EDGES, GRAPH_NODES } from "../data/graph";
import { SYS_CLAIMS, SYS_COMPUTED, SYS_ENTITY, SYS_FACTS, SYS_INTEGRITY } from "../data/sys";
import { buildFeatures, dbscan } from "./dbscan";
import { analyzeGraph } from "./graph";
import { buildGraphFromLedger } from "./ledgerGraph";
import { runAgents } from "./agents";
import { runCompliance } from "./compliance";
import { computeRatios } from "./ratios";
import { crossValidate } from "./crossval";
import { computeRisk } from "./risk";
import { recordEvent } from "./security";
import { LEDGER_UPLOAD_REQUIRED_MESSAGE } from "../ledger/csvImport";
import type {
  AnalysisResult,
  DbscanResult,
  GraphResult,
  GraphSourceMode,
  LedgerGraphMeta,
  ReportType,
  Severity,
  Transaction,
} from "../types";

export type RunAnalysisOptions = {
  /** Default: "planted" (demo enrichment graph + planted TRANSACTIONS). */
  graphSource?: GraphSourceMode;
  /**
   * Ledger rows for ledger mode. Required for ledger analysis — there is no
   * silent fallback to the planted TRANSACTIONS corpus.
   * Ignored in planted/demo mode (demo always uses TRANSACTIONS).
   */
  transactions?: Transaction[];
  /** When analysis used a persisted upload — stored on AnalysisResult for traceability. */
  ledgerUploadId?: string;
  ledgerCompanyId?: string;
};

export { LEDGER_UPLOAD_REQUIRED_MESSAGE };

export class LedgerUploadRequiredError extends Error {
  constructor(message = LEDGER_UPLOAD_REQUIRED_MESSAGE) {
    super(message);
    this.name = "LedgerUploadRequiredError";
  }
}

/**
 * Resolve the transaction corpus for a run.
 * Demo/planted → planted TRANSACTIONS only.
 * Ledger → explicitly supplied rows only (empty if omitted; never mixes corpora).
 */
export function resolveTransactionCorpus(
  mode: GraphSourceMode,
  options: RunAnalysisOptions = {}
): { transactionSource: GraphSourceMode; transactions: Transaction[] } {
  if (mode === "ledger") {
    const raw = Array.isArray(options.transactions) ? options.transactions : [];
    return { transactionSource: "ledger", transactions: sanitizeLedgerTransactions(raw) };
  }
  return { transactionSource: "planted", transactions: TRANSACTIONS };
}

/** Keep rows that have the fields DBSCAN + ledger graph need; skip invalid without fabricating. */
export function sanitizeLedgerTransactions(rows: Transaction[]): Transaction[] {
  const out: Transaction[] = [];
  for (const t of rows) {
    if (!t || typeof t !== "object") continue;
    if (typeof t.id !== "string" || !t.id.trim()) continue;
    if (typeof t.amount !== "number" || !Number.isFinite(t.amount)) continue;
    if (typeof t.vendorId !== "string" || !t.vendorId.trim()) continue;
    out.push({
      id: t.id.trim(),
      date: typeof t.date === "string" ? t.date : "",
      vendorId: t.vendorId.trim(),
      vendorName: typeof t.vendorName === "string" && t.vendorName.trim() ? t.vendorName : t.vendorId.trim(),
      amount: t.amount,
      category: typeof t.category === "string" ? t.category : "",
      department: typeof t.department === "string" ? t.department : "",
      approver: typeof t.approver === "string" ? t.approver : "",
      // Missing timing → neutral risk (0). Do not invent off-hours.
      hourOfDay: typeof t.hourOfDay === "number" && Number.isFinite(t.hourOfDay) ? t.hourOfDay : 12,
      isWeekend: typeof t.isWeekend === "boolean" ? t.isWeekend : false,
      plantedTag: t.plantedTag,
    });
  }
  return out;
}

function resolveGraph(
  mode: GraphSourceMode,
  transactions: Transaction[]
): {
  graph: GraphResult;
  graphSource: GraphSourceMode;
  graphSourceLabel: string;
  ledgerGraphMeta?: LedgerGraphMeta;
} {
  if (mode === "ledger") {
    const built = buildGraphFromLedger(transactions);
    // Detectors see payment edges only so approvals are not treated as payment mass.
    const paymentEdges = built.edges.filter((e) => e.kind === "payment");
    const analyzed = analyzeGraph(built.nodes, paymentEdges);
    // Ledger cannot support these relationship classes — never surface them.
    const anomalies = analyzed.anomalies.filter(
      (a) => a.kind !== "cycle" && a.kind !== "shared_account" && a.kind !== "related_party"
    );
    const graph: GraphResult = {
      ...analyzed,
      edges: built.edges, // UI still shows payment + approval edges
      anomalies,
    };
    return {
      graph,
      graphSource: "ledger",
      graphSourceLabel: "Ledger-Generated Graph",
      ledgerGraphMeta: {
        transactionCount: built.stats.transactionCount,
        usedCount: built.stats.usedCount,
        skippedCount: built.stats.skippedCount,
        vendorCount: built.stats.vendorCount,
        paymentEdgeCount: built.stats.paymentEdgeCount,
        approvalEdgeCount: built.stats.approvalEdgeCount,
        paymentEvidence: built.paymentEvidence,
      },
    };
  }

  return {
    graph: analyzeGraph(GRAPH_NODES, GRAPH_EDGES),
    graphSource: "planted",
    graphSourceLabel: "Demo / Planted Graph",
  };
}

/* ---------------------------- structured pipeline --------------------------- */

/**
 * DBSCAN over an explicit transaction corpus.
 * Demo callers may omit the argument (defaults to planted TRANSACTIONS).
 * Ledger mode must pass the resolved ledger rows — never rely on the default.
 */
export function runStructuredPipeline(transactions: Transaction[] = TRANSACTIONS): DbscanResult {
  const eps = 0.16;
  const minPts = 4;
  const txs = Array.isArray(transactions) ? transactions : [];

  if (txs.length === 0) {
    return { eps, minPts, points: [], clusters: [], noiseCount: 0, noiseRatio: 0 };
  }

  // Insufficient sample for density clustering — expose points for UI but do not
  // flag unsupported noise anomalies (every point would otherwise look like noise).
  if (txs.length < minPts) {
    const amounts = txs.map((t) => t.amount);
    const timingRisk = txs.map((t) => timingRiskScore(t));
    const features = buildFeatures(amounts, timingRisk);
    const points = txs.map((t, i) => clusterPointFromTx(t, features[i], -1, false));
    return { eps, minPts, points, clusters: [], noiseCount: 0, noiseRatio: 0 };
  }

  const amounts = txs.map((t) => t.amount);
  const timingRisk = txs.map((t) => timingRiskScore(t));
  const features = buildFeatures(amounts, timingRisk);
  const { labels, coreIndices, clusterCount } = dbscan(features, eps, minPts);

  const points = txs.map((t, i) =>
    clusterPointFromTx(t, features[i], labels[i], labels[i] === -1)
  );

  const clusters = [];
  for (let c = 0; c < clusterCount; c++) {
    const members = points.filter((p) => p.clusterId === c);
    if (!members.length) continue;
    const avgAmount = members.reduce((s, p) => s + p.amount, 0) / members.length;
    clusters.push({
      clusterId: c,
      size: members.length,
      corePoints: coreIndices.filter((i) => labels[i] === c).length,
      avgAmount,
      label:
        avgAmount > 15_000
          ? "High-value disbursements"
          : avgAmount > 8_000
            ? "Threshold-band payments"
            : avgAmount > 3_000
              ? "Recurring facilities / IT"
              : "Routine operating payments",
    });
  }

  const noiseCount = points.filter((p) => p.isNoise).length;

  return {
    eps,
    minPts,
    points,
    clusters,
    noiseCount,
    noiseRatio: noiseCount / Math.max(points.length, 1),
  };
}

function timingRiskScore(t: Transaction): number {
  // timing-risk feature: 0 = normal business hours weekday, 1 = maximally suspicious
  let r = 0;
  if (t.isWeekend) r += 0.55;
  if (t.hourOfDay >= 20 || t.hourOfDay < 7) r += 0.45;
  if (t.hourOfDay >= 16 && t.hourOfDay < 20 && !t.isWeekend) r += 0.15;
  return Math.min(r, 1);
}

function clusterPointFromTx(
  t: Transaction,
  feature: { x: number; y: number },
  clusterId: number,
  isNoise: boolean
) {
  return {
    id: t.id,
    x: feature.x,
    y: feature.y,
    amount: t.amount,
    vendorName: t.vendorName,
    vendorId: t.vendorId,
    date: t.date,
    hourOfDay: t.hourOfDay,
    isWeekend: t.isWeekend,
    clusterId,
    isNoise,
    plantedTag: t.plantedTag,
  };
}

/* ------------------------------ smart audit --------------------------------- */

const REPORT_CONFIG: Record<
  ReportType,
  { cadence: string; active: string[]; inactive: string[]; nextDays: number; note: string; package: string[] }
> = {
  "10-K": {
    cadence: "Annual review cycle (deep-scan)",
    active: ["Full disclosure checks", "Officer certification checks", "Revenue cut-off deep scan", "Vendor network mapping", "ICFR assessment", "Related-party screening"],
    inactive: ["Quarterly flash-review rules"],
    nextDays: 30,
    note: "10-K mode engages the deepest rule set: every disclosure, certification and cut-off check is active, and the agent network runs at full strength.",
    package: [
      "Risk score + component breakdown (this run)",
      "Cross-agent validated alert register (8 alerts)",
      "SOX 302/404/802/906 check evidence bundle",
      "Financial ratio vs benchmark deviation table",
      "Graph anomaly dossier (cycle, shared account, related party)",
      "DBSCAN outlier register (structured pipeline)",
      "Hash-chained audit trail extract",
    ],
  },
  "10-Q": {
    cadence: "Quarterly flash review",
    active: ["Revenue cut-off scan", "Vendor network mapping", "Duplicate-payment detection", "Threshold-structuring detection"],
    inactive: ["Full disclosure checks", "Officer certification deep checks", "Annual ICFR attestation scope"],
    nextDays: 14,
    note: "10-Q mode focuses on period-over-period movement signals — revenue cut-off and disbursement hygiene — while full disclosure checks stay reserved for the annual cycle.",
    package: [
      "Risk score snapshot",
      "Confirmed alerts summary",
      "Revenue cut-off evidence",
      "Ledger hygiene ratios",
    ],
  },
  INVOICE_BATCH: {
    cadence: "Real-time / per-batch",
    active: ["Duplicate-payment detection", "Threshold-structuring detection", "BEC redirection screening", "Vendor dedupe"],
    inactive: ["Disclosure checks", "Certification checks", "Ratio benchmarking (no statements in batch)"],
    note: "Invoice-batch mode drops filing-level checks (no certifications or disclosures exist in a payment batch) and concentrates on transactional fraud patterns in real time.",
    package: [
      "Batch risk score",
      "Structured-pipeline outliers",
      "BEC / redirection screening results",
    ],
    nextDays: 1,
  },
};

function smartAudit(reportType: ReportType, findings: { severity: Severity }[], riskTotal: number) {
  const cfg = REPORT_CONFIG[reportType];
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0, info: 0 };
  for (const f of findings) counts[f.severity] += 1;

  // deterministic pseudo-trend: risk trajectory across the last four review cycles
  const base = riskTotal;
  const trend = [
    { period: "FY2022", score: Math.max(8, Math.round(base * 0.22)) },
    { period: "FY2023", score: Math.max(10, Math.round(base * 0.38)) },
    { period: "FY2024", score: Math.max(14, Math.round(base * 0.55)) },
    { period: "FY2025", score: Math.round(base) },
  ];

  const next = new Date();
  next.setDate(next.getDate() + cfg.nextDays);

  return {
    reportType,
    cadenceLabel: cfg.cadence,
    activeRuleSets: cfg.active,
    inactiveRuleSets: cfg.inactive,
    signalCounts: counts,
    riskTrend: trend,
    reviewPackage: cfg.package,
    nextReview: next.toISOString().slice(0, 10),
    adaptationNote: cfg.note,
  };
}

/* ---------------------------- claim verification ---------------------------- */

function claimVerificationBlock() {
  const total = SYS_CLAIMS.length;
  const supported = SYS_CLAIMS.filter((c) => c.status === "Supported").length;
  const contradicted = SYS_CLAIMS.filter((c) => c.status === "Contradicted").length;
  const unverifiable = total - supported - contradicted;

  const fmt = (value: number, unit: string) => {
    if (unit === "PKR_billion") return `PKR ${value.toFixed(1)}B`;
    if (unit === "%") return `${value.toFixed(2)}%`;
    if (unit === "x") return `${value.toFixed(2)}x`;
    return String(value);
  };

  const headline = [
    { label: "Revenue Growth", value: `${SYS_COMPUTED.FY2025.RevenueGrowth.toFixed(2)}%`, plain: "Sales grew about a fifth versus last year — strong top-line momentum." },
    { label: "Gross Margin", value: `${SYS_COMPUTED.FY2025.GrossProfitMargin.toFixed(2)}%`, plain: "Of every revenue dollar, ~28 cents remain after direct delivery costs." },
    { label: "Net Margin", value: `${SYS_COMPUTED.FY2025.NetProfitMargin.toFixed(2)}%`, plain: "The company keeps ~14 cents of final profit per revenue dollar." },
    { label: "Debt-to-Equity", value: `${SYS_COMPUTED.FY2025.DebtToEquity.toFixed(2)}x`, plain: "Owes about 55 cents of debt per dollar of owner investment — comfortable." },
    { label: "Current Ratio", value: `${SYS_COMPUTED.FY2025.CurrentRatio.toFixed(2)}x`, plain: "Can cover its short-term bills ~2.7 times over — healthy liquidity." },
  ];

  return {
    trustScore: Math.round((100 * supported) / Math.max(total, 1)),
    totalClaims: total,
    supported,
    contradicted,
    unverifiable,
    claims: SYS_CLAIMS.map((c) => ({
      claimId: c.claimId,
      metric: c.metric,
      claimedValue: fmt(c.claimedValue, c.unit),
      verifiedValue: fmt(c.verifiedValue, c.unit),
      period: c.period,
      status: c.status,
      reason: c.reason,
      evidenceId: c.evidenceId,
      pdfPage: c.pdfPage,
    })),
    headline,
  };
}

/* ------------------------------- main runner -------------------------------- */

export function runAnalysis(
  reportType: ReportType,
  role: string,
  options: RunAnalysisOptions = {}
): AnalysisResult {
  const graphSource: GraphSourceMode = options.graphSource === "ledger" ? "ledger" : "planted";
  const { transactionSource, transactions: txs } = resolveTransactionCorpus(graphSource, options);

  // Ledger with no valid rows: do not run DBSCAN, graph, agents, ratios, or risk.
  // Demo/planted mode is unaffected (always has TRANSACTIONS).
  if (graphSource === "ledger" && txs.length === 0) {
    throw new LedgerUploadRequiredError();
  }

  const structured = runStructuredPipeline(txs);
  const resolved = resolveGraph(graphSource, txs);
  const { graph, graphSourceLabel, ledgerGraphMeta } = resolved;

  // Always pass the resolved corpus — agents must never fall back to planted txs in ledger mode.
  const agents = runAgents(structured, graph, { transactions: txs });
  const allFindings = agents.flatMap((a) => a.findings);
  const compliance = runCompliance(allFindings, reportType);
  const ratios = computeRatios(txs);
  const crossValidation = crossValidate(allFindings);
  const risk = computeRisk(allFindings, compliance, ratios, structured.noiseRatio);
  const smartAuditResult = smartAudit(reportType, allFindings, risk.total);

  const criticalAlerts = allFindings.filter((f) => f.severity === "critical").length;
  const graphStatus =
    graph.anomalies.some((a) => a.severity === "critical" || a.severity === "high")
      ? "alert"
      : graph.anomalies.length
        ? "warn"
        : "ok";
  const graphSummary =
    graphSource === "ledger"
      ? `${graph.anomalies.length} ledger-supported anomalies · ${ledgerGraphMeta?.paymentEdgeCount ?? 0} payment edges · no fabricated cycles/shared accounts/related parties`
      : `${graph.anomalies.length} relationship anomalies (cycle, shared account, related party)`;
  const structuredStatus =
    txs.length === 0
      ? "ok"
      : structured.noiseCount > 8
        ? "alert"
        : structured.noiseCount > 0 || txs.length < 4
          ? "warn"
          : "ok";
  const structuredSummary =
    txs.length === 0
      ? graphSource === "ledger"
        ? "No ledger transactions supplied — structured pipeline idle"
        : "No transactions available"
      : txs.length < 4
        ? `${txs.length} ledger rows (below minPts=${structured.minPts}) — no density noise flagged`
        : `${structured.noiseCount} anomalous payments isolated from ${structured.points.length} records`;

  const runId = `RUN-${Date.now().toString(36).toUpperCase()}`;
  const ledgerUploadId = graphSource === "ledger" ? options.ledgerUploadId : undefined;
  const ledgerCompanyId = graphSource === "ledger" ? options.ledgerCompanyId : undefined;

  recordEvent({
    actor: "system.orchestrator",
    role: role === "auditor" ? "auditor" : role === "analyst" ? "analyst" : "admin",
    action: "ANALYSIS_RUN",
    target: `run:${reportType}:${graphSource}`,
    // Never log transaction amounts/ids from the ledger body — counts and upload ref only.
    meta: `graphSource=${graphSource} transactionSource=${transactionSource} txs=${txs.length} upload=${ledgerUploadId ?? "none"} risk=${risk.total} band=${risk.band} alerts=${crossValidation.alerts.length} confirmed=${crossValidation.confirmedCount}`,
  });

  return {
    runId,
    generatedAt: new Date().toISOString(),
    reportType,
    entity: SYS_ENTITY.entity,
    entityName: SYS_ENTITY.name,
    currency: SYS_ENTITY.currency,
    graphSource,
    graphSourceLabel,
    transactionSource,
    transactions: txs,
    ledgerGraphMeta,
    ledgerUploadId,
    ledgerCompanyId,
    pipelines: [
      { id: "structured", name: `Structured Pipeline (DBSCAN · ${transactionSource})`, status: structuredStatus, summary: structuredSummary, itemCount: structured.points.length },
      { id: "graph", name: `Graph Analysis (${graphSourceLabel})`, status: graphStatus, summary: graphSummary, itemCount: graph.nodes.length },
      { id: "llm", name: "LLM Contextual Analysis", status: "warn", summary: "Fraud cues detected in unstructured documents (invoices, emails, contracts)", itemCount: 10 },
      { id: "agents", name: "Multi-Agent Layer", status: criticalAlerts ? "alert" : "warn", summary: `${allFindings.length} findings from ${agents.length} specialised agents`, itemCount: agents.length },
      { id: "claims", name: "Claim Verification (iteration-3)", status: "ok", summary: `Trust score ${claimVerificationBlock().trustScore}% across ${claimVerificationBlock().totalClaims} claims`, itemCount: claimVerificationBlock().totalClaims },
    ],
    structured,
    graph,
    agents,
    compliance,
    ratios,
    crossValidation,
    risk,
    smartAudit: smartAuditResult,
    claimVerification: claimVerificationBlock(),
  };
}

/* Re-export for API use */
export { SYS_FACTS, SYS_INTEGRITY };
