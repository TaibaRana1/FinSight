"use client";

/**
 * Unstructured pipeline tab — LLM contextual analysis over the document corpus
 * plus the interactive entity-relationship graph with anomaly highlighting.
 */

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Brain, FileText, Inbox, Loader2, Mail, Notebook, ReceiptText, ScrollText, Sparkles,
  AlertTriangle, CircleDot,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import type {
  ContextualCue,
  GraphResult,
  GraphSourceMode,
  LlmAnalysis,
  LlmScanResult,
  UnstructuredDoc,
} from "@/lib/finsight/types";
import { PlainBox, SectionTitle, SeverityBadge, StatusChip, Term, SEV_STYLE } from "./shared";

const KIND_META: Record<string, { icon: React.ReactNode; label: string }> = {
  invoice: { icon: <ReceiptText className="h-4 w-4" />, label: "Invoice" },
  email: { icon: <Mail className="h-4 w-4" />, label: "Email" },
  contract: { icon: <FileText className="h-4 w-4" />, label: "Contract" },
  disclosure: { icon: <ScrollText className="h-4 w-4" />, label: "Disclosure" },
  memo: { icon: <Notebook className="h-4 w-4" />, label: "Memo" },
};

const SENTIMENT_META: Record<string, { tone: "alert" | "warn" | "muted" | "info"; label: string }> = {
  "evasive+urgent": { tone: "alert", label: "evasive + urgent" },
  urgent: { tone: "alert", label: "urgent" },
  evasive: { tone: "warn", label: "evasive" },
  normal: { tone: "muted", label: "normal" },
};

function sourceChip(scan: LlmScanResult): { tone: "ok" | "warn" | "alert" | "muted" | "info"; label: string } {
  switch (scan.source) {
    case "llm":
      return { tone: "info", label: "Model scan (LLM)" };
    case "heuristic":
      return { tone: "muted", label: "Rule-based only (not AI)" };
    case "unavailable":
      return { tone: "warn", label: "LLM unavailable · rule-based shown" };
    case "no_documents":
      return { tone: "muted", label: "No documents" };
    case "failed":
      return { tone: "alert", label: "Scan failed" };
    default:
      return { tone: "muted", label: String(scan.source) };
  }
}

export function UnstructuredTab({
  graph,
  graphSourceLabel,
  documentSource,
  documents,
  llmScan,
  llmLoading,
  onRunLlm,
  plainMode,
}: {
  graph: GraphResult;
  graphSourceLabel?: string;
  documentSource: GraphSourceMode;
  documents: UnstructuredDoc[];
  llmScan: LlmScanResult | null;
  llmLoading: boolean;
  onRunLlm: () => void;
  plainMode: boolean;
}) {
  const docs = Array.isArray(documents) ? documents : [];
  const docById = useMemo(() => new Map(docs.map((d) => [d.id, d])), [docs]);
  const cueCount = llmScan?.analyses.reduce((s, a) => s + a.cues.length, 0) ?? 0;
  const chip = llmScan ? sourceChip(llmScan) : null;
  const isLedger = documentSource === "ledger";
  const canScan = docs.length > 0;

  return (
    <div className="space-y-8">
      {/* ------------------- optional document contextual scan ------------------- */}
      <div>
        <SectionTitle
          title="Optional document contextual scan"
          sub={
            <>
              Separate from the main fraud-risk score. Tries a language model when configured; otherwise a{" "}
              <Term
                label="rule-based regex detector"
                plain="Pattern matching on known fraud phrases — not an AI model."
              />
              . Results are never merged into the 70/20/10 risk blend.
            </>
          }
          right={
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip tone={isLedger ? "info" : "muted"}>
                {isLedger ? "Ledger documents" : "Demo documents"} · {docs.length}
              </StatusChip>
              {llmScan && chip && (
                <StatusChip tone={chip.tone}>
                  <Sparkles className="h-3 w-3" /> {chip.label}
                  {llmScan.source !== "no_documents" ? ` · ${cueCount} cues` : ""}
                </StatusChip>
              )}
              <Button
                size="sm"
                onClick={onRunLlm}
                disabled={llmLoading || !canScan}
                className="gap-1.5"
                title={!canScan ? "No documents available to scan" : undefined}
              >
                {llmLoading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Brain className="h-3.5 w-3.5" />
                )}
                {llmScan ? "Re-run document scan" : "Run document scan"}
              </Button>
            </div>
          }
        />

        <PlainBox tone="amber" className="mb-3">
          This optional scan does <b>not</b> affect the main risk score. Agent findings from the analysis
          run already cover document-linked fraud signals when documents are in the corpus.
        </PlainBox>

        {isLedger && docs.length === 0 && (
          <Card className="mb-3 border-dashed">
            <CardContent className="flex flex-col items-center gap-2 py-8 text-center">
              <Inbox className="h-8 w-8 text-muted-foreground" />
              <p className="text-sm font-semibold">No uploaded documents</p>
              <p className="max-w-md text-xs text-muted-foreground">
                Ledger mode does not use planted Systems Limited demo documents. Upload or supply
                unstructured documents with the ledger analysis to enable this scan. Transaction-only
                uploads leave this panel empty.
              </p>
            </CardContent>
          </Card>
        )}

        {!isLedger && !llmScan && !llmLoading && (
          <PlainBox tone="teal" className="mb-3">
            Demo mode can scan {docs.length} planted demo documents. Press <b>Run document scan</b> for
            an optional model read (GLM via z-ai SDK when configured). If the model is unreachable, a
            rule-based detector runs instead — labeled as not AI-generated.
          </PlainBox>
        )}

        {llmLoading && (
          <div className="mb-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: Math.min(Math.max(docs.length, 3), 6) }).map((_, i) => (
              <Card key={i} className="animate-pulse">
                <CardContent className="py-4">
                  <div className="mb-2 h-3 w-1/3 rounded bg-muted" />
                  <div className="h-3 w-3/4 rounded bg-muted" />
                  <div className="mt-2 h-3 w-2/3 rounded bg-muted" />
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <AnimatePresence>
          {llmScan && !llmLoading && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-3">
              <p className="text-xs text-muted-foreground">
                Engine:{" "}
                <span className="font-semibold text-foreground">{llmScan.modelLabel}</span>
                {" · "}
                <span className="text-muted-foreground">{llmScan.message}</span>
              </p>
              {llmScan.source === "no_documents" ? null : (
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {llmScan.analyses.map((a) => (
                    <DocCueCard key={a.docId} analysis={a} doc={docById.get(a.docId)} />
                  ))}
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* ------------------------------ graph analysis ---------------------------- */}
      <div>
        <SectionTitle
          title="Graph relationship mapping"
          sub="Entities, payment flows and hidden links — the geometry of the money"
          right={
            <div className="flex flex-wrap items-center gap-2">
              {graphSourceLabel && <StatusChip tone="info">{graphSourceLabel}</StatusChip>}
              <StatusChip tone={graph.anomalies.length ? "alert" : "ok"}>
                <AlertTriangle className="h-3 w-3" /> {graph.anomalies.length} anomalies
              </StatusChip>
            </div>
          }
        />
        <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
          <Card className="fs-pop overflow-hidden">
            <CardContent className="p-2">
              <GraphViz graph={graph} />
              <GraphLegend />
            </CardContent>
          </Card>
          <div className="space-y-3">
            {graph.anomalies.map((an, i) => (
              <motion.div key={an.id} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.06 }}>
                <Card className={`fs-pop border-l-4 ${SEV_STYLE[an.severity].border}`}>
                  <CardContent className="py-3.5">
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 font-mono text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                        <CircleDot className="h-3 w-3" /> {an.kind.replace("_", " ")}
                      </span>
                      <SeverityBadge severity={an.severity} />
                    </div>
                    <p className="text-sm font-semibold leading-snug">{an.title}</p>
                    <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{an.explanation}</p>
                    <Badge variant="outline" className="mt-2 font-mono text-[10px] text-violet-300">{an.regulationRef}</Badge>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>
        </div>
        {plainMode && (
          <PlainBox tone="teal" className="mt-3">
            Think of this like a social network for money. Companies, people and bank accounts are dots; payments and approvals are lines. Fraud leaves shapes — a triangle of vendors paying each other in a loop, two "unrelated" companies sharing one bank account, or an approver secretly connected to a vendor. The graph engine looks for exactly those shapes.
          </PlainBox>
        )}
      </div>
    </div>
  );
}

/* ------------------------------ doc cue card ------------------------------- */

function DocCueCard({ analysis, doc }: { analysis: LlmAnalysis; doc?: UnstructuredDoc }) {
  if (!doc) {
    return (
      <Card className="fs-pop border-dashed">
        <CardContent className="py-4">
          <p className="font-mono text-xs text-muted-foreground">{analysis.docId}</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Document text not in the active corpus (scan result ignored for display).
          </p>
        </CardContent>
      </Card>
    );
  }
  const worst = analysis.cues.reduce<ContextualCue | null>(
    (worst, c) => (!worst || sevRank(c.severity) < sevRank(worst.severity) ? c : worst),
    null
  );
  const sent = SENTIMENT_META[analysis.sentimentFlag] ?? SENTIMENT_META.normal;
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Card className={`fs-pop cursor-pointer ${worst ? (worst.severity === "critical" ? "fs-pop-rose border-rose-500/35" : worst.severity === "high" ? "fs-pop-amber border-amber-500/30" : "") : ""}`}>
          <CardContent className="py-4">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-muted-foreground">{KIND_META[doc.kind]?.icon}<span className="text-[11px] font-semibold uppercase tracking-wider">{KIND_META[doc.kind]?.label}</span></span>
              <StatusChip tone={sent.tone}>{sent.label}</StatusChip>
            </div>
            <p className="text-sm font-semibold leading-snug">{doc.title}</p>
            <p className="mt-1 text-xs text-muted-foreground">{doc.from} → {doc.to}</p>
            {analysis.cues.length ? (
              <div className="mt-2.5 space-y-1.5">
                {analysis.cues.slice(0, 2).map((c) => (
                  <div key={c.id} className="flex items-start gap-1.5">
                    <span className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${SEV_STYLE[c.severity].dot}`} />
                    <p className="text-[12px] leading-snug text-foreground/85">{c.cueType.replaceAll("_", " ").toLowerCase()} — {c.explanation.slice(0, 88)}…</p>
                  </div>
                ))}
                {analysis.cues.length > 2 && <p className="pl-3 text-[11px] text-muted-foreground">+{analysis.cues.length - 2} more cue(s)</p>}
              </div>
            ) : (
              <p className="mt-2.5 text-[12px] italic text-muted-foreground">Reads clean — no fraud cues.</p>
            )}
          </CardContent>
        </Card>
      </DialogTrigger>
      <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto fs-scroll">
        <DialogHeader>
          <DialogTitle className="text-left leading-snug">{doc.title}</DialogTitle>
          <DialogDescription className="text-left">{doc.from} → {doc.to} · {doc.date}{doc.amount ? ` · $${doc.amount.toLocaleString()}` : ""}</DialogDescription>
        </DialogHeader>
        <ScrollArea className="max-h-48 rounded-md border bg-muted/30 p-3">
          <pre className="whitespace-pre-wrap font-mono text-[12px] leading-relaxed">{doc.body}</pre>
        </ScrollArea>
        <div className="space-y-2.5">
          <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Detected cues ({analysis.cues.length}) · {analysis.modelLabel}</p>
          {analysis.cues.length === 0 && <p className="text-sm italic text-muted-foreground">No fraud cues in this document.</p>}
          {analysis.cues.map((c) => (
            <div key={c.id} className={`rounded-lg border p-3 ${SEV_STYLE[c.severity].border} ${SEV_STYLE[c.severity].bg}`}>
              <div className="mb-1 flex flex-wrap items-center gap-2">
                <SeverityBadge severity={c.severity} />
                <Badge variant="outline" className="font-mono text-[10px]">{c.cueType}</Badge>
                <span className="ml-auto font-mono text-[11px] text-muted-foreground">conf {(c.confidence * 100).toFixed(0)}% · {c.source}</span>
              </div>
              <p className="mb-1.5 border-l-2 border-muted-foreground/40 pl-2 font-mono text-[11px] italic text-muted-foreground">“{c.excerpt}”</p>
              <p className="text-[13px] leading-relaxed">{c.explanation}</p>
              <Badge variant="outline" className="mt-2 font-mono text-[10px] text-violet-300">{c.regulationRef}</Badge>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}

function sevRank(s: string): number {
  return ["critical", "high", "medium", "low", "info"].indexOf(s);
}

/* ------------------------------- graph viz --------------------------------- */

const NODE_COLOR: Record<string, string> = {
  company: "#2dd4bf",
  vendor: "#f59e0b",
  employee: "#a78bfa",
  account: "#94a3b8",
};

function GraphViz({ graph }: { graph: GraphResult }) {
  const layout = useMemo(() => computeLayout(graph), [graph]);
  const W = 760;
  const H = 520;
  const nodeById = useMemo(() => new Map(graph.nodes.map((n) => [n.id, n])), [graph]);

  const anomalousNodes = useMemo(() => {
    const s = new Set<string>();
    for (const a of graph.anomalies) a.nodeIds.forEach((id) => s.add(id));
    return s;
  }, [graph.anomalies]);

  const cycleNodes = useMemo(() => {
    const cyc = graph.anomalies.find((a) => a.kind === "cycle");
    return new Set(cyc?.nodeIds ?? []);
  }, [graph.anomalies]);

  return (
    <div className="relative w-full overflow-x-auto fs-scroll">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[680px]" role="img" aria-label="Entity relationship graph">
        {/* edges */}
        {graph.edges.map((e) => {
          const a = layout.get(e.source);
          const b = layout.get(e.target);
          if (!a || !b) return null;
          const isShared = e.kind === "shared_account";
          const isRP = e.kind === "related_party";
          const isCycleEdge = isCycleEdgeFn(e, graph);
          const stroke = isShared ? "#f43f5e" : isRP ? "#a78bfa" : isCycleEdge ? "#fb923c" : "rgba(148,163,184,0.35)";
          const dashed = isShared ? "6 4" : isRP ? "2 4" : isCycleEdge ? "8 4" : undefined;
          return (
            <line
              key={e.id}
              x1={a.x} y1={a.y} x2={b.x} y2={b.y}
              stroke={stroke}
              strokeWidth={isShared || isRP || isCycleEdge ? 2.2 : 1.4}
              strokeDasharray={dashed}
              className={isCycleEdge || isShared ? "fs-flow-line" : undefined}
            />
          );
        })}
        {/* nodes */}
        {[...layout.values()].map((n) => {
          const node = nodeById.get(n.id);
          if (!node) return null;
          const flagged = anomalousNodes.has(n.id);
          const inCycle = cycleNodes.has(n.id);
          return (
            <g key={n.id} transform={`translate(${n.x},${n.y})`}>
              {flagged && <circle r={20} fill="none" stroke={inCycle ? "#fb923c" : "#f43f5e"} strokeWidth={1.4} opacity={0.75} className="fs-pulse" />}
              <circle r={n.r} fill={NODE_COLOR[node.type]} fillOpacity={0.92} stroke="rgba(0,0,0,0.45)" strokeWidth={1.2} />
              <text y={n.r + 13} textAnchor="middle" fontSize={10.5} fill="rgba(226,232,240,0.92)" fontWeight={flagged ? 700 : 500}>
                {node.label.length > 26 ? node.label.slice(0, 24) + "…" : node.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function isCycleEdgeFn(
  e: { source: string; target: string; kind?: string },
  graph: GraphResult
): boolean {
  const cyc = graph.anomalies.find((a) => a.kind === "cycle");
  if (!cyc) return false;
  const set = cyc.nodeIds;
  return set.includes(e.source) && set.includes(e.target) && e.kind === "payment";
}

function computeLayout(graph: GraphResult): Map<string, { id: string; x: number; y: number; r: number }> {
  // deterministic radial layout grouped by type
  const groups: Record<string, string[]> = { company: [], employee: [], vendor: [], account: [] };
  for (const n of graph.nodes) groups[n.type]?.push(n.id);
  const pos = new Map<string, { id: string; x: number; y: number; r: number }>();
  const W = 760;
  const H = 520;

  // company center-left; employees top; vendors middle band; accounts bottom
  const place = (ids: string[], cx: number, cy: number, radius: number, r: number, arcStart = 0, arcEnd = Math.PI * 2) => {
    ids.forEach((id, i) => {
      const a = ids.length === 1 ? 0 : arcStart + (arcEnd - arcStart) * (i / (ids.length - 1 || 1));
      pos.set(id, { id, x: cx + radius * Math.cos(a), y: cy + radius * Math.sin(a), r });
    });
  };

  pos.set("SYS", { id: "SYS", x: W * 0.5, y: H * 0.42, r: 26 });
  place(groups.employee, W * 0.5, H * 0.13, 130, 12, Math.PI * 1.05, Math.PI * 1.95);
  place(groups.vendor, W * 0.5, H * 0.45, 185, 15, Math.PI * 0.62, Math.PI * 1.38);
  place(groups.account, W * 0.5, H * 0.83, 240, 10, Math.PI * 1.18, Math.PI * 1.82);
  return pos;
}

function GraphLegend() {
  const items = [
    { c: "#2dd4bf", label: "Company (payer)" },
    { c: "#f59e0b", label: "Vendor" },
    { c: "#a78bfa", label: "Employee / approver" },
    { c: "#94a3b8", label: "Bank account" },
  ];
  const lines = [
    { c: "rgba(148,163,184,0.6)", label: "payment / approval flow", dash: undefined },
    { c: "#f43f5e", label: "shared bank account (flagged)", dash: "6 4" },
    { c: "#a78bfa", label: "related-party link (flagged)", dash: "2 4" },
    { c: "#fb923c", label: "shell-ring cycle flow", dash: "8 4" },
  ];
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1.5 border-t px-3 pb-2 pt-2.5">
      {items.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: i.c }} /> {i.label}
        </span>
      ))}
      {lines.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <svg width="22" height="6"><line x1="0" y1="3" x2="22" y2="3" stroke={i.c} strokeWidth="2" strokeDasharray={i.dash} /></svg>
          {i.label}
        </span>
      ))}
    </div>
  );
}
