# Independent-source mismatch investigation (2026-12-08)

Structured review of the **100** report-scope `Mismatch` results produced by `multi_source_v2` against stored SBP FSA and PSX snapshots. No Stage B values were modified. No mismatches were auto-converted to `Verified`.

## 1. Population

| Item | Value |
|---|---|
| Reports scanned | 85 |
| Report-scope figures | 1,611 |
| Mismatches reviewed | **100** |
| Basis of every mismatch | **standalone** (0 consolidated mismatches) |

Consolidated report figures were already kept out of Verified: before this pass they were mostly `Unavailable` (`basis_not_published`); they are now classified as **`Basis Mismatch` (`basis_differ`)** when the provider’s basis differs, which matches the product rule that standalone never confirms consolidated.

## 2. Breakdown by attributed cause

Classification uses reason codes, metric comparability metadata, and percentage gaps. It is an investigation label, not a silent status rewrite.

| Cause (investigation) | Count | Engine treatment after improvements |
|---|---|---|
| Definition difference already flagged (`definition_may_differ`, mainly OperatingProfit / TotalEquity) | 49 | OperatingProfit & CashAndEquivalents → **Insufficient Evidence** (`definitions_not_aligned`); approximate metrics with notes stay Mismatch but explained |
| Large numerical disagreement (≥20%, beyond tolerance) | 18 | Remain **Mismatch** |
| Likely definition/scope (TotalLiabilities / equity-adjacent beyond tolerance) | 11 | Remain **Mismatch**; TotalLiabilities now carries an approximate definition note |
| Numerical disagreement (1–20%) | 11 | Remain **Mismatch** |
| Near-tolerance rounding (&lt;1% but beyond ±2 SBP published units) | 9 | Remain **Mismatch** (not auto-Verified) |
| Providers disagree (SBP vs PSX) | 2 | Remain **Mismatch** (`providers_disagree`); not trust-penalised |

### By metric (before reclassification)

| Metric | Count |
|---|---|
| OperatingProfit | 41 |
| TotalLiabilities | 13 |
| NetIncome | 9 |
| CurrentAssets | 9 |
| TotalEquity | 8 |
| CurrentLiabilities | 8 |
| Revenue | 5 |
| GrossProfit | 4 |
| TotalAssets | 2 |
| CostOfRevenue | 1 |

### By company (top)

ILP 24, PIOC 21, FCCL 17, ANL 10, BWCL 9, KOHC 6, POWER 6, others ≤2.

### By percentage gap

≥20%: 44 · &lt;5%: 21 · &lt;1%: 19 · &lt;20%: 16

## 3. Representative examples (evidence retained in engine rows)

1. **OperatingProfit / definition** — many companies. SBP line is **EBIT**; FinSight uses annual-report **operating profit**. Example pattern: FCCL / ILP OperatingProfit with `definition_may_differ`. **Action taken:** mark metric `not_directly_comparable` → Insufficient Evidence.
2. **ILP TotalEquity** — gaps about −35% to −47% with SBP equity (includes revaluation surplus C3). Remains unresolved Mismatch with approximate definition note; not Verified.
3. **Near tolerance** — KOHC FY2021 TotalAssets differs by PKR 2,306 on a ~PKR 31.8B figure (&lt;0.001%). Still beyond ±2×Rs.'000 cell tolerance. Left as Mismatch; raising tolerance without a published SBP rule would invent precision.
4. **Providers disagree** — two Revenue/PAT cases where one provider agrees and the other does not. Status stays Mismatch with `providers_disagree`; trust does not penalise.

Machine-readable dump: `tests/audits/mismatch_investigation.json`.

## 4. What was corrected vs left unresolved

**Corrected with evidence (status semantics, not inventing agreement):**
- Differing reporting bases → `Basis Mismatch` / `basis_differ` (was `Unavailable` / `basis_not_published`).
- Not-directly-comparable metrics (OperatingProfit, CashAndEquivalents) → `Insufficient Evidence` instead of Mismatch (including when values are numerically close).
- Explicit metric definition / comparability layer in `multi_source.METRICS`.
- FFC company identity mapped to SBP with documented Dec vs Stage B Jun conflict; SBP period ends preserved; Stage B untouched. FFC reports remain ineligible, so this does not mint Verified rows.

**After-pass report-scope counts (85 reports, 1,611 figures):**
Verified 535 · Mismatch **59** · Restated 16 · Basis Mismatch 795 · Period Mismatch 1 · Insufficient Evidence 70 · Unavailable 135.

**Unresolved (still Mismatch, as required):**
- ILP / PIOC / FCCL / ANL / BWCL material standalone gaps on Revenue, PAT, equity, liabilities, CA/CL where definitions are aligned or only approximate (~59 remaining).
- Near-tolerance residuals under 1%.
- No second independent consolidated publisher was available in-project to verify consolidated reports.

## 5. Recommended follow-ups (need supervisor approval)

1. Manual review of ILP and PIOC standalone packs against SBP line items (possible restatement or mapping of equity subtotals).
2. Decide whether SBP rounding tolerance should be widened beyond the published “minor differences” note (currently ±2 units).
3. Source a genuinely independent **consolidated** dataset before claiming consolidated Verified coverage.
4. Stage B FFC unit / year-end quality (separate track; do not silently patch CSV here).
