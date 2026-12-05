/**
 * Ledger upload safety limits — refuse oversized files entirely.
 * Never silently truncate: over-limit uploads fail with a clear message.
 */

/** Maximum upload size (CSV or XLSX) read into the browser. */
export const LEDGER_MAX_FILE_BYTES = 8 * 1024 * 1024; // 8 MiB

/** Maximum data rows (excluding header). Entire file is rejected if exceeded. */
export const LEDGER_MAX_DATA_ROWS = 25_000;

/** Yield to the event loop every N validated rows so the UI stays responsive. */
export const LEDGER_PARSE_YIELD_EVERY = 400;

/** Keep full `raw` snapshots only for the first N rejections (counts stay complete). */
export const LEDGER_REJECT_RAW_CAP = 250;

export function formatByteSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function fileSizeLimitMessage(fileBytes: number): string {
  return `File is too large (${formatByteSize(fileBytes)}). Maximum allowed size is ${formatByteSize(LEDGER_MAX_FILE_BYTES)}. Split the ledger or reduce columns, then upload again — records were not truncated.`;
}

export function rowCountLimitMessage(rowCount: number): string {
  return `Ledger has ${rowCount.toLocaleString()} data rows, which exceeds the maximum of ${LEDGER_MAX_DATA_ROWS.toLocaleString()}. The file was not partially imported. Split into smaller files and upload again.`;
}

export function checkLedgerFileSize(fileBytes: number): string | null {
  if (!Number.isFinite(fileBytes) || fileBytes < 0) return "Could not determine file size.";
  if (fileBytes === 0) return "File is empty.";
  if (fileBytes > LEDGER_MAX_FILE_BYTES) return fileSizeLimitMessage(fileBytes);
  return null;
}
