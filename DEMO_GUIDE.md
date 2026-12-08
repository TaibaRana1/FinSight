# FinSight — Final Demonstration Guide (Milestone 6)

**Audience:** FYP evaluators and supervisors  
**Stack for this demo:** Flask app on `http://127.0.0.1:5000` (financial-statement intelligence).  
**Separate module:** Enterprise Fraud & Transaction Intelligence on port **3000** (optional; not mixed into dossier scores).

Frozen research results are **precomputed**. The dossier adapts them — it does not re-run CCAI/Causes research phases while browsing.

---

## 0. Start FinSight

```bash
# from repository root
pip install -r requirements.txt
python app.py
```

Open: [http://127.0.0.1:5000/dossier](http://127.0.0.1:5000/dossier)

Shutdown: stop the Python process (Ctrl+C in the terminal).

Full install / env / Enterprise notes: [`DEPLOYMENT.md`](DEPLOYMENT.md).

---

## 1. Overview (2 minutes)

FinSight connects three financial-statement perspectives:

| Perspective | Meaning | Demo company |
|---|---|---|
| Report Trust | Verify figures/claims against evidence | **SYS** (Trust-only) or **KOHC** (triad) |
| Temporal (Causes) | Unusual vs own history | **KOHC** (Tier A) |
| Cross-Company (CCAI) | Unusual vs peers | **KOHC** (Tier A) |
| All three together | Consolidated Financial Intelligence Dossier | **KOHC** (first complete triad) |

Navigate with the top bar: Mid-2 · CCAI · Causes · **Dossier**.

---

## 2. Company selection

On `/dossier`, use the **Company** dropdown (SYS + Tier A).  
Use **Reporting period filter** to focus FY2024/FY2025.  
Use **Report view** for Trust / Temporal / Cross-company / Consolidated projections.

---

## 3. SYS — Trust-only workflow

1. Select **SYS**.
2. Confirm module status:
   - Trust: `completed_with_findings`
   - Causes: `not_integrated`
   - CCAI: `not_integrated`
3. Open Financial Data Reliability / verification / metrics.
4. Confirm the UI says unavailable modules are **not** “zero findings”.
5. Optional deep dive: `/mid2`.

---

## 4. KOHC — first complete triad (Trust + Temporal + CCAI)

1. Select **KOHC**.
2. Confirm Trust + Causes + CCAI all `completed_with_findings` (~61 findings; Trust from Mid-2 FY2025 artefacts).
3. Read **Executive Summary**.
4. Open **Financial Data Reliability** (Trust score, verification coverage, evidence).
5. Open **Historical Behaviour** (own-history anomalies; precomputed Causes).
6. Open **Cross-Company Benchmarking** (peer anomalies; precomputed Phase 14 CCAI).
7. Open **Combined Findings and Relationships** (related-family links are **not** identical metrics).
8. Open **Key Findings Requiring Attention** and click finding IDs.
9. Review **Evidence and Methodology** + **Limitations**.
10. Optionally open each module’s individual report projection alongside the consolidated dossier.

---

## 5. Difference: temporal vs peer

- **Temporal:** company vs its own history (Causes).  
- **Peer:** company vs peer group statistics (CCAI).  
- Overlaps are complementary context — **not** fraud confirmation or causation.

---

## 6. Evidence traceability

Finding cards list evidence IDs / sources when present.  
CCAI often discloses **evidence unavailable** when source observation IDs are missing — this is intentional honesty.

---

## 7. Consolidated dossier

Report view → **Consolidated dossier** (or API):

`GET /api/dossier/KOHC/reports/consolidated`

Individual projections:

- `/api/dossier/SYS/reports/trust`
- `/api/dossier/KOHC/reports/temporal`
- `/api/dossier/KOHC/reports/cross_company`

---

## 8. Research evaluation results

```bash
python scripts/evaluation/run_evaluation.py
```

Read: [`docs/research_report/FinSight_Milestone5_Evaluation_Report.md`](docs/research_report/FinSight_Milestone5_Evaluation_Report.md)

---

## 9. Fraud & Transaction Intelligence (separate)

```bash
cd enterprise
npm ci
copy .env.example .env   # configure locally; never commit secrets
npm run db:generate
npx prisma db push
npm run dev              # http://localhost:3000
```

Do **not** present Enterprise risk scores as Financial Intelligence Dossier trust/peer/temporal scores.

---

## 10. Limitations to state aloud

- Statistical anomalies ≠ fraud.  
- Suggested explanations ≠ confirmed causes.  
- CCAI/Causes browsing uses frozen research.  
- Simulated role claims on `/ccai` and `/causes` are **not** production authentication.  
- No universal risk score across modules.

---

## Suggested 12-minute script

1. Overview + start `/dossier` (1 min)  
2. SYS Trust-only honesty (2 min)  
3. KOHC temporal findings (2 min)  
4. KOHC peer findings + evidence gaps (2 min)  
5. Relationships + attention list (2 min)  
6. Evaluation report highlights (2 min)  
7. Optional Enterprise mention + limitations (1 min)
