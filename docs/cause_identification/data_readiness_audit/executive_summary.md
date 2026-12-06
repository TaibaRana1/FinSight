# 1. Executive Summary

## Verdict: **CONDITIONAL GO**

Existing FinSight Stage B observations and CCAI research surfaces are sufficient to implement a **scoped** Automatic Anomaly Cause Identification MVP. Additional annual-report collection is **not** required for that MVP. Implementation must not start as a whole-universe feature and must not treat correlation as causation.

## What exists today (inspected)

| Lane | Role for cause identification | Status |
|---|---|---|
| Stage B corrected observations (`data/ccai/phase15/…`) | Primary multi-year absolute-PKR facts | **Ready** for YoY / contribution math on eligible tracks |
| Report Trust (Flask Mid-1/2) | Claim extraction, verification, PDF page evidence for Mid corpus | **Reusable patterns**; not the PSX Stage B store |
| Historical Financial Analysis (named module) | Multi-year comparable series | **Not a separate product module** — Series exists inside Stage B + CCAI APIs |
| Financial Anomaly Cause Engine | Contribution + cross-statement investigation | **Not implemented** (must be new) |
| Explanation Engine (cause-ID) | Structured, evidence-grounded cause narratives | **Not implemented**; CCAI research templates are tone/schema references only |
| CCAI Phase 13–19 | Peer/context findings | **Frozen** — optional context only; do not modify |

## Recalculated headline numbers (2026-12-06)

Source: `_phase1_recalc.json` (computed from live files; supersedes older brief figures).

| Statistic | Prior brief | Recalculated |
|---|---:|---:|
| PDF allowlist entries present on disk | 127 | **122** |
| Research-universe companies | 34 | **34** |
| CCAI-selectable companies | 33 | **33** |
| Stage B observation rows | 8,154 | **8,154** |
| Usable current `analysis_value_pkr` | 3,694 | **3,347** |
| Standardized metrics in Stage B | 28 | **28** |

## Architecture decisions (accepted)

1. Support annual statements **and** (later) user-uploaded statements — uploads **designed**, not built in Phase 1.  
2. Use existing FinSight datasets first.  
3. Do **not** request more annual reports until coverage evaluation (this audit) — **evaluation complete: no new PDFs for MVP**.  
4. Build a **separate** analytical engine (do not fold into CCAI detection corpora).  
5. Reuse Report Trust for verified figures/evidence **where those pipelines apply**; for PSX research facts, Stage B + observation linkage is the source of truth.  
6. CCAI may supply optional peer context; Phase 13–19 remain frozen.  
7. Do not duplicate detection / extraction / ratio engines — wrap and call.  
8. Preserve Report Trust, Enterprise fraud, and CCAI research as the three FinSight capabilities.

## MVP scope lock (conditions for GO)

1. **Metric-level eligibility** (not whole-company discard).  
2. **Same reporting basis only** within a company-year track (`separate` / `consolidated` / `unconsolidated`).  
3. Exclude **`trade_payables`** and standalone **`selling_expenses`** (absent from Stage B schema).  
4. Use `distribution_cost` as the selling/distribution proxy; use `profit_for_the_year` / `profit_attributable` aliases for “net profit”; use `long_term_loans` for LTD.  
5. Frame outputs as **explanatory bridges / investigative signals**, never proven causation.  
6. First company set: cross-statement **fully eligible** tracks — FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL (basis-specific).  
7. Uploads: design-only gate through Mid extract → normalize → Stage-B-compatible observation → then cause engine.

## Final questions (short)

1. Implement with existing data? **Yes, under scope.**  
2. First companies? **FCCL, KOHC, KTML, MLCF, NCL, NML, SFL (+ KML); optional ATRL/FATIMA/SEARL partial.**  
3. Insufficient coverage? **Payables; selling as separate line; many CF tracks; several universe tickers with &lt;2 consecutive years.**  
4. Need more annual reports? **Not for MVP.**  
5. Reuse? **Stage B, CCAI observation APIs/semantics, Mid PDF extract/verify patterns, `calculate_metrics` ratios — not Phase 13 attribution %.**  
6. Fix first? **Eligibility gates + alias map + scope docs — not silent data repair.**  
7. Annual + uploads? **Annual yes now; uploads after normalization bridge.**  
8. Min architecture? **Change → Contribution → Cross-statement → Explanation → Evidence attach.**  
9. Implement first? **Eligibility service + YoY change detection on Tier A.**  
10. Academically sufficient? **Yes for a scoped, gap-disclosed MVP.**
