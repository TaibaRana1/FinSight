"use client";

/**
 * FinSight Enterprise — single-page forensic console.
 * Dual-pipeline, multi-agent financial fraud detection with:
 *  1. Dual-Pipeline Architecture       6. Cross-Agent Validation
 *  2. Risk Scoring Framework (70/20/10) 7. Smart Audit Mode
 *  3. Multi-Agent System               8. No Data Leakage Protocol
 *  4. Regulatory Compliance (SEC/GAAP/SOX) 9. LLM Contextual Analysis
 *  5. Financial Ratio Monitoring       10. Interactive Dashboard
 *
 * plus the iteration-3 SYS claim-verification pipeline carried forward.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, FileSearch, Landmark, Layers, MessageSquareWarning, Network, ShieldCheck } from "lucide-react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PERMISSIONS, can } from "@/lib/finsight/engine/rbac";
import type {
  AnalysisResult,
  GraphSourceMode,
  LlmScanResult,
  ReportType,
  Role,
  Transaction,
} from "@/lib/finsight/types";

import { FinSightHeader } from "@/components/finsight/header";
import { OverviewTab } from "@/components/finsight/overview";
import { ClaimsTab } from "@/components/finsight/claims";
import { UnstructuredTab } from "@/components/finsight/unstructured";
import { StructuredTab } from "@/components/finsight/structured";
import { AgentsTab } from "@/components/finsight/agents";
import { ComplianceTab } from "@/components/finsight/compliance";
import { RatiosTab } from "@/components/finsight/ratios";
import { SmartAuditTab } from "@/components/finsight/smartaudit";
import { SecurityTab } from "@/components/finsight/security";
import { LedgerUploadPanel, type LedgerUploadState } from "@/components/finsight/ledgerUpload";
import { LEDGER_UPLOAD_REQUIRED_MESSAGE } from "@/lib/finsight/ledger/csvImport";

/** Optional encrypted persist — set via sessionStorage after POST /api/ledger/companies. */
const LEDGER_TOKEN_KEY = "finsight.ledger.apiToken";
const LEDGER_COMPANY_KEY = "finsight.ledger.companyId";

async function tryPersistLedgerUpload(opts: {
  fileName: string;
  transactions: Transaction[];
  rejectedCount: number;
  byteSize?: number;
}): Promise<{ uploadId?: string; persisted: boolean; error?: string }> {
  if (typeof window === "undefined") return { persisted: false };
  const token = sessionStorage.getItem(LEDGER_TOKEN_KEY)?.trim();
  if (!token) return { persisted: false };

  const contentType = opts.fileName.toLowerCase().endsWith(".xlsx")
    ? "xlsx"
    : opts.fileName.toLowerCase().endsWith(".json")
      ? "json"
      : "csv";

  try {
    const res = await fetch("/api/ledger/uploads", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        fileName: opts.fileName,
        contentType,
        transactions: opts.transactions,
        rejectedCount: opts.rejectedCount,
        byteSize: opts.byteSize,
      }),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok || !json.upload?.id) {
      return {
        persisted: false,
        error: json.error ?? `Persist failed (${res.status})`,
      };
    }
    // Keep company id if API returns it; otherwise leave any previously stored value.
    if (typeof json.upload.companyId === "string" && json.upload.companyId) {
      sessionStorage.setItem(LEDGER_COMPANY_KEY, json.upload.companyId);
    }
    return { uploadId: json.upload.id as string, persisted: true };
  } catch (e) {
    return {
      persisted: false,
      error: e instanceof Error ? e.message : "Persist network error",
    };
  }
}

const TABS = [
  { id: "overview", label: "Overview", icon: <ShieldCheck className="h-3.5 w-3.5" /> },
  { id: "claims", label: "Claim Verification", icon: <FileSearch className="h-3.5 w-3.5" /> },
  { id: "unstructured", label: "Unstructured Pipeline", icon: <MessageSquareWarning className="h-3.5 w-3.5" /> },
  { id: "structured", label: "Structured Pipeline", icon: <Layers className="h-3.5 w-3.5" /> },
  { id: "agents", label: "Agents & Validation", icon: <Network className="h-3.5 w-3.5" /> },
  { id: "compliance", label: "Compliance", icon: <Landmark className="h-3.5 w-3.5" /> },
  { id: "ratios", label: "Ratio Monitor", icon: <AlertTriangle className="h-3.5 w-3.5" /> },
  { id: "audit", label: "Smart Audit", icon: <Layers className="h-3.5 w-3.5" /> },
  { id: "security", label: "Security & Trail", icon: <ShieldCheck className="h-3.5 w-3.5" /> },
];

export default function Page() {
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [reportType, setReportType] = useState<ReportType>("10-K");
  const [role, setRole] = useState<Role>("admin");
  const [graphSource, setGraphSource] = useState<GraphSourceMode>("planted");
  const [ledgerUpload, setLedgerUpload] = useState<LedgerUploadState | null>(null);
  const [plainMode, setPlainMode] = useState(true);
  const [running, setRunning] = useState(false);
  const [stage, setStage] = useState(-1);
  const [llmScan, setLlmScan] = useState<LlmScanResult | null>(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const stageTimer = useRef<ReturnType<typeof setInterval> | null>(null);
  const ledgerTxsRef = useRef<Transaction[]>([]);

  /* ------------------------------ run analysis ------------------------------ */

  const runAnalysis = useCallback(
    async (rt: ReportType, rl: Role, gs: GraphSourceMode, announce: boolean, ledgerTxs?: Transaction[]) => {
      if (!can(rl, "run_analysis")) {
        toast.error("Read-only role", { description: `The ${rl} role cannot trigger analyses. Switch to Admin or Analyst.` });
        return;
      }

      const txsForLedger = ledgerTxs ?? ledgerTxsRef.current;
      if (gs === "ledger" && txsForLedger.length === 0) {
        // Idle: no fetch, no demo txs, clear any prior Demo/Ledger findings.
        setAnalysis(null);
        setLlmScan(null);
        setError(null);
        setRunning(false);
        setStage(-1);
        toast.info("Ledger mode idle", { description: LEDGER_UPLOAD_REQUIRED_MESSAGE });
        return;
      }

      setRunning(true);
      setError(null);
      setLlmScan(null); // drop stale optional scan when starting a new analysis
      setStage(0);
      stageTimer.current = setInterval(() => setStage((s) => Math.min(s + 1, 6)), 420);

      try {
        const t0 = Date.now();
        let ledgerPersistNote = "";
        let analyzeHeaders: Record<string, string> = { "Content-Type": "application/json" };
        let analyzeBody: Record<string, unknown> = {
          reportType: rt,
          role: rl,
          graphSource: gs,
        };

        if (gs === "ledger") {
          // Prefer encrypted DB upload when a company token is present; otherwise ephemeral inline txs.
          const persist = await tryPersistLedgerUpload({
            fileName: ledgerUpload?.fileName ?? "ledger-upload.csv",
            transactions: txsForLedger,
            rejectedCount: ledgerUpload?.parse.rejected.length ?? 0,
            byteSize: ledgerUpload?.fileBytes,
          });
          if (persist.persisted && persist.uploadId) {
            const token = sessionStorage.getItem(LEDGER_TOKEN_KEY)?.trim() ?? "";
            analyzeHeaders = {
              "Content-Type": "application/json",
              Authorization: `Bearer ${token}`,
            };
            analyzeBody = {
              reportType: rt,
              role: rl,
              graphSource: "ledger",
              uploadId: persist.uploadId,
              fileName: ledgerUpload?.fileName,
            };
            ledgerPersistNote = " · ledger encrypted & linked";
          } else {
            analyzeBody = {
              reportType: rt,
              role: rl,
              graphSource: "ledger",
              transactions: txsForLedger,
              fileName: ledgerUpload?.fileName,
            };
            ledgerPersistNote = persist.error
              ? " · ephemeral (persist failed)"
              : " · ephemeral (in-session only)";
            if (persist.error && announce) {
              toast.warning("Ledger not saved to database", {
                description: `${persist.error} — continuing with in-session analysis (not claiming encrypted persistence).`,
              });
            }
          }
        }

        const res = await fetch("/api/analyze", {
          method: "POST",
          headers: analyzeHeaders,
          // Ledger: validated uploaded rows or persisted uploadId. Never planted TRANSACTIONS.
          body: JSON.stringify(analyzeBody),
        });
        const json = await res.json();
        // let the stage animation reach the final step for at least ~1.6s
        const elapsed = Date.now() - t0;
        if (elapsed < 2600) await new Promise((r) => setTimeout(r, 2600 - elapsed));

        if (!json.ok) {
          if (json.idle) {
            setAnalysis(null);
            setLlmScan(null);
            setError(null);
            toast.info("Ledger mode idle", {
              description: json.error ?? LEDGER_UPLOAD_REQUIRED_MESSAGE,
            });
            return;
          }
          setError(json.error ?? "Analysis failed");
          toast.error("Analysis failed", { description: json.error });
          return;
        }
        setAnalysis(json.result as AnalysisResult);
        if (announce) {
          const ledgerNote =
            gs === "ledger"
              ? ` · ${json.result.transactions?.length ?? 0} uploaded txs${ledgerPersistNote}`
              : "";
          const hist = json.historyPersisted ?? json.result.historyPersisted;
          const historyNote =
            hist?.ok === true
              ? " · history saved"
              : hist?.ok === false
                ? " · history not saved"
                : "";
          toast.success("Analysis complete", {
            description: `Risk ${json.result.risk.total.toFixed(1)} (${json.result.risk.band}) · ${json.result.graphSourceLabel}${ledgerNote} · ${json.result.crossValidation.confirmedCount} confirmed alerts · run ${json.result.runId}${historyNote}`,
          });
          if (hist && hist.ok === false) {
            toast.warning("History not persisted", {
              description: hist.error ?? "Database write failed — analysis result is still shown.",
            });
          }
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Network error";
        setError(msg);
        toast.error("Analysis failed", { description: msg });
      } finally {
        if (stageTimer.current) clearInterval(stageTimer.current);
        setStage(6);
        setTimeout(() => setStage(-1), 350);
        setRunning(false);
      }
    },
    [ledgerUpload]
  );

  useEffect(() => {
    runAnalysis("10-K", "admin", "planted", false);
    return () => {
      if (stageTimer.current) clearInterval(stageTimer.current);
    };
  }, [runAnalysis]);

  /* -------------------- optional document contextual scan -------------------- */

  const runLlm = useCallback(async () => {
    setLlmLoading(true);
    try {
      const mode: GraphSourceMode = graphSource;
      const docs =
        mode === "ledger" ? (analysis?.documentSource === "ledger" ? analysis.documents : []) : undefined;
      const res = await fetch("/api/llm-context", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          graphSource: mode,
          ...(mode === "ledger" ? { docs: docs ?? [] } : {}),
        }),
      });
      const json = await res.json();
      if (!json.ok && json.source === "failed") {
        toast.error("Document scan failed", { description: json.error ?? json.message });
        return;
      }
      const scan: LlmScanResult = {
        ok: json.ok !== false,
        analyses: Array.isArray(json.analyses) ? json.analyses : [],
        modelLabel: String(json.modelLabel ?? "—"),
        source: json.source ?? "failed",
        affectsRiskScore: false,
        documentSource: json.documentSource === "ledger" ? "ledger" : "planted",
        documentCount: Number(json.documentCount ?? 0),
        message: String(json.message ?? ""),
      };
      setLlmScan(scan);

      const cueCount = scan.analyses.reduce((s, a) => s + a.cues.length, 0);
      if (scan.source === "no_documents") {
        toast.info("No documents to scan", { description: scan.message });
      } else if (scan.source === "llm") {
        toast.success("Model document scan complete", {
          description: `${scan.documentCount} doc(s) · ${cueCount} cues · does not affect risk score`,
        });
      } else if (scan.source === "heuristic") {
        toast.message("Rule-based document scan (not AI)", {
          description: `${scan.documentCount} doc(s) · ${cueCount} cues · ${scan.message}`,
        });
      } else {
        toast.message("Document scan unavailable", {
          description: scan.message || "LLM unavailable — rule-based results shown when documents exist.",
        });
      }
    } catch (e) {
      toast.error("Document scan failed", {
        description: e instanceof Error ? e.message : "network error",
      });
    } finally {
      setLlmLoading(false);
    }
  }, [graphSource, analysis]);

  /* ------------------------------ interactions ------------------------------ */

  const onRoleChange = (rl: Role) => {
    setRole(rl);
    toast.info(`Role switched to ${rl}`, {
      description: can(rl, "run_analysis")
        ? "Permissions updated — penalty visibility and audit scope adjusted."
        : "Read-only mode: analysis triggers and raw ledger are locked.",
    });
    void fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "ROLE_SWITCH", target: rl, role: rl, actor: "web.session" }),
    });
  };

  const onReportChange = (rt: ReportType) => {
    setReportType(rt);
    if (graphSource === "ledger" && ledgerTxsRef.current.length === 0) {
      return;
    }
    void runAnalysis(rt, role, graphSource, true);
  };

  const onGraphSourceChange = (gs: GraphSourceMode) => {
    setGraphSource(gs);
    if (gs === "planted") {
      // Leaving ledger mode — clear uploaded corpus so it cannot leak into demo runs.
      ledgerTxsRef.current = [];
      setLedgerUpload(null);
      void runAnalysis(reportType, role, "planted", true);
      return;
    }
    // Ledger mode: clear stale Demo/Ledger findings; do not auto-run without CSV.
    setAnalysis(null);
    setLlmScan(null);
    setError(null);
    setRunning(false);
    setStage(-1);
    if (ledgerTxsRef.current.length > 0) {
      void runAnalysis(reportType, role, "ledger", true, ledgerTxsRef.current);
    } else {
      toast.info("Ledger mode idle", { description: LEDGER_UPLOAD_REQUIRED_MESSAGE });
    }
  };

  const onLedgerUpload = (state: LedgerUploadState) => {
    setLedgerUpload(state);
    ledgerTxsRef.current = state.parse.valid;
    // New file replaces prior run — drop stale findings until Analyze is clicked.
    if (graphSource === "ledger") {
      setAnalysis(null);
      setLlmScan(null);
    }
  };

  const onLedgerClear = () => {
    setLedgerUpload(null);
    ledgerTxsRef.current = [];
    if (graphSource === "ledger") {
      setAnalysis(null);
      setLlmScan(null);
      setError(null);
      setRunning(false);
      setStage(-1);
    }
  };

  const onPackageReady = () => {
    void fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "REVIEW_PACKAGE", target: `${reportType} cycle`, role, actor: "web.session" }),
    });
  };

  /* ------------------------------ agent-tab jump ----------------------------- */

  useEffect(() => {
    const jump = () => {
      const el = document.querySelector('[data-tab="agents"]') as HTMLElement | null;
      el?.click();
    };
    document.addEventListener("fs-goto-agents", jump);
    return () => document.removeEventListener("fs-goto-agents", jump);
  }, []);

  /* --------------------------------- render --------------------------------- */

  return (
    <div className="fs-grid-bg flex min-h-screen flex-col bg-background">
      <FinSightHeader
        reportType={reportType}
        role={role}
        graphSource={graphSource}
        plainMode={plainMode}
        running={running}
        stage={stage}
        analysis={analysis}
        ledgerFileName={ledgerUpload?.fileName}
        ledgerValidCount={ledgerUpload?.parse.valid.length}
        onReportChange={onReportChange}
        onRoleChange={onRoleChange}
        onGraphSourceChange={onGraphSourceChange}
        onPlainChange={setPlainMode}
        onRun={() => runAnalysis(reportType, role, graphSource, true)}
      />

      <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-6">
        {graphSource === "ledger" && (
          <div className="mb-5">
            <LedgerUploadPanel
              upload={ledgerUpload}
              onUpload={onLedgerUpload}
              onClear={onLedgerClear}
              onAnalyze={() => runAnalysis(reportType, role, "ledger", true, ledgerTxsRef.current)}
              running={running}
              canAnalyze={can(role, "run_analysis")}
            />
          </div>
        )}

        {!analysis ? (
          error ? (
            <Card className="mx-auto mt-10 max-w-lg border-rose-500/40">
              <CardContent className="py-8 text-center">
                <AlertTriangle className="mx-auto mb-3 h-10 w-10 text-rose-400" />
                <p className="text-lg font-bold">Analysis engine unavailable</p>
                <p className="mt-1 text-sm text-muted-foreground">{error}</p>
              </CardContent>
            </Card>
          ) : graphSource === "ledger" ? (
            <Card className="mx-auto mt-4 max-w-xl border-teal-500/25">
              <CardContent className="py-8 text-center">
                <p className="text-lg font-bold">Pipeline idle</p>
                <p className="mt-2 text-sm text-muted-foreground">
                  {ledgerUpload && ledgerUpload.parse.valid.length > 0
                    ? `Ready: ${ledgerUpload.parse.valid.length} valid / ${ledgerUpload.parse.rejected.length} rejected from ${ledgerUpload.fileName}. Click “Analyze uploaded ledger”.`
                    : LEDGER_UPLOAD_REQUIRED_MESSAGE}
                </p>
                {!(ledgerUpload && ledgerUpload.parse.valid.length > 0) && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Demo transactions are not sent. DBSCAN, graph analysis, agents, and financial analysis will not run until a valid ledger is uploaded.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : (
            <LoadingSkeleton />
          )
        ) : (
          <Tabs defaultValue="overview" className="space-y-5">
            <TabsList className="fs-scroll h-auto w-full flex-wrap justify-start gap-1 bg-card/60 p-1.5 backdrop-blur">
              {TABS.map((t) => (
                <TabsTrigger
                  key={t.id}
                  value={t.id}
                  data-tab={t.id}
                  className="gap-1.5 px-3 py-2 text-[12.5px] font-medium data-[state=active]:bg-primary data-[state=active]:text-primary-foreground"
                >
                  {t.icon}
                  {t.label}
                </TabsTrigger>
              ))}
            </TabsList>

            <AnimatePresence mode="wait">
              <motion.div key={analysis.runId + reportType} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
                <TabsContent value="overview">
                  <OverviewTab analysis={analysis} plainMode={plainMode} ledgerUpload={ledgerUpload} />
                </TabsContent>
                <TabsContent value="claims">
                  <ClaimsTab analysis={analysis} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="unstructured">
                  <UnstructuredTab
                    graph={analysis.graph}
                    graphSourceLabel={analysis.graphSourceLabel}
                    documentSource={analysis.documentSource}
                    documents={analysis.documents}
                    llmScan={llmScan}
                    llmLoading={llmLoading}
                    onRunLlm={runLlm}
                    plainMode={plainMode}
                  />
                </TabsContent>
                <TabsContent value="structured">
                  <StructuredTab
                    dbscan={analysis.structured}
                    transactions={analysis.transactions}
                    transactionSource={analysis.transactionSource}
                    ledgerUpload={ledgerUpload}
                    plainMode={plainMode}
                  />
                </TabsContent>
                <TabsContent value="agents">
                  <AgentsTab
                    agents={analysis.agents}
                    crossValidation={analysis.crossValidation}
                    transactionSource={analysis.transactionSource}
                    plainMode={plainMode}
                  />
                </TabsContent>
                <TabsContent value="compliance">
                  <ComplianceTab compliance={analysis.compliance} role={role} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="ratios">
                  <RatiosTab ratios={analysis.ratios} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="audit">
                  <SmartAuditTab analysis={analysis} role={role} onPackageReady={onPackageReady} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="security">
                  <SecurityTab role={role} permissions={PERMISSIONS} />
                </TabsContent>
              </motion.div>
            </AnimatePresence>
          </Tabs>
        )}
      </main>

      <footer className="mt-auto border-t border-border/70 bg-card/40">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-2 px-4 py-3 text-[11px] text-muted-foreground lg:px-6">
          <p>
            FinSight Enterprise FYP · dual-pipeline multi-agent fraud detection · SOX / SEC / GAAP aware · demo corpus: Systems Limited (SYS) FY2025 + synthetic disbursement ledger
          </p>
          <p className="font-mono">
            {analysis ? `run ${analysis.runId} · ${new Date(analysis.generatedAt).toLocaleTimeString()}` : "initialising…"}
          </p>
        </div>
      </footer>
    </div>
  );
}

function LoadingSkeleton() {
  return (
    <div className="space-y-5 pt-2">
      <div className="grid gap-4 lg:grid-cols-[380px_1fr_320px]">
        <Skeleton className="h-[330px] rounded-xl" />
        <div className="space-y-3">
          <Skeleton className="h-8 w-64 rounded-lg" />
          <div className="grid gap-3 md:grid-cols-3">
            <Skeleton className="h-32 rounded-xl" />
            <Skeleton className="h-32 rounded-xl" />
            <Skeleton className="h-32 rounded-xl" />
          </div>
        </div>
        <Skeleton className="h-[260px] rounded-xl" />
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-28 rounded-xl" />
        ))}
      </div>
      <p className="text-center text-sm text-muted-foreground">Running dual-pipeline analysis…</p>
    </div>
  );
}
