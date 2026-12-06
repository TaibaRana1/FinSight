/**
 * Browser dedicated worker — runs synchronous SheetJS extract off the main thread.
 * Bundled via `new Worker(new URL("./xlsxSheet.worker.ts", import.meta.url))`.
 */

import { extractLedgerSheetTable } from "./excelSheetExtract";

export type XlsxWorkerRequest = {
  type: "extract";
  id: number;
  /** Transferred ArrayBuffer (detached on the main thread after post). */
  buffer: ArrayBuffer;
};

export type XlsxWorkerProgress = {
  type: "progress";
  id: number;
  phase: "reading" | "parsing";
  percent: number;
  processedRows: number;
  totalRows: number;
};

export type XlsxWorkerResult = {
  type: "result";
  id: number;
  ok: true;
  headers: string[];
  rows: string[][];
};

export type XlsxWorkerFailure = {
  type: "error";
  id: number;
  ok: false;
  malformed: boolean;
  message: string;
  headers: string[];
  rows: string[][];
};

export type XlsxWorkerResponse = XlsxWorkerProgress | XlsxWorkerResult | XlsxWorkerFailure;

/** Local worker scope typing — avoids DedicatedWorkerGlobalScope (not in default DOM libs). */
type ExcelWorkerScope = {
  onmessage: ((ev: MessageEvent<XlsxWorkerRequest>) => void) | null;
  postMessage: (message: unknown) => void;
};

const ctx = self as unknown as ExcelWorkerScope;

ctx.onmessage = (ev: MessageEvent<XlsxWorkerRequest>) => {
  const msg = ev.data;
  if (!msg || msg.type !== "extract") return;

  const { id, buffer } = msg;
  try {
    ctx.postMessage({
      type: "progress",
      id,
      phase: "reading",
      percent: 8,
      processedRows: 0,
      totalRows: 0,
    } satisfies XlsxWorkerProgress);

    const extracted = extractLedgerSheetTable(buffer);

    ctx.postMessage({
      type: "progress",
      id,
      phase: "parsing",
      percent: 22,
      processedRows: extracted.ok ? extracted.rows.length : 0,
      totalRows: extracted.ok ? extracted.rows.length : 0,
    } satisfies XlsxWorkerProgress);

    if (!extracted.ok) {
      const fail: XlsxWorkerFailure = {
        type: "error",
        id,
        ok: false,
        malformed: extracted.malformed,
        message: extracted.message,
        headers: extracted.headers,
        rows: extracted.rows,
      };
      ctx.postMessage(fail);
      return;
    }

    const ok: XlsxWorkerResult = {
      type: "result",
      id,
      ok: true,
      headers: extracted.headers,
      rows: extracted.rows,
    };
    ctx.postMessage(ok);
  } catch (e) {
    const fail: XlsxWorkerFailure = {
      type: "error",
      id,
      ok: false,
      malformed: true,
      message: e instanceof Error ? `Invalid Excel file: ${e.message}` : "Invalid Excel file.",
      headers: [],
      rows: [],
    };
    ctx.postMessage(fail);
  }
};
