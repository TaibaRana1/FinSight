"use client";

/**
 * FinSight shared UI atoms — severity badges, plain-language boxes,
 * term tooltips, pop-out insight cards, the risk gauge and band bars.
 */

import { Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { HoverCard, HoverCardContent, HoverCardTrigger } from "@/components/ui/hover-card";
import { cn } from "@/lib/utils";
import type { Severity } from "@/lib/finsight/types";
import { motion } from "framer-motion";

/* ------------------------------ severity map ------------------------------ */

export const SEV_STYLE: Record<Severity, { bg: string; text: string; border: string; dot: string; label: string }> = {
  critical: { bg: "bg-rose-500/12", text: "text-rose-400", border: "border-rose-500/40", dot: "bg-rose-500", label: "Critical" },
  high: { bg: "bg-orange-500/12", text: "text-orange-400", border: "border-orange-500/40", dot: "bg-orange-500", label: "High" },
  medium: { bg: "bg-amber-400/12", text: "text-amber-300", border: "border-amber-400/40", dot: "bg-amber-400", label: "Medium" },
  low: { bg: "bg-teal-500/12", text: "text-teal-300", border: "border-teal-500/40", dot: "bg-teal-500", label: "Low" },
  info: { bg: "bg-slate-500/12", text: "text-slate-300", border: "border-slate-500/40", dot: "bg-slate-400", label: "Info" },
};

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const s = SEV_STYLE[severity];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide",
        s.bg, s.text, s.border, className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", s.dot)} />
      {s.label}
    </span>
  );
}

export function StatusChip({ tone, children, className }: { tone: "ok" | "warn" | "alert" | "muted" | "info"; children: React.ReactNode; className?: string }) {
  const map = {
    ok: "border-emerald-500/40 bg-emerald-500/10 text-emerald-400",
    warn: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    alert: "border-rose-500/40 bg-rose-500/10 text-rose-400",
    muted: "border-slate-500/40 bg-slate-500/10 text-slate-300",
    info: "border-teal-500/40 bg-teal-500/10 text-teal-300",
  } as const;
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium", map[tone], className)}>
      {children}
    </span>
  );
}

/* --------------------------- plain language box --------------------------- */

export function PlainBox({ title = "In plain English", children, tone = "teal", className }: {
  title?: string;
  children: React.ReactNode;
  tone?: "teal" | "rose" | "amber" | "emerald";
  className?: string;
}) {
  const map = {
    teal: "border-teal-500/35 bg-teal-500/[0.07]",
    rose: "border-rose-500/35 bg-rose-500/[0.07]",
    amber: "border-amber-500/35 bg-amber-500/[0.07]",
    emerald: "border-emerald-500/35 bg-emerald-500/[0.07]",
  } as const;
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className={cn("rounded-lg border px-3.5 py-2.5", map[tone], className)}
    >
      <p className="mb-1 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
        <Info className="h-3.5 w-3.5" /> {title}
      </p>
      <p className="text-sm leading-relaxed text-foreground/90">{children}</p>
    </motion.div>
  );
}

/* ------------------------------ term tooltip ------------------------------ */

export function Term({ label, plain }: { label: string; plain: string }) {
  return (
    <HoverCard openDelay={120} closeDelay={80}>
      <HoverCardTrigger asChild>
        <button
          type="button"
          className="inline-flex items-center gap-1 text-foreground underline decoration-dotted decoration-muted-foreground/60 underline-offset-4 transition-colors hover:text-primary"
          aria-label={`${label}: ${plain}`}
        >
          {label}
          <Info className="h-3 w-3 text-muted-foreground" />
        </button>
      </HoverCardTrigger>
      <HoverCardContent side="top" className="w-72 text-sm leading-relaxed">
        <span className="mb-1 block text-xs font-bold uppercase tracking-wider text-primary">{label}</span>
        {plain}
      </HoverCardContent>
    </HoverCard>
  );
}

/* ------------------------------ reg ref chip ------------------------------ */

export function RegChip({ code, body }: { code: string; body: string }) {
  return (
    <HoverCard openDelay={120}>
      <HoverCardTrigger asChild>
        <span className="inline-flex cursor-default items-center rounded-md border border-violet-500/35 bg-violet-500/10 px-2 py-0.5 text-[11px] font-semibold text-violet-300">
          {code}
        </span>
      </HoverCardTrigger>
      <HoverCardContent side="top" className="w-80 text-sm leading-relaxed">
        <span className="mb-1 block text-xs font-bold uppercase tracking-wider text-violet-300">{body}</span>
        {REG_DESCRIPTIONS[code] ?? "Referenced U.S. regulation."}
      </HoverCardContent>
    </HoverCard>
  );
}

export const REG_DESCRIPTIONS: Record<string, string> = {
  "SOX §302": "Officers must personally certify that financial reports do not contain material misstatements.",
  "SOX §404(a)-(b)": "Management and external auditors must assess internal controls over financial reporting (ICFR).",
  "SOX §802": "Criminal penalties — up to 20 years — for destroying or altering records to impede an official proceeding.",
  "SOX §906": "Knowing false certification: up to $1M fine / 10 years. Willful: up to $5M / 20 years.",
  "SOX §404 / ASC 850-10": "Internal-controls assessment plus related-party disclosure duties.",
  "SOX §404 / FinCEN 31 CFR 1020.320": "Control failure coupled with suspicious money-movement reporting duties.",
  "SEC Rule 10b-5": "Prohibits fraudulent or misleading statements in connection with buying or selling securities.",
  "SEC SAB 101/104": "SEC staff guidance: revenue must be realised or realizable and EARNED before it is booked.",
  "SEC Reg S-X 17 CFR 210": "Form and content rules for financial statements in SEC filings.",
  "SEC SAB 101 / GAAP ASC 606-10-55": "Revenue can only be booked when control of the goods truly transfers to the customer.",
  "GAAP ASC 606": "Revenue from Contracts with Customers — the five-step model.",
  "GAAP ASC 850": "Related-Party Disclosures — material insider-linked transactions must be disclosed.",
  "GAAP ASC 450": "Losses that are probable and estimable must be accrued.",
  "FinCEN 31 CFR 1020.320": "Suspicious Activity Reports must be filed for suspected money movement.",
  "ACFE Fraud Tree — Billing Schemes": "Taxonomy of billing fraud: shell companies, invoice splitting, duplicate billing.",
  "18 U.S.C. §1519": "Federal obstruction statute criminalising record destruction (amended by SOX §802).",
};

/* -------------------------------- risk gauge ------------------------------- */

export function RiskGauge({ score, band, bandColor }: { score: number; band: string; bandColor: string }) {
  const R = 92;
  const CX = 110;
  const CY = 105;
  const arc = (frac: number) => {
    // semicircle from 180deg to 0deg
    const a = Math.PI * (1 - Math.min(Math.max(frac, 0), 1));
    return `${CX + R * Math.cos(a)} ${CY - R * Math.sin(a)}`;
  };
  const needleA = Math.PI * (1 - Math.min(Math.max(score / 100, 0), 1));
  return (
    <div className="relative flex flex-col items-center">
      <svg viewBox="0 0 220 128" className="w-full max-w-[280px]">
        <path d={`M ${CX - R} ${CY} A ${R} ${R} 0 0 1 ${CX + R} ${CY}`} fill="none" stroke="oklch(1 0 0 / 8%)" strokeWidth="16" strokeLinecap="round" />
        <motion.path
          d={`M ${CX - R} ${CY} A ${R} ${R} 0 0 1 ${arc(1)}`}
          fill="none"
          stroke="url(#gaugeGrad)"
          strokeWidth="16"
          strokeLinecap="round"
          initial={{ strokeDasharray: "0 1000" }}
          animate={{ strokeDasharray: `${(score / 100) * Math.PI * R} 1000` }}
          transition={{ duration: 1.1, ease: "easeOut" }}
        />
        <defs>
          <linearGradient id="gaugeGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#10b981" />
            <stop offset="55%" stopColor="#f59e0b" />
            <stop offset="100%" stopColor={bandColor} />
          </linearGradient>
        </defs>
        <motion.line
          x1={CX} y1={CY}
          x2={CX + (R - 14) * Math.cos(needleA)}
          y2={CY - (R - 14) * Math.sin(needleA)}
          stroke={bandColor}
          strokeWidth="3"
          strokeLinecap="round"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.9, duration: 0.4 }}
        />
        <circle cx={CX} cy={CY} r="5" fill={bandColor} />
      </svg>
      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col items-center">
        <motion.span
          key={score}
          initial={{ opacity: 0, scale: 0.85 }}
          animate={{ opacity: 1, scale: 1 }}
          className="font-mono text-5xl font-bold tracking-tight"
          style={{ color: bandColor }}
        >
          {score.toFixed(1)}
        </motion.span>
        <span className="text-[11px] font-bold uppercase tracking-[0.2em] text-muted-foreground">/ 100 risk</span>
      </div>
      <div className="mt-1 flex w-full justify-between px-1 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
        <span>0 · Low</span>
        <span>100 · Critical</span>
      </div>
    </div>
  );
}

/* --------------------------- contribution bar ------------------------------ */

export function WeightBar({ label, weight, rawScore, contribution, detail, color }: {
  label: string;
  weight: number;
  rawScore: number;
  contribution: number;
  detail: string;
  color: string;
}) {
  return (
    <div className="rounded-lg border bg-card/60 p-3.5">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <span className="text-sm font-semibold">{label}</span>
        <span className="font-mono text-xs text-muted-foreground">weight {Math.round(weight * 100)}%</span>
      </div>
      <div className="mb-1.5 h-2.5 w-full overflow-hidden rounded-full bg-muted">
        <motion.div
          className="h-full rounded-full"
          style={{ backgroundColor: color }}
          initial={{ width: 0 }}
          animate={{ width: `${rawScore}%` }}
          transition={{ duration: 0.9, ease: "easeOut" }}
        />
      </div>
      <div className="flex items-baseline justify-between gap-2 text-xs">
        <span className="text-muted-foreground">sub-risk <span className="font-mono font-semibold text-foreground">{rawScore.toFixed(1)}</span></span>
        <span className="text-muted-foreground">contributes <span className="font-mono font-semibold" style={{ color }}>+{contribution.toFixed(1)}</span></span>
      </div>
      <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{detail}</p>
    </div>
  );
}

/* ------------------------------ section title ------------------------------ */

export function SectionTitle({ title, sub, right }: { title: string; sub?: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 className="text-lg font-bold tracking-tight">{title}</h2>
        {sub && <p className="mt-0.5 text-sm text-muted-foreground">{sub}</p>}
      </div>
      {right}
    </div>
  );
}
