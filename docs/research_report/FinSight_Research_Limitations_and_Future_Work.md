# FinSight Research Limitations and Future Work

## 1. Limitations (verified)

### 1.1 Evaluation science

- **No labelled fraud / non-fraud dataset** in the PSX research track.
- Therefore **precision, recall, F1, accuracy, and false-positive rates are not defensible** and are not reported (Phase 19 policy).
- Passing unit/phase tests proves **implementation reproducibility**, not accounting correctness.

### 1.2 Peer detection

- Small peer groups (including LOO \(n=2\)–3) elevate false-positive risk.
- Phase 19 peer-quality labels: **53** weak-support rows; **76** single-method but adequate sample; only **133** multi-method + adequate sample among **347** quality rows spanning corpora.
- Industry labels can mix heterogeneous business models.
- Extreme peers can influence dispersion (outlier-drop experiment).
- Phase 14 finding-level OIDs may still be empty for some standalone rows (Phase 18 fixed provenance code and Phase 17 overlay; Phase 14 CSVs were not rewritten).

### 1.3 Cross-statement

- Thresholds (20%/30%/35%/40% bands) are conventional heuristics.
- **R5 is a CapEx-versus-total-assets proxy**, not a PPE roll-forward (PPE/depreciation/disposals absent from Stage B metrics).
- Divergences may be legitimate accounting outcomes.

### 1.4 Historical

- Percentage changes unstable with small bases / sign changes.
- One-off events cannot be separated automatically from structural shifts.
- Missing years are excluded (good practice) but reduce pools.

### 1.5 Severity

- Heuristic labels (method agreement; cross high/medium) ≠ calibrated financial risk ≠ fraud probability.
- Related multi-detector findings can inflate “risk” if naively summed (897 relationship pairs; 191 cross-detector related).

### 1.6 Evidence

- Observation-record and file-existence checks ≠ visual PDF verification.
- Phases 18–19 did **not** re-OCR pages.

### 1.7 Product integration

- Enterprise Next.js console and Mid-2 SYS demo are **separate tracks**; they do not present Phase 13–19 research findings as a first-class integrated investigator UI.
- Collection metadata (`companies.csv` = 20) disagrees with research universe (34)—documentation must not conflate them.

### 1.8 Coverage

- Uneven PDF year coverage; residual `unit_unknown` at some issuers deferred in Stage B.
- ADMM shell (0 obs); PSO PDFs without fabricated P&L recovery.

---

## 2. Future roadmap (not implemented)

1. **Expert-reviewed labelled subset** for evaluation metrics that are currently impossible.
2. **Stronger peer construction** (finer industry slices, size floors, default multi-method gates).
3. **PPE roll-forward inputs** to replace or quarantine R5 proxy.
4. **Company-year relationship intelligence UI** preserving findings while showing Phase 19 links.
5. **Severity framework** separating statistical strength, accounting concern, and data quality.
6. **Auditor review / feedback workflow**.
7. **Visual evidence verification protocol** for sampled pages.
8. **Expanded issuer and industry coverage** with readiness gates unchanged until criteria met.
9. **Optional integration** of Track A research artefacts into Enterprise for demonstration continuity—only if explicitly engineered (currently absent).

---

## 3. Claims that remain out of scope

FinSight (CCAI track) must **not** be described as:

- a proven fraud detector;
- a distress predictor (e.g., Altman-style);
- a production multi-tenant risk engine;
- a system with validated precision/recall on Pakistani fraud cases.
