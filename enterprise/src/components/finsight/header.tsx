"use client";

/**
 * FinSight header — brand, run controls (report type / role / plain-language),
 * the animated dual-pipeline run progress and live risk band chip.
 */

import { motion, AnimatePresence } from "framer-motion";
import { Brain, ChevronDown, Network, Play, RefreshCw, ShieldCheck, Timer, UserCog } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { StatusChip } from "./shared";
import type { AnalysisResult, GraphSourceMode, ReportType, Role } from "@/lib/finsight/types";

const STAGES = [
  { id: "ingest", label: "Ingest evidence" },
  { id: "structured", label: "DBSCAN clustering" },
  { id: "graph", label: "Graph mapping" },
  { id: "agents", label: "6 agents" },
  { id: "crossval", label: "Cross-validation" },
  { id: "score", label: "Risk score" },
];

const REPORTS: { value: ReportType; label: string; hint: string }[] = [
  { value: "10-K", label: "10-K — Annual deep scan", hint: "Full rule set: disclosures, certifications, cut-off" },
  { value: "10-Q", label: "10-Q — Quarterly flash", hint: "Movement signals: cut-off + disbursement hygiene" },
  { value: "INVOICE_BATCH", label: "Invoice batch — Real-time", hint: "Transactional patterns only, filing checks off" },
];

const ROLES: { value: Role; label: string; hint: string }[] = [
  { value: "admin", label: "Admin (simulated)", hint: "Demo claim — full UI + analyze API" },
  { value: "analyst", label: "Analyst (simulated)", hint: "Demo claim — can analyze; penalties hidden in UI" },
  { value: "auditor", label: "Auditor (simulated)", hint: "Demo claim — analyze API returns 403" },
];

const GRAPH_SOURCES: { value: GraphSourceMode; label: string }[] = [
  { value: "planted", label: "Demo / Planted Graph" },
  { value: "ledger", label: "Ledger-Generated Graph" },
];

export function FinSightHeader({
  reportType,
  role,
  graphSource,
  plainMode,
  running,
  stage,
  analysis,
  ledgerFileName,
  ledgerValidCount,
  onReportChange,
  onRoleChange,
  onGraphSourceChange,
  onPlainChange,
  onRun,
}: {
  reportType: ReportType;
  role: Role;
  graphSource: GraphSourceMode;
  plainMode: boolean;
  running: boolean;
  stage: number;
  analysis: AnalysisResult | null;
  ledgerFileName?: string;
  ledgerValidCount?: number;
  onReportChange: (r: ReportType) => void;
  onRoleChange: (r: Role) => void;
  onGraphSourceChange: (s: GraphSourceMode) => void;
  onPlainChange: (v: boolean) => void;
  onRun: () => void;
}) {
  const bandTone =
    analysis?.risk.band === "Critical" ? "alert" : analysis?.risk.band === "High" ? "warn" : analysis?.risk.band === "Moderate" ? "info" : "ok";

  // Cross-origin CCAI research UI (Flask). Empty = hide link (no hardcoded localhost).
  const ccaiOrigin = (process.env.NEXT_PUBLIC_CCAI_ORIGIN || "").replace(/\/$/, "");

  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-4 gap-y-3 px-4 py-3 lg:px-6">
        {/* brand */}
        <div className="flex items-center gap-3">
          <span className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-primary/40 bg-primary/10 text-primary fs-glow-teal">
            <ShieldCheck className="h-5.5 w-5.5" />
          </span>
          <div>
            <h1 className="text-base font-bold leading-tight tracking-tight">
              FinSight <span className="text-primary">Enterprise</span>
            </h1>
            <p className="text-[11px] leading-tight text-muted-foreground">
              Dual-pipeline · multi-agent fraud detection · SOX / SEC / GAAP aware
            </p>
          </div>
        </div>

        {ccaiOrigin ? (
          <a
            href={`${ccaiOrigin}/ccai`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-border/80 bg-card/50 px-2.5 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
            title="Opens CCAI research lane (separate Flask origin)"
          >
            <Network className="h-3.5 w-3.5 text-primary" />
            Cross-Company Intelligence
          </a>
        ) : null}

        <div className="hidden h-8 w-px bg-border xl:block" />

        {/* controls */}
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5">
            <Timer className="h-3.5 w-3.5 text-muted-foreground" />
            <Select value={reportType} onValueChange={(v) => onReportChange(v as ReportType)}>
              <SelectTrigger size="sm" className="w-[210px]" aria-label="Report type">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {REPORTS.map((r) => (
                  <SelectItem key={r.value} value={r.value}>
                    <span className="font-medium">{r.label}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-1.5">
            <UserCog className="h-3.5 w-3.5 text-muted-foreground" />
            <Select value={role} onValueChange={(v) => onRoleChange(v as Role)}>
              <SelectTrigger size="sm" className="w-[190px]" aria-label="Simulated role (demo RBAC)">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {ROLES.map((r) => (
                  <SelectItem key={r.value} value={r.value}>
                    <span className="font-medium">{r.label}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-1.5">
            <Select value={graphSource} onValueChange={(v) => onGraphSourceChange(v as GraphSourceMode)}>
              <SelectTrigger size="sm" className="w-[200px]" aria-label="Graph data source">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {GRAPH_SOURCES.map((g) => (
                  <SelectItem key={g.value} value={g.value}>
                    <span className="font-medium">{g.label}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-2 rounded-lg border bg-card/60 px-2.5 py-1.5">
            <Brain className="h-3.5 w-3.5 text-primary" />
            <Label htmlFor="plain-mode" className="text-xs font-medium text-muted-foreground">Plain-language mode</Label>
            <Switch id="plain-mode" checked={plainMode} onCheckedChange={onPlainChange} aria-label="Toggle plain-language mode" />
          </div>
        </div>

        {/* risk chip + run */}
        <div className="flex items-center gap-3">
          {graphSource === "ledger" && (
            <StatusChip tone={ledgerValidCount ? "info" : "warn"}>
              {ledgerFileName
                ? `${ledgerFileName} · ${ledgerValidCount ?? 0} valid`
                : "Ledger · no CSV uploaded"}
            </StatusChip>
          )}
          {analysis && (
            <>
              <StatusChip tone={analysis.graphSource === "ledger" ? "info" : "muted"}>
                {analysis.graphSourceLabel}
              </StatusChip>
              <StatusChip tone={bandTone as "alert" | "warn" | "info" | "ok"}>
                <span className="font-mono font-bold">{analysis.risk.total.toFixed(1)}</span> · {analysis.risk.band} risk
              </StatusChip>
            </>
          )}
          <Button
            onClick={onRun}
            disabled={running || (graphSource === "ledger" && !(ledgerValidCount && ledgerValidCount > 0))}
            className="gap-2 font-semibold"
            aria-label="Run analysis"
          >
            {running ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {running ? "Analyzing…" : "Run Analysis"}
          </Button>
        </div>
      </div>

      {/* pipeline run strip */}
      <AnimatePresence>
        {running && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden border-t border-border/60 bg-card/50"
          >
            <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-2 px-4 py-2.5 lg:px-6">
              {STAGES.map((s, i) => {
                const done = i < stage;
                const active = i === stage;
                return (
                  <div key={s.id} className="flex items-center gap-2">
                    <span
                      className={
                        "flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors " +
                        (done
                          ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-400"
                          : active
                            ? "border-primary/50 bg-primary/10 text-primary fs-pulse"
                            : "border-border bg-muted/30 text-muted-foreground")
                      }
                    >
                      {done ? "✓" : active ? <RefreshCw className="h-3 w-3 animate-spin" /> : i + 1}
                      {s.label}
                    </span>
                    {i < STAGES.length - 1 && <span className="text-muted-foreground/50">→</span>}
                  </div>
                );
              })}
              <span className="ml-auto hidden items-center gap-1 text-[11px] text-muted-foreground sm:flex">
                <ChevronDown className="h-3 w-3" /> dual-pipeline execution trace
              </span>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
