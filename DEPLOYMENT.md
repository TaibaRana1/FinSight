# FinSight — Deployment Guide (FYP)

**Audience:** local Final Year Project demonstration and university evaluation.  
**Not** a public multi-user or internet-facing production guide.

This document describes how to **install, configure, run, test, and build** FinSight as it exists today. Every command below matches scripts and paths in this repository.

**Evaluator quick path:** [`DEMO_GUIDE.md`](DEMO_GUIDE.md) · Milestone 6 validation report: [`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md). Primary financial-intelligence demo URL after `python app.py`: `http://127.0.0.1:5000/dossier`.

---

## 1. Architecture overview

FinSight is a **dual stack**. The Enterprise Next.js app and the Flask/Python apps are **independent**. Flask is **not** required for Enterprise to run.

| Component | Path | Port | Required for Enterprise demo? | Role |
| --- | --- | --- | --- | --- |
| **Enterprise (Next.js)** | `enterprise/` | **3000** | **Yes** | Fraud / anomaly UI, APIs, Prisma persistence, Smart Audit |
| **Flask Mid-1 / Mid-2** | `app.py` (+ templates/static) | **5000** (`127.0.0.1`) | No | `/` → `/mid2`; Mid-1 UI (`/mid1`); Mid-2 UI (`/mid2`) |
| **Mid-1 Python package** | `finsight_mid1part/` | n/a | No | Evidence / optional LLM / Streamlit extras |
| **Mid-2 pipeline** | `FinSight Final iteration/` | n/a | No | Offline SYS verification pipeline (source of truth for Mid-2 gold) |
| **Prisma SQLite** | URL in `enterprise/.env` | n/a | Yes (for history + ledger persist) | `Company`, `LedgerUpload`, `AnalysisRun`, … |

```
                    ┌─────────────────────────────┐
   Browser ────────►│  Enterprise Next.js :3000   │──► Prisma SQLite (or Postgres URL)
                    │  (fraud engines + APIs)     │
                    └─────────────────────────────┘
                                   ✕ no HTTP dependency on Flask

                    ┌─────────────────────────────┐
   Browser ────────►│  Flask app.py :5000         │──► Mid-1 / Mid-2 Python code on disk
                    │  (Mid-1 / Mid-2 UI)         │
                    └─────────────────────────────┘
```

**Optional services**

- Anthropic LLM (Mid-1 / Mid-2 writer or extract) — only if `ANTHROPIC_API_KEY` is set.
- Live SEC ingest — only if `SEC_USER_AGENT` is set for Mid-1 SEC paths.
- Enterprise optional document scan (`/api/llm-context`) — uses `z-ai-web-dev-sdk` when available; otherwise heuristic fallback. Does **not** change the main risk score.

---

## 2. Required software and versions

Aligned with CI (`.github/workflows/ci.yml`):

| Software | Version | Used by |
| --- | --- | --- |
| **Node.js** | **20** (20+ recommended) | Enterprise |
| **npm** | Bundled with Node 20 | **Official** package manager for Enterprise |
| **Python** | **3.11** (CI); 3.10+ typically fine | Flask / Mid-1 / Mid-2 |
| **pip** | Current with Python | Python deps |

**Package manager policy**

- Use **`npm ci`** with the committed **`enterprise/package-lock.json`**.
- A `enterprise/bun.lock` file may exist in the tree; **Bun is not the documented installation path**. Do not delete `bun.lock` without team approval. Do not mix Bun and npm installs for the same working tree.

---

## 3. Node.js 20 and npm setup

1. Install [Node.js 20 LTS](https://nodejs.org/).
2. Confirm versions:

```bash
node -v    # expect v20.x
npm -v
```

3. All Enterprise commands below are run from **`enterprise/`** unless noted.

---

## 4. Enterprise installation (Next.js)

From the **repository root** (the folder that contains `enterprise/`, `app.py`, and this file):

```bash
cd enterprise
npm ci
```

Copy the env template (Windows vs Unix):

```bash
# Windows (cmd / PowerShell)
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `enterprise/.env` — see [§7 Environment variables](#7-environment-variable-configuration). Replace placeholder values with **local-only** secrets you generate yourself. Never commit `.env`.

Generate the Prisma client and apply the schema to a local SQLite file:

```bash
npm run db:generate
npx prisma db push
```

Notes:

- Prefer **`npx prisma db push`** (no data-loss flag) for normal local setup.
- The npm script `npm run db:push` runs `prisma db push --accept-data-loss`. That flag is used in **CI** for disposable databases. **Do not** use `--accept-data-loss` as a recommended production deployment command.
- There is **no** `enterprise/prisma/migrations/` directory today. Schema sync is via `db push` only. This is acceptable for local FYP SQLite; it is **not** production migration readiness.

Create the data directory if needed (gitignored):

```bash
# from enterprise/
mkdir .data
```

Default `DATABASE_URL` in `.env.example` is `file:../.data/finsight.db`, which resolves relative to `prisma/` → **`enterprise/.data/finsight.db`**.

---

## 5. Python 3.11 setup

Install Python 3.11 (matches CI). Confirm:

```bash
python --version
# or
python3 --version
```

Keep **separate** virtual environments per stack if you prefer (recommended). Do **not** merge the three `requirements.txt` files into one.

---

## 6. Python component installation

### 6.1 Flask Mid-1 / Mid-2 (root)

From the **repository root**:

```bash
pip install -r requirements.txt
python app.py
```

- Serves **http://127.0.0.1:5000**
- `/` — redirects to `/mid2` (Final Iteration landing)
- `/mid1` — FYP-1 Mid Evaluation UI
- `/mid2` — Final Iteration UI

Flask binds to **localhost only** (`127.0.0.1`). Do not rebind to `0.0.0.0` for a public demo.

Optional root `.env` (gitignored) for Mid-1 LLM/SEC vars — loaded by `app.py` via `python-dotenv` **without overriding** variables already set in the shell.

### 6.2 Mid-1

```bash
pip install -r finsight_mid1part/requirements.txt
python -m pytest finsight_mid1part/tests/ -q
```

Install Mid-1 extras when you need Streamlit / optional Anthropic. Root `test_pipeline.py` still exercises the legacy offline Trust pipeline modules (not a Flask UI page):

```bash
python -m pytest test_pipeline.py -q
```

Run root and Mid-1 tests as **separate** invocations (both directories contain a `test_pipeline.py`-style basename clash if combined carelessly). CI runs them separately.

### 6.3 Mid-2

```bash
cd "FinSight Final iteration"
pip install -r requirements.txt
python -m pytest tests/ -q
python pipeline_mid2.py --skip-pdf-ingest --max-retries 1
```

Mid-2 is an **offline** pipeline. Enterprise Claims uses a **static** Mid-2 snapshot (`enterprise/src/lib/finsight/data/sys.ts`); `npm run test:sys-snapshot` fails if Mid-2 `generated_at` drifts.

---

## 7. Environment variable configuration

### 7.1 Where files live

| File | Purpose |
| --- | --- |
| `enterprise/.env` | **Required** for Enterprise / Prisma / ledger crypto. Next.js and Prisma load this from `enterprise/`. |
| `enterprise/.env.example` | Template only — safe to commit. |
| Repository root `.env` | Optional — Flask / Mid-1 LLM & SEC helpers. |

**Why Enterprise vars belong in `enterprise/.env`:** Next.js and Prisma run with `enterprise/` as the working directory. A root-only `.env` is **not** automatically used by the Enterprise app.

**Never:**

- Commit `.env` (blocked by `.gitignore`).
- Put secrets in `NEXT_PUBLIC_*` variables (none are required for core FinSight).
- Paste real API keys into documentation, tickets, or screenshots.

### 7.2 Variable inventory

| Variable | Used by | Required? | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | Prisma / Enterprise | **Yes** | SQLite path or Postgres URL |
| `LEDGER_ENCRYPTION_KEY` | Enterprise ledger crypto | **Yes** for persisted ledger uploads (≥32 characters) | AES-256-GCM for `LedgerUpload` ciphertext |
| `LEDGER_BOOTSTRAP_SECRET` | `POST /api/ledger/companies` | **Yes in production** (`NODE_ENV=production`); optional in local `next dev` | Gates company provisioning (`X-Ledger-Bootstrap-Secret`) |
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Security tab demo cipher | Optional (≥16 if set) | Demo-only cipher; if unset, process-ephemeral key is used and labelled |
| `NODE_ENV` | Next / bootstrap gate | Set by tooling | `production` enables stricter bootstrap checks |
| `CI` | Test scripts | CI / tests only | Isolates test DBs and behaviours |
| `ANTHROPIC_API_KEY` | Mid-1 / Mid-2 optional LLM | Optional | LLM writer / extract when enabled |
| `FINSIGHT_MODEL` | Mid-1 / Mid-2 optional LLM | Optional | Model id override |
| `SEC_USER_AGENT` | Mid-1 SEC ingest | Conditional | Required **only** for live SEC (`source=sec`) requests |

### 7.3 Creating local secrets

Generate your own values locally (examples only — **do not** copy these into commits as “the” project secrets):

```bash
# macOS / Linux / Git Bash
openssl rand -base64 32    # candidate for LEDGER_ENCRYPTION_KEY
openssl rand -hex 32       # candidate for LEDGER_BOOTSTRAP_SECRET
openssl rand -base64 24    # candidate for FINSIGHT_DEMO_ENCRYPTION_KEY
```

On Windows without OpenSSL, use any password manager or `node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"` from a Node install.

Replace every `replace-with-…` placeholder in `.env.example` before relying on ledger persistence.

---

## 8. Prisma and database (SQLite)

### What exists today

- Schema: `enterprise/prisma/schema.prisma`
- Client: `@prisma/client` via `npm run db:generate` / `npx prisma generate`
- **No** `prisma/migrations/` directory
- Local/CI schema apply: **`prisma db push`**
- Models used for demo persistence: `Company`, `LedgerUpload`, `LedgerAnalysisLink`, `AnalysisRun`

### Initialize (local FYP)

```bash
cd enterprise
npm run db:generate
npx prisma db push
```

### What is persisted

| Data | Model / store | Survives restart? |
| --- | --- | --- |
| Smart Audit analysis history | `AnalysisRun` (+ hash fields) | Yes, if the SQLite file is kept |
| Encrypted ledger uploads | `LedgerUpload` (+ company token hash) | Yes |
| Security-tab audit chain | In-memory | **No** — resets on process restart |

### Preserving data

- Back up the SQLite file pointed to by `DATABASE_URL` (default under `enterprise/.data/`).
- Deleting that file **wipes** companies, uploads, and Smart Audit history for that URL.
- History/persistence **tests** use isolated files under `.data/` — they do not target your demo `finsight.db` when scripts set their own `DATABASE_URL`.

### Local FYP vs future production DB

| Topic | Local FYP (current) | Future production (not implemented here) |
| --- | --- | --- |
| Engine | SQLite file | Typically Postgres (`DATABASE_URL`) |
| Schema apply | `prisma db push` | Versioned **`prisma migrate`** history |
| Data-loss flags | Avoid in shared DBs | Never use `--accept-data-loss` on real data |
| Multi-tenant history | Global per Demo/Ledger mode | Would need per-company scoping (schema change — not in P3) |

Do **not** claim production migration readiness while `migrations/` is absent.

More detail: `enterprise/docs/ANALYSIS_HISTORY.md`, `enterprise/docs/LEDGER_PERSISTENCE.md`.

---

## 9. Development startup

### Enterprise only (minimum FYP demo)

```bash
cd enterprise
npm run db:generate    # if not already done
npx prisma db push     # if DB not yet created
npm run dev
```

Open **http://localhost:3000**. The UI auto-runs a Demo analysis on first load.

**Windows note:** `npm run dev` is defined as `next dev -p 3000 2>&1 | tee dev.log`. If `tee` is unavailable in PowerShell/cmd, run:

```bash
npx next dev -p 3000
```

Port busy? `npx next dev -p 3001`

### Flask Mid-1 / Mid-2 UI (optional)

```bash
# repository root
python app.py
```

Open **http://127.0.0.1:5000/** (lands on `/mid2`)

### Startup order

1. Configure `enterprise/.env`
2. Prisma generate + `db push`
3. Start Enterprise (`npm run dev` or `npx next dev -p 3000`)
4. Optionally start Flask for Mid-1 / Mid-2 demos

---

## 10. Production build and startup (local machine)

From `enterprise/`:

```bash
npm run build
npm run start
```

What these scripts do:

- `build` → `next build --webpack` then `node scripts/copy-standalone-assets.mjs` (copies `.next/static` and `public/` into the standalone output)
- `start` → `node .next/standalone/server.js` (`output: "standalone"` in `next.config.ts`)

Requirements:

- Run **`npm run build` successfully before** `npm run start`
- Same `enterprise/.env` (or equivalent environment) must be available to the Node process
- For `NODE_ENV=production`, set `LEDGER_BOOTSTRAP_SECRET` before creating companies

This is a **local standalone** start — not a claim of hosted cloud production hardening.

---

## 11. Testing

### Enterprise (from `enterprise/`)

```bash
npm run test:ci
npm run build
npx tsc --noEmit
```

`test:ci` runs the regression suite defined in `package.json` (security, history, isolation, risk, agents, ledger, e2e, SYS snapshot, history fingerprint, …).

Individual suites: `npm run test:security`, `test:smart-audit-history`, `test:document-isolation`, etc.

### Python

```bash
# repository root — legacy Trust pipeline modules (offline; not a UI page)
python -m pytest test_pipeline.py -q

# Mid-1
python -m pytest finsight_mid1part/tests/ -q

# Mid-2
cd "FinSight Final iteration"
python -m pytest tests/ -q
```

CI also runs these jobs on push/PR to `main` (Node 20 + Python 3.11).

---

## 12. Authentication and security transparency (FYP)

**Current behaviour (honest):**

- UI roles (`admin` / `analyst` / `auditor`) are **simulated**. The client sends a claimed `role` string; some APIs call `requirePermission` against that claim. This is **not** login-based identity.
- Ledger **company API tokens** (`fs_…`) are validated server-side (SHA-256 hash stored; plaintext shown once). Uploads are encrypted with `LEDGER_ENCRYPTION_KEY` (AES-256-GCM).
- Ledger tokens currently have **no expiry / revocation** mechanism beyond deleting the company/upload rows.
- Some routes remain **ungated** or rely on claimed roles (for example optional `/api/llm-context` has no login gate).
- Flask has **no** application authentication; mitigation is **localhost bind**.
- `next-auth` may appear in `package.json` but **no login flow is configured**.

> **Warning:** FinSight's current authentication is **not suitable for public multi-user deployment**.  
> For the FYP: keep services on **localhost**, do **not** expose the app to the public internet, and do **not** describe simulated RBAC as real login security.

Trust-score and fraud-risk meanings: see `enterprise/docs/TRUST_SCORES.md`.

---

## 13. Troubleshooting

| Problem | Likely cause | Fix |
| --- | --- | --- |
| `npm ci` fails | Wrong directory or Node version | `cd enterprise`, use Node 20, use `package-lock.json` |
| Prisma cannot find DB / schema errors | Missing generate or wrong `DATABASE_URL` | `npm run db:generate` then `npx prisma db push` from `enterprise/` |
| Ledger encrypt errors | Short or missing key | Set `LEDGER_ENCRYPTION_KEY` to ≥32 characters in `enterprise/.env` |
| Company create fails in production start | Missing bootstrap secret | Set `LEDGER_BOOTSTRAP_SECRET` when `NODE_ENV=production` |
| Port 3000 in use | Another process | `npx next dev -p 3001` |
| `npm run dev` fails on Windows (`tee`) | `tee` not in PATH | `npx next dev -p 3000` |
| `npm run start` fails | No prior build / missing standalone assets | Run `npm run build` first |
| History empty after restart | Different `DATABASE_URL` or deleted `.db` file | Confirm path in `.env`; restore backup if needed |
| LLM / heuristic only | No LLM credentials | Expected; risk score unchanged |
| Flask import errors | Wrong venv / missing root requirements | `pip install -r requirements.txt` from repo root |
| Mid-1 tests fail without Anthropic | Optional dep | Install Mid-1 requirements; LLM paths skip without key |
| Enterprise README said `cd FinSight` | Outdated path | Use `cd enterprise` from repo root (see `enterprise/README.md`) |

---

## 14. Quick reference — minimum FYP demo

```bash
# 1) Enterprise
cd enterprise
npm ci
copy .env.example .env          # then edit secrets locally
npm run db:generate
npx prisma db push
npx next dev -p 3000            # or: npm run dev
# → http://localhost:3000

# 2) Optional Flask (Mid-1 / Mid-2)
cd ..
pip install -r requirements.txt
python app.py
# → http://127.0.0.1:5000/  (redirects to /mid2)
```

---

## 15. What this guide deliberately does not do

- Introduce Auth.js / NextAuth wiring
- Create Prisma migrations
- Change API authorization behaviour
- Merge Python requirements
- Delete or regenerate `bun.lock` / `package-lock.json`
- Claim public-internet production readiness
