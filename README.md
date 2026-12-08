# FinSight

**Local FYP demonstration** — not a public multi-user deployment.  
Full install, ports, env vars, and security honesty: **[`DEPLOYMENT.md`](DEPLOYMENT.md)**.  
Evaluator walkthrough: **[`DEMO_GUIDE.md`](DEMO_GUIDE.md)** · M6 validation: [`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md).

One Flask app, one design system. The former Next.js Enterprise fraud console was
ported into this app: fraud detection runs at `/fraud` with engines in Python —
**no Node.js / Next.js required** for the primary demo. The `enterprise/` tree may
still exist as legacy reference code; it is **not** part of the supported Flask
runtime path described here.

## Layout

| Path | Role |
| --- | --- |
| `app.py`, `fraud/`, `templates/`, `static/`, `mid2_web.py`, `mid2_actions.py` | Whole platform (Flask, port **5000**) |
| `fraud/` | Fraud Detection engines (Python port: DBSCAN, graph analysis, agents, compliance, ratios, cross-validation, risk 70/20/10, simulated RBAC, audit chain, heuristic doc scan) |
| `templates/fraud.html`, `static/fraud/` | Fraud Detection console UI |
| `static/finsight.css` | Shared design system |
| `templates/_nav.html` | Shared top navigation |
| `scripts/platform_kernel/` | Intelligence Kernel + unified Financial Intelligence Dossier |
| `scripts/evaluation/` | Milestone 5 research evaluation harness |
| `finsight_mid1part/` | Mid-1 Python package (optional LLM / Streamlit extras) |
| `FinSight Final iteration/` | Mid-2 pipeline (source of truth for financial data & verification) |

## Pages

| Route | Page |
| --- | --- |
| `/` | Report Verification (same page as `/mid2`) |
| `/mid1` | **Phase 1 — Report Generation** (evidence-linked report writer + claim verification, optional LLM) |
| `/mid2` | **Phase 2 — Report Verification** (pipeline outputs, claim extraction, evidence, independent multi-source verification, external PDF audit) |
| `/fraud` | **Phase 3 — Fraud Detection** — dual-pipeline forensic console (demo corpus or CSV ledger) |
| `/dossier` | Unified Financial Intelligence Dossier |
| `/ccai` | Module — Cross-Company Anomaly Intelligence (research SPA) |
| `/causes` | Module — Automatic Identification of Anomaly Causes (SPA) |

## Quick start

```bash
pip install -r requirements.txt   # Flask, requests, python-dotenv, PyMuPDF (+ optional: cryptography)
python app.py
# open http://127.0.0.1:5000/
#   /mid1 — Report Generation
#   /mid2 — Report Verification (primary Mid-2 UI)
#   /fraud — Fraud Detection
#   /dossier — Unified dossier (Trust + Causes + CCAI)
```

No API keys are required for Mid-1 template mode or Mid-2 bundle viewing.

`cryptography` is optional; when installed, the Security & Trail tab runs a real
AES-256-GCM demo cipher. Without it the tab shows an honest "unavailable" state —
no fake ciphertext is ever displayed.

### Fraud Detection data modes

- **Demo corpus (planted patterns)** — FY2025 disbursement ledger, invoice/email
  corpus and relationship graph with planted fraud scenarios. Engines never read
  the planted tags — findings are derived from the evidence only.
- **My ledger (CSV upload)** — upload your own disbursement CSV (`id, vendorId, amount`
  plus optional columns). Parsing is client-side (8 MB / 25,000-row limits), analysis is
  stateless per request, and the demo corpus is **never** silently substituted:
  statement claims are listed as unavailable for uploaded ledgers.

### Risk and alerts

Risk score: `0.70 × pipeline + 0.20 × compliance + 0.10 × ratios` (missing ratio
leg redistributed — missing ≠ clean). A finding becomes a
**confirmed alert** only when ≥2 independent agents share evidence with it.
Risk and alerts summarise **evidence intensity**, not proof of fraud.

## Mid-2 verification notes

- **Reference verification** is the primary trust regime. Each claim is labelled
  `independent` (checked against an independent prior-year original filing or
  compiled independent source such as SBP FSA / PSX DPS under documented rules) or
  `limited_independence` (checked against the same cited Stage B observation —
  consistency with cited evidence, not correctness of the original figure).
- Publisher agreement is **not** treated as genuinely independent verification.
- Consolidated figures are **not** marked Verified against standalone-only
  independent sources (Basis Mismatch).
- Approximate metric matches are **not** auto-Verified (Insufficient Evidence when
  definitions are incompatible).
- Trust scores are **not interchangeable** across modules — see Honesty notes.

## Honesty notes

- Trust scores are **not interchangeable**: Mid-2 claim-support / trust formula ≠
  fraud risk score ≠ any legacy pipeline deduction.
- Fraud risk is an evidence-intensity summary, **not proof of fraud**. The demo
  corpus contains planted patterns so every detector can be shown working.
- Simulated UI roles are **not** real login security (no authenticated identity).
- Fraud analysis history and the audit trail are in-memory SHA-256 / process
  memory; they reset on server restart and are not durable database storage.
- The document scan is a deterministic rule-based detector, clearly labelled —
  it is not presented as AI output and never affects the risk score.
- Live LLM generation has not been treated as a validated accuracy claim; the UI
  shows generation mode when LLM is used.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional Mid-1 / report LLM writer |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest |
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Optional Security-tab demo key (min 16 chars) |
| `FINSIGHT_FLASK_HOST` / `FINSIGHT_FLASK_PORT` | Bind overrides (default `127.0.0.1:5000`) |

Kernel: [`FINSIGHT_INTELLIGENCE_KERNEL.md`](FINSIGHT_INTELLIGENCE_KERNEL.md) ·
Independent verification: [`FinSight Final iteration/INDEPENDENT_SOURCE_VERIFICATION.md`](FinSight%20Final%20iteration/INDEPENDENT_SOURCE_VERIFICATION.md) ·
Causes: [`FINSIGHT_CAUSES_INTEGRATION.md`](FINSIGHT_CAUSES_INTEGRATION.md) ·
CCAI: [`FINSIGHT_CCAI_INTEGRATION.md`](FINSIGHT_CCAI_INTEGRATION.md).
