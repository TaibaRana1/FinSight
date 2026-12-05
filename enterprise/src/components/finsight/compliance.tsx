"use client";

/**
 * Compliance tab — rule checks (SOX / SEC / GAAP / FinCEN) derived from this run's findings.
 * Penalty exposure is gated by RBAC (hidden from the analyst role).
 */

import { motion } from "framer-motion";
import { BadgeCheck, CircleX, TriangleAlert, MinusCircle, Gavel, Lock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ComplianceResult, Role } from "@/lib/finsight/types";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

const BODY_COLORS: Record<string, string> = {
  SOX: "text-rose-300 border-rose-500/40 bg-rose-500/10",
  SEC: "text-teal-300 border-teal-500/40 bg-teal-500/10",
  GAAP: "text-violet-300 border-violet-500/40 bg-violet-500/10",
  FINCEN: "text-amber-300 border-amber-500/40 bg-amber-500/10",
};

const STATUS_ICON = {
  pass: <BadgeCheck className="h-4 w-4 text-emerald-400" />,
  violation: <CircleX className="h-4 w-4 text-rose-400" />,
  warning: <TriangleAlert className="h-4 w-4 text-amber-400" />,
  not_applicable: <MinusCircle className="h-4 w-4 text-slate-400" />,
};

export function ComplianceTab({ compliance, role, plainMode }: { compliance: ComplianceResult; role: Role; plainMode: boolean }) {
  const canSeePenalties = role === "admin" || role === "auditor";
  const bodies = ["SOX", "SEC", "GAAP", "FINCEN"] as const;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-4">
        <StatCard label="Checks executed" value={String(compliance.checks.length)} tone="muted" />
        <StatCard label="Passed" value={String(compliance.passCount)} tone="ok" />
        <StatCard label="Violations" value={String(compliance.violationCount)} tone="alert" />
        <StatCard label="Warnings" value={String(compliance.warningCount)} tone="warn" />
      </div>

      {!canSeePenalties && (
        <PlainBox title="Role access note" tone="amber">
          You are viewing as <b>Analyst</b>: penalty amounts and legal exposure are restricted to Admin / Auditor roles under the access-control policy. Everything else in this tab is visible.
        </PlainBox>
      )}

      {bodies.map((body) => {
        const checks = compliance.checks.filter((c) => c.body === body);
        if (!checks.length) return null;
        return (
          <div key={body}>
            <SectionTitle
              title={body === "FINCEN" ? "FinCEN (anti-money-laundering)" : body === "GAAP" ? "GAAP — FASB codification" : body === "SEC" ? "SEC — securities rules" : "Sarbanes-Oxley Act"}
              sub={`${checks.length} check${checks.length > 1 ? "s" : ""} evaluated against live evidence`}
            />
            <div className="space-y-3">
              {checks.map((c, i) => (
                <motion.div key={c.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}>
                  <Card className={`fs-pop ${c.status === "violation" ? "border-rose-500/35" : c.status === "warning" ? "border-amber-500/30" : c.status === "not_applicable" ? "opacity-60" : ""}`}>
                    <CardContent className="py-4">
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <Badge variant="outline" className={`font-mono text-[10px] font-bold ${BODY_COLORS[c.body]}`}>{c.rule}</Badge>
                        <span className="text-[15px] font-semibold">{c.title}</span>
                        <span className="ml-auto flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider">
                          {STATUS_ICON[c.status as keyof typeof STATUS_ICON]}
                          <span className={c.status === "pass" ? "text-emerald-400" : c.status === "violation" ? "text-rose-400" : c.status === "warning" ? "text-amber-400" : "text-slate-400"}>
                            {c.status.replace("_", " ")}
                          </span>
                        </span>
                      </div>
                      <p className="text-[13px] leading-relaxed text-foreground/85">{c.detail}</p>
                      {plainMode && <PlainBox tone={c.status === "violation" ? "rose" : c.status === "warning" ? "amber" : "emerald"} className="mt-2.5">{c.plain}</PlainBox>}
                      {canSeePenalties && c.penaltyNote !== "—" && (
                        <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-gold-500/30 border-amber-500/30 bg-amber-500/[0.07] px-3 py-2">
                          <Gavel className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                          <p className="text-[12px] leading-relaxed text-amber-200/90"><span className="font-bold uppercase tracking-wide">Penalty exposure: </span>{c.penaltyNote}</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </motion.div>
              ))}
            </div>
          </div>
        );
      })}

      {canSeePenalties && compliance.violationCount > 0 && (
        <Card className="fs-pop fs-pop-rose border-rose-500/40 bg-rose-500/[0.05]">
          <CardContent className="flex items-start gap-3 py-4">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-500/12 text-rose-400 fs-glow-rose">
              <Gavel className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm font-bold text-rose-300">Aggregate penalty exposure</p>
              <p className="mt-1 text-[13px] leading-relaxed text-foreground/85">{compliance.totalPenaltyExposure}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {plainMode && (
        <PlainBox title="What am I looking at?" tone="teal">
          Each row is a real U.S. rule the system checks automatically: <Term label="SOX" plain="Sarbanes-Oxley Act (2002) — the law that makes executives personally responsible for honest books and working internal controls." />, <Term label="SEC" plain="Securities and Exchange Commission — the U.S. markets regulator; its rules govern what public filings may say." />, <Term label="GAAP" plain="Generally Accepted Accounting Principles — the accounting rulebook (ASC codes) for how numbers may be booked." /> and <Term label="FinCEN" plain="Financial Crimes Enforcement Network — the anti-money-laundering bureau that collects suspicious-activity reports." />. A violation means the evidence breaks that rule; the note says what could happen because of it.
        </PlainBox>
      )}
    </div>
  );
}

function StatCard({ label, value, tone }: { label: string; value: string; tone: "ok" | "alert" | "warn" | "muted" }) {
  const color = tone === "ok" ? "text-emerald-400" : tone === "alert" ? "text-rose-400" : tone === "warn" ? "text-amber-400" : "text-foreground";
  return (
    <Card className="fs-pop">
      <CardContent className="py-4 text-center">
        <p className={`font-mono text-3xl font-bold ${color}`}>{value}</p>
        <p className="mt-1 text-xs text-muted-foreground">{label}</p>
      </CardContent>
    </Card>
  );
}
