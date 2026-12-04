"use client";

/**
 * Ratio monitor tab — liquidity / turnover / revenue-quality / leverage ratios
 * plotted against industry reference bands with plain-language explanations.
 */

import { motion } from "framer-motion";
import { ArrowDownRight, ArrowUpRight, CheckCircle2, Gauge } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { RatioResult } from "@/lib/finsight/types";
import { SECTOR_LABEL } from "@/lib/finsight/data/benchmarks";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

const CATEGORY_LABEL: Record<string, string> = {
  liquidity: "Liquidity — can bills be paid?",
  leverage: "Leverage — pressure from debt",
  profitability: "Profitability — what is kept per dollar",
  revenue_quality: "Revenue quality — is growth real?",
  turnover: "Turnover & ledger hygiene — efficiency",
};

export function RatiosTab({ ratios, plainMode }: { ratios: RatioResult; plainMode: boolean }) {
  const categories = [...new Set(ratios.metrics.map((m) => m.category))];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="fs-pop">
          <CardContent className="py-4 text-center">
            <p className="font-mono text-3xl font-bold text-primary">{ratios.metrics.length}</p>
            <p className="mt-1 text-xs text-muted-foreground">ratios monitored</p>
          </CardContent>
        </Card>
        <Card className="fs-pop">
          <CardContent className="py-4 text-center">
            <p className="font-mono text-3xl font-bold text-amber-400">{ratios.metrics.filter((m) => m.status === "deviation").length}</p>
            <p className="mt-1 text-xs text-muted-foreground">outside reference band</p>
          </CardContent>
        </Card>
        <Card className="fs-pop">
          <CardContent className="py-4 text-center">
            <p className="font-mono text-3xl font-bold">{(ratios.avgDeviation * 100).toFixed(1)}%</p>
            <p className="mt-1 text-xs text-muted-foreground">average normalised deviation (feeds 10% of the risk score)</p>
          </CardContent>
        </Card>
      </div>

      <PlainBox title="Benchmark source" tone="teal">
        {SECTOR_LABEL}. Every metric below shows the company's value, the sector reference band, and what the number means in everyday language.
      </PlainBox>

      {categories.map((cat) => (
        <div key={cat}>
          <SectionTitle title={CATEGORY_LABEL[cat]} />
          <div className="space-y-3">
            {ratios.metrics.filter((m) => m.category === cat).map((m, i) => (
              <motion.div key={m.key} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}>
                <RatioBandRow metric={m} plainMode={plainMode} />
              </motion.div>
            ))}
          </div>
        </div>
      ))}

      {plainMode && (
        <PlainBox title="How to read the bands" tone="teal">
          The grey band on each row is the range where companies in this industry normally sit. The teal tick is the sector midpoint; the bright marker is this company. A marker inside the band is normal. A marker hanging outside — especially on the ledger-hygiene rows at the bottom — is exactly the kind of quiet distortion fraud leaves behind.
        </PlainBox>
      )}
    </div>
  );
}

function RatioBandRow({ metric, plainMode }: { metric: RatioMetricLite; plainMode: boolean }) {
  const lo = metric.lowOk ?? 0;
  const hi = metric.highOk ?? metric.benchmark * 2;
  // chart domain with padding
  const spanLo = Math.min(lo, metric.value, metric.benchmark) * 0.9 || 0;
  const spanHi = Math.max(hi, metric.value, metric.benchmark) * 1.08 || 1;
  const pct = (v: number) => ((v - spanLo) / (spanHi - spanLo)) * 100;
  const statusTone = metric.status === "normal" ? "ok" : metric.status === "watch" ? "warn" : "alert";

  return (
    <Card className={`fs-pop ${metric.status === "deviation" ? "border-rose-500/30" : metric.status === "watch" ? "border-amber-500/25" : ""}`}>
      <CardContent className="py-4">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold">{metric.name}</span>
          <Badge variant="outline" className="font-mono text-[10px] text-muted-foreground">{metric.formula}</Badge>
          <span className="ml-auto flex items-center gap-2">
            <span className="font-mono text-lg font-bold" style={{ color: metric.status === "normal" ? "#34d399" : metric.status === "watch" ? "#fbbf24" : "#f43f5e" }}>
              {metric.unit === "%" ? `${metric.value.toFixed(2)}%` : metric.unit === "x" ? `${metric.value.toFixed(2)}x` : `${(metric.value * 100).toFixed(1)}%`}
            </span>
            <StatusChip tone={statusTone as "ok" | "warn" | "alert"}>
              {metric.status === "normal" ? <CheckCircle2 className="h-3 w-3" /> : metric.direction === "above" ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              {metric.status === "normal" ? "within band" : `${metric.direction} band`}
            </StatusChip>
          </span>
        </div>

        {/* band visualization */}
        <div className="relative mb-1 h-9 w-full overflow-hidden rounded-lg bg-muted/40">
          {/* reference band */}
          <div
            className="absolute inset-y-1.5 rounded-md border border-teal-500/35 bg-teal-500/12"
            style={{ left: `${pct(lo)}%`, width: `${Math.max(pct(hi) - pct(lo), 1)}%` }}
          />
          {/* benchmark tick */}
          <div className="absolute inset-y-0 w-0.5 bg-teal-400/80" style={{ left: `${pct(metric.benchmark)}%` }} />
          {/* value marker */}
          <motion.div
            className="absolute top-1/2 -translate-y-1/2"
            style={{ left: `${Math.min(Math.max(pct(metric.value), 1), 99)}%` }}
            initial={{ scale: 0, x: "-50%" }}
            animate={{ scale: 1, x: "-50%" }}
            transition={{ type: "spring", stiffness: 200, damping: 18 }}
          >
            <span className={`flex h-6 w-6 items-center justify-center rounded-full border-2 text-[9px] font-bold shadow-lg ${metric.status === "normal" ? "border-emerald-300 bg-emerald-500 text-white" : metric.status === "watch" ? "border-amber-200 bg-amber-500 text-black" : "border-rose-200 bg-rose-500 text-white"}`}>
              <Gauge className="h-3 w-3" />
            </span>
          </motion.div>
        </div>
        <div className="flex justify-between text-[10px] text-muted-foreground">
          <span className="font-mono">band {metric.unit === "ratio" ? `${(lo * 100).toFixed(1)}–${(hi * 100).toFixed(1)}%` : `${lo}–${hi}${metric.unit}`}</span>
          <span className="font-mono">sector benchmark {metric.unit === "%" ? `${metric.benchmark}%` : metric.unit === "x" ? `${metric.benchmark}x` : `${(metric.benchmark * 100).toFixed(1)}%`}</span>
        </div>

        {plainMode && <p className="mt-2 text-[13px] leading-relaxed text-foreground/85">{metric.plain}</p>}
      </CardContent>
    </Card>
  );
}

type RatioMetricLite = RatioResult["metrics"][number];

/* keep the Term import used for tree-shaking safety */
void Term;
