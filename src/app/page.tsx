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
import { PERMISSIONS, can } from "@/lib/finsight/engine/security";
import type { AnalysisResult, LlmAnalysis, ReportType, Role } from "@/lib/finsight/types";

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
  const [plainMode, setPlainMode] = useState(true);
  const [running, setRunning] = useState(false);
  const [stage, setStage] = useState(-1);
  const [llm, setLlm] = useState<LlmAnalysis[] | null>(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const stageTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  /* ------------------------------ run analysis ------------------------------ */

  const runAnalysis = useCallback(
    async (rt: ReportType, rl: Role, announce: boolean) => {
      if (!can(rl, "run_analysis")) {
        toast.error("Read-only role", { description: `The ${rl} role cannot trigger analyses. Switch to Admin or Analyst.` });
        return;
      }
      setRunning(true);
      setError(null);
      setStage(0);
      stageTimer.current = setInterval(() => setStage((s) => Math.min(s + 1, 6)), 420);

      try {
        const t0 = Date.now();
        const res = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reportType: rt, role: rl }),
        });
        const json = await res.json();
        // let the stage animation reach the final step for at least ~1.6s
        const elapsed = Date.now() - t0;
        if (elapsed < 2600) await new Promise((r) => setTimeout(r, 2600 - elapsed));

        if (!json.ok) {
          setError(json.error ?? "Analysis failed");
          toast.error("Analysis failed", { description: json.error });
          return;
        }
        setAnalysis(json.result as AnalysisResult);
        if (announce) {
          toast.success("Analysis complete", {
            description: `Risk ${json.result.risk.total.toFixed(1)} (${json.result.risk.band}) · ${json.result.crossValidation.confirmedCount} confirmed alerts · run ${json.result.runId}`,
          });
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
    []
  );

  useEffect(() => {
    runAnalysis("10-K", "admin", false);
    return () => {
      if (stageTimer.current) clearInterval(stageTimer.current);
    };
  }, [runAnalysis]);

  /* ------------------------------ llm deep scan ----------------------------- */

  const runLlm = useCallback(async () => {
    setLlmLoading(true);
    try {
      const res = await fetch("/api/llm-context", { method: "POST" });
      const json = await res.json();
      if (!json.ok) {
        toast.error("LLM scan failed", { description: json.error });
        return;
      }
      setLlm(json.analyses as LlmAnalysis[]);
      toast.success(
        json.source === "llm" ? "LLM deep scan complete" : "Heuristic fallback used",
        {
          description:
            json.source === "llm"
              ? `Model analysed 10 documents · ${json.analyses.reduce((s: number, a: LlmAnalysis) => s + a.cues.length, 0)} contextual cues`
              : "Model unreachable — deterministic detector results retained (pipeline never breaks).",
        }
      );
    } catch (e) {
      toast.error("LLM scan failed", { description: e instanceof Error ? e.message : "network error" });
    } finally {
      setLlmLoading(false);
    }
  }, []);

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
    void runAnalysis(rt, role, true);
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
        plainMode={plainMode}
        running={running}
        stage={stage}
        analysis={analysis}
        onReportChange={onReportChange}
        onRoleChange={onRoleChange}
        onPlainChange={setPlainMode}
        onRun={() => runAnalysis(reportType, role, true)}
      />

      <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-6">
        {!analysis ? (
          error ? (
            <Card className="mx-auto mt-10 max-w-lg border-rose-500/40">
              <CardContent className="py-8 text-center">
                <AlertTriangle className="mx-auto mb-3 h-10 w-10 text-rose-400" />
                <p className="text-lg font-bold">Analysis engine unavailable</p>
                <p className="mt-1 text-sm text-muted-foreground">{error}</p>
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
                  <OverviewTab analysis={analysis} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="claims">
                  <ClaimsTab analysis={analysis} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="unstructured">
                  <UnstructuredTab graph={analysis.graph} llm={llm} llmLoading={llmLoading} onRunLlm={runLlm} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="structured">
                  <StructuredTab dbscan={analysis.structured} plainMode={plainMode} />
                </TabsContent>
                <TabsContent value="agents">
                  <AgentsTab agents={analysis.agents} crossValidation={analysis.crossValidation} plainMode={plainMode} />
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
                  <SecurityTab role={role} permissions={PERMISSIONS.filter((p) => p.roles.includes(role))} />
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
