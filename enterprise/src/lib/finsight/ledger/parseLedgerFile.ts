/**
 * Unified ledger file entrypoint — CSV or Excel → shared validation.
 * Applies size limits before reading; uses async parse with progress for UI.
 */

import { parseLedgerCsvAsync, type LedgerParseProgress, type LedgerParseResult } from "./csvImport";
import { parseLedgerXlsxAsync } from "./excelImport";
import { checkLedgerFileSize } from "./limits";

export type LedgerFileKind = "csv" | "xlsx" | "unknown";

export function detectLedgerFileKind(fileName: string, mimeType?: string): LedgerFileKind {
  const name = fileName.toLowerCase();
  if (name.endsWith(".xlsx")) return "xlsx";
  if (name.endsWith(".csv")) return "csv";
  const mime = (mimeType ?? "").toLowerCase();
  if (
    mime.includes("spreadsheetml") ||
    mime === "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" ||
    mime === "application/vnd.ms-excel"
  ) {
    return "xlsx";
  }
  if (mime.includes("csv") || mime === "text/plain" || mime === "text/csv") return "csv";
  return "unknown";
}

export type LedgerFileLike = {
  name: string;
  type?: string;
  size?: number;
  text: () => Promise<string>;
  arrayBuffer: () => Promise<ArrayBuffer>;
};

export type ParseLedgerFileOptions = {
  onProgress?: (p: LedgerParseProgress) => void;
  /** Cancel in-flight Excel worker / parse. */
  signal?: AbortSignal;
  /** Force SheetJS on the calling thread (Excel path). */
  forceMainThread?: boolean;
};

/**
 * Parse a user-uploaded ledger file. Validation is always parseLedgerTable
 * (via CSV or Excel adapters). Never invents rows or falls back to demo data.
 * Oversized files are refused before parsing — no silent truncation.
 */
export async function parseLedgerFile(
  file: LedgerFileLike,
  options?: ParseLedgerFileOptions
): Promise<LedgerParseResult> {
  const kind = detectLedgerFileKind(file.name, file.type);
  if (kind === "unknown") {
    return {
      ok: false,
      malformed: true,
      message: "Unsupported file type. Please upload a .csv or .xlsx ledger.",
      headers: [],
      totalRows: 0,
      valid: [],
      rejected: [],
      duplicateIds: [],
    };
  }

  if (typeof file.size === "number") {
    const sizeError = checkLedgerFileSize(file.size);
    if (sizeError) {
      return {
        ok: false,
        malformed: false,
        limitExceeded: true,
        message: sizeError,
        headers: [],
        totalRows: 0,
        valid: [],
        rejected: [],
        duplicateIds: [],
      };
    }
  }

  options?.onProgress?.({
    phase: "reading",
    processedRows: 0,
    totalRows: 0,
    validCount: 0,
    rejectedCount: 0,
    percent: 2,
  });

  if (kind === "xlsx") {
    const buf = await file.arrayBuffer();
    // Defense in depth if size was unavailable pre-read
    const sizeError = checkLedgerFileSize(buf.byteLength);
    if (sizeError) {
      return {
        ok: false,
        malformed: false,
        limitExceeded: true,
        message: sizeError,
        headers: [],
        totalRows: 0,
        valid: [],
        rejected: [],
        duplicateIds: [],
      };
    }
    return parseLedgerXlsxAsync(buf, {
      onProgress: options?.onProgress,
      signal: options?.signal,
      forceMainThread: options?.forceMainThread,
    });
  }

  const text = await file.text();
  // Avoid a full TextEncoder re-copy when File.size already passed the limit check.
  // Re-measure only when size was unknown (defense for unusual readers / UTF-16 inflation).
  if (typeof file.size !== "number" && typeof TextEncoder !== "undefined") {
    const bytes = new TextEncoder().encode(text).byteLength;
    const sizeError = checkLedgerFileSize(bytes);
    if (sizeError) {
      return {
        ok: false,
        malformed: false,
        limitExceeded: true,
        message: sizeError,
        headers: [],
        totalRows: 0,
        valid: [],
        rejected: [],
        duplicateIds: [],
      };
    }
  }

  return parseLedgerCsvAsync(text, { onProgress: options?.onProgress });
}
