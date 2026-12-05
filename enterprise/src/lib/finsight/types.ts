/**
 * FinSight Enterprise — shared type definitions
 * Dual-pipeline multi-agent financial fraud detection system
 */

/* ---------------------------------- Roles --------------------------------- */

export type Role = "admin" | "analyst" | "auditor";

export interface Permission {
  id: string;
  label: string;
  roles: Role[];
  note: string;
}

/* ------------------------------ Report types ------------------------------ */

export type ReportType = "10-K" | "10-Q" | "INVOICE_BATCH";

/* ------------------------------- Severity -------------------------------- */

export type Severity = "critical" | "high" | "medium" | "low" | "info";

/* --------------------------- Structured pipeline -------------------------- */

/** A single structured financial record (transaction / payment / journal entry). */
export interface Transaction {
  id: string;
  date: string; // ISO date
  vendorId: string;
  vendorName: string;
  amount: number; // USD
  category: string;
  department: string;
  approver: string;
  hourOfDay: number; // 0-23
  isWeekend: boolean;
  /** label used only for demo narration; engines never read this */
  plantedTag?: string;
}

export interface ClusterPoint {
  id: string;
  x: number; // feature-1 (log-scaled amount, normalised 0-1)
  y: number; // feature-2 (timing risk 0-1)
  amount: number;
  vendorName: string;
  vendorId?: string;
  date?: string;
  hourOfDay?: number;
  isWeekend?: boolean;
  clusterId: number; // -1 = noise / anomaly
  isNoise: boolean;
  plantedTag?: string;
}

export interface DbscanCluster {
  clusterId: number;
  size: number;
  corePoints: number;
  avgAmount: number;
  label: string;
}

export interface DbscanResult {
  eps: number;
  minPts: number;
  points: ClusterPoint[];
  clusters: DbscanCluster[];
  noiseCount: number;
  noiseRatio: number;
}

/* -------------------------- Unstructured pipeline ------------------------- */

export type DocKind = "invoice" | "email" | "contract" | "disclosure" | "memo";

export interface UnstructuredDoc {
  id: string;
  kind: DocKind;
  title: string;
  from: string;
  to: string;
  date: string;
  amount?: number;
  body: string;
  /** planted tags for demo narration only */
  plantedTag?: string;
}

/** One contextual fraud cue detected in text. */
export interface ContextualCue {
  id: string;
  docId: string;
  cueType: string; // e.g. "VAGUE_TERM", "MISSING_PO", "URGENT_REDIRECT", "ROUND_BILLING", "PURGE_REQUEST", "BILL_AND_HOLD", "MISSING_DISCLOSURE"
  excerpt: string;
  confidence: number; // 0-1
  severity: Severity;
  explanation: string; // plain language
  regulationRef: string;
  source: "llm" | "heuristic";
}

export interface LlmAnalysis {
  docId: string;
  cues: ContextualCue[];
  sentimentFlag: "normal" | "evasive" | "urgent" | "evasive+urgent";
  summary: string;
  source: "llm" | "heuristic";
  modelLabel: string;
}

/**
 * How a document contextual scan was produced.
 * - llm: model returned usable JSON for at least one document
 * - heuristic: regex/rule detector only (not AI-generated)
 * - unavailable: SDK/config missing or model call failed before usable output
 * - no_documents: nothing to scan (typical ledger idle)
 * - failed: hard failure after validation (rare; prefer heuristic when docs exist)
 */
export type LlmScanSource = "llm" | "heuristic" | "unavailable" | "no_documents" | "failed";

/** Optional separate document scan — does NOT feed the main risk score. */
export interface LlmScanResult {
  ok: boolean;
  analyses: LlmAnalysis[];
  modelLabel: string;
  source: LlmScanSource;
  /** Always false — scan is intentionally outside the 70/20/10 risk blend. */
  affectsRiskScore: false;
  documentSource: GraphSourceMode;
  documentCount: number;
  message: string;
}

/* ------------------------------ Graph pipeline ---------------------------- */

export type GraphNodeType = "company" | "vendor" | "employee" | "account";

export interface GraphNode {
  id: string;
  label: string;
  type: GraphNodeType;
  detail?: string;
}

export type GraphEdgeKind = "payment" | "approval" | "shared_account" | "related_party";

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  kind: GraphEdgeKind;
  weight?: number;
  detail?: string;
}

export interface GraphAnomaly {
  id: string;
  kind: "cycle" | "shared_account" | "related_party" | "degree_spike" | "concentration";
  nodeIds: string[];
  title: string;
  explanation: string; // plain language
  severity: Severity;
  regulationRef: string;
}

export interface GraphResult {
  nodes: GraphNode[];
  edges: GraphEdge[];
  anomalies: GraphAnomaly[];
  pagerank: { nodeId: string; score: number }[];
}

/* --------------------------------- Agents --------------------------------- */

export type AgentId =
  | "invoice_agent"
  | "payment_agent"
  | "revenue_agent"
  | "disclosure_agent"
  | "vendor_agent"
  | "compliance_agent";

export interface RegulationRef {
  code: string; // e.g. "SOX §404"
  body: string; // e.g. "Sarbanes-Oxley"
  description: string;
}

export interface AgentFinding {
  id: string;
  agentId: AgentId;
  title: string;
  severity: Severity;
  confidence: number; // 0-1 pipeline confidence
  evidenceRefs: string[]; // transaction ids / doc ids / graph anomaly ids
  detail: string; // technical
  plain: string; // plain-language explanation
  regulationRefs: RegulationRef[];
  fraudType: string; // ACFE-style fraud tree label
}

export interface AgentResult {
  id: AgentId;
  name: string;
  icon: string; // lucide icon name
  domain: string;
  color: string;
  status: "clear" | "watch" | "alert";
  findingsCount: number;
  highestSeverity: Severity;
  avgConfidence: number;
  findings: AgentFinding[];
  coverage: string; // what this agent examines
}

/* ------------------------------- Compliance ------------------------------- */

export type RegulationBody = "SEC" | "GAAP" | "SOX" | "FINCEN";

export interface ComplianceCheck {
  id: string;
  body: RegulationBody;
  rule: string; // e.g. "SOX §404(a)(1)-(2)"
  title: string;
  status: "pass" | "violation" | "warning" | "not_applicable";
  detail: string;
  plain: string;
  penaltyNote: string;
  /** normalised violation weight 0-1 used by the risk scorer */
  weight: number;
  evidenceRefs: string[];
}

export interface ComplianceResult {
  checks: ComplianceCheck[];
  passCount: number;
  violationCount: number;
  warningCount: number;
  /** 0 (worst) - 100 (clean) compliance health */
  healthScore: number;
  totalPenaltyExposure: string;
}

/* --------------------------- Financial ratios ----------------------------- */

export interface RatioMetric {
  key: string;
  name: string;
  category: "liquidity" | "turnover" | "profitability" | "revenue_quality" | "leverage";
  value: number;
  unit: "x" | "%" | "ratio";
  benchmark: number;
  lowOk?: number; // acceptable band
  highOk?: number;
  deviation: number; // normalised 0-1
  direction: "above" | "below" | "within";
  status: "normal" | "watch" | "deviation";
  formula: string;
  plain: string; // plain-language explanation
}

/** What financial inputs fed the ratio module for this run. */
export type RatioScope = "statement_and_ledger" | "ledger_hygiene" | "unavailable";

export interface UnavailableStatementRatio {
  key: string;
  name: string;
  reason: string;
}

/** Descriptive stats derived only from disbursement-ledger rows. */
export interface LedgerMetricSummary {
  transactionCount: number;
  /** Sum of payment amounts (outbound disbursement ledger). */
  totalOutgoingAmount: number;
  /**
   * Inbound receipts are not present on the Transaction schema — always 0 with
   * incomingAvailable === false.
   */
  totalIncomingAmount: number;
  incomingAvailable: boolean;
  averageTransactionValue: number;
  duplicatePairCount: number;
  /** Share of transactions involved in a same-vendor/same-amount pair within 7 days. */
  duplicateRate: number;
  offHoursCount: number;
  offHoursShare: number;
  thresholdBandCount: number;
  thresholdShare: number;
}

export interface RatioResult {
  metrics: RatioMetric[];
  avgDeviation: number; // 0-1
  narrative: string;
  /** statement_and_ledger = demo SYS + hygiene; ledger_hygiene = upload only; unavailable = none */
  scope: RatioScope;
  /** Balance-sheet / income-statement ratios that cannot be derived from a payment ledger. */
  unavailableStatementRatios: UnavailableStatementRatio[];
  /** Ledger-derived descriptive summary (demo and ledger modes). */
  ledgerSummary?: LedgerMetricSummary;
}

export interface ClaimVerificationResult {
  /** false in ledger mode when no statement claims were supplied for the upload. */
  available: boolean;
  unavailableReason?: string;
  trustScore: number;
  totalClaims: number;
  supported: number;
  contradicted: number;
  unverifiable: number;
  claims: {
    claimId: string;
    metric: string;
    claimedValue: string;
    verifiedValue: string;
    period: string;
    status: "Supported" | "Contradicted" | "Unverifiable";
    reason: string;
    evidenceId: string;
    pdfPage: number;
  }[];
  headline: { label: string; value: string; plain: string }[];
}

/* --------------------------- Cross-agent validation ------------------------ */

export interface ValidatedAlert {
  alertId: string;
  title: string;
  severity: Severity;
  fraudType: string;
  detectingAgents: AgentId[];
  confirmingAgents: AgentId[];
  status: "confirmed" | "pending_review";
  /** combined confidence after corroboration */
  validatedConfidence: number;
  evidenceRefs: string[];
  plain: string;
  /** merged technical detail from all contributing findings */
  detail?: string;
  regulationRefs: RegulationRef[];
}

export interface CrossValidationResult {
  alerts: ValidatedAlert[];
  confirmedCount: number;
  pendingCount: number;
  suppressedCount: number; // single-agent low/mid findings that did not become alerts
  falsePositiveReduction: string; // e.g. "38%"
}

/* -------------------------------- Risk score ------------------------------- */

export interface RiskComponent {
  key: "pipeline" | "compliance" | "ratios";
  label: string;
  rawScore: number; // 0-100 sub-risk
  weight: number; // 0.7 / 0.2 / 0.1
  contribution: number; // rawScore * weight
  detail: string;
}

/**
 * Explainable contributions to the final 0–100 total (weights already applied).
 * Parts are constructed to sum to `RiskScore.total` within one-decimal rounding.
 */
export interface RiskBreakdown {
  findingVolume: number;
  severity: number;
  confidence: number;
  corroboration: number;
  structuredAnomaly: number;
  compliance: number;
  ratios: number;
}

export interface RiskScore {
  total: number; // 0-100, higher = riskier
  band: "Low" | "Moderate" | "High" | "Critical";
  bandColor: string;
  components: RiskComponent[];
  formula: string;
  plain: string;
  /** Factor-level contribution to the final total (optional for older snapshots). */
  breakdown?: RiskBreakdown;
}

/* -------------------------------- Smart audit ------------------------------ */

export interface SmartAuditTrendPoint {
  period: string;
  score: number;
  runId: string;
  createdAt: string;
}

export interface SmartAuditHistoryComparison {
  available: boolean;
  message: string;
  previousRunId?: string;
  previousScore?: number;
  latestRunId?: string;
  latestScore?: number;
  absoluteChange?: number;
  /** null when percent change is undefined (e.g. previous score was 0 and latest ≠ 0) */
  percentChange?: number | null;
}

export interface SmartAuditResult {
  reportType: ReportType;
  cadenceLabel: string;
  activeRuleSets: string[];
  inactiveRuleSets: string[];
  signalCounts: Record<Severity, number>;
  /**
   * Genuine analysis history for this mode only (Demo or Ledger).
   * Empty when no prior/current records exist — never fabricated FY series.
   */
  riskTrend: SmartAuditTrendPoint[];
  historyComparison: SmartAuditHistoryComparison;
  historySource: "prisma_database" | "recorded_analyses";
  historyMode: GraphSourceMode;
  historyNote: string;
  /** Whether this run's history row was written to the database. */
  historyPersisted?: boolean;
  historyDatabaseAvailable?: boolean;
  reviewPackage: string[];
  nextReview: string;
  adaptationNote: string;
}

export interface HistoryPersistedStatus {
  ok: boolean;
  storage: "prisma_database";
  error?: string;
  idempotentReuse?: boolean;
}

/* --------------------------------- Security -------------------------------- */

export interface RbacMatrix {
  permissions: Permission[];
  activeRole: Role;
  /** true — roles are UI-selected claims, not authenticated identity */
  simulated?: boolean;
  note?: string;
}

export interface AuditEvent {
  id: string;
  ts: string;
  actor: string;
  role: Role;
  action: string;
  target: string;
  meta?: string;
  prevHash: string;
  hash: string;
}

export interface EncryptionRecord {
  docId: string;
  algorithm: "AES-256-GCM";
  keyFingerprint: string;
  ivPreview: string;
  ciphertextPreview: string;
  encryptedBytes: number;
  rotatedAt: string;
}

export type DemoEncryptionMode = "env_configured" | "ephemeral_process" | "unavailable";

export interface SecurityResult {
  rbac: RbacMatrix;
  encryption: EncryptionRecord[];
  encryptionMeta?: {
    mode: DemoEncryptionMode;
    fingerprint: string | null;
    selfTestPassed: boolean;
    message: string;
    /** Always false for Security-tab demo ciphertext */
    persistsDocuments: boolean;
  };
  auditChain: {
    length: number;
    headHash: string;
    chainValid: boolean;
    verifiedAt: string;
    storage?: "in_memory_process";
    note?: string;
  };
  controlsNote: string;
}

/* ------------------------------- Orchestrator ------------------------------ */

export interface PipelineStageResult {
  id: string;
  name: string;
  status: "ok" | "warn" | "alert";
  summary: string;
  itemCount: number;
}

/** Which relationship graph fed analyzeGraph / graph agents for this run. */
export type GraphSourceMode = "planted" | "ledger";

export interface LedgerGraphMeta {
  transactionCount: number;
  usedCount: number;
  skippedCount: number;
  vendorCount: number;
  paymentEdgeCount: number;
  approvalEdgeCount: number;
  /** Transaction ids aggregated into each company→vendor payment edge. */
  paymentEvidence: Record<string, string[]>;
}

export interface AnalysisResult {
  runId: string;
  generatedAt: string;
  reportType: ReportType;
  entity: string;
  entityName: string;
  currency: string;
  /** planted = demo enrichment graph; ledger = buildGraphFromLedger only */
  graphSource: GraphSourceMode;
  graphSourceLabel: string;
  /**
   * Transaction corpus for this run (same mode as graphSource).
   * planted → demo TRANSACTIONS; ledger → explicitly supplied ledger rows only.
   */
  transactionSource: GraphSourceMode;
  /**
   * Document corpus for this run (same mode as graphSource).
   * planted → demo DOCS; ledger → explicitly supplied docs only (often empty).
   */
  documentSource: GraphSourceMode;
  /**
   * Unstructured documents for this run.
   * planted → demo DOCS; ledger → user-supplied only (often empty).
   * Never silently substitutes planted docs in ledger mode.
   */
  documents: UnstructuredDoc[];
  /** Sanitized transactions actually fed to DBSCAN / ledger agents / ratios. */
  transactions: Transaction[];
  /** Present when graphSource === "ledger" */
  ledgerGraphMeta?: LedgerGraphMeta;
  /** Persisted upload id when ledger analysis used a stored upload (tenant-scoped). */
  ledgerUploadId?: string;
  /** Company/tenant id that owned ledgerUploadId (never a demo corpus id). */
  ledgerCompanyId?: string;
  pipelines: PipelineStageResult[];
  structured: DbscanResult;
  graph: GraphResult;
  agents: AgentResult[];
  compliance: ComplianceResult;
  ratios: RatioResult;
  crossValidation: CrossValidationResult;
  risk: RiskScore;
  smartAudit: SmartAuditResult;
  /** Demo: SYS claim verification. Ledger: available=false unless statement claims are supplied. */
  claimVerification: ClaimVerificationResult;
  /** Separates analysis success from history persistence success. */
  historyPersisted?: HistoryPersistedStatus;
}

/* ------------------------------ Claim evidence ----------------------------- */

export interface SysClaimRow {
  claimId: string;
  metric: string;
  metricKey: string;
  claimedValue: number;
  verifiedValue: number;
  unit: string;
  period: string;
  status: "Supported" | "Contradicted" | "Unverifiable";
  reason: string;
  evidenceId: string;
  pdfPage: number;
}
