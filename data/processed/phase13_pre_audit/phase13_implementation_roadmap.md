# Phase 13 Implementation Roadmap

Ordered from audit evidence. Do **not** rebuild working pieces.

---

## Must fix before Phase 13 detection claims

1. **Wire detectors to expanded dataset** (8136 obs / 34 companies), not Phase 6-only paths.
2. **Enforce `canonical_capability_readiness.csv` participation flags** for peer / cross / historical / evidence.
3. **Honor KAPCO & SEARL:** `participate_peer_relative=no` while allowing cross/hist/evid.
4. **Honor NRL** under canonical CROSS_PAIRS (cross Ready with 6 pairs) — do not use Audit B’s 6-pair alternate catalog.
5. **Exclude ADMM** from all analytic+evidence participation; exclude ILP/LUCK from analytic peer/cross/hist (evidence-only allowed).
6. **Refuse non-canonical readiness files** as runtime inputs (`expanded_readiness/`, `phase12b/` overall tables are historical only).
7. **Do not invent PPE/R5 detections** without metrics; keep insufficient_evidence or drop from Phase 13 scope statement.
8. **Add research unit tests** for gates and consecutive-year logic before demo claims.

---

## Already implemented — do not rebuild

| Component | Reuse as |
| --- | --- |
| Phase 7 LOO Z / modified-Z / IQR statistics | Peer scoring core |
| Phase 7 comparability filters (basis/year/currency/skip missing) | Extend industry keys; keep filters |
| Phase 8 YoY safe_growth + same-basis prior lookup | Cross YoY primitives |
| Phase 8 R1–R4/R6 rule ideas | Adapt after pair-catalog alignment |
| Phase 9 evidence retrieval + templates + no-fraud language | Explanation layer |
| Phase 10 robustness experiments | Optional re-run after rewire |
| Phase 12A expanded datasets | Detection inputs |
| Phase 12B reconciliation canonical CSV | Eligibility authority |
| Extraction/unit inference pipeline | Data maintenance (out of Phase 13 detection scope unless blocking) |

---

## Complete existing partial implementations

1. Port Phase 7 runner → expanded ratios (build ratios for expanded if missing) + canonical peer gate + multi-industry peer keys.
2. Port Phase 8 runner → expanded obs + canonical CROSS_PAIRS + participate_cross gate; document R5 out-of-scope or implement metrics.
3. Extend Phase 9 loaders to expanded observations and new finding IDs.
4. Extend Phase 9 company summaries with eligibility annotations and historical findings (once hist exists).
5. Update methodology markdown for Phase 13 without overwriting Phase 7–12 historical reports.

---

## New functionality required

1. **Historical anomaly detection engine** (primary net-new detector):
   - Input: consecutive usable absolute-PKR years only
   - Gate: `participate_historical=yes`
   - Output: findings CSV compatible with Phase 9 unify schema
   - Must distinguish missing years from anomalies; no imputation
2. **Canonical eligibility service** shared by all detectors.
3. **Phase 13 output directory** `data/processed/phase13/` with results, exclusions, methodology, validation.
4. **Research pytest suite** for eligibility matrix (KAPCO/NRL/SEARL/ADMM/ILP/LUCK).
5. **Sample visual PDF page audit** for demo findings (manual protocol + recorded sheet).

---

## Optional improvements

- Research results viewer UI (read-only) — after offline engine works
- Stricter peer min-n for “priority” findings; sensitivity tables
- Finding deduplication / prioritization across engines
- Calibrated severity — only if method is justified; otherwise avoid
- Enterprise integration — only with clear labeling that it is research CCAI not ledger DBSCAN
- PPE metric extraction to revive R5

---

## Suggested Phase 13 work sequence

```text
1. Eligibility module + tests (canonical CSV)
2. Expanded ratio panel (if not present) from expanded observations
3. Peer detection v13 (reuse Phase7 stats)
4. Cross detection v13 (canonical pairs + gates)
5. Historical detection v13 (new)
6. Explanations v13 (reuse Phase9)
7. Validation report + sample PDF page checks
8. (Optional) read-only UI / Phase10-style sensitivity re-run
```

---

## Explicit non-goals for Phase 13

- Stock prediction / trading advice
- Fraud probability scores
- Overwriting Phase 4–6 / 12A / 12B / reconciliation artefacts
- Replacing Mid-2 SYS verification or Enterprise ledger demo
- Silent imputation of missing financials
