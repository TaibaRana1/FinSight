"use client";

/**
 * Structured pipeline tab — DBSCAN clustering over the payment ledger.
 * Scatter plot of the two engineered features + cluster table + noise register.
 */

import { useState } from "react";
import { motion } from "framer-motion";
import { Binary, Layers, ScanSearch, TriangleAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ScatterChart, Scatter, XAxis, YAxis, ZAxis, CartesianGrid, Tooltip as RTooltip, ResponsiveContainer, ReferenceLine } from "recharts";
import { ClusterPoint, DbscanResult, GraphSourceMode, Transaction } from "@/lib/finsight/types";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

const CLUSTER_COLORS = ["#2dd4bf", "#a78bfa", "#f59e0b", "#e879f9", "#34d399"];

/** Custom scatter tooltip — separate component avoids Recharts NameType generic clash. */
function ClusterScatterTooltip({
  payload,
}: {
  payload?: ReadonlyArray<{ payload?: unknown }>;
}) {
  if (!payload?.length) return null;
  const p = payload[0]?.payload as {
    vendorName: string;
    amount: number;
    id: string;
    isNoise: boolean;
    y: number;
  };
  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-xs shadow-xl">
      <p className="font-mono font-semibold text-primary">{p.id}</p>
      <p>{p.vendorName}</p>
      <p>${p.amount.toLocaleString()} · timing risk {p.y.toFixed(2)}</p>
      {p.isNoise && <p className="mt-1 font-semibold text-rose-400">NOISE — fits no cluster</p>}
    </div>
  );
}

export function StructuredTab({
  dbscan,
  transactions,
  transactionSource,
  ledgerUpload,
  plainMode,
}: {
  dbscan: DbscanResult;
  transactions?: Transaction[];
  transactionSource?: GraphSourceMode;
  ledgerUpload?: { fileName: string; parse: { totalRows: number; valid: unknown[]; rejected: unknown[] } } | null;
  plainMode: boolean;
}) {
  const noise = dbscan.points.filter((p) => p.isNoise);
  const txById = new Map((transactions ?? []).map((t) => [t.id, t]));
  const sourceLabel =
    transactionSource === "ledger" ? "Ledger-derived transactions" : transactionSource === "planted" ? "Demo / planted transactions" : null;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-4">
        <ParamCard label="Neighbourhood ε (eps)" value={String(dbscan.eps)} plain="How close two payments must be to count as neighbours in the feature space." />
        <ParamCard label="Minimum cluster size (minPts)" value={String(dbscan.minPts)} plain="How many neighbours are needed before a point counts as 'dense' rather than lonely." />
        <ParamCard label="Clusters discovered" value={String(dbscan.clusters.length)} plain="Natural behaviour groups in the ledger — normal operating patterns." />
        <ParamCard
          label="Noise = anomalies"
          value={`${dbscan.noiseCount} / ${dbscan.points.length}`}
          tone="alert"
          plain="Payments that fit NO group. Isolated outliers get flagged for review — DBSCAN calls them noise."
        />
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {sourceLabel && (
          <StatusChip tone={transactionSource === "ledger" ? "info" : "muted"}>{sourceLabel}</StatusChip>
        )}
        {transactionSource === "ledger" && ledgerUpload && (
          <>
            <StatusChip tone="info">{ledgerUpload.fileName}</StatusChip>
            <StatusChip tone="muted">{ledgerUpload.parse.totalRows} uploaded</StatusChip>
            <StatusChip tone="ok">{ledgerUpload.parse.valid.length} valid</StatusChip>
            <StatusChip tone={ledgerUpload.parse.rejected.length ? "warn" : "muted"}>
              {ledgerUpload.parse.rejected.length} rejected
            </StatusChip>
            <StatusChip tone="info">{dbscan.points.length} analyzed</StatusChip>
          </>
        )}
        {transactionSource === "ledger" && dbscan.points.length === 0 && (
          <StatusChip tone="warn">No valid ledger rows — structured pipeline idle (demo data not used)</StatusChip>
        )}
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_400px]">
        <Card className="fs-pop">
          <CardContent className="pt-5">
            <SectionTitle
              title="Feature-space scatter"
              sub="Each dot = one payment. X: payment size (log-scaled) · Y: timing-risk score (weekend / late-night weight)"
            />
            <div className="h-[360px]">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 16, bottom: 18, left: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                  <XAxis
                    type="number" dataKey="x" domain={[0, 1]}
                    tick={{ fill: "rgba(148,163,184,0.8)", fontSize: 11 }}
                    label={{ value: "payment size (log-scaled, normalised)", position: "insideBottom", offset: -10, fill: "rgba(148,163,184,0.7)", fontSize: 11 }}
                  />
                  <YAxis
                    type="number" dataKey="y" domain={[0, 1]}
                    tick={{ fill: "rgba(148,163,184,0.8)", fontSize: 11 }}
                    label={{ value: "timing risk", angle: -90, position: "insideLeft", fill: "rgba(148,163,184,0.7)", fontSize: 11 }}
                  />
                  <ZAxis range={[42, 42]} />
                  <ReferenceLine y={0.55} stroke="#f43f5e" strokeDasharray="5 5" label={{ value: "off-hours zone", fill: "#f43f5e", fontSize: 10, position: "right" }} />
                  <RTooltip
                    contentStyle={{ background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))", borderRadius: 10, fontSize: 12 }}
                    formatter={(v, n) => (n === "amount" ? [`$${Number(v).toLocaleString()}`, "amount"] : [String(v), String(n)])}
                    labelFormatter={() => ""}
                    content={ClusterScatterTooltip}
                  />
                  {dbscan.clusters.map((c, i) => (
                    <Scatter key={c.clusterId} name={c.label} data={dbscan.points.filter((p) => p.clusterId === c.clusterId)} fill={CLUSTER_COLORS[i % CLUSTER_COLORS.length]} fillOpacity={0.85} />
                  ))}
                  <Scatter name="Noise / anomaly" data={noise} fill="#f43f5e" fillOpacity={0.95} />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
            <div className="flex flex-wrap justify-center gap-x-4 gap-y-1">
              {dbscan.clusters.map((c, i) => (
                <span key={c.clusterId} className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: CLUSTER_COLORS[i % CLUSTER_COLORS.length] }} />
                  {c.label} ({c.size})
                </span>
              ))}
              <span className="flex items-center gap-1.5 text-[11px] font-semibold text-rose-400">
                <span className="h-2.5 w-2.5 rounded-full bg-rose-500" /> Noise / anomaly ({noise.length})
              </span>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-3">
          <Card className="fs-pop border-rose-500/30">
            <CardContent className="pt-4">
              <div className="mb-2 flex items-center gap-2">
                <TriangleAlert className="h-4 w-4 text-rose-400" />
                <p className="text-sm font-semibold">Noise register — flagged payments</p>
              </div>
              <PlainBox tone="rose" className="mb-3">
                These {noise.length} payments were too far from every behaviour group to belong anywhere. Density outliers are statistical investigation leads — not confirmed fraud by themselves.
              </PlainBox>
              <div className="max-h-[300px] space-y-2 overflow-y-auto fs-scroll pr-1">
                {noise.map((p) => {
                  const tx = txById.get(p.id);
                  const reason = explainNoise(tx, p);
                  return (
                    <NoiseRow key={p.id} id={p.id} vendor={p.vendorName} amount={p.amount} reason={reason} />
                  );
                })}
              </div>
            </CardContent>
          </Card>

          <Card className="fs-pop">
            <CardContent className="pt-4">
              <p className="mb-2 text-sm font-semibold">Cluster profiles</p>
              <div className="space-y-2">
                {dbscan.clusters.map((c, i) => (
                  <div key={c.clusterId} className="flex items-center justify-between rounded-lg border bg-muted/20 px-3 py-2">
                    <span className="flex items-center gap-2 text-[13px]">
                      <span className="h-2.5 w-2.5 rounded-full" style={{ background: CLUSTER_COLORS[i % CLUSTER_COLORS.length] }} />
                      {c.label}
                    </span>
                    <span className="font-mono text-[11px] text-muted-foreground">{c.size} pts · avg ${Math.round(c.avgAmount).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {plainMode && (
        <PlainBox title="What is DBSCAN?" tone="teal">
          <Term label="DBSCAN" plain="Density-Based Spatial Clustering of Applications with Noise — an algorithm that groups data points that sit close together and marks loners as noise." />{" "}
          Imagine plotting every payment on a map: normal spending forms thick neighbourhoods, while fraudulent payments often stand alone. DBSCAN finds the neighbourhoods automatically and everything left outside them becomes an investigation lead — no hand-coded thresholds needed.
        </PlainBox>
      )}
    </div>
  );
}

function ParamCard({ label, value, plain, tone }: { label: string; value: string; plain: string; tone?: "alert" }) {
  return (
    <Card className={`fs-pop ${tone === "alert" ? "border-rose-500/30" : ""}`}>
      <CardContent className="py-4">
        <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">{label}</p>
        <p className={`mt-1 font-mono text-2xl font-bold ${tone === "alert" ? "text-rose-400" : "text-primary"}`}>{value}</p>
        <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{plain}</p>
      </CardContent>
    </Card>
  );
}

function NoiseRow({ id, vendor, amount, reason }: { id: string; vendor: string; amount: number; reason: string }) {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <button className="w-full rounded-lg border border-rose-500/25 bg-rose-500/[0.06] px-3 py-2 text-left transition-colors hover:bg-rose-500/[0.12]">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[12px] font-bold text-rose-300">{id}</span>
            <span className="font-mono text-[12px]">${amount.toLocaleString()}</span>
          </div>
          <p className="text-[12px] text-muted-foreground">{vendor} · {reason}</p>
        </button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="font-mono">{id} — {vendor}</DialogTitle>
          <DialogDescription>Flagged as DBSCAN noise (fits no behavioural cluster)</DialogDescription>
        </DialogHeader>
        <p className="text-sm leading-relaxed">{reason}</p>
      </DialogContent>
    </Dialog>
  );
}

function explainNoise(tx?: Transaction, point?: ClusterPoint): string {
  const amount = tx?.amount ?? point?.amount;
  const isWeekend = tx?.isWeekend ?? point?.isWeekend;
  const hourOfDay = tx?.hourOfDay ?? point?.hourOfDay;
  if (amount == null) return "Statistical outlier in the feature space.";
  if (amount >= 20_000) return "Amount is a severe outlier — far beyond any normal disbursement band for this ledger.";
  if (isWeekend || (typeof hourOfDay === "number" && hourOfDay >= 20)) {
    return "Approved outside business hours (weekend / late night), when oversight is minimal.";
  }
  if (amount >= 9_000 && amount < 10_000) return "Sits suspiciously just under the $10,000 approval threshold.";
  if (amount >= 12_000) return "Large-value consulting payment away from the routine band.";
  return "Isolated from all dense payment groups.";
}
