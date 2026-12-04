# FinSight Enterprise — Dual-Pipeline Multi-Agent Financial Fraud Detection

Final Year Project (FYP) · FinSight Enterprise

FinSight Enterprise is a web-based AI fraud-detection system for finance teams and auditors.
It reads **both kinds of evidence** — structured records (payment ledgers, spreadsheets) and
unstructured documents (invoices, emails, contracts) — and turns them into a single
**0–100 weighted fraud-risk score** backed by evidence, U.S. regulation citations (SOX / SEC /
GAAP / FinCEN), and plain-English explanations that non-finance people can understand.

Everything runs locally. No database server is required; the demo corpus ships with the code.

---

## 1. Quick start (2 steps)

### Requirements
- **Node.js 20+** (download: https://nodejs.org) — *or* **Bun 1.1+** (either works)
- Internet connection **only for the first install** (the app itself runs offline;
  the optional LLM deep-scan degrades gracefully to a built-in detector if unreachable)

### Option A — with npm (most common)

```bash
# 1. unzip the folder, then inside it:
npm install        # first time only (~2-4 min)

# 2. start the app
npm run dev
```

### Option B — with Bun (faster)

```bash
bun install        # first time only
bun run dev
```

Then open **http://localhost:3000** in your browser.

The dashboard loads and **automatically runs the first full analysis** (risk score, alerts,
graph anomalies, DBSCAN clusters, compliance checks, ratio monitor, audit plan) — you do not
need to configure anything.

> First-run tip: the dev server prints `Ready in ~10s`. If port 3000 is busy, run
> `npx next dev -p 3001` and open http://localhost:3001 instead.

### Production build (optional, for demos)

```bash
npm run build
npm run start      # serves the optimized build
```

---

## 2. What you will see (guided 3-minute tour)

The header holds three controls — **report type** (10-K annual review / 10-Q quarterly),
**role** (Admin / Analyst / Auditor), and the **Run Analysis** button. The main screen has 9 tabs:

| Tab | What it shows |
| --- | --- |
| **Overview** | The 0–100 weighted risk gauge, the 70/20/10 score breakdown, severity donut, and the dual-pipeline execution summary |
| **Claim Verification** | Iteration-3 pipeline: 13 financial claims from the FY2025 report cross-checked against source documents (trust score) |
| **Unstructured Pipeline** | Relationship graph of vendors/employees/accounts (cycles, shared accounts, related parties) + the **LLM contextual scan** button for fraud cues in documents |
| **Structured Pipeline** | DBSCAN clustering of 44 payment records — outlier payments isolated from normal behaviour clusters |
| **Agents & Validation** | The 6 specialised agents with their findings/confidence, plus the **cross-agent validation board** (how many agents must agree before an alarm is confirmed) |
| **Compliance** | Live SEC / GAAP / SOX / FinCEN rule checks with pass, warning, and violation verdicts |
| **Ratio Monitor** | 9 financial ratios (liquidity, turnover, revenue-quality) compared against industry benchmarks |
| **Smart Audit** | The generated audit plan: priorities, focus areas adapted to the report type, review packages |
| **Security & Trail** | The No-Data-Leakage protocol: AES-256-GCM encryption at rest, role-based access control matrix, tamper-evident SHA-256 audit trail |

Things to try:
1. **Switch role to Auditor** — the penalty-exposure panel and raw ledger lock (RBAC in action).
2. Click **Run Analysis** with report type **10-Q** — compliance scope and audit focus adapt.
3. In *Unstructured Pipeline*, press **Run LLM Deep Scan** — with API credentials it uses the
   LLM; without them it automatically falls back to the deterministic cue detector.
4. Click any alert row anywhere — an **evidence popup** opens with excerpts, graph anomalies,
   ratio deviations, and agent votes.
5. In *Security & Trail*, press **Re-verify chain** — the tamper check re-hashes the audit log.

---

## 3. The 10 implemented features (where the code lives)

| # | Feature | Engine module | Dashboard tab |
| --- | --- | --- | --- |
| 1 | Dual-Pipeline Architecture (unstructured → LLM + graph; structured → DBSCAN) | `src/lib/finsight/engine/graph.ts`, `dbscan.ts`, `llm-context.ts` | Unstructured / Structured Pipeline |
| 2 | Risk Scoring Framework — `Risk = 0.70×pipeline + 0.20×compliance + 0.10×ratios`, banded 0–100 | `engine/risk.ts` | Overview |
| 3 | Multi-Agent System — 6 specialised agents (Invoice, Payment, Revenue, Disclosure, Vendor, Compliance), each citing U.S. regulations | `engine/agents.ts` | Agents & Validation |
| 4 | Regulatory Compliance Integration — live SOX/SEC/GAAP/FinCEN checks with severity penalties | `engine/compliance.ts` | Compliance |
| 5 | Financial Ratio Monitoring — liquidity, turnover, revenue-quality vs. industry benchmarks | `engine/ratios.ts`, `data/benchmarks.ts` | Ratio Monitor |
| 6 | Cross-Agent Validation — ≥2 independent agents must corroborate a high-risk signal before it escalates (cuts false positives) | `engine/crossval.ts` | Agents & Validation |
| 7 | Smart Audit Mode — aggregates risk signals into a prioritised audit plan adapted to report type (10-K vs 10-Q) | `engine/orchestrator.ts` | Smart Audit |
| 8 | No Data Leakage Protocol — AES-256-GCM encryption at rest, SHA-256 hash-chained audit trail, RBAC (Admin/Analyst/Auditor) | `engine/security.ts` | Security & Trail |
| 9 | LLM-Powered Contextual Analysis — detects vague terms, missing disclosures, BEC redirection, record-purge requests; deterministic fallback guarantees uptime | `engine/llm-context.ts` | Unstructured Pipeline |
| 10 | Interactive Dashboard — risk gauge, charts, evidence popups, plain-language mode for non-finance readers | `src/components/finsight/*`, `src/app/page.tsx` | all tabs |

Demo corpus: **Systems Limited (SYS) FY2025** annual-report claims + a synthetic disbursement
ledger and 10 forensic documents (invoices, emails, contracts) with planted fraud patterns.

---

## 4. API endpoints (for the report / viva demo)

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/analyze` | POST | Runs the full dual-pipeline analysis. Body: `{"reportType":"10-K","role":"admin"}` |
| `/api/llm-context` | POST | LLM deep scan of the 10 unstructured documents (heuristic fallback included) |
| `/api/audit` | POST | Appends a tamper-evident event to the audit trail. Body: `{"action":"...","actor":"...","role":"..."}` |

---

## 5. Project structure

```
src/
├── app/
│   ├── page.tsx                  # forensic console (9 tabs)
│   └── api/
│       ├── analyze/route.ts      # full analysis endpoint
│       ├── llm-context/route.ts  # LLM contextual scan endpoint
│       └── audit/route.ts        # audit-trail endpoint
├── components/finsight/          # dashboard UI (overview, agents, compliance, ratios, …)
└── lib/finsight/
    ├── engine/                   # the 10 feature modules (risk, agents, dbscan, graph,
    │                             #   compliance, ratios, crossval, security, llm-context,
    │                             #   orchestrator)
    ├── data/                     # demo corpus (transactions, documents, graph, benchmarks,
    │                             #   SYS FY2025 claims)
    └── types.ts                  # shared domain types
```

---

## 6. Troubleshooting

| Problem | Fix |
| --- | --- |
| `Port 3000 is in use` | `npx next dev -p 3001` then open http://localhost:3001 |
| `npm install` fails on peer deps | run `npm install --legacy-peer-deps` |
| LLM deep scan says "heuristic fallback used" | expected without API credentials — the deterministic detector results are used and the pipeline keeps working |
| Charts look empty on first load | the first analysis runs automatically ~2 s after load; press **Run Analysis** |
| Node version error | use Node.js 20 or newer (`node -v` to check) |

---

## 7. Tech stack

Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 · shadcn/ui · Recharts ·
Framer Motion · z-ai-web-dev-sdk (optional LLM layer) — no external database required.
