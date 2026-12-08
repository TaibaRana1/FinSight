# FinSight — Deployment & Operations (combined Flask platform)

**Audience:** local Final Year Project demonstration and university evaluation.  
**Not** a public multi-user or internet-facing production guide.

Evaluator quick path: [`DEMO_GUIDE.md`](DEMO_GUIDE.md) · Milestone 6 validation:
[`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md).

One Flask application serves every FinSight surface. The former Next.js
"Enterprise" fraud console was ported into this app (`/fraud`) — there is no
Node.js/Next.js/Prisma requirement for the supported local demo. A legacy
`enterprise/` tree may remain in the repository for historical reference only.

Primary demo URL after `python app.py`: `http://127.0.0.1:5000/mid2` (also `/`,
`/fraud`, `/dossier`).

---

## 1. Install

```bash
python -m venv .venv && source .venv/bin/activate   # optional; Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
# → http://127.0.0.1:5000/
```

`requirements.txt` core: `flask`, `requests`, `python-dotenv`, `PyMuPDF`.
Optional: `cryptography` — enables the real AES-256-GCM demo cipher in the
Security & Trail tab. Without it that tab reports "unavailable" honestly.

**Software:** Python **3.11** preferred (3.10+ typically fine). Node.js is **not**
required for the Flask platform demo.

Required backend folders: `finsight_mid1part/`, `scripts/ccai/`,
`scripts/cause_identification/`, `scripts/platform_kernel/`,
`"FinSight Final iteration"/` (Mid-2 gold outputs and verification engine).

---

## 2. Routes

| Route | Page |
| --- | --- |
| `/` | Report Verification (same as `/mid2`) |
| `/mid2` | **Phase 2 — Report Verification** |
| `/fraud` | **Phase 3 — Fraud Detection console** |
| `/mid1` | **Phase 1 — Report Generation** |
| `/dossier` | Unified Financial Intelligence Dossier |
| `/ccai` (+ `/ccai/*`) | Cross-Company Intelligence research SPA |
| `/causes` (+ `/causes/*`) | Anomaly Causes research SPA |
| `/api/mid1/*`, `/api/mid2/*` | Report Generation / Verification APIs + external PDF audit |
| `/api/fraud/*` | analyze · scan-docs · audit · history |
| `/api/ccai/*`, `/api/causes/*`, `/api/dossier/*` | Research / dossier APIs |

---

## 3. Ports & binding

- Default bind: `127.0.0.1:5000`. Overrides: `FINSIGHT_FLASK_HOST`,
  `FINSIGHT_FLASK_PORT`.
- Keep demos on localhost — this is a local FYP demo, not a hardened public
  deployment.
- Flask `MAX_CONTENT_LENGTH` is 32 MB (PDF audit uploads). Oversized bodies are
  refused.

---

## 4. Fraud Detection notes

- **Demo corpus** ships with the app (`fraud/data.py`): planted fraud patterns.
  Engines never read planted tags.
- **CSV ledger upload**: parsed client-side; limits 8 MB / 25,000 rows (oversize
  refused, never truncated); analysis is stateless — rows are not persisted
  server-side; demo claims are NOT applied to uploaded ledgers.
- **Risk score**: `0.70 × pipeline + 0.20 × compliance + 0.10 × ratios`; when
  statement ratios are unavailable the 10% leg is redistributed (missing ≠ clean).
- **History**: in-memory (process-local), resets on Flask restart. Not durable.
  API responses report `historyDatabaseAvailable: false` and an in-memory
  persistence status object — do not treat history as database-backed.

---

## 5. Environment variables

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional Report Generation LLM writer (`use_llm: true`) |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest |
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Optional Security-tab demo key (min 16 chars) |
| `FINSIGHT_FLASK_HOST` / `FINSIGHT_FLASK_PORT` | Bind overrides |

---

## 6. Security honesty (read before demoing)

1. **Simulated RBAC** — roles are UI-selected claims; APIs check permissions
   against the claimed string, not an authenticated identity. There is no login.
2. **Audit trail** — SHA-256 hash chain in process memory. Detects local
   tampering of entries/links; resets on restart; not durable.
3. **Demo encryption** — AES-256-GCM over the demo corpus with an env key or a
   process-ephemeral key. Ciphertext shown in the tab is a live round-trip demo,
   not stored document encryption.
4. **Trust scores are not interchangeable** — Mid-2 claim-support / trust formula
   ≠ fraud risk score ≠ legacy pipeline deduction. Each screen labels its own metric.
5. **Scores are not proof** — the fraud score summarises evidence intensity.
   Anomalies are never automatic confirmation of fraud. Planted tags are narration
   only and never read by the engines.
6. **Evidence PDF serving** — only allowlisted `data/raw/*.pdf` paths (and curated
   SYS references) are served; path traversal is rejected.
7. **Independent verification** — SBP FSA / PSX DPS multi-source rules do not mark
   consolidated figures Verified against standalone-only sources, and do not
   auto-accept approximate metric definitions.

---

## 7. Optional legacy Enterprise tree

The `enterprise/` directory (Next.js / Prisma) is **not** required to run or
evaluate the Flask platform. Do not follow older dual-stack port-3000 instructions
for the current FYP demo. If you deliberately study that tree, treat it as
historical reference only.
