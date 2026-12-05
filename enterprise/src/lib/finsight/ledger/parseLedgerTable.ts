/**
 * Shared ledger table validation — used by CSV and Excel importers.
 * Field aliases, required columns, duplicate policy (first wins), and
 * optional-field handling live here only. Do not fork these rules.
 */

import type { Transaction } from "../types";
import { LEDGER_PARSE_YIELD_EVERY, LEDGER_REJECT_RAW_CAP } from "./limits";
import { yieldToMain } from "./yieldToMain";

export type LedgerRejectReason =
  | "missing_id"
  | "missing_vendor_id"
  | "missing_amount"
  | "invalid_amount"
  | "invalid_id"
  | "invalid_vendor_id"
  | "duplicate_id"
  | "empty_row";

export type LedgerReject = {
  rowNumber: number; // 1-based data row (header is row 1; first data = 2)
  reason: LedgerRejectReason;
  message: string;
  raw?: Record<string, string>;
};

export type LedgerParseProgress = {
  phase: "reading" | "parsing" | "validating" | "done";
  processedRows: number;
  totalRows: number;
  validCount: number;
  rejectedCount: number;
  /** 0–100 */
  percent: number;
};

export type LedgerParseResult = {
  ok: boolean;
  /** True when the file could not be interpreted (no usable header / zero columns). */
  malformed: boolean;
  message?: string;
  headers: string[];
  totalRows: number;
  valid: Transaction[];
  rejected: LedgerReject[];
  duplicateIds: string[];
  /** Wall time for parse+validate when measured. */
  parseMs?: number;
  /** True when the upload was refused for size/row limits (nothing imported). */
  limitExceeded?: boolean;
  /**
   * Excel only: where XLSX.read / sheet_to_json ran.
   * `"worker"` = off the calling thread; `"main"` = blocked this thread (fallback / sync).
   */
  sheetExtractMode?: "worker" | "main";
};

export type ParseLedgerTableOptions = {
  emptyDataMessage?: string;
  /** Called periodically during validation (async path). */
  onProgress?: (p: LedgerParseProgress) => void;
  /** Yield to the event loop every N rows (async path). */
  yieldEvery?: number;
  yieldFn?: () => Promise<void>;
  /** Attach `raw` field only for the first N rejections (counts remain complete). */
  rejectRawCap?: number;
};

const REQUIRED_ALIASES: Record<"id" | "vendorId" | "amount", string[]> = {
  id: ["id", "transaction_id", "transactionid", "tx_id", "txid", "txn_id", "txnid"],
  vendorId: ["vendor_id", "vendorid", "vendor", "supplier_id", "supplierid"],
  amount: ["amount", "amt", "value", "payment_amount", "paymentamount"],
};

const OPTIONAL_ALIASES: Record<
  "vendorName" | "date" | "category" | "department" | "approver" | "hourOfDay" | "isWeekend",
  string[]
> = {
  vendorName: ["vendor_name", "vendorname", "supplier_name", "suppliername", "payee"],
  date: ["date", "txn_date", "txndate", "transaction_date", "transactiondate", "payment_date"],
  category: ["category", "gl_category", "glcategory", "type"],
  department: ["department", "dept", "cost_center", "costcenter"],
  approver: ["approver", "approved_by", "approvedby", "approver_id"],
  hourOfDay: ["hour_of_day", "hourofday", "hour", "tx_hour", "txhour"],
  isWeekend: ["is_weekend", "isweekend", "weekend"],
};

const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$/;

function normHeader(h: string): string {
  return h.trim().toLowerCase().replace(/[\s-]+/g, "_");
}

function resolveColumn(headers: string[], aliases: string[]): number {
  const normalized = headers.map(normHeader);
  for (const alias of aliases) {
    const idx = normalized.indexOf(alias);
    if (idx >= 0) return idx;
  }
  return -1;
}

function cell(row: string[], idx: number): string {
  if (idx < 0 || idx >= row.length) return "";
  return (row[idx] ?? "").trim();
}

function parseAmount(raw: string): number | null {
  if (!raw) return null;
  let s = raw.replace(/[$\s]/g, "").replace(/,/g, "");
  if (s.startsWith("(") && s.endsWith(")")) {
    s = "-" + s.slice(1, -1);
  }
  if (!s || !/^-?\d+(\.\d+)?$/.test(s)) return null;
  const n = Number(s);
  if (!Number.isFinite(n)) return null;
  return n;
}

function parseHour(raw: string): number | null {
  if (!raw) return null;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0 || n > 23) return null;
  return Math.floor(n);
}

function parseWeekend(raw: string): boolean | null {
  if (!raw) return null;
  const v = raw.trim().toLowerCase();
  if (["1", "true", "yes", "y", "weekend"].includes(v)) return true;
  if (["0", "false", "no", "n", "weekday"].includes(v)) return false;
  return null;
}

/** Coerce spreadsheet cell values to trimmed strings for shared validation. */
export function cellToString(value: unknown): string {
  if (value == null) return "";
  if (typeof value === "string") return value.trim();
  if (typeof value === "number" && Number.isFinite(value)) {
    // Avoid scientific notation for ordinary ledger amounts / hours
    if (Number.isInteger(value)) return String(value);
    return String(value);
  }
  if (typeof value === "boolean") return value ? "true" : "false";
  if (value instanceof Date && !Number.isNaN(value.getTime())) {
    return value.toISOString().slice(0, 10);
  }
  return String(value).trim();
}

type ColMap = {
  id: number;
  vendorId: number;
  amount: number;
  vendorName: number;
  date: number;
  category: number;
  department: number;
  approver: number;
  hourOfDay: number;
  isWeekend: number;
};

function resolveColMap(headers: string[]): { col: ColMap; missingRequired: string[] } {
  const col: ColMap = {
    id: resolveColumn(headers, REQUIRED_ALIASES.id),
    vendorId: resolveColumn(headers, REQUIRED_ALIASES.vendorId),
    amount: resolveColumn(headers, REQUIRED_ALIASES.amount),
    vendorName: resolveColumn(headers, OPTIONAL_ALIASES.vendorName),
    date: resolveColumn(headers, OPTIONAL_ALIASES.date),
    category: resolveColumn(headers, OPTIONAL_ALIASES.category),
    department: resolveColumn(headers, OPTIONAL_ALIASES.department),
    approver: resolveColumn(headers, OPTIONAL_ALIASES.approver),
    hourOfDay: resolveColumn(headers, OPTIONAL_ALIASES.hourOfDay),
    isWeekend: resolveColumn(headers, OPTIONAL_ALIASES.isWeekend),
  };
  const missingRequired: string[] = [];
  if (col.id < 0) missingRequired.push("id (transaction id)");
  if (col.vendorId < 0) missingRequired.push("vendorId");
  if (col.amount < 0) missingRequired.push("amount");
  return { col, missingRequired };
}

function pushReject(rejected: LedgerReject[], entry: LedgerReject): void {
  rejected.push(entry);
}

/** Validate one data row against resolved columns. Mutates seenIds / outputs. */
function consumeLedgerRow(
  headers: string[],
  col: ColMap,
  row: string[],
  rowNumber: number,
  seenIds: Set<string>,
  duplicateIds: Set<string>,
  valid: Transaction[],
  rejected: LedgerReject[],
  rejectRawCap: number
): void {
  const includeRaw = rejected.length < rejectRawCap;
  const raw: Record<string, string> | undefined = includeRaw ? {} : undefined;
  if (raw) {
    for (let hi = 0; hi < headers.length; hi++) {
      raw[headers[hi]] = cell(row, hi);
    }
  }

  const allBlank = row.every((c) => !String(c ?? "").trim());
  if (allBlank) {
    pushReject(rejected, {
      rowNumber,
      reason: "empty_row",
      message: "Empty row skipped.",
      raw,
    });
    return;
  }

  const idRaw = cell(row, col.id);
  const vendorIdRaw = cell(row, col.vendorId);
  const amountRaw = cell(row, col.amount);

  if (!idRaw) {
    pushReject(rejected, {
      rowNumber,
      reason: "missing_id",
      message: "Missing transaction id.",
      raw,
    });
    return;
  }
  if (!ID_PATTERN.test(idRaw)) {
    pushReject(rejected, {
      rowNumber,
      reason: "invalid_id",
      message: `Malformed transaction id "${idRaw}".`,
      raw,
    });
    return;
  }
  if (!vendorIdRaw) {
    pushReject(rejected, {
      rowNumber,
      reason: "missing_vendor_id",
      message: "Missing vendor id.",
      raw,
    });
    return;
  }
  if (!ID_PATTERN.test(vendorIdRaw)) {
    pushReject(rejected, {
      rowNumber,
      reason: "invalid_vendor_id",
      message: `Malformed vendor id "${vendorIdRaw}".`,
      raw,
    });
    return;
  }
  if (!amountRaw) {
    pushReject(rejected, {
      rowNumber,
      reason: "missing_amount",
      message: "Missing amount.",
      raw,
    });
    return;
  }
  const amount = parseAmount(amountRaw);
  if (amount === null) {
    pushReject(rejected, {
      rowNumber,
      reason: "invalid_amount",
      message: `Invalid numeric amount "${amountRaw}".`,
      raw,
    });
    return;
  }

  if (seenIds.has(idRaw)) {
    duplicateIds.add(idRaw);
    pushReject(rejected, {
      rowNumber,
      reason: "duplicate_id",
      message: `Duplicate transaction id "${idRaw}" — first occurrence kept.`,
      raw,
    });
    return;
  }
  seenIds.add(idRaw);

  const vendorNameRaw = cell(row, col.vendorName);
  const hourParsed = parseHour(cell(row, col.hourOfDay));
  const weekendParsed = parseWeekend(cell(row, col.isWeekend));

  valid.push({
    id: idRaw,
    vendorId: vendorIdRaw,
    amount,
    vendorName: vendorNameRaw || vendorIdRaw,
    date: cell(row, col.date) || "",
    category: cell(row, col.category) || "",
    department: cell(row, col.department) || "",
    approver: cell(row, col.approver) || "",
    hourOfDay: hourParsed === null ? 12 : hourParsed,
    isWeekend: weekendParsed === null ? false : weekendParsed,
  });
}

function finalizeTableResult(
  headers: string[],
  totalRows: number,
  valid: Transaction[],
  rejected: LedgerReject[],
  duplicateIds: Set<string>,
  emptyDataMessage: string,
  t0: number
): LedgerParseResult {
  return {
    ok: valid.length > 0,
    malformed: false,
    message:
      valid.length > 0
        ? undefined
        : totalRows === 0
          ? emptyDataMessage
          : "No valid transaction rows after validation.",
    headers,
    totalRows,
    valid,
    rejected,
    duplicateIds: [...duplicateIds],
    parseMs: Math.max(0, Math.round(performanceNow() - t0)),
  };
}

function performanceNow(): number {
  return typeof performance !== "undefined" && typeof performance.now === "function"
    ? performance.now()
    : Date.now();
}

/**
 * Validate a rectangular ledger table (headers + data rows as strings).
 * Shared by CSV and Excel — do not fork these rules.
 */
export function parseLedgerTable(
  headers: string[],
  rows: string[][],
  options?: ParseLedgerTableOptions
): LedgerParseResult {
  const emptyDataMessage = options?.emptyDataMessage ?? "File has a header but no data rows.";
  const rejectRawCap = options?.rejectRawCap ?? LEDGER_REJECT_RAW_CAP;
  const t0 = performanceNow();

  if (!headers.length || headers.every((h) => !h.trim())) {
    return {
      ok: false,
      malformed: true,
      message: "File is malformed or missing a header row.",
      headers,
      totalRows: rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      parseMs: Math.max(0, Math.round(performanceNow() - t0)),
    };
  }

  const { col, missingRequired } = resolveColMap(headers);
  if (missingRequired.length) {
    return {
      ok: false,
      malformed: false,
      message: `Missing required column(s): ${missingRequired.join(", ")}.`,
      headers,
      totalRows: rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      parseMs: Math.max(0, Math.round(performanceNow() - t0)),
    };
  }

  const valid: Transaction[] = [];
  const rejected: LedgerReject[] = [];
  const seenIds = new Set<string>();
  const duplicateIds = new Set<string>();

  for (let i = 0; i < rows.length; i++) {
    consumeLedgerRow(
      headers,
      col,
      rows[i],
      i + 2,
      seenIds,
      duplicateIds,
      valid,
      rejected,
      rejectRawCap
    );
  }

  return finalizeTableResult(
    headers,
    rows.length,
    valid,
    rejected,
    duplicateIds,
    emptyDataMessage,
    t0
  );
}

/**
 * Async validation with periodic yields + progress — same rules as parseLedgerTable.
 * Does not truncate: processes every row or refuses earlier via caller limits.
 */
export async function parseLedgerTableAsync(
  headers: string[],
  rows: string[][],
  options?: ParseLedgerTableOptions
): Promise<LedgerParseResult> {
  const emptyDataMessage = options?.emptyDataMessage ?? "File has a header but no data rows.";
  const rejectRawCap = options?.rejectRawCap ?? LEDGER_REJECT_RAW_CAP;
  const yieldEvery = options?.yieldEvery ?? LEDGER_PARSE_YIELD_EVERY;
  const yieldFn = options?.yieldFn ?? yieldToMain;
  const onProgress = options?.onProgress;
  const t0 = performanceNow();

  if (!headers.length || headers.every((h) => !h.trim())) {
    return {
      ok: false,
      malformed: true,
      message: "File is malformed or missing a header row.",
      headers,
      totalRows: rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      parseMs: Math.max(0, Math.round(performanceNow() - t0)),
    };
  }

  const { col, missingRequired } = resolveColMap(headers);
  if (missingRequired.length) {
    return {
      ok: false,
      malformed: false,
      message: `Missing required column(s): ${missingRequired.join(", ")}.`,
      headers,
      totalRows: rows.length,
      valid: [],
      rejected: [],
      duplicateIds: [],
      parseMs: Math.max(0, Math.round(performanceNow() - t0)),
    };
  }

  const valid: Transaction[] = [];
  const rejected: LedgerReject[] = [];
  const seenIds = new Set<string>();
  const duplicateIds = new Set<string>();
  const totalRows = rows.length;

  onProgress?.({
    phase: "validating",
    processedRows: 0,
    totalRows,
    validCount: 0,
    rejectedCount: 0,
    percent: totalRows === 0 ? 100 : 0,
  });

  for (let i = 0; i < totalRows; i++) {
    consumeLedgerRow(
      headers,
      col,
      rows[i],
      i + 2,
      seenIds,
      duplicateIds,
      valid,
      rejected,
      rejectRawCap
    );

    if (yieldEvery > 0 && (i + 1) % yieldEvery === 0) {
      onProgress?.({
        phase: "validating",
        processedRows: i + 1,
        totalRows,
        validCount: valid.length,
        rejectedCount: rejected.length,
        percent: Math.min(99, Math.round(((i + 1) / Math.max(totalRows, 1)) * 100)),
      });
      await yieldFn();
    }
  }

  onProgress?.({
    phase: "done",
    processedRows: totalRows,
    totalRows,
    validCount: valid.length,
    rejectedCount: rejected.length,
    percent: 100,
  });

  return finalizeTableResult(
    headers,
    totalRows,
    valid,
    rejected,
    duplicateIds,
    emptyDataMessage,
    t0
  );
}
