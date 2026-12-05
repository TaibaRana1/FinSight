/**
 * Ledger Excel (.xlsx) import — SheetJS extract (optionally off-thread) →
 * shared parseLedgerTable validation (same rules as CSV).
 *
 * Honesty: only when extract mode === "worker" did XLSX.read / sheet_to_json
 * run outside the main/UI thread. The "async" name alone does not imply that.
 */

import * as XLSX from "xlsx";
import { LEDGER_MAX_DATA_ROWS, rowCountLimitMessage } from "./limits";
import { extractLedgerSheetTable } from "./excelSheetExtract";
import {
  extractLedgerSheetTableAsync,
  type ExcelSheetExtractMode,
} from "./excelSheetWorkerHost";
import {
  parseLedgerTable,
  parseLedgerTableAsync,
  type LedgerParseProgress,
  type LedgerParseResult,
} from "./parseLedgerTable";

export type { ExcelSheetExtractMode };

function refuseRowLimit(rowCount: number, headers: string[]): LedgerParseResult {
  return {
    ok: false,
    malformed: false,
    limitExceeded: true,
    message: rowCountLimitMessage(rowCount),
    headers,
    totalRows: rowCount,
    valid: [],
    rejected: [],
    duplicateIds: [],
  };
}

function finishValidated(mode: ExcelSheetExtractMode, validated: LedgerParseResult): LedgerParseResult {
  return { ...validated, sheetExtractMode: mode };
}

/**
 * Parse an .xlsx buffer synchronously on the calling thread (SheetJS blocks).
 */
export function parseLedgerXlsx(data: ArrayBuffer | Uint8Array | Buffer): LedgerParseResult {
  const extracted = extractLedgerSheetTable(data);
  if (!extracted.ok) {
    return {
      ok: false,
      malformed: extracted.malformed,
      message: extracted.message,
      headers: extracted.headers,
      totalRows: extracted.rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      sheetExtractMode: "main",
    };
  }

  const { headers, rows } = extracted;
  if (rows.length > LEDGER_MAX_DATA_ROWS) {
    return { ...refuseRowLimit(rows.length, headers), sheetExtractMode: "main" };
  }

  return finishValidated(
    "main",
    parseLedgerTable(headers, rows, {
      emptyDataMessage: "Excel sheet has a header but no data rows.",
    })
  );
}

export type ParseLedgerXlsxAsyncOptions = {
  onProgress?: (p: LedgerParseProgress) => void;
  signal?: AbortSignal;
  /** Force SheetJS on the calling thread (skips Worker). */
  forceMainThread?: boolean;
};

/**
 * Parse .xlsx with progress. SheetJS extract prefers a Worker / worker_threads;
 * validation still uses shared parseLedgerTableAsync on this thread.
 * Inspect `result.sheetExtractMode` — only `"worker"` means SheetJS ran off-thread.
 */
export async function parseLedgerXlsxAsync(
  data: ArrayBuffer | Uint8Array | Buffer,
  options?: ParseLedgerXlsxAsyncOptions
): Promise<LedgerParseResult> {
  const extracted = await extractLedgerSheetTableAsync(data, {
    onProgress: options?.onProgress,
    signal: options?.signal,
    forceMainThread: options?.forceMainThread,
  });

  if (!extracted.ok) {
    return {
      ok: false,
      malformed: extracted.malformed,
      message: extracted.message,
      headers: extracted.headers,
      totalRows: extracted.rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      sheetExtractMode: extracted.mode,
    };
  }

  const { headers, rows, mode } = extracted;
  if (rows.length > LEDGER_MAX_DATA_ROWS) {
    return { ...refuseRowLimit(rows.length, headers), sheetExtractMode: mode };
  }

  const validated = await parseLedgerTableAsync(headers, rows, {
    emptyDataMessage: "Excel sheet has a header but no data rows.",
    onProgress: options?.onProgress,
  });
  return finishValidated(mode, validated);
}

/** Build a minimal .xlsx buffer for tests (first sheet, AOA). */
export function buildLedgerXlsxBuffer(aoa: unknown[][]): Uint8Array {
  const sheet = XLSX.utils.aoa_to_sheet(aoa);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, sheet, "Ledger");
  const out = XLSX.write(wb, { type: "array", bookType: "xlsx" }) as ArrayBuffer | Uint8Array | number[];
  if (out instanceof Uint8Array) return out;
  if (out instanceof ArrayBuffer) return new Uint8Array(out);
  return Uint8Array.from(out as number[]);
}
