# 11. Proposed Analytical Architecture

**Status:** Design only — not implemented.  
**Constraint:** Separate engine; do not modify frozen CCAI Phase 13–19 or Phase 4/4.1 product surfaces beyond additive APIs later.

## Proposed stack (maps to Part 1 decisions)

| Component | Responsibility | Exists today? |
|---|---|---|
| Report Trust Intelligence | Extract / verify / page evidence (Mid corpus) | **Yes** — Mid-1/2 + Streamlit external audit |
| Historical Financial Analysis | Comparable multi-year Stage B series | **Partial** — data + CCAI observations API; no dedicated cause series module |
| Financial Anomaly Cause Engine | Contribution + cross-statement investigation | **No — new** |
| Explanation Engine | Structured, non-causal narratives | **No — new** (templates exist for research tone) |
| CCAI | Optional peer/context | **Yes — frozen findings** |

```mermaid
flowchart LR
  subgraph inputs
    SB[Stage B observations]
    UP[User upload PDF - later]
    RT[Report Trust extract/verify]
  end
  subgraph engine
    EL[EligibilityGate]
    CH[ChangeDetection]
    CO[ContributionAnalysis]
    XS[CrossStatementInvestigation]
    EX[ExplanationEngine]
    EV[EvidenceGrounding]
  end
  SB --> EL
  UP --> RT --> EL
  EL --> CH --> CO --> XS --> EX --> EV
  CCAI[CCAI findings optional] -.-> EX
```

## A. Financial Change Detection

| | |
|---|---|
| **Responsibility** | Absolute / % YoY / multi-year trend / ratio deltas / scale vs revenue or total assets |
| **Inputs** | Eligible metric series `(company, basis, metric, year → analysis_value_pkr)` |
| **Outputs** | `ChangeRecord` with prior/current, Δ, %Δ, flags for zero-denominator / sign flip / missing |
| **Reuse** | Mid `revenue_growth` pattern; Stage B values via `observations_service` |
| **New** | Stage-B-native change service with safe denominator rules |
| **Validation** | Same basis; CUR only; reject null/quarantine; never invent % when prior=0 |

## B. Contribution Analysis

| | |
|---|---|
| **Responsibility** | Rank items that **arithmetically** compose a target change |
| **Inputs** | Target `ChangeRecord` + child-line series + identity definition (e.g. PAT bridge) |
| **Outputs** | `ContributionFactor[]` with `kind ∈ {direct_arithmetic, residual, correlated_only, potential_explanatory}` |
| **Reuse** | None for waterfall % (Phase 13 `attribution.py` is **not** this) |
| **New** | Bridge calculator + residual bucket |
| **Validation** | Only assign contribution % when identity holds; else `correlated_only` / `potential_explanatory` without fake % |

## C. Cross-Statement Investigation

| | |
|---|---|
| **Responsibility** | Pairwise investigative checks (rev vs AR, inv vs COS, debt vs finance cost, OCF vs WC proxies) |
| **Inputs** | Multi-statement series for same track |
| **Outputs** | `InvestigationSignal` with relationship type, magnitudes, accounting-check pass/fail/unknown |
| **Reuse** | `scripts/cross_statement/rules.py`, `scripts/phase13/cross.py` as **flag patterns only** |
| **New** | Productized investigator returning structured signals (not regenerating Phase 13) |
| **Validation** | Without `trade_payables`, WC bridge must mark AP channel **unavailable** |

## D. Explanation Engine

Structured payload fields (required):

- Detected anomaly / change  
- Current / previous values, absolute & % change  
- Main contributing factors (typed)  
- Supporting figures  
- Evidence references  
- Possible implications (hedged language)  
- Confidence / evidence-strength class  
- Missing information  
- Alternative explanations  

**Rule:** Possible causes ≠ confirmed facts.

## E. Evidence Grounding

| Strength | Condition |
|---|---|
| Verified observation | Stage B value + PDF path + page (+ evidence_ref when present) |
| Observation only | Value present, page missing → cite observation_id, label page gap |
| Unverified | Upload not yet Mid-verified, or fabricated linkage forbidden |

## Upload path (design — Part 8)

Existing: Mid-2 Streamlit `external_audit` upload (`FinSight Final iteration/external_audit/pipeline.py`, `pdf_ingest.py`, `extract_statements_from_pdf`).  
**Not** present: Flask `/ccai` upload; Stage B ingestion of user PDFs.

Proposed gate (do not bypass):

1. Upload PDF → Mid extract  
2. Validation / confidence thresholds  
3. Metric + unit + reporting-basis normalization to Stage-B-compatible observation schema  
4. Evidence mapping (saved upload path + page)  
5. Verification status stamp  
6. Only then Cause Engine eligibility  

v1 ships **annual Stage B only**; upload bridge is Phase post-MVP.

## Backend / frontend connection

- **Backend:** Flask (same process as CCAI/Mid) — new `/api/causes/*` read APIs; Python module `cause_identification/`  
- **Frontend:** new CCAI SPA section or `/causes` page consuming those APIs  
- **Do not** add Node cause service; Enterprise `:3000` remains ledger fraud  
- **Do not** write into Phase 13–19 corpora
