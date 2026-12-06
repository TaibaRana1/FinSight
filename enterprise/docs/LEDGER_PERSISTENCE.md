# Ledger persistence & tenant isolation

## Security posture (honest)

FinSight ledger persistence implements **company-token multi-tenancy** and **AES-256-GCM at-rest encryption**. It is **not** a complete production IAM stack:

| Layer | Status |
|-------|--------|
| NextAuth / login sessions | **Not configured** — `next-auth` is a dependency only |
| UI RBAC (`admin` / `analyst` / `auditor`) | Client-selected demo roles; **not** tenant auth |
| Company API token | **Implemented** — possession of `fs_…` token scopes uploads |
| AES-256-GCM payloads | **Implemented** — key from `LEDGER_ENCRYPTION_KEY` + per-company derivation |
| TLS / rate limits / WAF | **Deployer responsibility** — not provided by this app |
| Demo planted `TRANSACTIONS` | Never written to the ledger store |

**Do not claim production-ready security** unless the deployment checklist below is satisfied and independently verified.

## Deployment configuration (required)

1. Copy `.env.example` → `.env` (never commit real secrets).
2. Set `LEDGER_ENCRYPTION_KEY` to **≥ 32** random characters (`openssl rand -base64 32`).
3. Set `LEDGER_BOOTSTRAP_SECRET` to **≥ 16** random characters (`openssl rand -hex 32`).
   - **Production (`NODE_ENV=production`)**: company create is **refused (503)** if this is missing.
   - Clients must send header `X-Ledger-Bootstrap-Secret: <secret>` when creating companies.
4. Set `DATABASE_URL` (SQLite under `.data/` for local; **Postgres** recommended for production).
5. Apply schema:

```bash
npx prisma generate
npx prisma db push
```

6. Ensure `.data/` is **not** web-accessible (gitignored; never under `public/`).
7. Terminate **TLS** at the reverse proxy; do not send company tokens over cleartext HTTP.
8. Add **rate limits** on `/api/ledger/*` and `/api/analyze` at the proxy.

## APIs

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/api/ledger/companies` | `X-Ledger-Bootstrap-Secret` (required in prod) | Create company; returns `apiToken` once |
| GET | `/api/ledger/uploads` | `Authorization: Bearer` or `X-Company-Token` | List metadata (no bodies) |
| POST | `/api/ledger/uploads` | company token | Persist validated txs (encrypted) |
| GET | `/api/ledger/uploads/:id` | company token | Metadata; `?include=transactions` for payload |
| DELETE | `/api/ledger/uploads/:id` | company token | Soft-delete + **ciphertext scrub**; `?hard=1` row remove |
| POST | `/api/analyze` | company token **header** when `uploadId` set | Analyze from stored upload |

### Analyze with stored upload

```json
{
  "reportType": "10-K",
  "role": "admin",
  "graphSource": "ledger",
  "uploadId": "<upload cuid>"
}
```

Header only: `X-Company-Token: fs_...` or `Authorization: Bearer fs_...`  
**JSON body must not carry the company token** (rejected / ignored — prevents proxy & APM log leakage).

Demo mode (`graphSource: "planted"`) never loads uploads.

### Console UI (optional persistence)

The main forensic console analyzes ledgers **ephemerally by default** (inline `transactions`).

If `sessionStorage.setItem("finsight.ledger.apiToken", "<fs_…>")` is set after `POST /api/ledger/companies`, Analyze will:

1. `POST /api/ledger/uploads` (encrypted), then
2. `POST /api/analyze` with `uploadId` + `Authorization` header.

Persist failures **fall back to ephemeral analysis** and toast a warning — they never claim a successful encrypted save. Demo/planted mode is unchanged.

## Security properties (implemented)

- Payloads encrypted at rest with **AES-256-GCM**; key material from `LEDGER_ENCRYPTION_KEY` (≥32) with per-`companyId` derivation.
- Cross-tenant reads/deletes fail with **401/404**.
- Upload size limits enforced on the **server-measured** sanitized JSON payload (not client-declared `byteSize`).
- Soft-delete sets `deletedAt` and **overwrites ciphertext** with a sealed empty payload (financial rows not recoverable from that upload).
- Hard-delete (`?hard=1`) removes the row (and ciphertext) permanently.
- Audit events record upload ids and counts — **not** amounts or full transaction JSON.
- Prisma query logging of row bodies is disabled (`error`/`warn` only).

## Traceability

- `LedgerAnalysisLink` maps `runId` ↔ `uploadId` (company-scoped create via owned upload check).
- Analysis results include `ledgerUploadId` / `ledgerCompanyId` when analysis used a stored upload.
- Findings / structured points reference transaction ids from the upload corpus only (ledger mode).
- Smart Audit historical scores persist in `AnalysisRun` (same `DATABASE_URL`) — see [ANALYSIS_HISTORY.md](./ANALYSIS_HISTORY.md).

## Deletion & retention

| Action | Metadata | Ciphertext |
|--------|----------|------------|
| Soft-delete | Retained (`deletedAt` set); hidden from list/get | **Scrubbed** (empty sealed payload) |
| Hard-delete | Removed | Removed with row |

Soft-deleted uploads are not readable via the API. Older deployments that soft-deleted **before** scrubbing may still hold ciphertext until a hard-delete or a second soft-delete call (re-scrub).

## Known residual risks (not “fixed” by this app alone)

- Ephemeral `/api/analyze` with inline `transactions` remains **unauthenticated compute** (demo path) — protect with network controls / rate limits.
- Compromise of `LEDGER_ENCRYPTION_KEY` + database allows decrypting all tenants’ ciphertext.
- No automated key rotation / KMS envelope encryption.
- Bootstrap secret still allows minting tenants to whoever holds it — treat like a root credential.
