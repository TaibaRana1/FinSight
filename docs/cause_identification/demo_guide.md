# FYP Demo Guide — Automatic Identification of Anomaly Causes

## Start the application

From the FinSight repository root (`FinSight/`):

```text
python app.py
```

Open:

- Causes UI: http://127.0.0.1:5000/causes  
- Health API: http://127.0.0.1:5000/api/causes/health  
- Mid-2 (nav link to Causes): http://127.0.0.1:5000/mid2  

If `/causes` returns Not Found, restart Flask so it loads the Phase 7 routes (an old process will not have them).

Simulated role (top-right): leave as **Analyst**. State clearly to examiners: this is a **demo claim**, not real authentication.

## Suggested demonstration sequence

1. **Company overview** (`/causes`) — eight Tier A cards; point out ANOMALOUS / WATCH counts.  
2. Open **KOHC** → periods FY2024/FY2025.  
3. **Anomaly explorer** — filter Company=KOHC, Class=ANOMALOUS.  
4. Open **KOHC FY2025 gross_profit** — walk panels top to bottom.  
5. Contrast with **FCCL FY2025 operating_cash_flow** (unresolved explanation).  
6. Show **KML FY2024 current_assets** (association-supported).  
7. Show **KML FY2024 gross_profit** (insufficient evidence).  
8. Open **Limitations** page — RBAC + impact≠cause disclosures.

## Recommended examples (from acceptance audit)

### 1) KOHC FY2025 gross profit — mathematically supported

- Phase 2: **ANOMALOUS**  
- Phase 3: **DIRECT_MATHEMATICAL** (revenue + cost of sales contributions)  
- Phase 5: **MATHEMATICALLY_SUPPORTED**  
- Phase 6: potential profitability relief (directional implication of GP increase)

**Talking point:** Composition is reconciled by an accounting identity. That explains *how the line items add up*, not an external business narrative. Impact remains “potential.”

Direct URL pattern: `/causes/anomaly/EXP::KOHC::separate::FY2025::gross_profit`

### 2) FCCL FY2025 operating cash flow — unresolved + directional impact

- Phase 2: **ANOMALOUS**  
- Phase 3: **NOT_SUPPORTED**  
- Phase 4: unsupported relationships in the linked set  
- Phase 5: **UNRESOLVED**  
- Phase 6: directional liquidity interpretation may still appear

**Talking point:** Point at the Phase 5 UNRESOLVED classification first. Then show the **Potential financial impact** panel note: it is *not* a confirmed cause when explanation evidence is unresolved.

URL: `/causes/anomaly/EXP::FCCL::separate::FY2025::operating_cash_flow`

### 3) KML FY2024 current assets — association-supported

- Phase 2: **WATCH**  
- Phase 5: **ASSOCIATION_SUPPORTED**  
- Phase 4: **STRONG_ASSOCIATION** (contextual only)

**Talking point:** Strong association provides context, not proof that one metric caused the other.

URL: `/causes/anomaly/EXP::KML::separate::FY2024::current_assets`

### 4) KML FY2024 gross profit — insufficient evidence

- Phase 5: **INSUFFICIENT_EVIDENCE**  
- Phase 3: **INSUFFICIENT_DATA** (missing cost_of_sales component; not imputed as zero)  
- Phase 6: **INSUFFICIENT_EVIDENCE**, severity NOT_ASSIGNED

**Talking point:** The system refuses to invent a complete GP bridge or a confident impact story.

URL: `/causes/anomaly/EXP::KML::separate::FY2024::gross_profit`

## How to explain the panels

| Panel | What to say |
|---|---|
| Movement stats | Observed Phase 2 values; class not recalculated in UI |
| Evidence-grounded explanation | Phase 5 assembly from frozen evidence |
| Contribution analysis | Direct / Partial / Associative — associative ≠ direct math |
| Cross-statement relationships | Association, not causation |
| Potential financial impact | Implication of the movement; not the cause finding |
| Evidence / source documents | Traceable IDs; PDF paths only if stored on frozen records |

## Likely examiner questions

**Q: Is this proving fraud?**  
A: No. Research signals and evidence-grounded interpretations only.

**Q: Did an LLM write the explanations?**  
A: No. Deterministic templates in Phases 5–6; Phase 7 displays them unchanged.

**Q: How is this different from CCAI?**  
A: Separate lane (`/causes` vs `/ccai`). CCAI browses broader Phase 13–19 research artefacts; this feature explains Tier A YoY anomalies through Phases 1–6.

**Q: Is access control secure?**  
A: No — simulated role claim for demo. Not production RBAC.

**Q: Why show an impact when explanation is unresolved?**  
A: Phase 6 maps metric direction to a *potential* implication. The UI states it is not a confirmed cause when Phase 5 is unresolved/insufficient.

**Q: Why only eight companies?**  
A: Frozen Tier A research scope for comparable multi-year coverage on 15 metrics.
