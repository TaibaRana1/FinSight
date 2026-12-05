# Analysis history (Smart Audit) — persistence & backup

FinSight stores Smart Audit historical analysis in the **same Prisma database** used for ledger uploads (`DATABASE_URL`). Provider defaults to **SQLite** (`file:../.data/finsight.db`).

Model: `AnalysisRun` — one row per successful analysis (`runId` unique). Demo (`mode=DEMO`, `graphSource=planted`) and Ledger (`mode=LEDGER`, `graphSource=ledger`) are filtered server-side and never mixed.

## Apply schema

```bash
npx prisma generate
npx prisma db push
```

History **survives application restarts** because rows live in the database file (or Postgres), not process memory.

## Backup (SQLite)

1. Stop the app (or ensure no writes) so the file is consistent.
2. Copy the database file:

```bash
# From FinSight/
copy .data\finsight.db .data\finsight-backup-YYYYMMDD.db
```

On Unix:

```bash
cp .data/finsight.db .data/finsight-backup-$(date +%Y%m%d).db
```

Optional: also copy any `.data/analysis-history.json.migrated` artifact (legacy Fix 7 file; not used at runtime).

## Restore (SQLite)

1. Stop the app.
2. Replace `.data/finsight.db` with the backup copy.
3. Run `npx prisma generate` if the client is missing, then start the app.
4. Confirm Smart Audit history for Demo/Ledger via `GET /api/analysis-history?graphSource=planted&role=admin`.

## Postgres (optional)

If `DATABASE_URL` points at Postgres, use the provider’s dump/restore (`pg_dump` / `pg_restore`). Keep migrations/`db push` reproducible from `prisma/schema.prisma`.

## Hash chain (honest limits)

Each `AnalysisRun` stores `recordHash` and `prevHash` (SHA-256 over a canonical field string within the same mode). Verification detects modified scores, counts, timestamps, snapshots, broken previous-hash links, and reordering relative to `prevHash`.

This is **not** immutable storage. An administrator with full database write access can rewrite rows and hashes. Do not claim enterprise audit immutability.

## Legacy JSON

Fix 7 used `.data/analysis-history.json`. Fix 8 uses Prisma only. A cautious one-time migrator (`migrateJsonHistoryIfPresent`) imports only records with established `graphSource` and valid scores; ambiguous rows are skipped. Runtime does **not** fall back to JSON or fabricate data.

## Retention

Historical rows are **not** auto-deleted on analysis failure or mode switch. A soft cap trims the oldest rows per mode above 40 entries so the demo database stays bounded.
