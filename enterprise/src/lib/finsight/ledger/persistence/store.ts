/**
 * Secure ledger persistence — company-scoped uploads with encrypted payloads.
 *
 * Access control: callers must authenticate with the company API token.
 * UI role (admin/analyst/auditor) alone cannot cross tenants.
 * Demo/planted TRANSACTIONS are never written here.
 */

import { db } from "@/lib/db";
import type { Transaction } from "../../types";
import { LEDGER_MAX_DATA_ROWS, LEDGER_MAX_FILE_BYTES } from "../limits";
import { sanitizeLedgerTransactions } from "../../engine/orchestrator";
import {
  decryptLedgerPayload,
  encryptEmptyLedgerPayload,
  encryptLedgerPayload,
  generateCompanyToken,
  hashCompanyToken,
  tokensEqual,
} from "./crypto";
import type {
  CreateCompanyResult,
  LedgerContentType,
  LedgerUploadMeta,
  LedgerUploadRecord,
  PersistUploadInput,
} from "./types";

export class LedgerAccessError extends Error {
  status: number;
  constructor(message: string, status = 403) {
    super(message);
    this.name = "LedgerAccessError";
    this.status = status;
  }
}

export class LedgerValidationError extends Error {
  status: number;
  constructor(message: string, status = 400) {
    super(message);
    this.name = "LedgerValidationError";
    this.status = status;
  }
}

function toMeta(row: {
  id: string;
  companyId: string;
  fileName: string;
  contentType: string;
  byteSize: number;
  rowCount: number;
  validCount: number;
  rejectedCount: number;
  createdAt: Date;
  deletedAt: Date | null;
}): LedgerUploadMeta {
  return {
    id: row.id,
    companyId: row.companyId,
    fileName: row.fileName,
    contentType: row.contentType as LedgerContentType,
    byteSize: row.byteSize,
    rowCount: row.rowCount,
    validCount: row.validCount,
    rejectedCount: row.rejectedCount,
    createdAt: row.createdAt.toISOString(),
    deletedAt: row.deletedAt ? row.deletedAt.toISOString() : null,
  };
}

/** Create a tenant company and return a one-time API token. */
export async function createCompany(name: string): Promise<CreateCompanyResult> {
  const trimmed = name.trim();
  if (!trimmed || trimmed.length > 120) {
    throw new LedgerValidationError("Company name is required (max 120 characters).");
  }
  const apiToken = generateCompanyToken();
  const tokenHash = hashCompanyToken(apiToken);
  const company = await db.company.create({
    data: { name: trimmed, tokenHash },
  });
  return { companyId: company.id, name: company.name, apiToken };
}

/** Resolve company from Bearer / X-Company-Token. */
export async function authenticateCompany(apiToken: string | null | undefined) {
  if (!apiToken || typeof apiToken !== "string" || !apiToken.startsWith("fs_")) {
    throw new LedgerAccessError("Missing or invalid company API token.", 401);
  }
  const tokenHash = hashCompanyToken(apiToken);
  const company = await db.company.findUnique({ where: { tokenHash } });
  if (!company || !tokensEqual(company.tokenHash, tokenHash)) {
    throw new LedgerAccessError("Unauthorized — company token not recognized.", 401);
  }
  return company;
}

function assertContentType(v: string): LedgerContentType {
  if (v === "csv" || v === "xlsx" || v === "json") return v;
  throw new LedgerValidationError("Unsupported content type. Allowed: csv, xlsx, json.");
}

/** Serialized encrypted-payload size — never trust client-declared byteSize for limits. */
export function measureLedgerPayloadBytes(transactions: Transaction[]): number {
  return Buffer.byteLength(JSON.stringify({ transactions }), "utf8");
}

/**
 * Persist validated transactions for a company.
 * Re-sanitizes server-side; refuses oversize payloads; encrypts before write.
 */
export async function persistLedgerUpload(
  companyId: string,
  input: Omit<PersistUploadInput, "companyId">
): Promise<LedgerUploadMeta> {
  const contentType = assertContentType(input.contentType);
  const fileName = (input.fileName || "ledger.json").slice(0, 255);

  const transactions = sanitizeLedgerTransactions(input.transactions ?? []);
  if (transactions.length === 0) {
    throw new LedgerValidationError("No valid transactions to persist.");
  }
  if (transactions.length > LEDGER_MAX_DATA_ROWS) {
    throw new LedgerValidationError(
      `Upload exceeds maximum of ${LEDGER_MAX_DATA_ROWS} transactions.`,
      413
    );
  }

  // Never log transaction bodies — only counts.
  const payload = JSON.stringify({ transactions });
  const payloadBytes = Buffer.byteLength(payload, "utf8");
  if (payloadBytes > LEDGER_MAX_FILE_BYTES) {
    throw new LedgerValidationError(
      `Upload exceeds maximum size of ${LEDGER_MAX_FILE_BYTES} bytes.`,
      413
    );
  }

  // Optional original-file size from client (metadata only); clamp and never use for authz.
  const declared =
    typeof input.byteSize === "number" && Number.isFinite(input.byteSize) && input.byteSize > 0
      ? Math.floor(input.byteSize)
      : payloadBytes;
  const byteSize = Math.min(Math.max(declared, payloadBytes), LEDGER_MAX_FILE_BYTES);

  const blob = encryptLedgerPayload(companyId, payload);

  const row = await db.ledgerUpload.create({
    data: {
      companyId,
      fileName,
      contentType,
      byteSize,
      rowCount: transactions.length + (input.rejectedCount ?? 0),
      validCount: transactions.length,
      rejectedCount: input.rejectedCount ?? 0,
      // Prisma Bytes expects Uint8Array; Buffer is runtime-compatible but TS-narrowed separately.
      ciphertext: new Uint8Array(blob.ciphertext),
      iv: new Uint8Array(blob.iv),
      authTag: new Uint8Array(blob.authTag),
    },
  });

  return toMeta(row);
}

async function loadOwnedUpload(companyId: string, uploadId: string, includeDeleted = false) {
  const row = await db.ledgerUpload.findFirst({
    where: {
      id: uploadId,
      companyId,
      ...(includeDeleted ? {} : { deletedAt: null }),
    },
  });
  if (!row) {
    throw new LedgerAccessError("Upload not found for this company.", 404);
  }
  return row;
}

export async function listLedgerUploads(companyId: string): Promise<LedgerUploadMeta[]> {
  const rows = await db.ledgerUpload.findMany({
    where: { companyId, deletedAt: null },
    orderBy: { createdAt: "desc" },
    select: {
      id: true,
      companyId: true,
      fileName: true,
      contentType: true,
      byteSize: true,
      rowCount: true,
      validCount: true,
      rejectedCount: true,
      createdAt: true,
      deletedAt: true,
    },
  });
  return rows.map(toMeta);
}

export async function getLedgerUpload(
  companyId: string,
  uploadId: string,
  opts?: { includeTransactions?: boolean }
): Promise<LedgerUploadMeta | LedgerUploadRecord> {
  const row = await loadOwnedUpload(companyId, uploadId);
  const meta = toMeta(row);
  if (!opts?.includeTransactions) return meta;

  const json = decryptLedgerPayload(companyId, {
    ciphertext: Buffer.from(row.ciphertext),
    iv: Buffer.from(row.iv),
    authTag: Buffer.from(row.authTag),
  });
  const parsed = JSON.parse(json) as { transactions?: Transaction[] };
  const transactions = sanitizeLedgerTransactions(parsed.transactions ?? []);
  return { ...meta, transactions };
}

/**
 * Soft-delete by default: marks deletedAt **and scrubs ciphertext** (empty sealed payload)
 * so soft-deleted financial data is not recoverable from the row.
 * hardDelete removes the row entirely.
 */
export async function deleteLedgerUpload(
  companyId: string,
  uploadId: string,
  opts?: { hard?: boolean }
): Promise<{ deleted: true; hard: boolean; scrubbed: boolean }> {
  const row = await loadOwnedUpload(companyId, uploadId, true);
  if (opts?.hard) {
    await db.ledgerUpload.delete({ where: { id: row.id } });
    return { deleted: true, hard: true, scrubbed: true };
  }
  if (!row.deletedAt) {
    const empty = encryptEmptyLedgerPayload(companyId);
    await db.ledgerUpload.update({
      where: { id: row.id },
      data: {
        deletedAt: new Date(),
        ciphertext: new Uint8Array(empty.ciphertext),
        iv: new Uint8Array(empty.iv),
        authTag: new Uint8Array(empty.authTag),
        validCount: 0,
      },
    });
    return { deleted: true, hard: false, scrubbed: true };
  }
  // Already soft-deleted — ensure payload stays scrubbed if an older row still holds data.
  const empty = encryptEmptyLedgerPayload(companyId);
  await db.ledgerUpload.update({
    where: { id: row.id },
    data: {
      ciphertext: new Uint8Array(empty.ciphertext),
      iv: new Uint8Array(empty.iv),
      authTag: new Uint8Array(empty.authTag),
      validCount: 0,
    },
  });
  return { deleted: true, hard: false, scrubbed: true };
}

export async function linkAnalysisToUpload(
  companyId: string,
  uploadId: string,
  runId: string
): Promise<void> {
  await loadOwnedUpload(companyId, uploadId);
  await db.ledgerAnalysisLink.create({
    data: { uploadId, runId },
  });
}

export async function getUploadIdsForRun(runId: string): Promise<string[]> {
  const links = await db.ledgerAnalysisLink.findMany({
    where: { runId },
    select: { uploadId: true },
  });
  return links.map((l) => l.uploadId);
}

/** Test helper — wipe all ledger data (never expose via public API). */
export async function __dangerouslyResetLedgerStoreForTests(): Promise<void> {
  if (process.env.NODE_ENV === "production") {
    throw new Error("__dangerouslyResetLedgerStoreForTests is blocked in production.");
  }
  await db.ledgerAnalysisLink.deleteMany();
  await db.ledgerUpload.deleteMany();
  await db.company.deleteMany();
}
