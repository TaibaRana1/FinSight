/**
 * Node worker_threads entry — same SheetJS extract as the browser worker.
 * Used by tests / SSR-less Node to prove off-main-thread Excel parsing.
 * Keep algorithm aligned with excelSheetExtract.ts.
 */
import { parentPort } from "worker_threads";
import * as XLSX from "xlsx";

function cellToString(value) {
  if (value == null) return "";
  if (typeof value === "string") return value.trim();
  if (typeof value === "number" && Number.isFinite(value)) {
    if (Number.isInteger(value)) return String(value);
    return String(value);
  }
  if (typeof value === "boolean") return value ? "true" : "false";
  if (value instanceof Date && !Number.isNaN(value.getTime())) {
    return value.toISOString().slice(0, 10);
  }
  return String(value).trim();
}

function extractLedgerSheetTable(data) {
  let workbook;
  try {
    const u8 = data instanceof ArrayBuffer ? new Uint8Array(data) : data;
    workbook = XLSX.read(u8, { type: "array", cellDates: true, dense: false });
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

  const sheet = workbook.Sheets[workbook.SheetNames[0]];
  if (!sheet) {
    return {
      ok: false,
      malformed: true,
      message: "Excel workbook has no sheets.",
      headers: [],
      rows: [],
    };
  }

  const matrix = XLSX.utils.sheet_to_json(sheet, {
    header: 1,
    raw: true,
    defval: "",
    blankrows: false,
  });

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

  const rows = new Array(matrix.length - 1);
  for (let ri = 1; ri < matrix.length; ri++) {
    const raw = matrix[ri];
    const row = Array.isArray(raw) ? raw : [];
    const cells = new Array(width);
    for (let c = 0; c < width; c++) cells[c] = cellToString(row[c]);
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

if (!parentPort) {
  throw new Error("xlsxSheet.node.worker.mjs must run as a worker_threads Worker");
}

parentPort.on("message", (msg) => {
  if (!msg || msg.type !== "extract") return;
  const { id, buffer } = msg;
  try {
    parentPort.postMessage({
      type: "progress",
      id,
      phase: "reading",
      percent: 8,
      processedRows: 0,
      totalRows: 0,
    });
    const extracted = extractLedgerSheetTable(buffer);
    parentPort.postMessage({
      type: "progress",
      id,
      phase: "parsing",
      percent: 22,
      processedRows: extracted.ok ? extracted.rows.length : 0,
      totalRows: extracted.ok ? extracted.rows.length : 0,
    });
    if (!extracted.ok) {
      parentPort.postMessage({
        type: "error",
        id,
        ok: false,
        malformed: extracted.malformed,
        message: extracted.message,
        headers: extracted.headers,
        rows: extracted.rows,
      });
      return;
    }
    parentPort.postMessage({
      type: "result",
      id,
      ok: true,
      headers: extracted.headers,
      rows: extracted.rows,
    });
  } catch (e) {
    parentPort.postMessage({
      type: "error",
      id,
      ok: false,
      malformed: true,
      message: e instanceof Error ? `Invalid Excel file: ${e.message}` : "Invalid Excel file.",
      headers: [],
      rows: [],
    });
  }
});
