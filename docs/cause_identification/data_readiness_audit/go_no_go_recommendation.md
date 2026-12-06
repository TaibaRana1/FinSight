# Go / No-Go Recommendation

## Verdict: **CONDITIONAL GO**

Existing FinSight Stage B data is sufficient for a defensible Automatic Anomaly Cause Identification MVP **after** the conditions below. Additional annual-report collection is **not** required for that MVP. Whole-universe rollout is **not** ready.

## Conditions (must accept before implementation)

1. Metric-level eligibility; one reporting basis per series.  
2. Exclude `trade_payables` and separate `selling_expenses`; use documented aliases.  
3. Contribution % only for arithmetic identities; otherwise label correlated / potential.  
4. First companies = cross fully eligible: **FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL**.  
5. Use recalculated stats (**122** PDFs, **3,347** usable CUR PKR) — not obsolete brief figures.  
6. Uploads designed but **not** in v1 until Mid normalize/verify bridge exists.  
7. Do not modify CCAI Phase 13–19 or Phase 4/4.1 frozen findings; optional read-only context only.  
8. Do not treat Phase 13 attribution CSV as a contribution waterfall.

If any condition is rejected in favour of “analyze all 33 companies with payables and proven causes,” verdict becomes **NO-GO** until data collection / extraction work lands.

## Final questions

| # | Question | Answer |
|---|---|---|
| 1 | Implement with existing data? | **Yes**, under the conditions above |
| 2 | Suitable first companies? | **FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL** (basis-specific); optional ATRL/FATIMA/SEARL partial |
| 3 | Insufficient historical coverage? | Payables; selling line; thin OP/LTD; many selectable tickers &lt;2 consecutive years; CF thinner than IS |
| 4 | Need additional annual reports? | **Not for MVP.** Yes only to expand universe or extract payables |
| 5 | Reuse what? | Stage B + CCAI observations/semantics/PDF refs/registry; Mid extract/verify for future uploads; ratio patterns from `calculate_metrics`; explanation tone from research templates — **not** Phase 13 attribution % |
| 6 | Fix first? | Scope lock + eligibility gate + alias map + factor typing — **no silent Stage B repairs** |
| 7 | Annual + uploaded statements? | Annual **yes now**; uploads **after** verification/normalization bridge |
| 8 | Minimum viable architecture? | Eligibility → Change → Contribution → Cross-statement → Explanation → Evidence |
| 9 | Implement first? | Eligibility service + YoY Change Detection on Tier A tracks |
| 10 | Academically sufficient for defensible MVP? | **Yes**, if scoped, gap-disclosed, and framed as explanatory bridges / investigative signals |

## Should coding start?

**Yes, after accepting CONDITIONAL GO conditions** — starting with Sprint 0–1 in [prioritized_implementation_roadmap.md](./prioritized_implementation_roadmap.md).  
**No** new PDF harvest required to begin.
