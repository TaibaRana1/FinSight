/**
 * Orchestrator — runs the complete dual-pipeline, multi-agent analysis:
 *
 *   structured ledger ──► DBSCAN clustering ──► structured anomalies ─┐
 *   unstructured docs  ──► graph analysis (optional LLM scan is separate) ┤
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
import { DOCS } from "../data/docs";
import { GRAPH_EDGES, GRAPH_NODES } from "../data/graph";
import {
  SYS_CLAIMS,
  SYS_COMPUTED,
  SYS_DATA_META,
  SYS_DUAL_BASIS_FY2024,
  SYS_ENTITY,
  SYS_FACTS,
  SYS_INTEGRITY,
  SYS_VERIFICATION_SUMMARIES,
} from "../data/sys";
import { buildFeatures, dbscan } from "./dbscan";
import { analyzeGraph } from "./graph";
import { buildGraphFromLedger } from "./ledgerGraph";
import { runAgents } from "./agents";
import { runCompliance } from "./compliance";
import { computeRatios } from "./ratios";
import { getAnalysisHistoryView, recordAnalysisHistory } from "./analysis-history";
import { crossValidate } from "./crossval";
import { computeRisk } from "./risk";
import { recordEvent } from "./security";
import { createHash } from "node:crypto";
import { LEDGER_UPLOAD_REQUIRED_MESSAGE } from "../ledger/csvImport";
import type {
  AnalysisResult,
  ClaimVerificationResult,
  DbscanCluster,
  DbscanResult,
  GraphResult,
  GraphSourceMode,
  LedgerGraphMeta,
  ReportType,
  Severity,
  Transaction,
  UnstructuredDoc,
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
  /**
   * Unstructured documents for ledger mode only.
   * Demo/planted always uses planted DOCS. Ledger never falls back to DOCS —
   * omitted or empty means no document-based findings.
   */
  docs?: UnstructuredDoc[];
  /** When analysis used a persisted upload — stored on AnalysisResult for traceability. */
  ledgerUploadId?: string;
  ledgerCompanyId?: string;
  /** Original upload file name (metadata only — never stored as raw ledger contents). */
  ledgerFileName?: string;
};

/** Privacy-safe fingerprint of sanitized txs (ids/amounts/dates only, sorted). */
export function fingerprintTransactions(txs: Transaction[]): string {
  const lines = txs
    .map((t) => `${t.id}|${t.vendorId ?? ""}|${t.amount}|${t.date ?? ""}`)
    .sort();
  return createHash("sha256").update(lines.join("\n"), "utf8").digest("hex").slice(0, 24);
}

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

/**
 * Resolve the unstructured document corpus for a run.
 * Demo/planted → planted DOCS only.
 * Ledger → explicitly supplied docs only (empty array if omitted; never planted DOCS).
 */
export function resolveDocumentCorpus(
  mode: GraphSourceMode,
  options: RunAnalysisOptions = {}
): { documentSource: GraphSourceMode; docs: UnstructuredDoc[] } {
  if (mode === "ledger") {
    const raw = Array.isArray(options.docs) ? options.docs : [];
    return { documentSource: "ledger", docs: sanitizeLedgerDocuments(raw) };
  }
  return { documentSource: "planted", docs: DOCS };
}

/** Keep usable unstructured docs; skip invalid without fabricating or substituting planted DOCS. */
export function sanitizeLedgerDocuments(rows: UnstructuredDoc[]): UnstructuredDoc[] {
  const out: UnstructuredDoc[] = [];
  for (const d of rows) {
    if (!d || typeof d !== "object") continue;
    if (typeof d.id !== "string" || !d.id.trim()) continue;
    if (typeof d.body !== "string") continue;
    const kind = d.kind;
    if (
      kind !== "invoice" &&
      kind !== "email" &&
      kind !== "contract" &&
      kind !== "disclosure" &&
      kind !== "memo"
    ) {
      continue;
    }
    out.push({
      id: d.id.trim(),
      kind,
      title: typeof d.title === "string" ? d.title : "",
      from: typeof d.from === "string" ? d.from : "",
      to: typeof d.to === "string" ? d.to : "",
      date: typeof d.date === "string" ? d.date : "",
      amount: typeof d.amount === "number" && Number.isFinite(d.amount) ? d.amount : undefined,
      body: d.body,
      plantedTag: d.plantedTag,
    });
  }
  return out;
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

  const clusters: DbscanCluster[] = [];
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
    note: "10-K mode sets the deepest review emphasis (disclosure, certification, cut-off). Detection still runs on available evidence; this list is the review plan for the filing type, not a separate disabled engine.",
    package: [
      "Risk score + component breakdown (this run)",
      "Cross-agent validated alert register",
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
    note: "10-Q mode emphasizes period movement and disbursement hygiene in the review package. Filing-level disclosure deep-dives stay lower priority versus the annual cycle.",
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
    note: "Invoice-batch mode marks selected filing-level compliance checks not applicable and concentrates the review package on transactional fraud patterns.",
    package: [
      "Batch risk score",
      "Structured-pipeline outliers",
      "BEC / redirection screening results",
    ],
    nextDays: 1,
  },
};

async function smartAudit(
  reportType: ReportType,
  findings: { severity: Severity }[],
  mode: GraphSourceMode,
  historyPersistOk: boolean,
  confirmedAlertCount: number
) {
  const cfg = REPORT_CONFIG[reportType];
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0, info: 0 };
  for (const f of findings) counts[f.severity] += 1;

  // Genuine mode-scoped Prisma history only — never fabricate FY / MoM series from current risk.
  const history = await getAnalysisHistoryView(mode);

  const next = new Date();
  next.setDate(next.getDate() + cfg.nextDays);

  const persistNote = historyPersistOk
    ? ""
    : " Current run was not permanently saved to database history.";

  const reviewPackage = cfg.package.map((line) =>
    line === "Cross-agent validated alert register" || line === "Confirmed alerts summary"
      ? `${line} (${confirmedAlertCount} confirmed)`
      : line
  );

  return {
    reportType,
    cadenceLabel: cfg.cadence,
    activeRuleSets: cfg.active,
    inactiveRuleSets: cfg.inactive,
    signalCounts: counts,
    riskTrend: history.riskTrend,
    historyComparison: history.comparison,
    historySource: "prisma_database" as const,
    historyMode: history.mode,
    historyNote: history.note + persistNote,
    historyPersisted: historyPersistOk,
    historyDatabaseAvailable: history.databaseAvailable,
    reviewPackage,
    nextReview: next.toISOString().slice(0, 10),
    adaptationNote: cfg.note,
  };
}

/* ---------------------------- claim verification ---------------------------- */

const LEDGER_CLAIMS_UNAVAILABLE =
  "Not available — financial statements / report claims were not provided for this uploaded ledger. Systems Limited demo claims are not applied.";

function claimVerificationUnavailable(): ClaimVerificationResult {
  return {
    available: false,
    unavailableReason: LEDGER_CLAIMS_UNAVAILABLE,
    trustScore: 0,
    totalClaims: 0,
    supported: 0,
    contradicted: 0,
    unverifiable: 0,
    claims: [],
    headline: [],
  };
}

/** Demo / planted only — Systems Limited Mid-2 claim register (independent-primary). */
function claimVerificationDemo(): ClaimVerificationResult {
  const total = SYS_CLAIMS.length;
  // Current SYS snapshot is all-Supported; widen for Mid-2 statuses the verifier still models.
  type IndependentClaimStatus = "Supported" | "Contradicted" | "Unverifiable";
  const independentStatus = (c: (typeof SYS_CLAIMS)[number]): IndependentClaimStatus =>
    c.independentStatus as IndependentClaimStatus;
  const supported = SYS_CLAIMS.filter((c) => independentStatus(c) === "Supported").length;
  const contradicted = SYS_CLAIMS.filter((c) => independentStatus(c) === "Contradicted").length;
  const unverifiable = total - supported - contradicted;
  const indSummary = SYS_VERIFICATION_SUMMARIES.independent;
  const trustFromIndependent = Math.round(
    (100 * (indSummary.supported ?? supported)) / Math.max(indSummary.total_claims ?? total, 1),
  );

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
    { label: "Debt-to-Equity", value: `${SYS_COMPUTED.FY2025.DebtToEquity.toFixed(2)}x`, plain: "Total liabilities are about 0.55× shareholders' equity (not interest-bearing debt alone) — comfortable leverage under this definition." },
    { label: "Current Ratio", value: `${SYS_COMPUTED.FY2025.CurrentRatio.toFixed(2)}x`, plain: "Can cover its short-term bills ~2.7 times over — healthy liquidity." },
    {
      label: "FY2024 GPM original",
      value: `${SYS_DUAL_BASIS_FY2024.original.GrossProfitMargin.toFixed(2)}%`,
      plain: "AR2024 original gross margin — distinct from the restated comparative.",
    },
    {
      label: "FY2024 GPM restated",
      value: `${SYS_DUAL_BASIS_FY2024.restated.GrossProfitMargin.toFixed(2)}%`,
      plain: "AR2025 restated FY2024 gross margin used in the working dataset.",
    },
  ];

  return {
    available: true,
    trustScore: trustFromIndependent,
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
      status: c.independentStatus as "Supported" | "Contradicted" | "Unverifiable",
      reason: `${c.reason} [mode=${c.verificationMode}; basis=${c.valueBasis ?? "n/a"}; generation=${c.generationStatus}; source=${SYS_DATA_META.independentVerificationFile}]`,
      evidenceId: c.evidenceId,
      pdfPage: c.pdfPage,
    })),
    headline,
  };
}

function resolveClaimVerification(mode: GraphSourceMode): ClaimVerificationResult {
  return mode === "ledger" ? claimVerificationUnavailable() : claimVerificationDemo();
}

function resolveEntity(mode: GraphSourceMode): { entity: string; entityName: string; currency: string } {
  if (mode === "ledger") {
    return {
      entity: "UPLOAD",
      entityName: "Uploaded ledger (entity not identified from statements)",
      currency: "USD",
    };
  }
  return {
    entity: SYS_ENTITY.entity,
    entityName: SYS_ENTITY.name,
    currency: SYS_ENTITY.currency,
  };
}

/* ------------------------------- main runner -------------------------------- */

export async function runAnalysis(
  reportType: ReportType,
  role: string,
  options: RunAnalysisOptions = {}
): Promise<AnalysisResult> {
  const graphSource: GraphSourceMode = options.graphSource === "ledger" ? "ledger" : "planted";
  const { transactionSource, transactions: txs } = resolveTransactionCorpus(graphSource, options);
  const { documentSource, docs } = resolveDocumentCorpus(graphSource, options);

  // Ledger with no valid rows: do not run DBSCAN, graph, agents, ratios, or risk.
  // Demo/planted mode is unaffected (always has TRANSACTIONS).
  if (graphSource === "ledger" && txs.length === 0) {
    throw new LedgerUploadRequiredError();
  }

  const structured = runStructuredPipeline(txs);
  const resolved = resolveGraph(graphSource, txs);
  const { graph, graphSourceLabel, ledgerGraphMeta } = resolved;

  // Always pass explicit txs + docs — agents must never fall back to planted corpora in ledger mode.
  const agents = runAgents(structured, graph, { transactions: txs, docs });
  const allFindings = agents.flatMap((a) => a.findings);
  const compliance = runCompliance(allFindings, reportType);
  const ratios = computeRatios(txs, graphSource);
  const crossValidation = crossValidate(allFindings);
  const claimVerification = resolveClaimVerification(graphSource);
  const entityMeta = resolveEntity(graphSource);
  const risk = computeRisk(allFindings, compliance, ratios, {
    crossValidation,
    structured: {
      noiseCount: structured.noiseCount,
      pointCount: structured.points.length,
      noiseRatio: structured.noiseRatio,
    },
  });

  const runId = `RUN-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 8).toUpperCase()}`;
  const generatedAt = new Date().toISOString();

  const severityCounts: Record<Severity, number> = {
    critical: 0,
    high: 0,
    medium: 0,
    low: 0,
    info: 0,
  };
  for (const f of allFindings) severityCounts[f.severity] += 1;

  const persist = await recordAnalysisHistory({
    runId,
    graphSource,
    reportType,
    riskScore: risk.total,
    riskLevel: risk.band,
    findingCount: allFindings.length,
    criticalCount: severityCounts.critical,
    highCount: severityCounts.high,
    mediumCount: severityCounts.medium,
    lowCount: severityCounts.low,
    infoCount: severityCounts.info,
    transactionCount: txs.length,
    createdAt: generatedAt,
    ledgerUploadId: graphSource === "ledger" ? options.ledgerUploadId : undefined,
    snapshot: {
      band: risk.band,
      confirmedAlerts: crossValidation.confirmedCount,
      noiseCount: structured.noiseCount,
      reportType,
      criticalCount: severityCounts.critical,
      highCount: severityCounts.high,
      mediumCount: severityCounts.medium,
      lowCount: severityCounts.low,
      infoCount: severityCounts.info,
      inputFingerprint: fingerprintTransactions(txs),
      inputSource:
        graphSource === "ledger"
          ? options.ledgerUploadId
            ? "ledger_upload"
            : "ledger_ephemeral"
          : "planted",
      documentCount: docs.length,
      fileName:
        graphSource === "ledger"
          ? options.ledgerFileName?.slice(0, 180) || undefined
          : "demo-planted-corpus",
    },
  });

  const historyPersisted = {
    ok: persist.ok,
    storage: persist.storage,
    error: persist.ok ? undefined : persist.error ?? "Failed to persist analysis history",
    idempotentReuse: persist.idempotentReuse,
  };

  const smartAuditResult = await smartAudit(
    reportType,
    allFindings,
    graphSource,
    persist.ok,
    crossValidation.confirmedCount
  );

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

  const ledgerUploadId = graphSource === "ledger" ? options.ledgerUploadId : undefined;
  const ledgerCompanyId = graphSource === "ledger" ? options.ledgerCompanyId : undefined;

  recordEvent({
    actor: "system.orchestrator",
    role: role === "auditor" ? "auditor" : role === "analyst" ? "analyst" : "admin",
    action: "ANALYSIS_RUN",
    target: `run:${reportType}:${graphSource}`,
    // Never log transaction amounts/ids from the ledger body — counts and upload ref only.
    meta: `graphSource=${graphSource} transactionSource=${transactionSource} documentSource=${documentSource} txs=${txs.length} docs=${docs.length} upload=${ledgerUploadId ?? "none"} risk=${risk.total} band=${risk.band} alerts=${crossValidation.alerts.length} confirmed=${crossValidation.confirmedCount}`,
  });

  const claimsPipeline = claimVerification.available
    ? {
        id: "claims" as const,
        name: "Claim Verification (iteration-3)",
        status: "ok" as const,
        summary: `Independent claim support rate ${claimVerification.trustScore}% across ${claimVerification.totalClaims} claims (not fraud risk)`,
        itemCount: claimVerification.totalClaims,
      }
    : {
        id: "claims" as const,
        name: "Claim Verification",
        status: "ok" as const,
        summary: "Not available — financial statements / report claims not provided for this ledger",
        itemCount: 0,
      };

  return {
    runId,
    generatedAt,
    reportType,
    entity: entityMeta.entity,
    entityName: entityMeta.entityName,
    currency: entityMeta.currency,
    graphSource,
    graphSourceLabel,
    transactionSource,
    documentSource,
    documents: docs,
    transactions: txs,
    ledgerGraphMeta,
    ledgerUploadId,
    ledgerCompanyId,
    pipelines: [
      { id: "structured", name: `Structured Pipeline (DBSCAN · ${transactionSource})`, status: structuredStatus, summary: structuredSummary, itemCount: structured.points.length },
      { id: "graph", name: `Graph Analysis (${graphSourceLabel})`, status: graphStatus, summary: graphSummary, itemCount: graph.nodes.length },
      {
        id: "llm",
        name: "Optional document contextual scan",
        status: "ok",
        summary:
          graphSource === "ledger"
            ? docs.length === 0
              ? "No uploaded documents — optional LLM/heuristic scan idle; planted demo docs not used; does not affect risk score"
              : `${docs.length} uploaded document(s) available for optional separate scan (LLM or regex) — results do not feed the risk score`
            : `${docs.length} demo documents available for optional separate scan (LLM or regex) — results do not feed the risk score`,
        itemCount: docs.length,
      },
      { id: "agents", name: "Multi-Agent Layer", status: criticalAlerts ? "alert" : "warn", summary: `${allFindings.length} findings from ${agents.length} specialised agents`, itemCount: agents.length },
      claimsPipeline,
    ],
    structured,
    graph,
    agents,
    compliance,
    ratios,
    crossValidation,
    risk,
    smartAudit: smartAuditResult,
    claimVerification,
    historyPersisted,
  };
}

/* Re-export for API use */
export { SYS_FACTS, SYS_INTEGRITY };
