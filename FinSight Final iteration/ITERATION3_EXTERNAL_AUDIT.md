# FinSight Iteration 3 — External Report Auditing

## Goal

Move FinSight from verifying its own generated report to auditing **external** financial reports:

1. Upload external PDF  
2. Extract claims  
3. Detect company + reporting period  
4. Retrieve official filing evidence  
5. Verify claims and show results in Streamlit  

## First build slice (implemented)

Reusable for future companies, currently evidenced for **Systems Limited (SYS)**.

```
External PDF
  → pdf_ingest (keyword-focused page selection)
  → detect (company + period)
  → extract_external (regex claims, no evidence IDs required)
  → evidence store (SYS cleaned + metrics)
  → verify_external (Supported / Contradicted / Unverifiable)
  → Streamlit: External Report Audit
```

## Module layout

```
FinSight Final iteration/external_audit/
  pdf_ingest.py
  detect.py
  extract_external.py
  evidence.py
  verify_external.py
  pipeline.py
  main.py
```

## UI

Integrated Mid-1 app → navigation item **External Report Audit**

```bash
cd finsight_mid1part
streamlit run app/streamlit_app.py
```

## CLI

```bash
cd "FinSight Final iteration/external_audit"
python main.py "../data/reports/Systems Limited-Annual Report 2025.pdf" --entity SYS --period FY2025
```

## Important limitations (current slice)

- Official evidence is annual (FY) for SYS; quarterly claims are marked Unverifiable for now.  
- Company registry currently includes SYS only.  
- External claim extraction is regex-based (LLM extraction can be added later).  
- Iteration-2 generated-report pipeline remains preserved and unchanged.
