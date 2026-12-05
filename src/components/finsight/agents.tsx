"use client";

/**
 * Agents tab — the six specialised detection agents and the cross-agent
 * validation board where high-risk alerts require ≥2 corroborating agents.
 */

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BadgeCheck, Clock, FileSearch, Filter, Landmark, Network, ReceiptText, ShieldCheck, TrendingUp, Users,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import { AgentFinding, AgentResult, CrossValidationResult } from "@/lib/finsight/types";
import { PlainBox, RegChip, SEV_STYLE, SectionTitle, SeverityBadge, StatusChip } from "./shared";
import { agentShort } from "./overview";

const ICONS: Record<string, React.ReactNode> = {
  ReceiptText: <ReceiptText className="h-5 w-5" />,
  Landmark: <Landmark className="h-5 w-5" />,
  TrendingUp: <TrendingUp className="h-5 w-5" />,
  FileSearch: <FileSearch className="h-5 w-5" />,
  Network: <Network className="h-5 w-5" />,
  ShieldCheck: <ShieldCheck className="h-5 w-5" />,
};

export function AgentsTab({
  agents,
  crossValidation,
  transactionSource,
  plainMode,
}: {
  agents: AgentResult[];
  crossValidation: CrossValidationResult;
  transactionSource?: "planted" | "ledger";
  plainMode: boolean;
}) {
  return (
    <div className="space-y-8">
      {transactionSource === "ledger" && (
        <PlainBox tone="teal">
          Ledger mode: transaction-linked findings cite uploaded ledger IDs only. Document findings appear only when documents were supplied with this ledger run — planted Systems Limited docs are never substituted. The optional Unstructured tab scan does not feed the risk score.
        </PlainBox>
      )}
      <PlainBox tone="amber">
        Confidence values are evidence-strength heuristics (rule weights), not calibrated
        statistical probabilities. Treat them as relative support within this demo, not fraud certainty.
      </PlainBox>
      {/* agent fleet */}
      <div>
        <SectionTitle
          title="Specialised agent fleet"
          sub="Six agents, each trained on one fraud domain, each citing U.S. regulations"
          right={<StatusChip tone="info"><Users className="h-3 w-3" /> {agents.reduce((s, a) => s + a.findingsCount, 0)} findings total</StatusChip>}
        />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {agents.map((a, i) => (
            <motion.div key={a.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}>
              <AgentCard agent={a} plainMode={plainMode} />
            </motion.div>
          ))}
        </div>
        {plainMode && (
          <PlainBox tone="teal" className="mt-3">
            Instead of one giant AI trying to spot everything, FinSight runs six focused reviewers — one for invoices, one for payments, one for revenue, one for disclosures, one for vendor networks and one for regulations. Focused reviewers notice what generalists miss, and they must agree before an alarm is raised.
          </PlainBox>
        )}
      </div>

      {/* cross-validation board */}
      <div>
        <SectionTitle
          title="Cross-agent validation board"
          sub={<>A high-risk signal only becomes a confirmed alert when <b>at least two agents</b> point at the same evidence. Single-agent signals wait for human review — that is the false-positive filter.</>}
          right={
            <div className="flex gap-2">
              <StatusChip tone="ok"><BadgeCheck className="h-3 w-3" /> {crossValidation.confirmedCount} confirmed</StatusChip>
              <StatusChip tone="warn"><Clock className="h-3 w-3" /> {crossValidation.pendingCount} pending</StatusChip>
              <StatusChip tone="muted"><Filter className="h-3 w-3" /> {crossValidation.suppressedCount} held below alert level</StatusChip>
            </div>
          }
        />
        <div className="space-y-3">
          {crossValidation.alerts.map((al, i) => {
            const confirmed = al.status === "confirmed";
            return (
              <motion.div key={al.alertId} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}>
                <Card className={`fs-pop border-l-4 ${confirmed ? "border-l-emerald-500/70" : "border-l-amber-500/70"}`}>
                  <CardContent className="py-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="mb-1.5 flex flex-wrap items-center gap-2">
                          <span className="font-mono text-[11px] font-bold text-muted-foreground">{al.alertId}</span>
                          <SeverityBadge severity={al.severity} />
                          {confirmed ? (
                            <StatusChip tone="ok"><BadgeCheck className="h-3 w-3" /> Confirmed</StatusChip>
                          ) : (
                            <StatusChip tone="warn"><Clock className="h-3 w-3" /> Pending manual corroboration</StatusChip>
                          )}
                          <span className="text-[11px] text-muted-foreground">· {al.fraudType}</span>
                        </div>
                        <p className="text-sm font-semibold leading-snug">{al.title}</p>
                        {plainMode && <p className="mt-1.5 text-[13px] leading-relaxed text-foreground/85">{al.plain}</p>}
                      </div>
                      <div className="w-36 shrink-0">
                        <div className="mb-1 flex justify-between text-[10px] font-medium text-muted-foreground">
                          <span>validated</span><span className="font-mono">{(al.validatedConfidence * 100).toFixed(0)}%</span>
                        </div>
                        <Progress value={al.validatedConfidence * 100} className="h-2" />
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-1.5">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">confirming agents:</span>
                      {al.confirmingAgents.map((ag) => (
                        <Badge key={ag} variant="outline" className="gap-1 text-[10px]">
                          <BadgeCheck className="h-3 w-3 text-emerald-400" /> {agentShort(ag)}
                        </Badge>
                      ))}
                      {al.regulationRefs.slice(0, 3).map((r) => (
                        <RegChip key={r.code} code={r.code} body={r.body} />
                      ))}
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------ agent card --------------------------------- */

function AgentCard({ agent, plainMode }: { agent: AgentResult; plainMode: boolean }) {
  const tone = agent.status === "alert" ? "alert" : agent.status === "watch" ? "warn" : "ok";
  const colorCls =
    agent.color === "rose" ? "text-rose-400 bg-rose-500/12" :
    agent.color === "amber" ? "text-amber-400 bg-amber-500/12" :
    agent.color === "teal" ? "text-teal-300 bg-teal-500/12" :
    agent.color === "violet" ? "text-violet-300 bg-violet-500/12" :
    agent.color === "orange" ? "text-orange-400 bg-orange-500/12" :
    "text-emerald-400 bg-emerald-500/12";

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Card className={`fs-pop cursor-pointer ${agent.status === "alert" ? "fs-pop-rose border-rose-500/30" : agent.status === "watch" ? "fs-pop-amber border-amber-500/25" : ""}`}>
          <CardContent className="py-4">
            <div className="mb-3 flex items-center justify-between">
              <span className={`flex h-10 w-10 items-center justify-center rounded-xl border border-current/20 ${colorCls}`}>{ICONS[agent.icon] ?? <ShieldCheck className="h-5 w-5" />}</span>
              <StatusChip tone={tone as "alert" | "warn" | "ok"}>{agent.status}</StatusChip>
            </div>
            <h3 className="text-[15px] font-bold">{agent.name}</h3>
            <p className="text-xs text-muted-foreground">{agent.domain}</p>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-md bg-muted/40 py-1.5">
                <p className="font-mono text-sm font-bold">{agent.findingsCount}</p>
                <p className="text-[10px] text-muted-foreground">findings</p>
              </div>
              <div className="rounded-md bg-muted/40 py-1.5">
                <p className="font-mono text-sm font-bold">{(agent.avgConfidence * 100).toFixed(0)}%</p>
                <p className="text-[10px] text-muted-foreground">confidence</p>
              </div>
              <div className="rounded-md bg-muted/40 py-1.5">
                <p className="font-mono text-sm font-bold capitalize">{agent.highestSeverity}</p>
                <p className="text-[10px] text-muted-foreground">peak</p>
              </div>
            </div>
            <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-muted-foreground">{agent.coverage}</p>
          </CardContent>
        </Card>
      </DialogTrigger>
      <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto fs-scroll">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-left">
            <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${colorCls}`}>{ICONS[agent.icon]}</span>
            {agent.name}
          </DialogTitle>
          <DialogDescription className="text-left">{agent.domain} · {agent.coverage}</DialogDescription>
        </DialogHeader>
        {agent.findings.length === 0 && <p className="text-sm italic text-muted-foreground">No findings — this domain reads clean.</p>}
        <div className="space-y-3">
          {agent.findings.map((f) => (
            <FindingRow key={f.id} finding={f} plainMode={plainMode} />
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}

function FindingRow({ finding, plainMode }: { finding: AgentFinding; plainMode: boolean }) {
  const s = SEV_STYLE[finding.severity];
  return (
    <div className={`rounded-lg border p-3.5 ${s.border} ${s.bg}`}>
      <div className="mb-1.5 flex flex-wrap items-center gap-2">
        <SeverityBadge severity={finding.severity} />
        <span className="font-mono text-[11px] text-muted-foreground">{finding.id}</span>
        <span className="ml-auto font-mono text-[11px] text-muted-foreground">conf {(finding.confidence * 100).toFixed(0)}%</span>
      </div>
      <p className="text-sm font-semibold leading-snug">{finding.title}</p>
      <p className="mt-0.5 text-[11px] font-medium text-muted-foreground">{finding.fraudType}</p>
      {plainMode && <p className="mt-2 rounded-md bg-background/50 px-2.5 py-2 text-[13px] leading-relaxed">{finding.plain}</p>}
      <ScrollArea className="mt-2 max-h-24 rounded-md border bg-background/40 p-2.5">
        <p className="text-[12px] leading-relaxed text-foreground/80">{finding.detail}</p>
      </ScrollArea>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {finding.regulationRefs.map((r) => (
          <RegChip key={r.code} code={r.code} body={r.body} />
        ))}
        {finding.evidenceRefs.slice(0, 8).map((e) => (
          <Badge key={e} variant="outline" className="font-mono text-[10px]">{e}</Badge>
        ))}
      </div>
    </div>
  );
}
