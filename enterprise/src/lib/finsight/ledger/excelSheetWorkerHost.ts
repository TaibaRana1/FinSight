/**
 * Host for off-main-thread SheetJS extract.
 *
 * - Browser: Dedicated Worker (xlsxSheet.worker.ts), ArrayBuffer transfer
 * - Node: worker_threads (xlsxSheet.node.worker.mjs) when available
 * - Fallback: main-thread extractLedgerSheetTable (honest — SheetJS still blocks)
 *
 * Cancellation: AbortSignal → terminate worker / reject; main-thread checks signal.
 */

import { extractLedgerSheetTable, type SheetExtractResult } from "./excelSheetExtract";
import type { LedgerParseProgress } from "./parseLedgerTable";
import { yieldToMain } from "./yieldToMain";

export type ExcelSheetExtractMode = "worker" | "main";

export type ExtractSheetTableOptions = {
  onProgress?: (p: LedgerParseProgress) => void;
  signal?: AbortSignal;
  /** Force main-thread SheetJS (tests / debugging). */
  forceMainThread?: boolean;
};

export type ExtractSheetTableOutcome = SheetExtractResult & {
  /** Where XLSX.read / sheet_to_json actually ran. */
  mode: ExcelSheetExtractMode;
};

let reqIdSeq = 1;

function abortedError(): Error {
  const err = new Error("Excel sheet extract cancelled");
  err.name = "AbortError";
  return err;
}

function throwIfAborted(signal?: AbortSignal) {
  if (signal?.aborted) throw abortedError();
}

/** True when a browser Dedicated Worker constructor exists. */
export function canUseBrowserExcelWorker(): boolean {
  return typeof Worker !== "undefined";
}

/** True when Node worker_threads can be used for off-thread extract. */
export function canUseNodeExcelWorker(): boolean {
  return typeof process !== "undefined" && !!process.versions?.node;
}

/**
 * Whether this environment can run SheetJS extract off the calling thread
 * (browser Worker or Node worker_threads).
 */
export function canUseExcelSheetWorker(): boolean {
  if (typeof window !== "undefined") return canUseBrowserExcelWorker();
  return canUseNodeExcelWorker();
}

function toTransferableBuffer(
  data: ArrayBuffer | Uint8Array | Buffer
): { buffer: ArrayBuffer; transferredFromInput: boolean } {
  if (data instanceof ArrayBuffer) {
    return { buffer: data, transferredFromInput: true };
  }
  if (typeof Buffer !== "undefined" && typeof Buffer.isBuffer === "function" && Buffer.isBuffer(data)) {
    const copy = data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
    return { buffer: copy as ArrayBuffer, transferredFromInput: false };
  }
  const view = data as Uint8Array;
  if (view.byteOffset === 0 && view.byteLength === view.buffer.byteLength) {
    return { buffer: view.buffer as ArrayBuffer, transferredFromInput: true };
  }
  const copy = view.buffer.slice(view.byteOffset, view.byteOffset + view.byteLength);
  return { buffer: copy as ArrayBuffer, transferredFromInput: false };
}

async function extractOnMainThread(
  data: ArrayBuffer | Uint8Array | Buffer,
  options?: ExtractSheetTableOptions
): Promise<ExtractSheetTableOutcome> {
  throwIfAborted(options?.signal);
  options?.onProgress?.({
    phase: "reading",
    processedRows: 0,
    totalRows: 0,
    validCount: 0,
    rejectedCount: 0,
    percent: 5,
  });
  await yieldToMain();
  throwIfAborted(options?.signal);

  const extracted = extractLedgerSheetTable(data);

  options?.onProgress?.({
    phase: "parsing",
    processedRows: extracted.ok ? extracted.rows.length : 0,
    totalRows: extracted.ok ? extracted.rows.length : 0,
    validCount: 0,
    rejectedCount: 0,
    percent: 22,
  });
  await yieldToMain();
  throwIfAborted(options?.signal);

  return { ...extracted, mode: "main" };
}

type WorkerLike = {
  postMessage: (msg: unknown, transfer?: Transferable[]) => void;
  terminate: () => void;
  addEventListener?: (type: string, fn: (ev: MessageEvent) => void) => void;
  removeEventListener?: (type: string, fn: (ev: MessageEvent) => void) => void;
  on?: (event: string, fn: (msg: unknown) => void) => void;
  off?: (event: string, fn: (msg: unknown) => void) => void;
};

async function createBrowserWorker(): Promise<WorkerLike> {
  const worker = new Worker(new URL("./xlsxSheet.worker.ts", import.meta.url));
  return worker as unknown as WorkerLike;
}

async function createNodeWorker(): Promise<WorkerLike> {
  // Avoid static bundling into the browser client graph.
  const wt = (await import(/* webpackIgnore: true */ "worker_threads")) as typeof import("worker_threads");
  const urlMod = (await import(/* webpackIgnore: true */ "url")) as typeof import("url");
  const path = urlMod.fileURLToPath(new URL("./xlsxSheet.node.worker.mjs", import.meta.url));
  return new wt.Worker(path) as unknown as WorkerLike;
}

function listen(
  worker: WorkerLike,
  onMessage: (data: unknown) => void,
  onError: (err: Error) => void
): () => void {
  if (typeof worker.addEventListener === "function") {
    const msgFn = (ev: MessageEvent) => onMessage(ev.data);
    const errFn = (ev: Event) => {
      const ee = ev as ErrorEvent;
      onError(ee.error instanceof Error ? ee.error : new Error(String(ee.message ?? "Worker error")));
    };
    worker.addEventListener("message", msgFn);
    worker.addEventListener("error", errFn);
    return () => {
      worker.removeEventListener?.("message", msgFn);
      worker.removeEventListener?.("error", errFn);
    };
  }
  const msgFn = (data: unknown) => onMessage(data);
  const errFn = (err: unknown) =>
    onError(err instanceof Error ? err : new Error(String(err)));
  worker.on?.("message", msgFn);
  worker.on?.("error", errFn);
  return () => {
    worker.off?.("message", msgFn);
    worker.off?.("error", errFn);
  };
}

async function extractViaWorker(
  data: ArrayBuffer | Uint8Array | Buffer,
  create: () => Promise<WorkerLike>,
  options?: ExtractSheetTableOptions
): Promise<ExtractSheetTableOutcome> {
  throwIfAborted(options?.signal);

  let worker: WorkerLike | null = null;
  let unlisten: (() => void) | null = null;
  let settled = false;

  const cleanup = () => {
    unlisten?.();
    unlisten = null;
    try {
      worker?.terminate();
    } catch {
      /* ignore */
    }
    worker = null;
  };

  try {
    worker = await create();
  } catch {
    return extractOnMainThread(data, options);
  }

  const id = reqIdSeq++;
  const { buffer, transferredFromInput } = toTransferableBuffer(data);

  return new Promise<ExtractSheetTableOutcome>((resolve, reject) => {
    const onAbort = () => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(abortedError());
    };

    if (options?.signal) {
      if (options.signal.aborted) {
        onAbort();
        return;
      }
      options.signal.addEventListener("abort", onAbort, { once: true });
    }

    unlisten = listen(
      worker!,
      (raw) => {
        const msg = raw as {
          type?: string;
          id?: number;
          phase?: "reading" | "parsing";
          percent?: number;
          processedRows?: number;
          totalRows?: number;
          ok?: boolean;
          malformed?: boolean;
          message?: string;
          headers?: string[];
          rows?: string[][];
        };
        if (!msg || msg.id !== id) return;

        if (msg.type === "progress") {
          options?.onProgress?.({
            phase: msg.phase === "parsing" ? "parsing" : "reading",
            processedRows: msg.processedRows ?? 0,
            totalRows: msg.totalRows ?? 0,
            validCount: 0,
            rejectedCount: 0,
            percent: msg.percent ?? 10,
          });
          return;
        }

        if (msg.type === "result" && msg.ok) {
          if (settled) return;
          settled = true;
          options?.signal?.removeEventListener("abort", onAbort);
          cleanup();
          resolve({
            ok: true,
            headers: msg.headers ?? [],
            rows: msg.rows ?? [],
            mode: "worker",
          });
          return;
        }

        if (msg.type === "error") {
          if (settled) return;
          settled = true;
          options?.signal?.removeEventListener("abort", onAbort);
          cleanup();
          resolve({
            ok: false,
            malformed: !!msg.malformed,
            message: msg.message ?? "Invalid Excel file.",
            headers: msg.headers ?? [],
            rows: msg.rows ?? [],
            mode: "worker",
          });
        }
      },
      (err) => {
        if (settled) return;
        settled = true;
        options?.signal?.removeEventListener("abort", onAbort);
        cleanup();
        // If the input ArrayBuffer was transferred, it is detached — cannot fall back.
        if (transferredFromInput) {
          reject(err);
          return;
        }
        extractOnMainThread(data, options).then(resolve, reject);
      }
    );

    options?.onProgress?.({
      phase: "reading",
      processedRows: 0,
      totalRows: 0,
      validCount: 0,
      rejectedCount: 0,
      percent: 5,
    });

    try {
      worker!.postMessage({ type: "extract", id, buffer }, [buffer]);
    } catch {
      if (settled) return;
      settled = true;
      options?.signal?.removeEventListener("abort", onAbort);
      cleanup();
      if (transferredFromInput && buffer.byteLength === 0) {
        reject(new Error("Excel worker failed after buffer transfer"));
        return;
      }
      extractOnMainThread(data, options).then(resolve, reject);
    }
  });
}

/**
 * Extract first-sheet string table. Prefers an off-thread worker; falls back to main.
 * When mode === "worker", XLSX.read / sheet_to_json did not run on the calling thread.
 */
export async function extractLedgerSheetTableAsync(
  data: ArrayBuffer | Uint8Array | Buffer,
  options?: ExtractSheetTableOptions
): Promise<ExtractSheetTableOutcome> {
  if (options?.forceMainThread) {
    return extractOnMainThread(data, options);
  }

  // Browser client: Dedicated Worker only (never pull worker_threads into the client graph).
  if (typeof window !== "undefined") {
    if (canUseBrowserExcelWorker()) {
      return extractViaWorker(data, createBrowserWorker, options);
    }
    return extractOnMainThread(data, options);
  }

  // Node (tests / tooling): worker_threads
  if (canUseNodeExcelWorker()) {
    return extractViaWorker(data, createNodeWorker, options);
  }

  return extractOnMainThread(data, options);
}
