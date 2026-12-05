"use client";

/**
 * Claims tab — Demo: Systems Limited claim verification.
 * Ledger: unavailable state (no SYS claims attached to an upload).
 */

import { BadgeCheck, CircleX, CircleHelp, Database, FileText } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { AnalysisResult } from "@/lib/finsight/types";
import { SYS_FORMULAS, SYS_FACTS, SYS_INTEGRITY } from "@/lib/finsight/data/sys";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

const STATUS_STYLE = {
  Supported: "text-emerald-400 bg-emerald-500/10 border-emerald-500/40",
  Contradicted: "text-rose-400 bg-rose-500/10 border-rose-500/40",
  Unverifiable: "text-amber-300 bg-amber-500/10 border-amber-500/40",
} as const;

export function ClaimsTab({ analysis, plainMode }: { analysis: AnalysisResult; plainMode: boolean }) {
  const cv = analysis.claimVerification;

  if (!cv.available) {
    return (
      <div className="space-y-6">
        <Card className="fs-pop">
          <CardContent className="space-y-3 py-8 text-center">
            <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              Report trust score
            </p>
            <p className="font-mono text-5xl font-bold text-muted-foreground">—</p>
            <p className="mx-auto max-w-xl text-sm text-muted-foreground">
              {cv.unavailableReason ??
                "Not available — financial statements / report claims were not provided for this uploaded ledger."}
            </p>
            <div className="flex justify-center gap-2 pt-2">
              <StatusChip tone="muted">0 claims</StatusChip>
              <StatusChip tone="muted">Systems Limited demo claims not applied</StatusChip>
            </div>
          </CardContent>
        </Card>
        <PlainBox title="Why claim verification is unavailable" tone="amber">
          Claim verification matches management-report assertions to audited financial-statement
          evidence. An uploaded payment ledger does not include those report claims, so FinSight
          does not display Systems Limited&apos;s trust score or claim register for this run.
        </PlainBox>
        {plainMode && (
          <PlainBox title="What would unlock this tab?" tone="teal">
            Provide financial statements and an explicit claim register for the uploaded entity.
            Until then, trust scoring stays in a not-provided state rather than borrowing demo
            company data.
          </PlainBox>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <Card className="fs-pop relative overflow-hidden">
          <CardContent className="pt-6 text-center">
            <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              Report trust score
            </p>
            <p className="mt-2 font-mono text-6xl font-bold text-emerald-400">{cv.trustScore}%</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {cv.supported}/{cv.totalClaims} claims verified against primary evidence
            </p>
            <div className="mt-4 flex justify-center gap-2">
              <StatusChip tone="ok">
                <BadgeCheck className="h-3 w-3" /> {cv.supported} supported
              </StatusChip>
              <StatusChip tone="alert">
                <CircleX className="h-3 w-3" /> {cv.contradicted}
              </StatusChip>
              <StatusChip tone="warn">
                <CircleHelp className="h-3 w-3" /> {cv.unverifiable}
              </StatusChip>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-3">
          <SectionTitle
            title="Demo — Systems Limited FY2025 headline metrics"
            sub={
              <>
                Pre-verified demo claim register (iteration-3): each claim was matched to a
                page-referenced evidence record in the Systems Limited corpus. Not live PDF OCR.
              </>
            }
          />
          <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-5">
            {cv.headline.map((h) => (
              <Card key={h.label} className="fs-pop">
                <CardContent className="py-3.5">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    {h.label}
                  </p>
                  <p className="mt-1 font-mono text-xl font-bold text-primary">{h.value}</p>
                  {plainMode && (
                    <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">
                      {h.plain}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Card className="fs-pop">
              <CardContent className="py-3.5">
                <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  <Database className="h-3.5 w-3.5" /> Data lineage (previous iteration)
                </p>
                <p className="mt-2 text-[13px] leading-relaxed text-foreground/85">
                  {SYS_INTEGRITY.restatement.decision} AR2024 original vs AR2025 restated: delta of{" "}
                  {SYS_INTEGRITY.restatement.delta.toLocaleString()} PKR on CostOfRevenue/GrossProfit
                  was accepted as a documented restatement, not a discrepancy.
                </p>
              </CardContent>
            </Card>
            <Card className="fs-pop">
              <CardContent className="py-3.5">
                <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  <FileText className="h-3.5 w-3.5" /> Source integrity checks
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <StatusChip tone="ok">GrossProfit = Revenue − COGS ✓</StatusChip>
                  <StatusChip tone="ok">Assets = Equity + Liabilities ✓</StatusChip>
                  <StatusChip tone="ok">AR2024 cross-check ✓</StatusChip>
                </div>
              </CardContent>
            </Card>
          </div>
          {plainMode && (
            <PlainBox title="What is this tab?" tone="teal">
              Before hunting fraud, the system checks whether the company&apos;s own report tells the
              truth. It reads 13 factual claims (revenue, margins, ratios…), finds the exact figure
              in the audited annual report — including the page number — and compares. A{" "}
              <Term
                label="trust score"
                plain="The share of report statements that match the audited source documents exactly."
              />{" "}
              of 100% means every claim checked out.
            </PlainBox>
          )}
        </div>
      </div>

      <div>
        <SectionTitle
          title="Claim register"
          sub="All 13 claims with verified values, evidence IDs and PDF page references"
        />
        <Card className="fs-pop overflow-hidden">
          <CardContent className="p-0">
            <ScrollArea className="max-h-[460px]">
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead className="w-[64px]">ID</TableHead>
                    <TableHead>Metric</TableHead>
                    <TableHead className="text-right">Claimed</TableHead>
                    <TableHead className="text-right">Verified</TableHead>
                    <TableHead>Period</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="w-[190px]">Evidence</TableHead>
                    <TableHead className="text-right">Page</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {cv.claims.map((c) => (
                    <TableRow key={c.claimId}>
                      <TableCell className="font-mono text-xs text-muted-foreground">
                        {c.claimId}
                      </TableCell>
                      <TableCell className="text-[13px] font-medium">{c.metric}</TableCell>
                      <TableCell className="text-right font-mono text-[13px]">
                        {c.claimedValue}
                      </TableCell>
                      <TableCell className="text-right font-mono text-[13px] text-muted-foreground">
                        {c.verifiedValue}
                      </TableCell>
                      <TableCell className="text-[13px]">{c.period}</TableCell>
                      <TableCell>
                        <span
                          className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${STATUS_STYLE[c.status]}`}
                        >
                          {c.status}
                        </span>
                      </TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">
                        {c.evidenceId}
                      </TableCell>
                      <TableCell className="text-right font-mono text-[13px] text-muted-foreground">
                        {c.pdfPage}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </ScrollArea>
          </CardContent>
        </Card>
        <p className="mt-2 text-[11px] text-muted-foreground">
          Source: Systems Limited Annual Report 2025 (consolidated, PKR) · statement pages 198–199 ·{" "}
          {SYS_FACTS.length} evidence records underpin the register.
        </p>
      </div>

      <div>
        <SectionTitle
          title="Computation transparency"
          sub="Exact formulas used by the metrics engine — no black boxes"
        />
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(SYS_FORMULAS).map(([k, f]) => (
            <div key={k} className="rounded-lg border bg-card/60 px-3 py-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                {k}
              </p>
              <p className="mt-0.5 font-mono text-[12px] text-foreground/85">{f}</p>
            </div>
          ))}
        </div>
        {plainMode && (
          <PlainBox tone="teal" className="mt-3">
            These formulas are deliberately visible. An auditor can reproduce every number in the
            trust score with a calculator — that is what makes the verification auditable rather
            than magical.
          </PlainBox>
        )}
      </div>
    </div>
  );
}
