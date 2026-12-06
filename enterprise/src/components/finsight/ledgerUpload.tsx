"use client";

/**
 * Ledger upload panel — CSV or Excel (.xlsx) → shared validation → ledger analysis.
 * Large files parse asynchronously with progress; oversize uploads are refused (not truncated).
 */

import { useMemo, useRef, useState } from "react";
import { FileUp, Trash2, Download, AlertTriangle, CheckCircle2, FileSpreadsheet, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ScrollArea } from "@/components/ui/scroll-area";
import { StatusChip } from "./shared";
import {
  LEDGER_CSV_TEMPLATE,
  LEDGER_UPLOAD_REQUIRED_MESSAGE,
  type LedgerParseProgress,
  type LedgerParseResult,
} from "@/lib/finsight/ledger/csvImport";
import { LEDGER_MAX_DATA_ROWS, LEDGER_MAX_FILE_BYTES, formatByteSize } from "@/lib/finsight/ledger/limits";
import { parseLedgerFile } from "@/lib/finsight/ledger/parseLedgerFile";
import type { Transaction } from "@/lib/finsight/types";

export type LedgerUploadState = {
  fileName: string;
  parse: LedgerParseResult;
  fileBytes?: number;
};

export function LedgerUploadPanel({
  upload,
  onUpload,
  onClear,
  onAnalyze,
  running,
  canAnalyze,
}: {
  upload: LedgerUploadState | null;
  onUpload: (state: LedgerUploadState) => void;
  onClear: () => void;
  onAnalyze: () => void;
  running: boolean;
  canAnalyze: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const parseAbortRef = useRef<AbortController | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [parsing, setParsing] = useState(false);
  const [progress, setProgress] = useState<LedgerParseProgress | null>(null);

  const handleFile = async (file: File | null) => {
    setLocalError(null);
    setProgress(null);
    if (!file) return;
    // Cancel any in-flight Excel worker / parse before starting a new one.
    parseAbortRef.current?.abort();
    const ac = new AbortController();
    parseAbortRef.current = ac;
    setParsing(true);
    try {
      const parse = await parseLedgerFile(file, {
        signal: ac.signal,
        // Throttle React updates: avoid re-render storms every yield on large files.
        onProgress: (p) =>
          setProgress((prev) => {
            if (
              prev &&
              prev.phase === p.phase &&
              p.phase !== "done" &&
              Math.abs((prev.percent ?? 0) - (p.percent ?? 0)) < 2
            ) {
              return prev;
            }
            return { ...p };
          }),
      });
      if (ac.signal.aborted) return;
      onUpload({ fileName: file.name, parse, fileBytes: file.size });
      if (parse.malformed || parse.limitExceeded) {
        setLocalError(parse.message ?? "Ledger file rejected.");
      } else if (!parse.ok) {
        setLocalError(parse.message ?? "No valid transactions found.");
      }
    } catch (e) {
      if (ac.signal.aborted || (e instanceof Error && e.name === "AbortError")) return;
      setLocalError(e instanceof Error ? e.message : "Failed to read file.");
    } finally {
      if (parseAbortRef.current === ac) parseAbortRef.current = null;
      setParsing(false);
      setProgress(null);
    }
  };

  const handleClear = () => {
    parseAbortRef.current?.abort();
    parseAbortRef.current = null;
    setParsing(false);
    setProgress(null);
    setLocalError(null);
    onClear();
  };

  const downloadTemplate = () => {
    const blob = new Blob([LEDGER_CSV_TEMPLATE], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "finsight-ledger-template.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  // Preview without copying the full valid array on every render beyond slice
  const preview: Transaction[] = useMemo(
    () => upload?.parse.valid.slice(0, 8) ?? [],
    [upload?.parse.valid]
  );
  const validCount = upload?.parse.valid.length ?? 0;
  const rejectedCount = upload?.parse.rejected.length ?? 0;
  const totalRows = upload?.parse.totalRows ?? 0;

  return (
    <Card className="fs-pop border-teal-500/25">
      <CardContent className="space-y-4 pt-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold tracking-tight">Ledger upload (CSV / Excel)</p>
            <p className="mt-1 max-w-2xl text-xs leading-relaxed text-muted-foreground">
              Upload a <span className="font-mono">.csv</span> or <span className="font-mono">.xlsx</span> disbursement
              ledger. Required columns: <span className="font-mono">id</span>,{" "}
              <span className="font-mono">vendorId</span>, <span className="font-mono">amount</span>. Limits:{" "}
              {formatByteSize(LEDGER_MAX_FILE_BYTES)} / {LEDGER_MAX_DATA_ROWS.toLocaleString()} rows (oversize files are
              refused entirely — never truncated). Demo transactions are never substituted. Analysis is{" "}
              <strong>ephemeral (in-session)</strong> by default; encrypted DB persistence runs only when{" "}
              <span className="font-mono">sessionStorage finsight.ledger.apiToken</span> is set after company
              provisioning — failures never claim a successful save.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={downloadTemplate} disabled={parsing}>
              <Download className="h-3.5 w-3.5" /> CSV template
            </Button>
            <Button
              type="button"
              size="sm"
              className="gap-1.5"
              onClick={() => inputRef.current?.click()}
              disabled={running || parsing}
            >
              {parsing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileUp className="h-3.5 w-3.5" />}
              {parsing ? "Parsing…" : "Choose file"}
            </Button>
            <input
              ref={inputRef}
              type="file"
              accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              className="hidden"
              aria-label="Upload ledger CSV or Excel"
              disabled={parsing || running}
              onChange={(e) => {
                const f = e.target.files?.[0] ?? null;
                void handleFile(f);
                e.target.value = "";
              }}
            />
          </div>
        </div>

        {parsing && (
          <div className="space-y-2 rounded-lg border border-teal-500/30 bg-teal-500/5 px-3 py-3">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="flex items-center gap-1.5 font-medium text-teal-300">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                {progress?.phase === "reading"
                  ? "Reading file…"
                  : progress?.phase === "parsing"
                    ? "Parsing spreadsheet…"
                    : progress?.phase === "validating"
                      ? `Validating rows (${progress.processedRows.toLocaleString()} / ${progress.totalRows.toLocaleString()})…`
                      : "Processing ledger…"}
              </span>
              <span className="font-mono text-muted-foreground">{progress?.percent ?? 0}%</span>
            </div>
            <Progress value={progress?.percent ?? 8} />
            {progress && progress.totalRows > 0 && (
              <p className="text-[11px] text-muted-foreground">
                {progress.validCount.toLocaleString()} valid · {progress.rejectedCount.toLocaleString()} rejected so far
              </p>
            )}
          </div>
        )}

        {!upload && !parsing && (
          <div className="flex items-start gap-2 rounded-lg border border-dashed border-border/80 bg-muted/20 px-3 py-3 text-xs text-muted-foreground">
            <FileSpreadsheet className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
            <p>{LEDGER_UPLOAD_REQUIRED_MESSAGE} Demo transactions are not used while the pipeline is idle.</p>
          </div>
        )}

        {upload && !parsing && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip tone="info">
                <FileSpreadsheet className="h-3 w-3" /> {upload.fileName}
              </StatusChip>
              {typeof upload.fileBytes === "number" && (
                <StatusChip tone="muted">{formatByteSize(upload.fileBytes)}</StatusChip>
              )}
              <StatusChip tone="muted">{totalRows.toLocaleString()} row{totalRows === 1 ? "" : "s"} read</StatusChip>
              <StatusChip tone={validCount ? "ok" : "alert"}>
                <CheckCircle2 className="h-3 w-3" /> {validCount.toLocaleString()} valid
              </StatusChip>
              <StatusChip tone={rejectedCount ? "warn" : "muted"}>
                <AlertTriangle className="h-3 w-3" /> {rejectedCount.toLocaleString()} rejected
              </StatusChip>
              {typeof upload.parse.parseMs === "number" && (
                <StatusChip tone="muted">{upload.parse.parseMs} ms</StatusChip>
              )}
              {upload.parse.duplicateIds.length > 0 && (
                <Badge variant="outline" className="font-mono text-[10px]">
                  {upload.parse.duplicateIds.length} duplicate id{upload.parse.duplicateIds.length === 1 ? "" : "s"} (first kept)
                </Badge>
              )}
              <Button type="button" variant="ghost" size="sm" className="ml-auto gap-1.5 text-xs" onClick={handleClear} disabled={running}>
                <Trash2 className="h-3.5 w-3.5" /> Clear
              </Button>
            </div>

            {(localError || upload.parse.message) && !upload.parse.ok && (
              <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                {localError ?? upload.parse.message}
              </p>
            )}

            {preview.length > 0 && (
              <div>
                <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                  Preview (first {preview.length} of {validCount.toLocaleString()})
                </p>
                <ScrollArea className="h-[180px] rounded-lg border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="font-mono text-[10px]">id</TableHead>
                        <TableHead className="font-mono text-[10px]">vendorId</TableHead>
                        <TableHead className="text-[10px]">vendor</TableHead>
                        <TableHead className="font-mono text-[10px]">amount</TableHead>
                        <TableHead className="text-[10px]">date</TableHead>
                        <TableHead className="text-[10px]">approver</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {preview.map((t) => (
                        <TableRow key={t.id}>
                          <TableCell className="font-mono text-[11px]">{t.id}</TableCell>
                          <TableCell className="font-mono text-[11px]">{t.vendorId}</TableCell>
                          <TableCell className="text-[11px]">{t.vendorName}</TableCell>
                          <TableCell className="font-mono text-[11px]">${t.amount.toLocaleString()}</TableCell>
                          <TableCell className="text-[11px] text-muted-foreground">{t.date || "—"}</TableCell>
                          <TableCell className="text-[11px] text-muted-foreground">{t.approver || "—"}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </ScrollArea>
              </div>
            )}

            {upload.parse.rejected.length > 0 && (
              <details className="rounded-lg border bg-muted/15 px-3 py-2 text-xs">
                <summary className="cursor-pointer font-medium text-muted-foreground">
                  Rejection details ({upload.parse.rejected.length.toLocaleString()} total — showing sample)
                </summary>
                <ul className="mt-2 max-h-36 space-y-1 overflow-y-auto font-mono text-[10px] text-muted-foreground">
                  {upload.parse.rejected.slice(0, 40).map((r, i) => (
                    <li key={`${r.rowNumber}-${i}`}>
                      row {r.rowNumber}: {r.reason} — {r.message}
                    </li>
                  ))}
                  {upload.parse.rejected.length > 40 && (
                    <li>… {upload.parse.rejected.length - 40} more (all counted; display sample only)</li>
                  )}
                </ul>
              </details>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                className="gap-1.5 font-semibold"
                disabled={!canAnalyze || running || parsing || validCount === 0}
                onClick={onAnalyze}
              >
                Analyze uploaded ledger ({validCount.toLocaleString()})
              </Button>
              {validCount === 0 && (
                <p className="text-xs text-muted-foreground">Upload at least one valid transaction to run Ledger analysis.</p>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
