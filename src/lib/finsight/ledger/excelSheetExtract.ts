/**
 * Synchronous SheetJS extract — first sheet → string table.
 * Used by the Web Worker, Node worker_threads worker, and main-thread fallback.
 * Keep this free of DOM / Worker APIs so it can run in any context.
 */

import * as XLSX from "xlsx";
import { cellToString } from "./parseLedgerTable";

export type SheetExtractOk = {
  ok: true;
  headers: string[];
  rows: string[][];
};

export type SheetExtractErr = {
  ok: false;
  malformed: boolean;
  message: string;
  headers: string[];
  rows: string[][];
};

export type SheetExtractResult = SheetExtractOk | SheetExtractErr;

function toUint8(data: ArrayBuffer | Uint8Array | Buffer): Uint8Array {
  if (typeof Buffer !== "undefined" && Buffer.isBuffer?.(data)) {
    return new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
  }
  if (data instanceof ArrayBuffer) {
    return new Uint8Array(data);
  }
  return data as Uint8Array;
}

/**
 * Run XLSX.read + sheet_to_json on the first sheet and coerce cells to strings.
 * This call is CPU-bound and blocks whatever thread it runs on.
 */
export function extractLedgerSheetTable(
  data: ArrayBuffer | Uint8Array | Buffer
): SheetExtractResult {
  let workbook: XLSX.WorkBook;
  try {
    workbook = XLSX.read(toUint8(data), {
      type: "array",
      cellDates: true,
      dense: false,
    });
  } catch (e) {
    return {
      ok: false,
      malformed: true,
      message: e instanceof Error ? `Invalid Excel file: ${e.message}` : "Invalid Excel file.",
      headers: [],
      rows: [],
    };
  }

  if (!workbook.SheetNames.length) {
    return {
      ok: false,
      malformed: true,
      message: "Excel workbook has no sheets.",
      headers: [],
      rows: [],
    };
  }

  const sheetName = workbook.SheetNames[0];
  const sheet = workbook.Sheets[sheetName];
  if (!sheet) {
    return {
      ok: false,
      malformed: true,
      message: "Excel workbook has no sheets.",
      headers: [],
      rows: [],
    };
  }

  const matrix = XLSX.utils.sheet_to_json<(string | number | boolean | Date | null | undefined)[]>(
    sheet,
    {
      header: 1,
      raw: true,
      defval: "",
      blankrows: false,
    }
  );

  // Drop workbook refs ASAP so GC can reclaim SheetJS structures after matrix is built.
  // (Caller / worker should not retain `workbook`.)

  if (!matrix.length) {
    return {
      ok: false,
      malformed: true,
      message: "Excel sheet is empty or missing a header row.",
      headers: [],
      rows: [],
    };
  }

  const headerRow = matrix[0] ?? [];
  const headers = headerRow.map((h) => cellToString(h));
  let width = headers.length;
  for (let i = 0; i < matrix.length; i++) {
    const r = matrix[i];
    if (Array.isArray(r) && r.length > width) width = r.length;
  }

  const rows: string[][] = new Array(matrix.length - 1);
  for (let ri = 1; ri < matrix.length; ri++) {
    const raw = matrix[ri];
    const row = Array.isArray(raw) ? raw : [];
    const cells: string[] = new Array(width);
    for (let c = 0; c < width; c++) {
      cells[c] = cellToString(row[c]);
    }
    rows[ri - 1] = cells;
  }

  while (headers.length < width) headers.push("");

  if (!headers.length || headers.every((h) => !h.trim())) {
    return {
      ok: false,
      malformed: true,
      message: "Excel sheet is empty or missing a header row.",
      headers,
      rows,
    };
  }

  return { ok: true, headers, rows };
}
