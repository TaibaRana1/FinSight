/** Shown when Ledger mode has no valid uploaded rows (UI + API). */
export const LEDGER_UPLOAD_REQUIRED_MESSAGE =
  "Please upload a valid ledger CSV or Excel (.xlsx) file to begin analysis.";

/**
 * Ledger CSV import — parse text into a table, then validate via shared rules.
 */

import {
  LEDGER_MAX_DATA_ROWS,
  LEDGER_PARSE_YIELD_EVERY,
  rowCountLimitMessage,
} from "./limits";
import {
  parseLedgerTable,
  parseLedgerTableAsync,
  type LedgerParseProgress,
  type LedgerParseResult,
} from "./parseLedgerTable";
import { yieldToMain } from "./yieldToMain";

export type {
  LedgerParseResult,
  LedgerReject,
  LedgerRejectReason,
  LedgerParseProgress,
} from "./parseLedgerTable";

export type CsvTable = { headers: string[]; rows: string[][] };

/** RFC4180-ish single-record splitter (quoted commas / escaped quotes). */
export function splitCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (inQuotes) {
      if (ch === '"') {
        if (line[i + 1] === '"') {
          cur += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        cur += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      out.push(cur);
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur);
  return out.map((c) => c.trim());
}

function isBlankRecord(fields: string[]): boolean {
  for (let i = 0; i < fields.length; i++) {
    if (fields[i]) return false;
  }
  return true;
}

export type CsvRecordScanEvent = {
  /** 0-based record index in file order (header is 0 when present). */
  index: number;
  fields: string[];
  /** Character index just after the record terminator (or EOF). */
  charIndex: number;
  textLength: number;
};

/**
 * Incremental CSV record scanner (generator).
 * - No `text.split("\n")` intermediate line array
 * - No full-string CRLF normalization copy
 * - Record separators only outside quotes (multiline quoted fields preserved)
 * - Supports commas in quotes, `""` escapes, LF and CRLF
 * - Unquoted fields use `slice` (no per-char string copies); quoted fields build only when needed
 * - Skips leading blank records; callers should trim trailing blank data rows
 */
export function* iterateCsvRecords(text: string): Generator<CsvRecordScanEvent> {
  const len = text.length;
  let i = text.charCodeAt(0) === 0xfeff ? 1 : 0;

  let fields: string[] = [];
  /** Start index of the current unquoted field slice (inclusive). */
  let fieldStart = i;
  /** Built content for quoted / escaped fields; null while using pure slices. */
  let built: string | null = null;
  let inQuotes = false;
  let sawContent = false;
  let index = 0;

  const flushField = () => {
    if (built !== null) {
      fields.push(built.trim());
      built = null;
    } else {
      fields.push(text.slice(fieldStart, i).trim());
    }
    fieldStart = i;
  };

  const takeRecord = (): string[] | null => {
    flushField();
    const record = fields;
    fields = [];
    if (!sawContent && isBlankRecord(record)) {
      return null;
    }
    sawContent = true;
    return record;
  };

  while (i < len) {
    const ch = text[i];

    if (inQuotes) {
      if (ch === '"') {
        if (i + 1 < len && text[i + 1] === '"') {
          built = (built ?? "") + '"';
          i += 2;
          continue;
        }
        inQuotes = false;
        i += 1;
        continue;
      }
      built = (built ?? "") + ch;
      i += 1;
      continue;
    }

    if (ch === '"') {
      // Enter quotes: keep any unquoted prefix already scanned in this field.
      if (built === null) {
        built = i > fieldStart ? text.slice(fieldStart, i) : "";
      }
      inQuotes = true;
      i += 1;
      continue;
    }

    if (ch === ",") {
      flushField();
      i += 1;
      fieldStart = i;
      continue;
    }

    if (ch === "\r" || ch === "\n") {
      const record = takeRecord();
      i += ch === "\r" && i + 1 < len && text[i + 1] === "\n" ? 2 : 1;
      fieldStart = i;
      if (record) {
        yield { index, fields: record, charIndex: i, textLength: len };
        index += 1;
      }
      continue;
    }

    i += 1;
  }

  if (i > fieldStart || built !== null || fields.length > 0 || inQuotes) {
    const record = takeRecord();
    if (record) {
      yield { index, fields: record, charIndex: i, textLength: len };
    }
  }
}

function recordsToTable(events: Iterable<CsvRecordScanEvent>): CsvTable {
  let headers: string[] | null = null;
  const rows: string[][] = [];

  for (const ev of events) {
    if (headers === null) {
      headers = ev.fields;
      continue;
    }
    rows.push(ev.fields);
  }

  while (rows.length > 0 && isBlankRecord(rows[rows.length - 1])) {
    rows.pop();
  }

  if (headers === null) {
    return { headers: [], rows: [] };
  }
  return { headers, rows };
}

/**
 * Incremental CSV → table (sync). No intermediate lines[] / normalize copy.
 */
export function parseCsvText(text: string): CsvTable {
  return recordsToTable(iterateCsvRecords(text));
}

export type ParseCsvTextAsyncOptions = {
  onProgress?: (p: LedgerParseProgress) => void;
  yieldEvery?: number;
  yieldFn?: () => Promise<void>;
};

/**
 * Async incremental CSV → table. Yields every N data rows; progress from char offset.
 */
export async function parseCsvTextAsync(
  text: string,
  options?: ParseCsvTextAsyncOptions
): Promise<CsvTable> {
  const yieldEvery = options?.yieldEvery ?? LEDGER_PARSE_YIELD_EVERY;
  const yieldFn = options?.yieldFn ?? yieldToMain;
  const onProgress = options?.onProgress;

  onProgress?.({
    phase: "parsing",
    processedRows: 0,
    totalRows: 0,
    validCount: 0,
    rejectedCount: 0,
    percent: 5,
  });

  let headers: string[] | null = null;
  const rows: string[][] = [];

  for (const ev of iterateCsvRecords(text)) {
    if (headers === null) {
      headers = ev.fields;
      continue;
    }
    rows.push(ev.fields);

    if (yieldEvery > 0 && rows.length % yieldEvery === 0) {
      const span = Math.max(ev.textLength, 1);
      onProgress?.({
        phase: "parsing",
        processedRows: rows.length,
        totalRows: rows.length,
        validCount: 0,
        rejectedCount: 0,
        percent: Math.min(20, 5 + Math.round((ev.charIndex / span) * 15)),
      });
      await yieldFn();
    }
  }

  while (rows.length > 0 && isBlankRecord(rows[rows.length - 1])) {
    rows.pop();
  }

  onProgress?.({
    phase: "parsing",
    processedRows: rows.length,
    totalRows: rows.length,
    validCount: 0,
    rejectedCount: 0,
    percent: 20,
  });

  if (headers === null) {
    return { headers: [], rows: [] };
  }
  return { headers, rows };
}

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

/**
 * Parse and validate a ledger CSV string into Transaction[].
 * Validation is delegated to parseLedgerTable (shared with Excel).
 * Over-limit files are refused entirely (no silent truncation).
 */
export function parseLedgerCsv(csvText: string): LedgerParseResult {
  if (typeof csvText !== "string" || !csvText.trim()) {
    return {
      ok: false,
      malformed: true,
      message: "CSV is empty.",
      headers: [],
      totalRows: 0,
      valid: [],
      rejected: [],
      duplicateIds: [],
    };
  }

  const { headers, rows } = parseCsvText(csvText);
  if (rows.length > LEDGER_MAX_DATA_ROWS) {
    return refuseRowLimit(rows.length, headers);
  }
  return parseLedgerTable(headers, rows, {
    emptyDataMessage: "CSV has a header but no data rows.",
  });
}

export type ParseLedgerCsvAsyncOptions = {
  onProgress?: (p: LedgerParseProgress) => void;
};

/** Async CSV parse with progress yields — same validation as parseLedgerCsv. */
export async function parseLedgerCsvAsync(
  csvText: string,
  options?: ParseLedgerCsvAsyncOptions
): Promise<LedgerParseResult> {
  if (typeof csvText !== "string" || !csvText.trim()) {
    return {
      ok: false,
      malformed: true,
      message: "CSV is empty.",
      headers: [],
      totalRows: 0,
      valid: [],
      rejected: [],
      duplicateIds: [],
    };
  }

  const { headers, rows } = await parseCsvTextAsync(csvText, {
    onProgress: options?.onProgress,
  });
  if (rows.length > LEDGER_MAX_DATA_ROWS) {
    return refuseRowLimit(rows.length, headers);
  }

  return parseLedgerTableAsync(headers, rows, {
    emptyDataMessage: "CSV has a header but no data rows.",
    onProgress: options?.onProgress,
  });
}

export const LEDGER_CSV_TEMPLATE = `id,vendorId,vendorName,amount,date,category,department,approver,hourOfDay,isWeekend
TX-1001,V-100,Acme Supplies,1250.00,2025-01-15,Office,Procurement,j.doe,10,false
TX-1002,V-200,Northwind IT,4800.50,2025-01-16,IT,IT,a.smith,14,false
TX-1003,V-100,Acme Supplies,9900.00,2025-01-17,Office,Procurement,j.doe,17,false
`;
