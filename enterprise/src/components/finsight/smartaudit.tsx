"use client";

/**
 * Smart Audit tab — review package adapted to report type + genuine risk history.
 * Historical charts use recorded analysis runs only (never fabricated FY series).
 */

import { motion } from "framer-motion";
import { CalendarClock, FileCheck2, PackageOpen, Inbox } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RTooltip, ResponsiveContainer } from "recharts";
import { AnalysisResult, Role } from "@/lib/finsight/types";
import { PlainBox, SEV_STYLE, SectionTitle, StatusChip, Term } from "./shared";

const SEV_COLORS = { critical: "#f43f5e", high: "#fb923c", medium: "#fbbf24", low: "#2dd4bf", info: "#94a3b8" };

export function SmartAuditTab({
  analysis,
  role,
  onPackageReady,
  plainMode,
}: {
  analysis: AnalysisResult;
  role: Role;
  onPackageReady: () => void;
  plainMode: boolean;
}) {
  const sa = analysis.smartAudit;
  const canGenerate = role !== "auditor";
  const trendData = sa.riskTrend.map((t) => ({
    ...t,
    label: t.period,
  }));
  const pointCount = sa.riskTrend.length;
  const showTrendChart = pointCount >= 2;
  const modeLabel = sa.historyMode === "ledger" ? "Ledger" : "Demo";

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
        <Card className="fs-pop">
          <CardContent className="pt-5">
            <SectionTitle
              title="Report-type adaptation"
              sub="Smart Audit Mode sets the review emphasis for each filing context (detection still runs on available evidence)"
            />
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <StatusChip tone="info">
                <CalendarClock className="h-3 w-3" /> {sa.cadenceLabel}
              </StatusChip>
              <StatusChip tone="muted">next review {sa.nextReview}</StatusChip>
              <StatusChip tone={sa.historyMode === "ledger" ? "info" : "muted"}>
                History mode: {modeLabel}
              </StatusChip>
            </div>
            <p className="text-[13px] leading-relaxed text-foreground/85">{sa.adaptationNote}</p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/[0.06] p-3">
                <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                  Review emphasis
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {sa.activeRuleSets.map((r) => (
                    <Badge
                      key={r}
                      variant="outline"
                      className="border-emerald-500/35 text-[11px] text-emerald-300"
                    >
                      {r}
                    </Badge>
                  ))}
                </div>
              </div>
              <div className="rounded-lg border border-slate-500/30 bg-slate-500/[0.05] p-3">
                <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Deferred emphasis for this mode
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {sa.inactiveRuleSets.map((r) => (
                    <Badge
                      key={r}
                      variant="outline"
                      className="border-slate-500/35 text-[11px] text-slate-400"
                    >
                      {r}
                    </Badge>
                  ))}
                </div>
              </div>
            </div>
            {plainMode && (
              <PlainBox tone="teal" className="mt-3">
                The system behaves like a season inspector: an annual 10-K review opens every drawer, a
                quarterly 10-Q spot-check opens the fast-moving ones, and a live invoice batch only
                watches the transaction pipe. Same engine, different depth.
              </PlainBox>
            )}
          </CardContent>
        </Card>

        <Card className="fs-pop">
          <CardContent className="pt-5">
            <SectionTitle
              title="Risk history"
              sub={`Recorded ${modeLabel} analyses only — not fabricated fiscal-year scores`}
            />
            <p className="mb-2 text-[11px] text-muted-foreground">{sa.historyNote}</p>
            {analysis.historyPersisted && (
              <p
                className={`mb-2 text-[11px] ${
                  analysis.historyPersisted.ok ? "text-emerald-400" : "text-amber-300"
                }`}
              >
                {analysis.historyPersisted.ok
                  ? "This analysis was saved to database history."
                  : `Analysis completed, but history was not saved${
                      analysis.historyPersisted.error ? `: ${analysis.historyPersisted.error}` : "."
                    }`}
              </p>
            )}

            {pointCount === 0 && (
              <div className="flex flex-col items-center gap-2 py-10 text-center">
                <Inbox className="h-8 w-8 text-muted-foreground" />
                <p className="text-sm font-semibold">No historical analysis records available yet.</p>
                <p className="max-w-sm text-xs text-muted-foreground">
                  Run an analysis to record a genuine risk score. Trends appear after two or more
                  distinct runs in this mode.
                </p>
              </div>
            )}

            {pointCount === 1 && (
              <div className="space-y-3 py-4">
                <div className="rounded-lg border bg-muted/30 px-4 py-3">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Latest analysis
                  </p>
                  <p className="mt-1 font-mono text-3xl font-bold text-primary">
                    {sa.riskTrend[0].score.toFixed(1)}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {sa.riskTrend[0].period} · {sa.riskTrend[0].runId}
                  </p>
                </div>
                <PlainBox tone="amber">
                  One analysis available. Historical trend comparison requires at least two analyses.
                </PlainBox>
              </div>
            )}

            {showTrendChart && (
              <>
                <div className="h-[230px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendData} margin={{ top: 6, right: 18, bottom: 4, left: -12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: "rgba(148,163,184,0.8)", fontSize: 11 }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: "rgba(148,163,184,0.8)", fontSize: 11 }}
                      />
                      <RTooltip
                        contentStyle={{
                          background: "hsl(var(--popover))",
                          border: "1px solid hsl(var(--border))",
                          borderRadius: 10,
                          fontSize: 12,
                        }}
                        formatter={(v, _n, item) => {
                          const runId = (item?.payload as { runId?: string } | undefined)?.runId;
                          return [`${v} / 100`, runId ? `risk · ${runId}` : "risk score"];
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="score"
                        stroke="#f43f5e"
                        strokeWidth={2.5}
                        dot={{ r: 4, fill: "#f43f5e" }}
                        activeDot={{ r: 6 }}
                        isAnimationActive
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <p className="mt-2 text-[12px] leading-relaxed text-foreground/85">
                  {sa.historyComparison.message}
                  {sa.historyComparison.available &&
                    sa.historyComparison.absoluteChange !== undefined && (
                      <span className="mt-1 block font-mono text-[11px] text-muted-foreground">
                        previous {sa.historyComparison.previousScore?.toFixed(1)} (
                        {sa.historyComparison.previousRunId}) → latest{" "}
                        {sa.historyComparison.latestScore?.toFixed(1)} (
                        {sa.historyComparison.latestRunId})
                        {sa.historyComparison.percentChange == null
                          ? " · % change N/A (previous was 0)"
                          : ` · Δ% ${sa.historyComparison.percentChange >= 0 ? "+" : ""}${sa.historyComparison.percentChange}`}
                      </span>
                    )}
                </p>
              </>
            )}

            {plainMode && (
              <PlainBox tone="teal" className="mt-2">
                Each point is a real Prisma database record for{" "}
                <Term
                  label={modeLabel + " mode"}
                  plain="Demo and Ledger histories are stored separately so planted sample runs never appear as uploaded-ledger history."
                />
                . Scores are not invented from the current run.
              </PlainBox>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card className="fs-pop">
          <CardContent className="pt-5">
            <SectionTitle title="Signal counts" sub="All findings this run" />
            <div className="space-y-2.5">
              {(Object.keys(SEV_COLORS) as (keyof typeof SEV_COLORS)[]).map((sev) => (
                <div key={sev} className="flex items-center gap-3">
                  <span className={`h-3 w-3 shrink-0 rounded-full ${SEV_STYLE[sev].dot}`} />
                  <span className="w-16 text-xs font-semibold capitalize">{sev}</span>
                  <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted">
                    <motion.div
                      className="h-full rounded-full"
                      style={{ background: SEV_COLORS[sev] }}
                      initial={{ width: 0 }}
                      animate={{
                        width: `${(sa.signalCounts[sev] / Math.max(analysis.agents.reduce((s, a) => s + a.findingsCount, 0), 1)) * 100}%`,
                      }}
                      transition={{ duration: 0.8 }}
                    />
                  </div>
                  <span className="w-6 text-right font-mono text-xs">{sa.signalCounts[sev]}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card className="fs-pop">
          <CardContent className="pt-5">
            <SectionTitle
              title="Periodic review package"
              sub="Everything an audit committee receives for this cycle"
              right={
                <Button
                  size="sm"
                  disabled={!canGenerate}
                  onClick={() => {
                    onPackageReady();
                    toast.success("Review package checklist recorded", {
                      description: `${sa.reviewPackage.length} listed artefacts · demo compile (no downloadable archive) · next review ${sa.nextReview}`,
                    });
                  }}
                  className="gap-1.5"
                >
                  <PackageOpen className="h-3.5 w-3.5" /> Compile package
                </Button>
              }
            />
            <div className="grid gap-2 sm:grid-cols-2">
              {sa.reviewPackage.map((item, i) => (
                <motion.div
                  key={item}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.04 }}
                  className="flex items-start gap-2 rounded-lg border bg-muted/25 px-3 py-2"
                >
                  <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                  <span className="text-[13px] leading-snug">{item}</span>
                </motion.div>
              ))}
            </div>
            {role === "auditor" && (
              <p className="mt-2 flex items-center gap-1.5 text-xs text-amber-300">
                Compilation is disabled for the simulated read-only auditor role.
              </p>
            )}
            {plainMode && (
              <PlainBox title="Why a package?" tone="teal" className="mt-3">
                Regulators and committees want a tidy bundle: the score, confirmed alerts, failed rule
                checks, and — when enough runs exist — a genuine history of prior analyses in this
                mode.
              </PlainBox>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
