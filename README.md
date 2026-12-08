# FinSight

**Local FYP demonstration** — not a public multi-user deployment.  
Full install, ports, env vars, Prisma notes, and security honesty: **[`DEPLOYMENT.md`](DEPLOYMENT.md)**.  
Evaluator walkthrough: **[`DEMO_GUIDE.md`](DEMO_GUIDE.md)** · M6 validation: [`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md).
Install, ports, env vars, and security honesty: **[`DEPLOYMENT.md`](DEPLOYMENT.md)**.

One Flask app, one design system. The separate Next.js Enterprise UI has been
merged in: the fraud-detection console now runs at `/fraud` with the same
engines ported to Python — **no Node.js / Next.js required**.

## Layout

| Path | Role | Port |
| --- | --- | --- |
| `enterprise/` | FinSight Enterprise (Next.js) — fraud engines, ledger, simulated RBAC, Claim Verification | **3000** |
| `app.py`, `templates/`, `static/`, `mid2_web.py`, `mid2_actions.py` | Flask Mid-1 / Mid-2 / CCAI / Causes / Dossier bridge (`/` → `/mid2`) | **5000** (`127.0.0.1`) |
| `scripts/platform_kernel/` | Intelligence Kernel + unified Financial Intelligence Dossier (Milestone 4) | served via `/dossier`, `/api/dossier` |
| `scripts/evaluation/` | Milestone 5 research evaluation harness | `python scripts/evaluation/run_evaluation.py` |
| `finsight_mid1part/` | Mid-1 Python package (optional LLM / Streamlit extras) | n/a |
| `FinSight Final iteration/` | Mid-2 pipeline (source of truth for SYS financial data & verification) | n/a |

Flask is **optional** and **not** required for Enterprise to run. Keep demos on **localhost**.
| Path | Role |
| --- | --- |
| `app.py`, `fraud/`, `templates/`, `static/`, `mid2_web.py`, `mid2_actions.py` | The whole platform (Flask, port **5000**) |
| `fraud/` | Fraud Detection engines (Python port of the former Enterprise TypeScript: DBSCAN, graph analysis, 6 agents, compliance, ratios, cross-validation, risk 70/20/10, RBAC, audit chain, heuristic doc scan) |
| `templates/fraud.html`, `static/fraud/` | Fraud Detection console UI (9 sub-tabs) |
| `static/finsight.css` | Shared design system — tokens + components used by every tab |
| `templates/_nav.html` | Shared top navigation on all pages |

## Pages

| Route | Page |
| --- | --- |
| `/` | Report Verification (same page as `/mid2`, served directly at the root) |
| `/mid1` | **Phase 1 — Report Generation** (evidence-linked report writer + claim verification, optional LLM) |
| `/mid2` | **Phase 2 — Report Verification** (pipeline outputs: visual report, claim extraction, evidence lookup, verification results, external PDF audit — company identity comes from the loaded outputs, never hardcoded) |
| `/fraud` | **Phase 3 — Fraud Detection** — dual-pipeline forensic console (demo corpus or your own CSV ledger) |
| `/ccai` | Module — Cross-Company Anomaly Intelligence (research SPA) |
| `/causes` | Module — Automatic Identification of Anomaly Causes (SPA) |

## Quick start

```bash
pip install -r requirements.txt   # Flask, requests, python-dotenv, PyMuPDF (+ optional: cryptography)
python app.py
# open http://127.0.0.1:5000/  — redirects to Final Iteration (/mid2)
#   /mid1 — FYP-1 Mid Evaluation (optional LLM)
#   /mid2 — Final Iteration: multi-company report generation & verification (primary Mid-2 UI;
#           SYS FY2025 curated reference + every eligible Stage B company-year)
#   /dossier — Unified Financial Intelligence Dossier (Trust + Causes + CCAI; Milestone 4)
#   /api/dossier/SYS — Trust-only consolidated dossier JSON
#   /api/dossier/KOHC — Causes + CCAI synthesised dossier JSON (Tier A example)
#   /api/dossier/KOHC/reports/consolidated — consolidated report projection
```

Kernel: [`FINSIGHT_INTELLIGENCE_KERNEL.md`](FINSIGHT_INTELLIGENCE_KERNEL.md) · Causes: [`FINSIGHT_CAUSES_INTEGRATION.md`](FINSIGHT_CAUSES_INTEGRATION.md) · CCAI: [`FINSIGHT_CCAI_INTEGRATION.md`](FINSIGHT_CCAI_INTEGRATION.md).

No API keys are required for Mid-1 template mode or Mid-2 bundle viewing.

Optional Mid-1 environment variables (root `.env` via `python-dotenv` if installed; already-exported shell vars win):
# open http://127.0.0.1:5000/
```

`cryptography` is optional; when installed, the Security & Trail tab runs a real
AES-256-GCM demo cipher. Without it the tab shows an honest "unavailable" state —
no fake ciphertext is ever displayed.

### Fraud Detection data modes

- **Demo corpus (planted patterns)** — the FY2025 disbursement ledger, invoice/email
  corpus and relationship graph with planted fraud scenarios (threshold splits,
  duplicates, BEC redirect, bill-and-hold, records destruction, shell-vendor ring).
  Engines never read the planted tags — findings are derived from the evidence only.
- **My ledger (CSV upload)** — upload your own disbursement CSV (`id, vendorId, amount`
  plus optional columns). Parsing is client-side (8 MB / 25,000-row limits), analysis is
  stateless per request, and the demo corpus is **never** silently substituted:
  statement claims are listed as unavailable for uploaded ledgers.

### Risk score (unchanged methodology)

`Risk = 0.70 × pipeline intensity + 0.20 × regulatory compliance + 0.10 × ratio deviations`
(bands: ≥80 Critical, ≥55 High, ≥30 Moderate, else Low). A signal becomes a
**confirmed alert** only when ≥2 independent agents share evidence with it.

## Optional Report Generation environment variables

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional LLM writer for Report Generation when `use_llm: true` |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest (`source=sec`) |

Install Mid-1 extras from `finsight_mid1part/requirements.txt` when needed. Keep Python requirement files **separate**.

```bash
python -m pytest test_pipeline.py -q
python -m pytest finsight_mid1part/tests/ -q
```

**Legacy root POC** (`report_generator.py`, `finance_engine.py`, `trust_score.py`, …) is **test-only**. It deliberately inflates revenue (~8%) to exercise verification and is **not** served by Flask Mid-1/Mid-2. Do not demo it as a live financial report.

### Mid-2 (Python)

```bash
cd "FinSight Final iteration"
pip install -r requirements.txt
python -m pytest tests/ -q
python pipeline_mid2.py --skip-pdf-ingest --max-retries 1
```

- Working FY2024 statement figures follow **AR2025 restated** comparatives.
- **Original vs restated** FY2024 ratios are exposed (Flask dashboard + Enterprise `SYS_DUAL_BASIS_FY2024`).
- **Reference verification** is the primary trust regime. Each claim is labelled `independent` (checked against an independent prior-year original filing) or `limited_independence` (checked against the same cited Stage B observation, which confirms consistency with the cited evidence, not the correctness of the original figure). Generation closed-loop (circular) is labeled separately.
- The primary Mid-2 interface is Flask `/mid2`. `app/streamlit_app.py` is a **legacy SYS-only** reference interface and does not support other companies.
- Reports are written by the deterministic template writer unless an LLM provider is configured; the UI shows the generation mode. Live LLM generation has not been tested.
- Trust scores are **not interchangeable** — see `enterprise/docs/TRUST_SCORES.md` (legacy root pipeline weighted deduction ≠ Mid-2/Enterprise claim support rate ≠ fraud risk).
- Enterprise Claims embeds a **static Mid-2 snapshot** (`sys.ts`); `npm run test:sys-snapshot` fails if Mid-2 `generated_at` drifts.
- Simulated UI roles are **not** real login security — see `DEPLOYMENT.md` §12.
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Optional Security-tab demo key (min 16 chars) |
| `FINSIGHT_FLASK_HOST` / `FINSIGHT_FLASK_PORT` | Bind overrides (default `127.0.0.1:5000`) |

## Honesty notes

- Trust scores are **not interchangeable** — see the former
  `enterprise/docs/TRUST_SCORES.md` rules: legacy root pipeline weighted deduction
  ≠ Mid-2/Enterprise claim support rate ≠ fraud risk score.
- Fraud risk is an evidence-intensity summary, **not proof of fraud**. The demo
  corpus contains planted patterns so every detector can be shown working.
- Simulated UI roles are **not** real login security (no authenticated identity).
- Audit trail is an in-memory SHA-256 hash chain; it resets on server restart.
- The document scan is a deterministic rule-based detector, clearly labelled —
  it is not presented as AI output and never affects the risk score.
