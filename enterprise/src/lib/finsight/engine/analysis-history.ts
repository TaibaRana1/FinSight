/**
 * Database-backed analysis history for Smart Audit (Fix 8).
 *
 * Primary store: Prisma `AnalysisRun` on the existing SQLite (or configured) database.
 * Never fabricates FY/month scores. Demo (planted) and Ledger histories are isolated.
 *
 * Hash chain: SHA-256 over canonical fields + prevHash within the same mode.
 * Limitations: an attacker with full DB write access can rewrite rows and hashes;
 * this detects casual tampering, not administrator-level reconstruction.
 */

import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { db } from "@/lib/db";
import type { GraphSourceMode, ReportType } from "../types";

export const HISTORY_GENESIS = "GENESIS";
export const HISTORY_STORAGE = "prisma_database" as const;

export type HistoryDbMode = "DEMO" | "LEDGER";

export interface AnalysisHistorySnapshot {
  band: string;
  confirmedAlerts: number;
  noiseCount: number;
  reportType: ReportType | string;
  /** Finding severity tallies mirrored for explainability (no transaction bodies). */
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  infoCount: number;
  /**
   * Privacy-safe reproducibility metadata (no raw amounts/docs).
   * Optional so older history rows remain readable.
   */
  inputFingerprint?: string;
  inputSource?: "planted" | "ledger_ephemeral" | "ledger_upload";
  documentCount?: number;
  fileName?: string;
}

export interface AnalysisHistoryRecord {
  runId: string;
  graphSource: GraphSourceMode;
  reportType: ReportType;
  /** Alias for riskScore — kept for Smart Audit / Fix 7 API compatibility. */
  riskTotal: number;
  riskScore: number;
  riskLevel: string;
  findingCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  infoCount: number;
  criticalHighCount: number;
  transactionCount: number;
  createdAt: string; // ISO
  ledgerUploadId?: string;
  recordHash?: string;
  prevHash?: string;
}

export interface AnalysisHistoryPersistInput {
  runId: string;
  graphSource: GraphSourceMode;
  reportType: ReportType;
  riskScore: number;
  riskLevel: string;
  findingCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  infoCount: number;
  transactionCount: number;
  createdAt: string;
  ledgerUploadId?: string;
  snapshot: AnalysisHistorySnapshot;
}

export interface HistoryPersistResult {
  ok: boolean;
  record?: AnalysisHistoryRecord;
  /** true when an existing runId was returned without overwrite */
  idempotentReuse?: boolean;
  error?: string;
  storage: typeof HISTORY_STORAGE;
}

export interface RiskTrendPoint {
  period: string;
  score: number;
  runId: string;
  createdAt: string;
}

export interface HistoryComparison {
  available: boolean;
  message: string;
  previousRunId?: string;
  previousScore?: number;
  latestRunId?: string;
  latestScore?: number;
  absoluteChange?: number;
  percentChange?: number | null;
}

export interface AnalysisHistoryView {
  records: AnalysisHistoryRecord[];
  riskTrend: RiskTrendPoint[];
  comparison: HistoryComparison;
  storage: typeof HISTORY_STORAGE;
  mode: GraphSourceMode;
  note: string;
  chainValid?: boolean;
  databaseAvailable: boolean;
  error?: string;
}

export interface HistoryChainVerification {
  valid: boolean;
  checked: number;
  mode: GraphSourceMode;
  failures: string[];
  note: string;
}

const MAX_RECORDS_PER_MODE = 40;

export function graphSourceToDbMode(graphSource: GraphSourceMode): HistoryDbMode {
  return graphSource === "ledger" ? "LEDGER" : "DEMO";
}

export function dbModeToGraphSource(mode: string): GraphSourceMode | null {
  if (mode === "LEDGER" || mode === "ledger") return "ledger";
  if (mode === "DEMO" || mode === "planted") return "planted";
  return null;
}

export function parseGraphSourceParam(raw: string | null | undefined): GraphSourceMode | null {
  if (raw === "planted" || raw === "ledger") return raw;
  return null;
}

/** Deterministic serialization of protected fields (order matters for hashing). */
export function canonicalHistoryPayload(fields: {
  runId: string;
  mode: HistoryDbMode;
  graphSource: GraphSourceMode;
  reportType: string;
  riskScore: number;
  riskLevel: string;
  findingCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  infoCount: number;
  transactionCount: number;
  createdAt: string;
  snapshotJson: string;
  prevHash: string;
}): string {
  return [
    fields.runId,
    fields.mode,
    fields.graphSource,
    fields.reportType,
    Number(fields.riskScore).toFixed(4),
    fields.riskLevel,
    String(fields.findingCount),
    String(fields.criticalCount),
    String(fields.highCount),
    String(fields.mediumCount),
    String(fields.lowCount),
    String(fields.infoCount),
    String(fields.transactionCount),
    fields.createdAt,
    fields.snapshotJson,
    fields.prevHash,
  ].join("|");
}

export function hashCanonical(canonical: string): string {
  return createHash("sha256").update(canonical, "utf8").digest("hex");
}

function round1(n: number): number {
  return Math.round(n * 10) / 10;
}

function formatPeriodLabel(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function clampScore(n: number): number {
  return Math.min(100, Math.max(0, n));
}

function rowToRecord(row: {
  runId: string;
  mode: string;
  graphSource: string;
  reportType: string;
  riskScore: number;
  riskLevel: string;
  findingCount: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  infoCount: number;
  transactionCount: number;
  createdAt: Date;
  ledgerUploadId: string | null;
  recordHash: string;
  prevHash: string;
}): AnalysisHistoryRecord | null {
  const graphSource = dbModeToGraphSource(row.graphSource) ?? dbModeToGraphSource(row.mode);
  if (!graphSource) return null;
  if (row.reportType !== "10-K" && row.reportType !== "10-Q" && row.reportType !== "INVOICE_BATCH") {
    return null;
  }
  const riskScore = Number(row.riskScore);
  if (!Number.isFinite(riskScore)) return null;
  return {
    runId: row.runId,
    graphSource,
    reportType: row.reportType,
    riskTotal: clampScore(riskScore),
    riskScore: clampScore(riskScore),
    riskLevel: row.riskLevel,
    findingCount: Math.max(0, row.findingCount),
    criticalCount: Math.max(0, row.criticalCount),
    highCount: Math.max(0, row.highCount),
    mediumCount: Math.max(0, row.mediumCount),
    lowCount: Math.max(0, row.lowCount),
    infoCount: Math.max(0, row.infoCount),
    criticalHighCount: Math.max(0, row.criticalCount) + Math.max(0, row.highCount),
    transactionCount: Math.max(0, row.transactionCount),
    createdAt: row.createdAt.toISOString(),
    ledgerUploadId: row.ledgerUploadId ?? undefined,
    recordHash: row.recordHash,
    prevHash: row.prevHash,
  };
}

function stableSnapshotJson(snapshot: AnalysisHistorySnapshot): string {
  // Fixed key order — do not rely on object insertion order alone.
  return JSON.stringify({
    band: snapshot.band,
    confirmedAlerts: snapshot.confirmedAlerts,
    noiseCount: snapshot.noiseCount,
    reportType: snapshot.reportType,
    criticalCount: snapshot.criticalCount,
    highCount: snapshot.highCount,
    mediumCount: snapshot.mediumCount,
    lowCount: snapshot.lowCount,
    infoCount: snapshot.infoCount,
    inputFingerprint: snapshot.inputFingerprint ?? "",
    inputSource: snapshot.inputSource ?? "",
    documentCount: snapshot.documentCount ?? 0,
    fileName: snapshot.fileName ?? "",
  });
}

/**
 * Persist a successful analysis. Idempotent on runId (no overwrite of prior fields).
 * Throws / returns ok:false on database failure — caller must not claim permanent save.
 */
export async function recordAnalysisHistory(
  input: AnalysisHistoryPersistInput
): Promise<HistoryPersistResult> {
  const graphSource: GraphSourceMode = input.graphSource === "ledger" ? "ledger" : "planted";
  const mode = graphSourceToDbMode(graphSource);
  const runId = String(input.runId || "").trim();
  const createdAtIso = input.createdAt;
  const riskScore = clampScore(Number(input.riskScore));

  if (!runId || !Number.isFinite(riskScore) || !createdAtIso || Number.isNaN(Date.parse(createdAtIso))) {
    return {
      ok: false,
      error: "Invalid analysis history payload.",
      storage: HISTORY_STORAGE,
    };
  }

  try {
    const existing = await db.analysisRun.findUnique({ where: { runId } });
    if (existing) {
      const mapped = rowToRecord(existing);
      return {
        ok: true,
        idempotentReuse: true,
        record: mapped ?? undefined,
        storage: HISTORY_STORAGE,
      };
    }

    const snapshotJson = stableSnapshotJson(input.snapshot);
    const prev = await db.analysisRun.findFirst({
      where: { mode },
      orderBy: [{ createdAt: "desc" }, { id: "desc" }],
      select: { recordHash: true },
    });
    const prevHash = prev?.recordHash ?? HISTORY_GENESIS;
    const createdAt = new Date(createdAtIso);
    const canonical = canonicalHistoryPayload({
      runId,
      mode,
      graphSource,
      reportType: input.reportType,
      riskScore,
      riskLevel: input.riskLevel,
      findingCount: Math.max(0, input.findingCount),
      criticalCount: Math.max(0, input.criticalCount),
      highCount: Math.max(0, input.highCount),
      mediumCount: Math.max(0, input.mediumCount),
      lowCount: Math.max(0, input.lowCount),
      infoCount: Math.max(0, input.infoCount),
      transactionCount: Math.max(0, input.transactionCount),
      createdAt: createdAt.toISOString(),
      snapshotJson,
      prevHash,
    });
    const recordHash = hashCanonical(canonical);

    const row = await db.analysisRun.create({
      data: {
        runId,
        mode,
        graphSource,
        reportType: input.reportType,
        riskScore,
        riskLevel: input.riskLevel,
        findingCount: Math.max(0, input.findingCount),
        criticalCount: Math.max(0, input.criticalCount),
        highCount: Math.max(0, input.highCount),
        mediumCount: Math.max(0, input.mediumCount),
        lowCount: Math.max(0, input.lowCount),
        infoCount: Math.max(0, input.infoCount),
        transactionCount: Math.max(0, input.transactionCount),
        ledgerUploadId: graphSource === "ledger" ? input.ledgerUploadId ?? null : null,
        snapshotJson,
        recordHash,
        prevHash,
        createdAt,
      },
    });

    // Trim oldest beyond cap (per mode) — never deletes the row just created if under cap.
    const count = await db.analysisRun.count({ where: { mode } });
    if (count > MAX_RECORDS_PER_MODE) {
      const oldest = await db.analysisRun.findMany({
        where: { mode },
        orderBy: [{ createdAt: "asc" }, { id: "asc" }],
        take: count - MAX_RECORDS_PER_MODE,
        select: { id: true, runId: true },
      });
      const dropIds = oldest.filter((o) => o.runId !== runId).map((o) => o.id);
      if (dropIds.length) {
        await db.analysisRun.deleteMany({ where: { id: { in: dropIds } } });
      }
    }

    return {
      ok: true,
      record: rowToRecord(row) ?? undefined,
      storage: HISTORY_STORAGE,
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : "database write failed";
    return {
      ok: false,
      error: message,
      storage: HISTORY_STORAGE,
    };
  }
}

/** Convenience for tests / migration that still speak riskTotal + criticalHighCount. */
export async function recordAnalysisHistoryLegacy(input: {
  runId: string;
  graphSource: GraphSourceMode;
  reportType: ReportType;
  riskTotal: number;
  findingCount: number;
  criticalHighCount: number;
  createdAt: string;
  ledgerUploadId?: string;
  riskLevel?: string;
}): Promise<HistoryPersistResult> {
  const critical = Math.max(0, Number(input.criticalHighCount) || 0);
  return recordAnalysisHistory({
    runId: input.runId,
    graphSource: input.graphSource,
    reportType: input.reportType,
    riskScore: input.riskTotal,
    riskLevel: input.riskLevel ?? "Moderate",
    findingCount: input.findingCount,
    criticalCount: critical,
    highCount: 0,
    mediumCount: 0,
    lowCount: 0,
    infoCount: 0,
    transactionCount: 0,
    createdAt: input.createdAt,
    ledgerUploadId: input.ledgerUploadId,
    snapshot: {
      band: input.riskLevel ?? "Moderate",
      confirmedAlerts: 0,
      noiseCount: 0,
      reportType: input.reportType,
      criticalCount: critical,
      highCount: 0,
      mediumCount: 0,
      lowCount: 0,
      infoCount: 0,
    },
  });
}

export async function listAnalysisHistory(mode: GraphSourceMode): Promise<AnalysisHistoryRecord[]> {
  const graphSource: GraphSourceMode = mode === "ledger" ? "ledger" : "planted";
  const dbMode = graphSourceToDbMode(graphSource);
  const rows = await db.analysisRun.findMany({
    where: { mode: dbMode, graphSource },
    orderBy: [{ createdAt: "asc" }, { id: "asc" }],
  });
  const out: AnalysisHistoryRecord[] = [];
  const seen = new Set<string>();
  for (const row of rows) {
    const mapped = rowToRecord(row);
    if (!mapped) continue;
    if (seen.has(mapped.runId)) continue;
    seen.add(mapped.runId);
    out.push(mapped);
  }
  return out;
}

export function buildRiskTrend(records: AnalysisHistoryRecord[]): RiskTrendPoint[] {
  return records.map((r) => ({
    period: formatPeriodLabel(r.createdAt),
    score: r.riskTotal,
    runId: r.runId,
    createdAt: r.createdAt,
  }));
}

export function compareLatestScores(records: AnalysisHistoryRecord[]): HistoryComparison {
  const sorted = [...records].sort((a, b) => Date.parse(a.createdAt) - Date.parse(b.createdAt));
  if (sorted.length === 0) {
    return {
      available: false,
      message: "No historical analysis records available yet.",
    };
  }
  if (sorted.length === 1) {
    return {
      available: false,
      message: "One analysis available. Historical trend comparison requires at least two analyses.",
      latestRunId: sorted[0].runId,
      latestScore: sorted[0].riskTotal,
    };
  }
  const previous = sorted[sorted.length - 2];
  const latest = sorted[sorted.length - 1];
  const absoluteChange = round1(latest.riskTotal - previous.riskTotal);
  let percentChange: number | null = null;
  if (previous.riskTotal === 0) {
    percentChange = latest.riskTotal === 0 ? 0 : null;
  } else {
    percentChange = round1((absoluteChange / previous.riskTotal) * 100);
  }
  const direction =
    absoluteChange > 0 ? "increased" : absoluteChange < 0 ? "decreased" : "unchanged";
  const pctText =
    percentChange === null
      ? "percent change not defined (previous score was 0)"
      : `${percentChange >= 0 ? "+" : ""}${percentChange}%`;
  return {
    available: true,
    message: `Latest vs previous analysis: risk ${direction} by ${Math.abs(absoluteChange).toFixed(1)} points (${pctText}).`,
    previousRunId: previous.runId,
    previousScore: previous.riskTotal,
    latestRunId: latest.runId,
    latestScore: latest.riskTotal,
    absoluteChange,
    percentChange,
  };
}

export async function getAnalysisHistoryView(mode: GraphSourceMode): Promise<AnalysisHistoryView> {
  const m: GraphSourceMode = mode === "ledger" ? "ledger" : "planted";
  const note =
    m === "ledger"
      ? "Ledger-mode history only — planted Demo analyses are excluded."
      : "Demo-mode history only — uploaded ledger analyses are excluded.";
  try {
    const records = await listAnalysisHistory(m);
    const chain = await verifyAnalysisHistoryChain(m);
    return {
      records,
      riskTrend: buildRiskTrend(records),
      comparison: compareLatestScores(records),
      storage: HISTORY_STORAGE,
      mode: m,
      note,
      chainValid: chain.valid,
      databaseAvailable: true,
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : "database unavailable";
    return {
      records: [],
      riskTrend: [],
      comparison: {
        available: false,
        message: "Historical analysis database is unavailable.",
      },
      storage: HISTORY_STORAGE,
      mode: m,
      note,
      databaseAvailable: false,
      error: message,
      chainValid: false,
    };
  }
}

/**
 * Verify hash chain for a mode, ordered by createdAt then id.
 * Detects modified scores/counts/timestamps/snapshots, broken prev links,
 * and reordering relative to the stored prevHash sequence.
 */
export async function verifyAnalysisHistoryChain(
  mode: GraphSourceMode
): Promise<HistoryChainVerification> {
  const graphSource: GraphSourceMode = mode === "ledger" ? "ledger" : "planted";
  const dbMode = graphSourceToDbMode(graphSource);
  const note =
    "SHA-256 hash chain over AnalysisRun rows for this mode. Detects modified fields and broken links. Not immutable storage — a DB administrator can rewrite records and hashes.";

  try {
    const rows = await db.analysisRun.findMany({
      where: { mode: dbMode, graphSource },
      orderBy: [{ createdAt: "asc" }, { id: "asc" }],
    });
    const failures: string[] = [];
    let expectedPrev = HISTORY_GENESIS;
    for (const row of rows) {
      if (row.prevHash !== expectedPrev) {
        failures.push(`broken_prev_link:${row.runId}`);
      }
      const canonical = canonicalHistoryPayload({
        runId: row.runId,
        mode: row.mode as HistoryDbMode,
        graphSource: row.graphSource as GraphSourceMode,
        reportType: row.reportType,
        riskScore: row.riskScore,
        riskLevel: row.riskLevel,
        findingCount: row.findingCount,
        criticalCount: row.criticalCount,
        highCount: row.highCount,
        mediumCount: row.mediumCount,
        lowCount: row.lowCount,
        infoCount: row.infoCount,
        transactionCount: row.transactionCount,
        createdAt: row.createdAt.toISOString(),
        snapshotJson: row.snapshotJson,
        prevHash: row.prevHash,
      });
      const expectedHash = hashCanonical(canonical);
      if (expectedHash !== row.recordHash) {
        failures.push(`hash_mismatch:${row.runId}`);
      }
      expectedPrev = row.recordHash;
    }
    return {
      valid: failures.length === 0,
      checked: rows.length,
      mode: graphSource,
      failures,
      note,
    };
  } catch (err) {
    return {
      valid: false,
      checked: 0,
      mode: graphSource,
      failures: [err instanceof Error ? err.message : "verify failed"],
      note,
    };
  }
}

/** Test helper: wipe AnalysisRun table (uses the configured DATABASE_URL). */
export async function resetAnalysisHistoryForTests(): Promise<void> {
  await db.analysisRun.deleteMany({});
}

/** Test helper: seed via Prisma (replaces JSON seed). Dedupes by runId. */
export async function seedAnalysisHistoryForTests(store: {
  planted: Array<Partial<AnalysisHistoryRecord> & { runId: string; createdAt: string; riskTotal: number }>;
  ledger: Array<Partial<AnalysisHistoryRecord> & { runId: string; createdAt: string; riskTotal: number }>;
}): Promise<void> {
  await resetAnalysisHistoryForTests();
  const buckets: Array<{ mode: GraphSourceMode; rows: typeof store.planted }> = [
    { mode: "planted", rows: store.planted },
    { mode: "ledger", rows: store.ledger },
  ];
  for (const bucket of buckets) {
    const seen = new Set<string>();
    const sorted = [...bucket.rows].sort(
      (a, b) => Date.parse(a.createdAt) - Date.parse(b.createdAt)
    );
    for (const r of sorted) {
      if (seen.has(r.runId)) continue;
      const risk = Number(r.riskTotal);
      if (!Number.isFinite(risk)) continue;
      if (r.graphSource && r.graphSource !== bucket.mode) continue;
      seen.add(r.runId);
      const reportType =
        r.reportType === "10-Q" || r.reportType === "INVOICE_BATCH" ? r.reportType : "10-K";
      await recordAnalysisHistoryLegacy({
        runId: r.runId,
        graphSource: bucket.mode,
        reportType,
        riskTotal: risk,
        findingCount: Math.max(0, Number(r.findingCount) || 0),
        criticalHighCount: Math.max(0, Number(r.criticalHighCount) || 0),
        createdAt: r.createdAt,
        ledgerUploadId: r.ledgerUploadId,
        riskLevel: r.riskLevel,
      });
    }
  }
}

/**
 * One-time cautious migration from Fix 7 JSON file.
 * Only imports records with established graphSource + valid scores.
 * Leaves ambiguous data unused. Renames file after attempt.
 */
export async function migrateJsonHistoryIfPresent(): Promise<{
  migrated: number;
  skipped: number;
  reason?: string;
}> {
  const p = path.join(process.cwd(), ".data", "analysis-history.json");
  if (!fs.existsSync(p)) {
    return { migrated: 0, skipped: 0, reason: "no JSON history file" };
  }
  let raw: unknown;
  try {
    raw = JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    return { migrated: 0, skipped: 0, reason: "JSON unreadable — left unused" };
  }
  const obj = raw as { planted?: unknown[]; ledger?: unknown[] };
  let migrated = 0;
  let skipped = 0;
  for (const [mode, list] of [
    ["planted", obj.planted],
    ["ledger", obj.ledger],
  ] as const) {
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (!item || typeof item !== "object") {
        skipped += 1;
        continue;
      }
      const row = item as Record<string, unknown>;
      if (row.graphSource !== mode) {
        skipped += 1;
        continue;
      }
      if (typeof row.runId !== "string" || !row.runId.trim()) {
        skipped += 1;
        continue;
      }
      const risk = Number(row.riskTotal);
      if (!Number.isFinite(risk)) {
        skipped += 1;
        continue;
      }
      if (
        typeof row.createdAt !== "string" ||
        Number.isNaN(Date.parse(row.createdAt))
      ) {
        skipped += 1;
        continue;
      }
      if (
        row.reportType !== "10-K" &&
        row.reportType !== "10-Q" &&
        row.reportType !== "INVOICE_BATCH"
      ) {
        skipped += 1;
        continue;
      }
      const result = await recordAnalysisHistoryLegacy({
        runId: row.runId.trim(),
        graphSource: mode,
        reportType: row.reportType,
        riskTotal: risk,
        findingCount: Math.max(0, Number(row.findingCount) || 0),
        criticalHighCount: Math.max(0, Number(row.criticalHighCount) || 0),
        createdAt: row.createdAt,
        ledgerUploadId:
          typeof row.ledgerUploadId === "string" ? row.ledgerUploadId : undefined,
      });
      if (result.ok) migrated += 1;
      else skipped += 1;
    }
  }
  try {
    fs.renameSync(p, `${p}.migrated`);
  } catch {
    /* leave file if rename fails */
  }
  return { migrated, skipped };
}
