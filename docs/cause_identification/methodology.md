# Methodology — Automatic Identification of Anomaly Causes

## Phase 1 — Eligibility and YoY change detection

- Restricts analysis to the approved Tier A company tracks and 15 Stage B–supported metrics.
- Builds comparable year-over-year changes using `analysis_value_pkr`.
- Preserves reporting basis per company.
- Does not treat missing observations as zero.
- Safeguards invalid / negative-prior percentage changes.

## Phase 2 — Company-specific anomaly detection

- Uses company-metric historical baselines (modified Z / MAD with floors).
- Emits ANOMALOUS, WATCH, NORMAL, or INSUFFICIENT_HISTORY.
- Phase 7 only promotes ANOMALOUS and WATCH into explanations (72 priority records).
- Classifications are never recalculated in the UI.

## Phase 3 — Accounting contribution analysis

- Applies registered accounting identities (e.g. gross profit = revenue + cost of sales under signed conventions).
- Classes: DIRECT_MATHEMATICAL, PARTIAL_MATHEMATICAL, ASSOCIATIVE_ONLY, NOT_SUPPORTED, INSUFFICIENT_DATA.
- Partial bridges remain explicitly incomplete; residuals are not hidden.

## Phase 4 — Cross-statement relationships

- Evaluates registered directional relationships (no Pearson on thin history as a causal claim).
- Classes include STRONG/MODERATE/TEMPORAL association, POSSIBLE_EXPLANATION, UNSUPPORTED, INSUFFICIENT_HISTORY.
- **Associations do not establish causation.** Forbidden causal language is retained as documentation of what *not* to claim.

## Phase 5 — Evidence-grounded explanation assembly

- Deterministic templates only (no LLM).
- Combines Phase 1–4 evidence per anomaly (company / basis / year / metric).
- Explanation classes: MATHEMATICALLY_SUPPORTED, PARTIALLY_SUPPORTED, ASSOCIATION_SUPPORTED, POSSIBLE_EXPLANATION, UNRESOLVED, INSUFFICIENT_EVIDENCE.
- Claims store supporting evidence IDs; conflicts are retained, not discarded.

## Phase 6 — Financial impact interpretation

- Deterministic metric×direction rules produce *potential* impact categories (liquidity, profitability, leverage, working capital, receivables, inventory, revenue deterioration, operating cost, and relief counterparts).
- Severity uses documented thresholds; no invented confidence percentages.
- **A potential impact is not a confirmed anomaly cause.** When Phase 5 is UNRESOLVED or INSUFFICIENT_EVIDENCE, the UI labels impact as directional implication only.

## Phase 7 — Presentation

- Flask SPA + `/api/causes` read-only over frozen Phase 1–6 outputs.
- Separates: observed movement → contributions → associations → Phase 5 explanation → Phase 6 potential impact → evidence/source refs.

## Evidence-grounding approach

Every explanation and impact row references frozen IDs (anomaly, change, Stage B observations, Phase 3/4/5/6 artefacts). Missing data is shown as missing. PDF paths appear only when present on frozen Phase 1/2 source references.

## Insufficient evidence

- Phase 3 INSUFFICIENT_DATA / Phase 5 INSUFFICIENT_EVIDENCE: no fabricated component values.
- Phase 6 INSUFFICIENT_EVIDENCE: severity NOT_ASSIGNED.
- Example: KML FY2024 gross profit (missing cost_of_sales component for the GP identity).
