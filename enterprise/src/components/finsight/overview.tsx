"use client";

/**
 * Overview tab — the executive fraud-risk cockpit:
 * risk gauge + 70/20/10 breakdown, pipeline stage cards, severity mix,
 * confirmed vs pending alerts and pop-out top-alert cards with evidence dialogs.
 */

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BadgeCheck, CircleAlert, Clock, FileSearch, Layers, MessageSquareWarning, Network,
  ShieldCheck, TrendingUp, ArrowRight,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip as RTooltip } from "recharts";
import { PlainBox, RegChip, RiskGauge, SEV_STYLE, SectionTitle, SeverityBadge, StatusChip, Term, WeightBar } from "./shared";
import type { AnalysisResult, ValidatedAlert } from "@/lib/finsight/types";

const SEV_COLORS = { critical: "#f43f5e", high: "#fb923c", medium: "#fbbf24", low: "#2dd4bf", info: "#94a3b8" };

export function OverviewTab({
  analysis,
  plainMode,
  ledgerUpload,
}: {
  analysis: AnalysisResult;
  plainMode: boolean;
  ledgerUpload?: { fileName: string; parse: { totalRows: number; valid: unknown[]; rejected: unknown[] } } | null;
}) {
  const { risk, crossValidation, pipelines, smartAudit } = analysis;

  const sevData = Object.entries(smartAudit.signalCounts)
    .filter(([, v]) => v > 0)
    .map(([k, v]) => ({ name: k, value: v }));

  const topAlerts = crossValidation.alerts.slice(0, 4);
  const criticalCount = smartAudit.signalCounts.critical + smartAudit.signalCounts.high;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <StatusChip tone={analysis.graphSource === "ledger" ? "info" : "muted"}>
          {analysis.graphSourceLabel}
        </StatusChip>
        <StatusChip tone={analysis.transactionSource === "ledger" ? "info" : "muted"}>
          {analysis.transactionSource === "ledger" ? "Ledger transactions" : "Demo / planted transactions"}
        </StatusChip>
        <StatusChip tone={analysis.entity === "UPLOAD" ? "warn" : "muted"}>
          {analysis.entityName}
        </StatusChip>
        {analysis.transactionSource === "ledger" && ledgerUpload && (
          <>
            <StatusChip tone="info">{ledgerUpload.fileName}</StatusChip>
            <StatusChip tone="muted">{ledgerUpload.parse.totalRows} rows</StatusChip>
            <StatusChip tone="ok">{ledgerUpload.parse.valid.length} valid</StatusChip>
            <StatusChip tone={ledgerUpload.parse.rejected.length ? "warn" : "muted"}>
              {ledgerUpload.parse.rejected.length} rejected
            </StatusChip>
            <StatusChip tone="info">{analysis.transactions.length} analyzed</StatusChip>
          </>
        )}
        {analysis.transactionSource === "ledger" && analysis.transactions.length === 0 && (
          <StatusChip tone="warn">No ledger rows analyzed — planted data was not substituted</StatusChip>
        )}
      </div>

      {/* row 1: gauge + breakdown + severity mix */}
      <div className="grid gap-4 lg:grid-cols-[380px_1fr_320px]">
        <Card className="fs-pop relative overflow-hidden">
          <CardContent className="pt-5">
            <p className="mb-1 text-xs font-bold uppercase tracking-wider text-muted-foreground">Weighted fraud-risk score</p>
            <RiskGauge score={risk.total} band={risk.band} bandColor={risk.bandColor} />
            <div className="mt-3 flex justify-center">
              <StatusChip tone={risk.band === "Critical" ? "alert" : risk.band === "High" ? "warn" : risk.band === "Moderate" ? "info" : "ok"}>
                Band: <span className="font-bold">{risk.band}</span>
              </StatusChip>
            </div>
            {plainMode && (
              <PlainBox tone={risk.band === "Low" || risk.band === "Moderate" ? "emerald" : "rose"} className="mt-4">
                {risk.plain}
              </PlainBox>
            )}
            <p className="mt-3 rounded-md bg-muted/50 px-3 py-2 text-center font-mono text-[11px] text-muted-foreground">{risk.formula}</p>
          </CardContent>
        </Card>

        <div className="space-y-3">
          <SectionTitle
            title="How the score is built"
            sub={<>Every finding feeds weighted buckets — <Term label="pipeline intensity" plain="Independent detection signals after evidence dedupe: volume, severity, confidence, cross-agent corroboration, plus uncovered DBSCAN residual." />, <Term label="regulatory compliance" plain="How many SOX/SEC/GAAP checks the evidence fails, weighted by how heavy each violation is." /> and <Term label="ratio deviations" plain="Statement or ledger-hygiene metric distance from reference bands. When statement ratios are unavailable, the 10% leg is redistributed so missing data is not treated as zero risk." />.</>}
            right={
              <Badge variant="outline" className="font-mono">
                {risk.components[0].weight.toFixed(2)} / {risk.components[1].weight.toFixed(2)} /{" "}
                {risk.components[2].weight.toFixed(2)}
              </Badge>
            }
          />
          <div className="grid gap-3 md:grid-cols-3">
            <WeightBar label="Pipeline Intensity" weight={risk.components[0].weight} rawScore={risk.components[0].rawScore} contribution={risk.components[0].contribution} detail={risk.components[0].detail} color="#2dd4bf" />
            <WeightBar label="Regulatory Compliance" weight={risk.components[1].weight} rawScore={risk.components[1].rawScore} contribution={risk.components[1].contribution} detail={risk.components[1].detail} color="#8b5cf6" />
            <WeightBar label={risk.components[2].label} weight={risk.components[2].weight} rawScore={risk.components[2].rawScore} contribution={risk.components[2].contribution} detail={risk.components[2].detail} color="#f59e0b" />
          </div>
          {risk.breakdown && (
            <Card className="fs-pop">
              <CardContent className="space-y-2 py-4">
                <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Score breakdown (points toward the 0–100 total)</p>
                <div className="grid gap-1.5 sm:grid-cols-2 text-[12px]">
                  <p>Finding volume <span className="float-right font-mono">{risk.breakdown.findingVolume.toFixed(1)}</span></p>
                  <p>Severity <span className="float-right font-mono">{risk.breakdown.severity.toFixed(1)}</span></p>
                  <p>Confidence <span className="float-right font-mono">{risk.breakdown.confidence.toFixed(1)}</span></p>
                  <p>Corroboration <span className="float-right font-mono">{risk.breakdown.corroboration.toFixed(1)}</span></p>
                  <p>Structured anomaly <span className="float-right font-mono">{risk.breakdown.structuredAnomaly.toFixed(1)}</span></p>
                  <p>Compliance <span className="float-right font-mono">{risk.breakdown.compliance.toFixed(1)}</span></p>
                  <p>Ratios <span className="float-right font-mono">{risk.breakdown.ratios.toFixed(1)}</span></p>
                </div>
              </CardContent>
            </Card>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <Card className="fs-pop fs-pop-rose border-rose-500/30">
              <CardContent className="flex items-center gap-3 py-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-500/12 text-rose-400 fs-glow-rose">
                  <CircleAlert className="h-5 w-5" />
                </span>
                <div>
                  <p className="font-mono text-2xl font-bold leading-none text-rose-400">{criticalCount}</p>
                  <p className="mt-1 text-xs text-muted-foreground">critical + high signals across the corpus</p>
                </div>
              </CardContent>
            </Card>
            <Card className="fs-pop border-emerald-500/30">
              <CardContent className="flex items-center gap-3 py-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-emerald-500/12 text-emerald-400">
                  <BadgeCheck className="h-5 w-5" />
                </span>
                <div>
                  <p className="font-mono text-2xl font-bold leading-none text-emerald-400">{crossValidation.falsePositiveReduction}</p>
                  <p className="mt-1 text-xs text-muted-foreground">signals filtered before alerting (cross-agent rule)</p>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>

        <div className="space-y-3">
          <SectionTitle title="Signal mix" sub="Findings by severity" />
          <Card className="fs-pop">
            <CardContent className="pt-2">
              <div className="h-[170px]">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={sevData} dataKey="value" nameKey="name" innerRadius={46} outerRadius={68} paddingAngle={3} strokeWidth={0}>
                      {sevData.map((e) => (
                        <Cell key={e.name} fill={SEV_COLORS[e.name as keyof typeof SEV_COLORS]} />
                      ))}
                    </Pie>
                    <RTooltip
                      contentStyle={{ background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))", borderRadius: 10, fontSize: 12 }}
                      formatter={(v, n) => [`${v} findings`, String(n)]}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex flex-wrap justify-center gap-x-3 gap-y-1 pb-1">
                {sevData.map((e) => (
                  <span key={e.name} className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                    <span className="h-2 w-2 rounded-full" style={{ background: SEV_COLORS[e.name as keyof typeof SEV_COLORS] }} />
                    {e.name} ({e.value})
                  </span>
                ))}
              </div>
            </CardContent>
          </Card>
          {plainMode && (
            <PlainBox title="Reading this panel" tone="teal">
              The dial shows a weighted investigative risk score from 0 to 100 (not a calibrated fraud probability). It is mostly driven by rule-based agent findings (70%), then applicable regulation checks (20%), then unusual financial ratios (10%). Missing legs are renormalized — they do not count as “clean.”
            </PlainBox>
          )}
        </div>
      </div>

      {/* row 2: pipeline stage strip */}
      <div>
        <SectionTitle
          title="Dual-pipeline execution"
          sub="Stages for this analysis run. The optional document scan is separate and does not change the risk score."
        />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {pipelines.map((p, i) => (
            <motion.div key={p.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.07 }}>
              <Card className={p.status === "alert" ? "fs-pop fs-pop-rose border-rose-500/30" : p.status === "warn" ? "fs-pop fs-pop-amber border-amber-500/25" : "fs-pop"}>
                <CardContent className="py-4">
                  <div className="mb-2 flex items-center justify-between">
                    <PipelineIcon id={p.id} />
                    <StatusChip
                      tone={
                        p.id === "llm"
                          ? "muted"
                          : p.status === "alert"
                            ? "alert"
                            : p.status === "warn"
                              ? "warn"
                              : "ok"
                      }
                    >
                      {p.id === "llm"
                        ? "optional"
                        : p.status === "alert"
                          ? "alerts"
                          : p.status === "warn"
                            ? "findings"
                            : "clean"}
                    </StatusChip>
                  </div>
                  <p className="text-sm font-semibold leading-tight">{p.name}</p>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{p.summary}</p>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>
      </div>

      {/* row 3: top alerts pop-out cards */}
      <div>
        <SectionTitle
          title="Top validated alerts"
          sub="Click any card for full evidence, corroborating agents and regulations"
          right={
            <div className="flex gap-2">
              <StatusChip tone="ok"><BadgeCheck className="h-3 w-3" /> {crossValidation.confirmedCount} confirmed</StatusChip>
              <StatusChip tone="warn"><Clock className="h-3 w-3" /> {crossValidation.pendingCount} pending</StatusChip>
            </div>
          }
        />
        <div className="grid gap-4 md:grid-cols-2">
          {topAlerts.map((a, i) => (
            <AlertPopCard key={a.alertId} alert={a} index={i} plainMode={plainMode} />
          ))}
        </div>
        <div className="mt-3 flex justify-center">
          <Button variant="outline" size="sm" onClick={() => document.dispatchEvent(new CustomEvent("fs-goto-agents"))} className="gap-1.5">
            See full cross-validation in the Agents tab <ArrowRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
    </div>
  );
}

function PipelineIcon({ id }: { id: string }) {
  const cls = "h-4.5 w-4.5";
  const map: Record<string, React.ReactNode> = {
    structured: <Layers className={cls} />,
    graph: <Network className={cls} />,
    llm: <MessageSquareWarning className={cls} />,
    agents: <ShieldCheck className={cls} />,
    claims: <FileSearch className={cls} />,
  };
  return <span className="text-primary">{map[id] ?? <TrendingUp className={cls} />}</span>;
}

/* ------------------------------ alert card -------------------------------- */

function AlertPopCard({ alert, index, plainMode }: { alert: ValidatedAlert; index: number; plainMode: boolean }) {
  const s = SEV_STYLE[alert.severity];
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.08 }}>
          <Card className={`fs-pop cursor-pointer border-l-4 ${s.border} ${s.bg}`}>
            <CardContent className="py-4">
              <div className="mb-2 flex items-center justify-between gap-2">
                <SeverityBadge severity={alert.severity} />
                {alert.status === "confirmed" ? (
                  <StatusChip tone="ok"><BadgeCheck className="h-3.5 w-3.5" /> Confirmed ×{alert.confirmingAgents.length}</StatusChip>
                ) : (
                  <StatusChip tone="warn"><Clock className="h-3.5 w-3.5" /> Pending review</StatusChip>
                )}
              </div>
              <h3 className="text-[15px] font-semibold leading-snug">{alert.title}</h3>
              <p className="mt-1 text-xs font-medium text-muted-foreground">{alert.fraudType}</p>
              {plainMode && <p className="mt-2 text-[13px] leading-relaxed text-foreground/85">{alert.plain}</p>}
              <div className="mt-3 flex flex-wrap items-center gap-1.5">
                {alert.confirmingAgents.map((ag) => (
                  <Badge key={ag} variant="outline" className="text-[10px] font-medium text-muted-foreground">
                    {agentShort(ag)}
                  </Badge>
                ))}
                <span className="ml-auto font-mono text-[11px] text-muted-foreground">conf {(alert.validatedConfidence * 100).toFixed(0)}%</span>
              </div>
            </CardContent>
          </Card>
        </motion.div>
      </DialogTrigger>
      <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto fs-scroll">
        <DialogHeader>
          <div className="flex items-center gap-2">
            <SeverityBadge severity={alert.severity} />
            {alert.status === "confirmed" ? (
              <StatusChip tone="ok"><BadgeCheck className="h-3.5 w-3.5" /> Confirmed by {alert.confirmingAgents.length} agents</StatusChip>
            ) : (
              <StatusChip tone="warn"><Clock className="h-3.5 w-3.5" /> Pending manual corroboration</StatusChip>
            )}
          </div>
          <DialogTitle className="text-left leading-snug">{alert.title}</DialogTitle>
          <DialogDescription className="text-left">{alert.fraudType} · confidence {(alert.validatedConfidence * 100).toFixed(0)}%</DialogDescription>
        </DialogHeader>

        <PlainBox tone={alert.severity === "critical" ? "rose" : "amber"}>{alert.plain}</PlainBox>

        <div>
          <p className="mb-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">Technical detail</p>
          <ScrollArea className="max-h-40 rounded-md border bg-muted/30 p-3">
            <p className="whitespace-pre-line text-[13px] leading-relaxed text-foreground/85">{alert.detail ?? alert.plain}</p>
          </ScrollArea>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <p className="mb-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">Corroborating agents</p>
            <div className="flex flex-wrap gap-1.5">
              {alert.detectingAgents.map((ag) => (
                <StatusChip key={ag} tone="info">{agentShort(ag)}</StatusChip>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">Evidence references</p>
            <div className="flex flex-wrap gap-1.5">
              {alert.evidenceRefs.slice(0, 10).map((e) => (
                <Badge key={e} variant="outline" className="font-mono text-[10px]">{e}</Badge>
              ))}
            </div>
          </div>
        </div>

        <div>
          <p className="mb-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">U.S. regulation references</p>
          <div className="flex flex-wrap gap-1.5">
            {alert.regulationRefs.map((r) => (
              <RegChip key={r.code} code={r.code} body={r.body} />
            ))}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function agentShort(id: string): string {
  return id
    .replace("_agent", "")
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
