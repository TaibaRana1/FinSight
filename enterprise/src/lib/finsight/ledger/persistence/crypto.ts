/**
 * At-rest encryption for ledger payloads.
 * Key material comes from LEDGER_ENCRYPTION_KEY (env) — never log plaintext txs.
 */

import { createCipheriv, createDecipheriv, createHash, randomBytes, timingSafeEqual } from "node:crypto";

const ALGO = "aes-256-gcm";
/** Minimum length for LEDGER_ENCRYPTION_KEY (docs require 32+ for production). */
export const LEDGER_ENCRYPTION_KEY_MIN_LEN = 32;

function masterKey(): Buffer {
  const secret = process.env.LEDGER_ENCRYPTION_KEY ?? "";
  if (secret.length < LEDGER_ENCRYPTION_KEY_MIN_LEN) {
    throw new Error(
      `LEDGER_ENCRYPTION_KEY is missing or too short (min ${LEDGER_ENCRYPTION_KEY_MIN_LEN} chars). See docs/LEDGER_PERSISTENCE.md.`
    );
  }
  return createHash("sha256").update(`finsight-ledger-v1:${secret}`).digest();
}

/** Per-company key derivation so ciphertext from one tenant cannot be decrypted as another. */
function companyKey(companyId: string): Buffer {
  return createHash("sha256")
    .update(Buffer.concat([masterKey(), Buffer.from(`|company|${companyId}`, "utf8")]))
    .digest();
}

export function hashCompanyToken(token: string): string {
  return createHash("sha256").update(`finsight-token-v1:${token}`).digest("hex");
}

export function generateCompanyToken(): string {
  return `fs_${randomBytes(32).toString("base64url")}`;
}

export function tokensEqual(aHash: string, bHash: string): boolean {
  try {
    const a = Buffer.from(aHash, "hex");
    const b = Buffer.from(bHash, "hex");
    if (a.length !== b.length) return false;
    return timingSafeEqual(a, b);
  } catch {
    return false;
  }
}

/** Constant-time compare for bootstrap secrets (handles unequal lengths). */
export function secretsEqual(a: string, b: string): boolean {
  const aBuf = Buffer.from(a, "utf8");
  const bBuf = Buffer.from(b, "utf8");
  if (aBuf.length !== bBuf.length) {
    // Still do a dummy compare to reduce trivial timing oracles on length alone.
    const dummy = createHash("sha256").update(aBuf).digest();
    timingSafeEqual(dummy, dummy);
    return false;
  }
  return timingSafeEqual(aBuf, bBuf);
}

export type EncryptedBlob = {
  ciphertext: Buffer;
  iv: Buffer;
  authTag: Buffer;
};

export function encryptLedgerPayload(companyId: string, plaintextUtf8: string): EncryptedBlob {
  const iv = randomBytes(12);
  const key = companyKey(companyId);
  const cipher = createCipheriv(ALGO, key, iv);
  const ciphertext = Buffer.concat([cipher.update(plaintextUtf8, "utf8"), cipher.final()]);
  return { ciphertext, iv, authTag: cipher.getAuthTag() };
}

export function decryptLedgerPayload(companyId: string, blob: EncryptedBlob): string {
  const key = companyKey(companyId);
  const decipher = createDecipheriv(ALGO, key, blob.iv);
  decipher.setAuthTag(blob.authTag);
  return Buffer.concat([decipher.update(blob.ciphertext), decipher.final()]).toString("utf8");
}

/** Sealed empty payload used to scrub soft-deleted uploads (ciphertext no longer holds txs). */
export function encryptEmptyLedgerPayload(companyId: string): EncryptedBlob {
  return encryptLedgerPayload(companyId, JSON.stringify({ transactions: [] }));
}
